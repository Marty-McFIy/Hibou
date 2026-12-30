"""
title: Documents joints
author: Hibou
version: 0.1.5
description: Trois demandes en français, sans bouton : « Anonymise ce document » (puis « Remets les vrais noms ») « Remplis ce modèle » (Word ou Excel, mise en page gardée) et « Fais un résumé audio ».
"""
# N773, N774, N779 : le modèle ne recopie jamais le document. Il classe des noms ou donne la valeur de zones numérotées ; ce filtre fait le reste
# dans le fichier d'origine (XML d'Office ouvert), donc la mise en page, les logos et les formules restent.
import asyncio
import inspect
import io
import json
import re
import unicodedata
import urllib.parse
import uuid
import zipfile

from pydantic import BaseModel, Field

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
# Textes hors des paragraphes : graphiques, en-têtes imprimés et commentaires d'Excel ; titres de colonnes des tableaux et valeurs des tableaux croisés.
LIBRES = {"{http://schemas.openxmlformats.org/drawingml/2006/chart}v", "{http://schemas.microsoft.com/office/spreadsheetml/2018/threadedcomments}text",
          *(S + x for x in ("oddHeader", "oddFooter", "evenHeader", "evenFooter", "firstHeader", "firstFooter"))}
LIBRES_ATTRIBUTS = {S + "tableColumn": "name", S + "cacheField": "name", S + "s": "v"}
ESPACE = "{http://www.w3.org/XML/1998/namespace}space"
BUREAU = (".docx", ".docm", ".dotx", ".xlsx", ".xlsm", ".pptx")
TEXTE = (".txt", ".md", ".csv", ".tsv", ".log", ".json", ".xml", ".yml", ".yaml", ".ini", ".conf", ".cfg", ".html", ".sql", ".sh", ".ps1", ".py", ".eml")
TAILLE = 200_000_000   # XML décompressé : une archive piégée s'arrête là


# --- lire et écrire dans un fichier Office ------------------------------------
def ouvrir(donnees: bytes) -> dict:
    with zipfile.ZipFile(io.BytesIO(donnees)) as z:
        if sum(i.file_size for i in z.infolist()) > TAILLE:
            raise ValueError("document trop gros")
        return {i.filename: z.read(i) for i in z.infolist()}


def fermer(pieces: dict) -> bytes:
    sortie = io.BytesIO()
    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, b in pieces.items():
            z.writestr(nom, b)
    return sortie.getvalue()


def arbre(b: bytes):
    from lxml import etree
    return etree.fromstring(b, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True))


def en_xml(racine) -> bytes:
    from lxml import etree
    return etree.tostring(racine, xml_declaration=True, encoding="UTF-8", standalone=True)


def morceaux(bloc) -> list:
    """[(nœud ou None, texte)] d'un paragraphe Word ou PowerPoint, ou d'un texte Excel ; tabulations et sauts comptent comme des séparateurs."""
    paragraphes, r = {W + "p", A + "p", S + "si", S + "is", S + "text"}, []
    for n in bloc.iter():
        if n is bloc or not isinstance(n.tag, str):
            continue
        parent = next((a for a in n.iterancestors() if a.tag in paragraphes or a.tag == S + "rPh"), None)
        if parent is not bloc:   # zone de texte imbriquée : traitée avec son propre paragraphe
            continue
        if n.tag in (W + "t", W + "delText", W + "instrText", A + "t", S + "t"):
            r.append((n, n.text or ""))
        elif n.tag in (W + "tab", W + "br", W + "cr", A + "br") and n.getparent().tag != W + "tabs":
            r.append((None, "\t" if n.tag == W + "tab" else "\n"))
    return r


def ecrire(bloc, changements: list):
    """[(début, fin, texte)] posés dans les morceaux du paragraphe : chaque morceau garde sa police et ses couleurs."""
    for debut, fin, texte in sorted(changements, reverse=True):
        pos, pose = 0, False
        for n, t in morceaux(bloc):
            a, b = pos, pos + len(t)
            pos = b
            touche = a <= debut <= b and not pose if debut == fin else max(a, debut) < min(b, fin)
            if n is None or not touche:
                continue
            n.text = t[:max(debut - a, 0)] + ("" if pose else texte) + t[max(min(fin, b) - a, 0):]
            n.set(ESPACE, "preserve")
            pose = True


def blocs(racine):
    return [e for e in racine.iter(W + "p", A + "p", S + "si", S + "is", S + "text")]


def texte_de(bloc) -> str:
    return "".join(t for _, t in morceaux(bloc))


def libres(racine):
    """(élément, attribut ou None, texte, texte sans les codes de mise en page « &L » d'un en-tête d'Excel, à la même longueur)."""
    for e in racine.iter():
        k = LIBRES_ATTRIBUTS.get(e.tag)
        if (e.tag in LIBRES and e.text) or (k and e.get(k)):
            t = e.get(k) if k else e.text
            yield e, k, t, re.sub(r'&("[^"]*"|\d+|[A-Za-z])', lambda m: "\n" * len(m[0]), t) if e.tag.endswith(("Header", "Footer")) else t


def nombre_long(c) -> str:
    """Numéro saisi comme un nombre dans Excel (SIRET, téléphone : le zéro de tête, perdu à la saisie, est remis), ou ""."""
    v = (c.findtext(S + "v") or "") if c.get("t") in (None, "n") and c.find(S + "f") is None else ""
    return "" if not re.fullmatch(r"[1-9]\d{8,14}", v) else "0" + v if len(v) == 9 else v


# --- anonymiser ---------------------------------------------------------------
PASSE = r"password|passwd|mdp|pwd|mots? de passe|passphrase"
MOTS = rf"secret|token|jeton|{PASSE}|api[_-]?key|private[_-]?key|clé|cle|community|credential"
# Suite d'une phrase et non un secret : « mot de passe : voir le coffre », « la clé est posée ici ». Sinon, « voir » était masqué partout, sans retour.
PHRASE = r"(?!(?:voir|demande\w*|dans|chez|sous|sur|avec|pour|obligatoire|nécessaire|requise?|inconnue?|identique|différente?|toujours|aucune?|bien|trop|plus)(?!\w))"
REGLES = [   # (genre, forme, groupe à masquer) : ce qui se reconnaît sans modèle, dans cet ordre
    ("Secret", r"-----BEGIN [A-Z ]*-----.*?-----END [A-Z ]*-----", 0),
    ("Secret", rf"(?i)(?<![a-zé])(?:{MOTS})(?:[_-]\w+)*[\"']?\s*[:=]\s*([\"'])([^\n]{{4,}}?)\1", 2),
    ("Secret", rf"(?i)(?<![a-zé])(?:{MOTS})(?:[_-]\w+)*[\"']?\s*(?:[:=]|est(?!\s+[a-zà-ÿ]+ée?s?(?!\w)))\s*[\"']?{PHRASE}([^\s\"',;<>]{{4,}})", 1),
    ("Secret", rf"(?i)(?<![a-zé])(?:{PASSE}) [^:=\n]{{1,40}}[:=]\s*{PHRASE}([^\s\"',;<>]{{4,}})", 1),                            # mot de passe du compte admin : …
    ("Secret", rf"(?im)^\s*(?:{PASSE})\b[^:=\n]{{0,30}}:?\n(?=\S*[\d\W_])(\S{{4,60}})$", 1),                                    # case d'un tableau, valeur dans la suivante
    ("Secret", r"(?i)\b(?:password|secret|pre-shared-key|psk|key-string)\s+(?:(?:encrypted|cipher|sha\d*|\d{1,2})\s+)*(?=\S*\d)(\S{4,})", 1),   # configuration réseau
    ("Secret", r"(?i)\bsnmp[^\n]{0,30}\bcommunity\s+(?:(?:name|read-only|read-write)\s+)?\"?([^\s\"]{4,})", 1),
    ("Secret", r"(?i)\b(?:bearer|basic)\s+([A-Za-z0-9+/_=.~-]{8,})", 1),
    ("Secret", r"\beyJ[\w-]+\.[\w-]+\.[\w-]*|\b(?:sk|ghp|gho|ghs|hf|glpat|github_pat)[-_][A-Za-z0-9_-]{12,}", 0),
    ("Courriel", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", 0),
    ("IBAN", r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b", 0),
    ("Numéro", r"(?<!\d)(?:\d{4}[ -]?){3}\d{4}(?!\d)", 0),                                                 # carte bancaire
    ("Numéro", r"(?<!\d)[12][ .]?\d{2}[ .]?\d{2}[ .]?\d[\dAB][ .]?\d{3}[ .]?\d{3}(?:[ .]?\d{2})?(?!\d)", 0),  # sécurité sociale
    ("Numéro", r"(?<!\d)\d{3} ?\d{3} ?\d{3} ?\d{5}(?!\d)|(?i:siren)\D{0,5}(?:\d{3} ?){3}", 0),                # SIRET, SIREN
    ("Téléphone", r"(?<!\d)(?<!\d\.)(?:(?:\+|00)33[ .-]?(?:\(0\)[ .-]?)?|0)[1-9](?:[ .-]?\d{2}){4}(?!\.?\d)", 0),
    ("Immatriculation", r"\b[A-HJ-NP-TV-Z]{2}-\d{3}-[A-HJ-NP-TV-Z]{2}\b", 0),
    ("Date de naissance", r"(?i)\bnée?s? le (\d{1,2}[ /.-](?:\d{1,2}|[a-zéû]+)[ /.-]\d{2,4})", 1),
    ("Adresse MAC", r"(?i)(?<![\w:-])[0-9a-f]{2}(?:[:-][0-9a-f]{2}){5}(?![\w:-])", 0),
    ("Adresse IP", r"(?<![\w.])(?!127\.|0\.|255\.)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:/\d{1,2})?(?![\w.]\d|\w)", 0),
    ("Adresse IP", r"(?i)(?<![\w:.])(?!::1(?![\w:]))(?:(?:[0-9a-f]{1,4}:){7}[0-9a-f]{1,4}|(?=[0-9a-f:]*::)[0-9a-f:]{3,39})(?![\w:])", 0),   # pas une heure (14:30:25)
    ("Serveur", r"(?i)(?<![\w.-])(?:[a-z0-9-]+\.)+(?:local|lan|intra|intranet|internal|corp|home)(?![\w-])", 0),
    ("Adresse", r"(?i)\b\d{1,4}(?: ?(?:bis|ter))?,? (?:rue|avenue|av\.|boulevard|bd|place|chemin|route|allée|impasse|quai|cours|square) [^,;\n|]{2,60}", 0),
    ("Adresse", r"\b(?!\d+ (?:Go|Mo|Ko|To|Hz|V|W|A)\b)\d{5} [A-ZÉÈ][\w'’-]+(?:[ -][A-ZÉÈ][\w'’-]+)*", 0),
]
NOM = r"[A-ZÀ-ÖØ-Þ][\wÀ-ÿ’'-]*"
RE_NOMS = re.compile(rf"(?:\b(?:M\.|Mme|Mlle|Mlle|Dr|Me|Monsieur|Madame)\s+)?(?<![\w’'.-]){NOM}(?:(?: (?:de|du|des|la|le|d’|d'|&))?(?: {NOM}|(?<=[’']){NOM})){{0,4}}")
CIVILITE = re.compile(r"^(?:M\.|Mme|Mlle|Dr|Me|Monsieur|Madame)\s+")
VIDES = set("le la les un une des ce cet cette ces il elle ils elles on je tu nous vous et ou où mais donc or ni car si de du en au aux par pour sur dans avec sans sous "
            "quand comme qui que quoi dont lors puis ensuite enfin après avant voir note notes attention objet titre page date nom total oui non bonjour cordialement merci "
            "janvier février mars avril mai juin juillet août septembre octobre novembre décembre lundi mardi mercredi jeudi vendredi samedi dimanche".split())
# Noms de famille et prénoms qui sont aussi des mots : masqués seuls avec leur majuscule, sinon « une procédure claire » y passait.
AUSSI_MOTS = set("aurore avril beau berger blanc blanche bon boucher boulanger bourgeois brun carré chevalier claire court cousin croix dubois fleur fontaine fort france "
                 "grand gros jardin jeune long marchand marin maison mercier meunier moulin noir olive page petit pierre place pont prudence riche rivière roche roi rose "
                 "rouge roux sage serein simple tour vallée vert violette voisin".split())
# Mots qui précèdent un nom dans un titre : « Dossier de Paul Vernier » (N924).
TITRES = set("absence anniversaire arrivée attestation bulletin bureau candidature certificat commande compte congés contrat convocation courrier demande départ devis dossier "
             "entretien facture fiche formation lettre mission ordinateur planning poste rapport visite".split())
GENRES = {"personne": "Personne", "organisation": "Organisation", "lieu": "Lieu", "projet": "Projet"}


def candidats(texte: str, limite: int = 200) -> list:
    """[(nom, extrait)] : suites de mots à majuscule à faire classer par le modèle, les plus parlantes d'abord. Au-delà de la limite, extrait vide :
    le nom n'est pas soumis au modèle, donc masqué ; seuls les mots de début de phrase sont alors laissés. Fonction pure."""
    minuscules, vus = set(re.findall(r"(?<![\w’'-])[a-zà-ÿ][\wà-ÿ-]+", texte)), {}
    for m in RE_NOMS.finditer(texte):
        brut = re.sub(r"\s+", " ", m[0]).strip(" .’'-")
        nom = CIVILITE.sub("", brut)
        mots = nom.split()
        while mots and mots[0].lower() in VIDES:
            mots = mots[1:]
        while mots and mots[-1].lower() in VIDES:
            mots = mots[:-1]
        nom = " ".join(mots)
        if len(nom) < 2 or nom.isdigit() or (len(mots) == 1 and nom.lower() in VIDES):
            continue
        ligne = texte[texte.rfind("\n", 0, m.start()) + 1:(texte.find("\n", m.end()) + 1 or len(texte) + 1) - 1].strip() == m[0].strip()   # case d'un tableau
        debut = not ligne and not texte[max(0, m.start() - 9):m.start()].rstrip(" ").endswith(tuple("abcdefghijklmnopqrstuvwxyzéèà,(:«")) and len(mots) == 1 and brut == nom
        if debut and nom.lower() in minuscules:   # « Serveur en panne » ; pas « Contact : Dupont (compte dupont) »
            continue
        rang = 0 if brut != nom else 1 if len(mots) > 1 else 3 if debut else 2   # civilité, plusieurs mots, milieu de phrase, début de phrase
        if nom not in vus or rang < vus[nom][0]:
            extrait = re.sub(r"\s+", " ", texte[max(0, m.start() - 35):m.end() + 35]).strip()
            vus[nom] = (rang, len(vus), extrait)
    for nom in list(vus):   # « Dossier de Paul Vernier » quand « Paul Vernier » est cité seul : sinon « Dossier de » revenait partout avec le vrai nom (N924)
        m = re.fullmatch(r"([\w’'-]+) (?:(?:de|du|des) |d[’'])(.+ .+)", nom)
        if m and m[1].lower() in TITRES and m[2] in vus:   # pas « Antoine de Saint Exupéry » : le prénom resterait en clair
            del vus[nom]
    ordre = sorted(vus.items(), key=lambda kv: kv[1][:2])
    return [(n, e) for n, (_, _, e) in ordre[:limite]] + [(n, "") for n, (r, _, _) in ordre[limite:] if r < 3]


class Table:
    """valeur → repère, le même partout : « [Personne 1] »."""
    def __init__(self, lignes=()):
        self.reperes, self.n = {}, {}
        for repere, valeur in lignes:
            self.reperes[valeur] = repere
            m = re.fullmatch(r"\[(.+) (\d+)\]", repere)
            self.n[m[1]] = max(self.n.get(m[1], 0), int(m[2]))

    def ajouter(self, genre: str, valeur: str):
        valeur = valeur.strip()
        if len(valeur) < 2 or re.fullmatch(r"\[[^\]]+ \d+\]", valeur):
            return
        for v, r in self.reperes.items():
            if v.lower() == valeur.lower():
                return
            # « Dupont » après « Jean Dupont » : même personne, même repère.
            if genre == "Personne" and r.startswith("[Personne") and set(valeur.lower().split()) <= set(v.lower().split()):
                self.reperes[valeur] = r
                return
        self.n[genre] = self.n.get(genre, 0) + 1
        self.reperes[valeur] = f"[{genre} {self.n[genre]}]"

    def formes(self) -> list:
        """[(expression, repère)] : la valeur, et pour une personne son nom seul, son prénom seul et ses identifiants usuels."""
        r, seul = {}, lambda x: f"(?-i:{re.escape(x.capitalize())}|{re.escape(x.upper())})" if x.lower() in AUSSI_MOTS else re.escape(x)
        for v, rep in self.reperes.items():
            r[seul(v) if rep.startswith("[Personne") and " " not in v else r"\s+".join(map(re.escape, v.split()))] = rep
        for v, rep in self.reperes.items():
            mots = [m for m in re.split(r"[\s]+", v) if len(m) > 2 and m.lower() not in VIDES]
            if rep.startswith("[Personne") and len(mots) > 1:
                prenom, nom = mots[0], mots[-1]
                sans = lambda x: re.escape(unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower())
                if not sans(prenom) or not sans(nom):   # autre alphabet : pas d'identifiant à en tirer
                    sans = re.escape
                for f in (seul(nom), seul(prenom), rf"{sans(prenom)[0]}[._-]?{sans(nom)}", rf"{sans(prenom)}[._-]?{sans(nom)}",
                          rf"{sans(nom)}[._-]?{sans(prenom)}?", rf"{sans(nom)}[._-]?{sans(prenom)[0]}"):
                    r.setdefault(f, rep)
        return sorted(r.items(), key=lambda x: (r"\s+" not in x[0], -len(x[0])))   # « Jean Dupont » avant « Dupont »


def reperer(texte: str, table: Table):
    """Ce qui se reconnaît à sa forme : adresses, numéros, secrets."""
    for genre, forme, groupe in REGLES:
        for m in re.finditer(forme, texte, flags=re.S if genre == "Secret" else 0):
            table.ajouter(genre, m[groupe].rstrip(".,;:"))


def masque(table: Table):
    """texte → [(début, fin, repère)]"""
    formes = table.formes()
    if not formes:
        return lambda t: []
    rx = re.compile("|".join(f"(?<![\\w@])(?P<g{i}>{f})(?!\\w)" if re.match(r"\w", f) else f"(?P<g{i}>{f})" for i, (f, _) in enumerate(formes)), re.I)
    return lambda t: [(m.start(), m.end(), formes[int(m.lastgroup[1:])][1]) for m in rx.finditer(t)]


def poser(texte: str, changements: list) -> str:
    for a, b, r in sorted(changements, reverse=True):
        texte = texte[:a] + r + texte[b:]
    return texte


def texte_du_fichier(nom: str, donnees: bytes) -> str:
    """Texte complet d'un fichier Office ou texte ; "" pour les autres (PDF : texte déjà extrait par Open WebUI)."""
    if nom.lower().endswith(BUREAU):
        r = []
        for p, b in ouvrir(donnees).items():
            if p.endswith(".xml") and p.startswith(("word/", "xl/", "ppt/")):
                racine = arbre(b)
                r += [texte_de(x) for x in blocs(racine)] + [c.findtext(S + "v") or "" for c in racine.iter(S + "c") if c.get("t") == "str"]
                r += [f.get("name") or "" for f in racine.iter(S + "sheet")] + [t for _, _, _, t in libres(racine)] + [n for c in racine.iter(S + "c") if (n := nombre_long(c))]
            elif p.lower().endswith(BUREAU):   # classeur d'un graphique
                r.append(texte_du_fichier(p, b))
        return "\n".join(r)
    if nom.lower().endswith(TEXTE):
        if donnees[:2] in (b"\xff\xfe", b"\xfe\xff"):   # sorties de PowerShell : illisibles autrement, donc « rien à masquer »
            return donnees.decode("utf-16")
        try:
            return donnees.decode("utf-8")
        except UnicodeDecodeError:
            return donnees.decode("cp1252", "replace")
    return ""


def changer_fichier(nom: str, donnees: bytes, changer) -> tuple:
    """(fichier modifié, remarques). changer(texte) → [(début, fin, texte)]. Office : texte, notes, commentaires, auteurs et liens ; le reste tel quel."""
    if not nom.lower().endswith(BUREAU):
        return poser(texte_du_fichier(nom, donnees), changer(texte_du_fichier(nom, donnees))).encode(), []
    pieces, images = ouvrir(donnees), 0
    for p, b in list(pieces.items()):
        if p.lower().endswith(BUREAU):   # classeur d'un graphique
            pieces[p], r = changer_fichier(p, b, changer)
            images += bool(r)
            continue
        if re.search(r"/(media|embeddings)/|thumbnail", p):
            images += 1
            if "thumbnail" in p:   # aperçu de la première page : illisible à vérifier, sans utilité
                images -= 1
                pieces[p] = b""
        if p.endswith(".rels"):
            racine = arbre(b)
            for lien in racine:
                cible = urllib.parse.unquote(lien.get("Target") or "")
                if lien.get("TargetMode") == "External" and changer(cible):
                    lien.set("Target", "https://exemple.invalid/")
            pieces[p] = en_xml(racine)
        elif p.startswith("docProps/") and p.endswith(".xml"):
            racine = arbre(b)
            for e in racine.iter():
                if isinstance(e.tag, str) and e.text and e.text.strip():
                    e.text = "" if re.search(r"\}(creator|lastModifiedBy|Manager|Company)$", e.tag) else poser(e.text, changer(e.text))
            pieces[p] = en_xml(racine)
        elif p.endswith(".xml") and p.startswith(("word/", "xl/", "ppt/")):
            racine = arbre(b)
            for x in blocs(racine):
                ecrire(x, changer(texte_de(x)))
            for c in racine.iter(S + "c"):
                v = c.find(S + "v")
                if c.get("t") == "str" and v is not None and v.text:
                    v.text = poser(v.text, changer(v.text))
                n = nombre_long(c)
                if n and changer(n):
                    en_texte(c, poser(n, changer(n)))
            for e, k, t, vu in list(libres(racine)):
                if k:
                    e.set(k, poser(t, changer(vu)))
                else:
                    e.text = poser(t, changer(vu))
            for e in racine.iter():
                for k, v in (e.attrib.items() if isinstance(e.tag, str) else ()):
                    if re.search(r"(^|\})(author|initials|displayName|userId|providerId|descr|title|alt)$", k) and v:
                        e.set(k, "Auteur" if k.endswith(("author", "initials", "displayName", "userId", "providerId")) else poser(v, changer(v)))
            for a in racine.iter(S + "author"):
                a.text = "Auteur"
            pieces[p] = en_xml(racine)
    if "docProps/thumbnail.jpeg" in pieces or any("thumbnail" in p for p in pieces):   # déclaré dans _rels : retiré avec son lien
        for p in [p for p in pieces if "thumbnail" in p]:
            del pieces[p]
        racine = arbre(pieces["_rels/.rels"])
        for lien in list(racine):
            if "thumbnail" in (lien.get("Target") or ""):
                racine.remove(lien)
        pieces["_rels/.rels"] = en_xml(racine)
    remarques = [f"{images} image(s) ou objet(s) incorporé(s) non vérifié(s) : regarde-les toi-même"] if images else []
    return fermer(pieces), remarques


def oublies(donnees: bytes, valeurs: list) -> list:
    """Valeurs encore lisibles quelque part dans le fichier produit (nom de feuille, propriété, champ rare). Fonction pure."""
    try:
        tout = "\n".join(b.decode("utf-8", "ignore") for p, b in ouvrir(donnees).items() if p.endswith((".xml", ".rels")))
    except zipfile.BadZipFile:
        tout = donnees.decode("utf-8", "ignore")
    from html import unescape
    tout = re.sub(r"\[[^\[\]\n]{3,30} \d+\]", "", unescape(tout)).lower()   # « Téléphone » dans « [Téléphone 1] » n'est pas un oubli
    return [v for v in valeurs if len(v) > 3 and re.search(rf"(?<!\w){re.escape(v.lower())}(?!\w)", tout)]


def references() -> set:
    """Références des équipements livrés avec Hibou (N790) ; aucune si les fiches sont absentes."""
    import glob
    return {l[14:].strip() for f in glob.glob("/app/hibou-fiches/*.md") for l in open(f, encoding="utf-8") if l.startswith("- Référence : ")}


def classement(reponse: str, noms: list, materiel=frozenset()) -> list:
    """Lignes « 3 personne » du modèle → [(genre, nom)] à masquer. Un nom que le modèle n'a pas classé est masqué aussi. Fonction pure."""
    dit = {int(n): g for n, g in re.findall(r"^\W*(\d+)[^a-z\n]+(?:.*\W)?(personne|organisation|entreprise|lieu|ville|projet|client|courant|produit|technique)\b", reponse.lower(), flags=re.M)}
    genres = {**GENRES, "entreprise": "Organisation", "client": "Organisation", "ville": "Lieu"}
    # Référence de matériel (C9300-48P) prise pour un projet par un petit modèle : en clair seulement si elle est dans les fiches livrées.
    # « ATLAS-2027 » a la même forme : dans le doute, masqué (N945).
    r = [(genres.get(dit.get(i), "Nom"), n) for i, n in enumerate(noms, 1)
         if dit.get(i) not in ("courant", "produit", "technique") and not (dit.get(i) == "projet" and n in materiel)]
    return sorted(r, key=lambda x: -len(x[1].split()))   # « Jean Dupont » avant « Dupont »


RE_LIGNE = re.compile(r"^\| (\[[^\]|]+ \d+\]) \| (.+?) \|$", flags=re.M)


def table_en_markdown(table: Table) -> str:
    lignes = [(r, "(masqué)" if r.startswith("[Secret") else v.replace("|", "\\|").replace("\n", " ")) for v, r in table.reperes.items()]
    return "\n".join(["| Repère | Valeur d’origine |", "| --- | --- |"] + [f"| {r} | {v} |" for r, v in dict.fromkeys(lignes)])


def table_de(messages: list) -> list:
    """[(repère, valeur)] de la dernière table donnée dans la conversation."""
    for m in reversed(messages):
        if m.get("role") == "assistant":
            l = [(r, v.replace("\\|", "|")) for r, v in RE_LIGNE.findall(contenu_de(m)) if v != "(masqué)"]
            if l:
                return l
    return []


def retablir(texte: str, lignes: list) -> list:
    """Repères → valeurs d'origine (la forme la plus complète de chacun). Fonction pure."""
    complet = {}
    for r, v in lignes:
        if len(v) > len(complet.get(r.lower(), "")):
            complet[r.lower()] = v
    return [(m.start(), m.end(), complet[m[0].lower()]) for m in re.finditer(r"\[[^\[\]\n]{3,30} \d+\]", texte) if m[0].lower() in complet]


# --- remplir un modèle --------------------------------------------------------
RE_ZONE = re.compile(r"\{\{[^{}\n]{1,80}\}\}|_{3,}|[.…]{4,}|…{2,}|☐|\[(?![xX ]?\])[^\[\]\d\n][^\[\]\n]{2,80}\]|<[^<>\n]{3,60}>")
ZONES = 200


def zones_docx(pieces: dict) -> tuple:
    """(arbres, texte avec les zones numérotées, [(paragraphe, début, fin, libellé, contrôle)])"""
    arbres, zones, lignes = {}, [], []

    def para(p, suivant=None, cellule=False, droite=""):
        t, r, fin = texte_de(p), "", 0
        invite = next((s for s in p.iterancestors(W + "sdt") if s.find(f"{W}sdtPr/{W}showingPlcHdr") is not None), None)
        trouvees = [(0, len(t))] if invite is not None and t else [m.span() for m in RE_ZONE.finditer(t)]
        if not trouvees and not cellule and re.search(r":\s*$", t) and len(t) < 90 and (suivant is None or not texte_de(suivant).strip() or re.match(r"[^:.]{2,40}\s*:", texte_de(suivant))):
            trouvees = [(len(t), len(t))]
        for a, b in trouvees[:max(0, ZONES - len(zones))]:
            libelle = t[b:].strip() if t[a:b] == "☐" else t[fin:a].strip(" :\t")
            zones.append((p, a, b, (libelle or droite or t[a:b].strip("{}[]<>"))[:60], invite))
            r += t[fin:a] + ("☐" if t[a:b] == "☐" else "") + f"[[{len(zones)}]]"
            fin = b
        return r + t[fin:]

    def parcourir(el, cellule=False, droite=""):
        r, enfants = [], [e for e in el if isinstance(e.tag, str)]
        for i, e in enumerate(enfants):
            if e.tag == W + "p":
                suivant = next((x for x in enfants[i + 1:i + 2] if x.tag == W + "p"), None)
                r.append(para(e, suivant, cellule, droite))
            elif e.tag == W + "tbl":
                entete = []
                for tr in e.iter(W + "tr"):
                    if next(tr.iterancestors(W + "tbl")) is not e:
                        continue
                    cases, gauche = [], ""
                    for c, tc in enumerate(tr.iter(W + "tc")):
                        if next(tc.iterancestors(W + "tr")) is not tr:
                            continue
                        titre = " · ".join(x for x in (gauche, entete[c] if c < len(entete) else "") if x)[:60]
                        t = " ".join(x for x in parcourir(tc, True, titre) if x.strip())
                        if not t.strip() and titre and len(zones) < ZONES and (vide := tc.find(W + "p")) is not None:
                            zones.append((vide, 0, 0, titre, None))
                            t = f"[[{len(zones)}]]"
                        elif c == 0 and "[[" not in t:
                            gauche = t.strip(" :")
                        cases.append(t)
                    entete = entete or [("" if "[[" in t else t.strip(" :")) for t in cases]
                    r.append("| " + " | ".join(cases) + " |")
            elif e.tag in (W + "sdt", W + "sdtContent", W + "ins", W + "body", W + "smartTag", W + "customXml"):
                r += parcourir(e, cellule, droite)   # shortcut: zones de texte flottantes non remplies, à ajouter si un formulaire en a
        return r

    for p in ["word/document.xml"] + sorted(x for x in pieces if re.fullmatch(r"word/(header|footer)\d*\.xml", x)):
        arbres[p] = arbre(pieces[p])
        lignes += parcourir(arbres[p])
    return arbres, "\n".join(l for l in lignes if l.strip()), zones


def colonne(n: int) -> str:
    r = ""
    while n:
        n, x = divmod(n - 1, 26)
        r = chr(65 + x) + r
    return r


def rang(lettres: str) -> int:
    n = 0
    for c in lettres:
        n = n * 26 + ord(c) - 64
    return n


def zones_xlsx(pieces: dict) -> tuple:
    """Cases vides à côté ou au-dessous d'un libellé, et {{champs}} : (arbres, texte, [(feuille, ligne, colonne, champ ou None, libellé)])"""
    communs = [texte_de(x) for x in arbre(pieces["xl/sharedStrings.xml"]).iter(S + "si")] if "xl/sharedStrings.xml" in pieces else []
    classeur, liens = arbre(pieces["xl/workbook.xml"]), {l.get("Id"): l.get("Target") for l in arbre(pieces["xl/_rels/workbook.xml.rels"])}
    arbres, lignes, zones = {}, [], []
    for f in classeur.iter(S + "sheet"):
        cible = liens[f.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")]
        p = cible.lstrip("/") if cible.startswith("/") else "xl/" + cible
        if p not in pieces or f.get("state") in ("hidden", "veryHidden") or "worksheets" not in p:
            continue
        arbres[p] = racine = arbre(pieces[p])
        cases, formules, fusion = {}, set(), set()
        for c in racine.iter(S + "c"):
            m = re.fullmatch(r"([A-Z]+)(\d+)", c.get("r") or "")
            if not m:
                continue
            k, v = (int(m[2]), rang(m[1])), c.findtext(S + "v") or ""
            cases[k] = communs[int(v)] if c.get("t") == "s" and v else "".join(texte_de(x) for x in c.iter(S + "is")) if c.get("t") == "inlineStr" else v
            if c.find(S + "f") is not None:
                formules.add(k)
        for m in racine.iter(S + "mergeCell"):
            a, b = (m.get("ref") + ":" + m.get("ref")).split(":")[:2]
            (ca, la), (cb, lb) = (re.fullmatch(r"([A-Z]+)(\d+)", x).groups() for x in (a, b))
            haut = (int(la), rang(ca))
            fusion |= {(l, c) for l in range(int(la), int(lb) + 1) for c in range(rang(ca), rang(cb) + 1)} - {haut}
        texte = lambda l, c: (cases.get((l, c)) or "").strip()
        lisible = lambda t: bool(re.search(r"[A-Za-zÀ-ÿ]{2}", t))
        gauche = lambda l, c: next((x for x in range(c - 1, 0, -1) if (l, x) not in fusion), 0)
        ajout = set()
        for (l, c), t in list(cases.items()):   # case de droite d'un libellé, même si elle n'existe pas encore
            droite = next(x for x in range(c + 1, c + 99) if (l, x) not in fusion)
            if t.strip().endswith(":") and not texte(l, droite):
                ajout.add((l, droite))
        lignes.append(f"Feuille « {f.get('name')} »")
        for l in sorted({k[0] for k in list(cases) + list(ajout)})[:300]:
            rendu = []
            for c in sorted(c for x, c in set(cases) | ajout if x == l):
                t, k = texte(l, c), (l, c)
                if k in formules or k in fusion:
                    rendu += [t] if t else []
                    continue
                if t:
                    fin, r = 0, ""
                    for m in RE_ZONE.finditer(t):
                        if len(zones) < ZONES:
                            zones.append((p, l, c, m.span(), t[fin:m.start()].strip(" :") or m[0].strip("{}[]<>")))
                            r += t[fin:m.start()] + f"[[{len(zones)}]]"
                            fin = m.end()
                    rendu.append(r + t[fin:])
                    continue
                a_gauche = texte(l, gauche(l, c))
                titre = next((texte(x, c) for x in range(l - 1, max(0, l - 40), -1) if texte(x, c)), "")
                libelle = a_gauche if lisible(a_gauche) else titre if lisible(titre) and (l - 1, c) in cases else ""
                if libelle and len(zones) < ZONES:
                    zones.append((p, l, c, None, libelle.strip(" :")[:60]))
                    rendu.append(f"[[{len(zones)}]]")
            if rendu:
                lignes.append(" | ".join(rendu))
    return arbres, "\n".join(lignes), zones


def en_texte(c, texte: str):
    """Case d'Excel changée en texte, style gardé."""
    from lxml import etree
    for x in list(c):
        c.remove(x)
    c.set("t", "inlineStr")
    t = etree.SubElement(etree.SubElement(c, S + "is"), S + "t")
    t.text = texte
    t.set(ESPACE, "preserve")


def poser_case(racine, ligne: int, col: int, texte: str):
    """Case créée ou reprise avec son style ; un nombre reste un nombre."""
    from lxml import etree
    donnees = racine.find(S + "sheetData")
    r = next((x for x in donnees if x.get("r") == str(ligne)), None)
    if r is None:
        r = etree.Element(S + "row", r=str(ligne))
        donnees.insert(sum(int(x.get("r")) < ligne for x in donnees), r)
    ref = f"{colonne(col)}{ligne}"
    c = next((x for x in r if x.get("r") == ref), None)
    if c is None:
        c = etree.Element(S + "c", r=ref)
        r.insert(sum(rang(re.match(r"[A-Z]+", x.get("r"))[0]) < col for x in r), c)
    # 0612… reste un texte, « 8 12 » aussi : une espace ne sépare que des milliers.
    if re.fullmatch(r"-?(0|[1-9]\d{0,14}|[1-9]\d{0,2}([ \u00a0\u202f]\d{3})+)([.,]\d+)?", texte):
        for x in list(c):
            c.remove(x)
        c.attrib.pop("t", None)
        etree.SubElement(c, S + "v").text = re.sub(r"[ \u00a0\u202f]", "", texte).replace(",", ".")
    else:
        en_texte(c, texte)


def zones_de(nom: str, donnees: bytes) -> tuple:
    pieces = ouvrir(donnees)
    return (pieces,) + (zones_xlsx if nom.lower().endswith((".xlsx", ".xlsm")) else zones_docx)(pieces)


def valeurs_de(reponse: str, n: int, libelles=()) -> dict:
    """Lignes « 4 = valeur » du modèle → {4: valeur} ; « ? » et zones inconnues laissés de côté. Fonction pure.
    Un petit modèle écrit aussi « 4. valeur » ou « Nom : valeur » (N945). Une liste n'est lue ainsi que si elle a une ligne par zone, dans l'ordre :
    trois remarques numérotées ou une date (« 2.5 kg », « 3.03.2027 ») ne sont pas des zones. Un libellé en double ne désigne aucune zone (N799)."""
    net = lambda x: " ".join(re.findall(r"\w+", unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()))
    noms = [net(x) for x in libelles]
    lignes = re.findall(r"^\W*(\d+)(?:\W*?\s*=|\W*?\s*:(?!\d\d\b)|\W*\]\])\s*(.+?)\s*$", reponse, flags=re.M)
    if not lignes:
        lignes = re.findall(r"^\W*(\d+)[.)\]]+\s+(.+?)\s*$", reponse, flags=re.M)
        if [int(i) for i, _ in lignes] != list(range(1, n + 1)):
            lignes = [(noms.index(net(l)) + 1, v) for l, v in re.findall(r"^([^\n=:]{2,80})[=:]\s*(.+?)\s*$", reponse, flags=re.M) if net(l) and noms.count(net(l)) == 1]
    r = {}
    for i, v in lignes:
        i, v = int(i), v.strip("`* ")
        l, _, suite = v.partition(":") if ":" in v else v.partition("=")
        if 0 < i <= len(noms) and noms[i - 1] and net(l) == noms[i - 1]:   # « 4. Nom : valeur » ; le libellé seul n'est pas une valeur
            v = suite.strip("`* ")
        if 0 < i <= n and v and not re.fullmatch(r"(?i)[?\W]+|\?.*|.*\?|à compléter\W*|a compléter\W*|inconnue?|non précisée?|n/a|aucune?", v):
            r.setdefault(i, v)
    return r


def remplir(nom: str, donnees: bytes, valeurs: dict) -> bytes:
    """Le même fichier, zones remplies, tout le reste identique."""
    from lxml import etree
    pieces, arbres, _, zones = zones_de(nom, donnees)
    if nom.lower().endswith((".xlsx", ".xlsm")):
        communs = [texte_de(x) for x in arbre(pieces["xl/sharedStrings.xml"]).iter(S + "si")] if "xl/sharedStrings.xml" in pieces else []
        champs = {}
        for i, v in valeurs.items():
            p, l, c, champ, _ = zones[i - 1]
            if champ is None:
                poser_case(arbres[p], l, c, v)
            else:
                champs.setdefault((p, l, c), []).append((*champ, v))
        for (p, l, c), chg in champs.items():
            case = next(x for x in arbres[p].iter(S + "c") if x.get("r") == f"{colonne(c)}{l}")
            t = communs[int(case.findtext(S + "v"))] if case.get("t") == "s" else "".join(texte_de(x) for x in case.iter(S + "is")) or case.findtext(S + "v")
            decalage = len(t) - len(t.lstrip())
            poser_case(arbres[p], l, c, poser(t, [(a + decalage, b + decalage, v) for a, b, v in chg]))
        classeur = arbre(pieces["xl/workbook.xml"])   # formules recalculées à l'ouverture
        calcul = classeur.find(S + "calcPr")
        if calcul is not None:
            calcul.set("fullCalcOnLoad", "1")
        pieces["xl/workbook.xml"] = en_xml(classeur)
    else:
        par_bloc = {}
        for i, v in valeurs.items():
            bloc, a, b, _, invite = zones[i - 1]
            if texte_de(bloc)[a:b] == "☐":
                v = "☒" if re.match(r"(?i)oui|x|vrai|coch", v) else "☐"
            elif a == b and a:   # « Nom : » suivi de rien
                v = " " + v
            par_bloc.setdefault(bloc, []).append((a, b, v))
            if invite is not None:
                pr = invite.find(W + "sdtPr")
                for x in pr.findall(W + "showingPlcHdr"):
                    pr.remove(x)
                for style in [x for x in bloc.iter(W + "rStyle")]:   # style gris « texte de l'invite »
                    style.getparent().remove(style)
        for bloc, chg in par_bloc.items():
            if not any(n is not None for n, _ in morceaux(bloc)):   # case vide : police de la case si elle est décrite
                r = etree.SubElement(bloc, W + "r")
                modele = bloc.find(f"{W}pPr/{W}rPr")
                if modele is not None:
                    pr = etree.SubElement(r, W + "rPr")
                    pr.extend([arbre(etree.tostring(x)) for x in modele if x.tag not in (W + "ins", W + "del", W + "rPrChange")])
                etree.SubElement(r, W + "t").text = ""
            ecrire(bloc, chg)
    for p, racine in arbres.items():
        pieces[p] = en_xml(racine)
    if nom.lower().endswith(".dotx"):   # rendu en .docx : Word refuse un document déclaré comme modèle
        pieces["[Content_Types].xml"] = pieces["[Content_Types].xml"].replace(b"template.main+xml", b"document.main+xml")
    return fermer(pieces)


# --- la conversation ----------------------------------------------------------
RE_JOINTS = re.compile(r"\A\s*<attached_files>.*?</attached_files>\s*", flags=re.S)   # N778 : Open WebUI 0.14 met la liste des fichiers joints avant la question


def contenu_de(m: dict) -> str:
    c = m.get("content")
    return RE_JOINTS.sub("", " ".join(p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text") if isinstance(c, list) else c or "")


def suite_de(question: str) -> str:
    """Ce qui suit la première phrase : le texte collé."""
    r = re.split(r"[.?!:\n]", question.strip(), maxsplit=1)
    return r[1].strip() if len(r) > 1 else ""


def demande(texte: str):
    """"anonymiser", "retablir", "remplir" ou None, d'après la première phrase. Fonction pure, testée par autotest."""
    t = unicodedata.normalize("NFKD", re.split(r"[.?!:\n]", (texte or "").strip(), maxsplit=1)[0][:200].lower().replace("’", "'")).encode("ascii", "ignore").decode()
    if re.match(r"(ou|comment|pourquoi|quand|qui|que|quel|quelle|est-ce)\b", t):
        return None
    if re.search(r"\b(anonymise|anonymiser|anonymises|pseudonymise|pseudonymiser)\b", t):
        return "anonymiser"
    if re.search(r"\b(remets|remettre|remet|retablis|retablir|restaure|restaurer)\b.*\b(noms|valeurs|donnees|informations)\b", t):
        return "retablir"
    # « Complète » ouvre la phrase : « la liste complète des sites du tableau » n'est pas un formulaire à remplir.
    if re.search(r"(\b(remplis|remplir|completer|renseigne|renseigner)|(^|, ?|\b(et|puis|alors|maintenant) )complete)(-(le|la|les)\b|\b.{0,40}\b(modele|formulaire|trame|fiche|tableau|gabarit|document|fichier|classeur|cerfa|questionnaire)\b)", t):
        return "remplir"
    if re.search(r"\b(fais|faire|cree|creer|prepare|preparer|genere|generer|transforme|transformer|veux|voudrais|donne)\b.{0,60}\b(resume|version|podcast|synthese)( en)? (audio|a ecouter)\b|\b(fais|cree|prepare)\b.{0,20}\bpodcast\b", t):
        return "audio"
    return None


def a_dire(reponse: str) -> str:
    """Texte lu par la voix : sans mise en forme, code, tableau ni renvoi de source. Fonction pure, testée par autotest."""
    t = re.sub(r"(?ms)<details\b.*?</details>|^\s*```.*?^\s*```\s*$", "", reponse)
    t = re.sub(r"(?m)^\s*\|.*$|\[\d+(?:[#, ]+\d+)*\]", "", t)
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"\A\s*[^\n]{0,120}résumé[^\n]{0,120}:[ *]*\n", "", t)   # « Voici le résumé audio : »
    t = re.sub(r"(\d) ?h(?= ?\d|(?!\w))", r"\1 heures", t)   # 18 h 30
    t = re.sub(r"(?m)^\s*(?:#{1,6}|[-*+>]|\d+[.)])\s+", "", t)
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[*_`#~]+", "", t)).strip()


def parler(texte: str) -> bytes:
    """WAV mono lu par la voix livrée dans le bundle, sur le processeur."""
    import glob, wave
    from piper import PiperVoice
    voix, b = PiperVoice.load(glob.glob("/app/hibou-voix/lecture/**/*.onnx", recursive=True)[0]), io.BytesIO()
    with wave.open(b, "wb") as w:   # shortcut: WAV, 2,6 Mo par minute ; MP3 si les fichiers pèsent trop
        voix.synthesize_wav(texte, w)
    return b.getvalue()


async def _att(x):
    return await x if inspect.isawaitable(x) else x


async def joindre(nom: str, donnees: bytes, user: dict, emetteur):
    from open_webui.models.files import FileForm, Files
    from open_webui.storage.provider import Storage
    import mimetypes
    ident, typ = str(uuid.uuid4()), mimetypes.guess_type(nom)[0] or "application/octet-stream"
    _, chemin = await _att(Storage.upload_file(io.BytesIO(donnees), f"{ident}_{nom}", {"OpenWebUI-User-Id": user["id"], "OpenWebUI-File-Id": ident}))
    f = await _att(Files.insert_new_file(user["id"], FileForm(id=ident, filename=nom, path=chemin, data={}, meta={"name": nom, "content_type": typ, "size": len(donnees)})))
    await emetteur({"type": "files", "data": {"files": [{"type": "file", "id": f.id, "url": f"/api/v1/files/{f.id}", "name": nom, "size": len(donnees),
                                                          "status": "uploaded", "file": f.model_dump()}]}})
    return f.id


# --- fichiers longs (N947) ----------------------------------------------------
def jetons(texte: str) -> int:
    """Estimation haute pour le français, le code et les tableaux : le modèle compte un jeton par chiffre et par séparateur (mesuré, Qwen3.5)."""
    return len(texte) // 3 + 2 * sum(map(texte.count, "0123456789;|")) // 3 + 1


def repartir(texte: str, place: int, taille: int = 1500) -> str:
    """Extraits pris régulièrement du début à la fin, coupés en fin de ligne quand c'est possible, « […] » entre deux. Fonction pure."""
    part = place / jetons(texte)
    n = max(2, int(len(texte) * part) // taille)
    long = int(len(texte) * part) // n
    r, fin = [], 0
    for i in range(n):
        d = max(fin, i * (len(texte) - long) // (n - 1))
        if d > fin:
            r.append("[…]")
            d = texte.find("\n", d, d + long // 4) + 1 or d
        f = min(len(texte), d + long)
        fin = f if f == len(texte) else max(texte.rfind("\n", f - long // 4, f), 0) or f
        r.append(texte[d:fin].strip("\n"))
    return "\n".join(r)


class Filter:
    class Valves(BaseModel):
        contextes: str = Field("{}", description="Contexte de chaque modèle servi, en JSON (écrit par « hibou mettre-a-jour »).")

    def __init__(self):
        self.valves = self.Valves()

    async def dimensionner(self, body: dict, modele: dict, metadata: dict) -> None:
        """Fichiers joints en entier tant qu'ils tiennent avec la conversation. Sinon Open WebUI ne donnait que les passages proches de la question : rien pour
        « fais un quiz » (N947). Ils sont alors remplacés par des extraits de tout le document, plus ces passages s'il reste de la place."""
        from open_webui.models.files import Files
        contexte = json.loads(self.valves.contextes or "{}").get(((modele or {}).get("info") or {}).get("base_model_id") or (modele or {}).get("id") or body.get("model"))
        textes = {}
        for i, f in enumerate(body.get("files") or []):
            info = await _att(Files.get_file_by_id(f.get("id"))) if f.get("type") == "file" and f.get("id") else None
            if info is not None and (info.data or {}).get("content"):
                textes[i] = info
        if not contexte or not textes:
            return
        # Place : 15 % pour la réponse, 6 000 jetons pour la consigne de Hibou, les outils et les gabarits ajoutés ensuite.
        place = max(contexte // 10, int(contexte * 0.85) - 6000 - sum(jetons(contenu_de(m) or "") for m in body.get("messages") or []))
        tailles = {i: jetons(x.data["content"]) for i, x in textes.items()}
        total, fichiers = sum(tailles.values()), list(body["files"])
        if total <= place:
            for i in textes:
                fichiers[i] = {**fichiers[i], "context": "full"}
            body["files"] = fichiers
            return
        passages = place >= 14000   # 10 passages de 2 000 caractères
        # Par paliers, et avant ces passages : les mêmes extraits d'une question à l'autre restent dans le cache du serveur (N949).
        place, lus, extraits = place - place % max(1, contexte // 16) - 7000 * passages, [], []
        for i, x in textes.items():
            if x.user_id != (metadata or {}).get("user_id"):   # fichier d'un dossier partagé : Open WebUI vérifie le droit de le lire
                continue
            texte = x.data["content"]
            extrait = repartir(texte, place * tailles[i] // total)
            lus.append((x.filename, max(1, 100 * len(extrait) // len(texte))))
            tete = f"Fichier trop long pour être donné en entier : extraits pris du début à la fin, {lus[-1][1]} % du texte. « […] » : passage non lu. "\
                "Un détail introuvable ici est peut-être dans un passage non lu : ne dis jamais qu'il n'est pas dans le document.\n\n"
            extraits.append({"type": "text", "name": x.filename, "context": "full", "file": {
                "data": {"content": tete + extrait}, "meta": {"file_id": x.id, "name": x.filename, "source": x.filename}}})
            if not passages or len(texte) <= 50000:   # au-dessous, Open WebUI le donnerait en entier
                fichiers[i] = None
        body["files"] = extraits + [f for f in fichiers if f]
        if lus and metadata is not None:
            metadata["hibou_extraits"] = lus

    async def fichier(self, body: dict, user: dict, extensions) -> tuple:
        """(nom, octets, texte extrait) du dernier fichier joint par la personne qui convient ; un nom de modèle ou de formulaire passe devant."""
        from open_webui.models.files import Files
        from open_webui.storage.provider import Storage
        bons = []
        for f in body.get("files") or (body.get("metadata") or {}).get("files") or []:
            fid = (f.get("file") or {}).get("id") or f.get("id")
            info = await _att(Files.get_file_by_id(fid)) if fid and f.get("type") == "file" else None
            if info is not None and info.user_id == user.get("id") and (not extensions or info.filename.lower().endswith(extensions)):
                bons.append(info)
        if not bons:
            return "", b"", ""
        info = next((i for i in bons if extensions and re.search(r"(?i)mod[eè]le|formulaire|trame|template|vierge", i.filename)), bons[-1])
        with open(await _att(Storage.get_file(info.path)), "rb") as h:
            return info.filename, h.read(), (info.data or {}).get("content") or ""

    async def inlet(self, body: dict, __user__: dict = None, __metadata__: dict = None, __event_emitter__=None, __model__: dict = None) -> dict:
        body = await self.demander(body, __user__, __metadata__, __event_emitter__)
        try:
            await self.dimensionner(body, __model__, __metadata__)
        except Exception as e:   # noqa: BLE001 — le choix d'Open WebUI reste
            print(f"documents : taille des fichiers joints inconnue ({type(e).__name__})", flush=True)
        return body

    async def demander(self, body: dict, __user__: dict = None, __metadata__: dict = None, __event_emitter__=None) -> dict:
        messages, user = body.get("messages") or [], __user__ or {}
        dernier = next((m for m in reversed(messages) if m.get("role") == "user"), None)
        action = demande(contenu_de(dernier)) if dernier else None
        if not action or __metadata__ is None:
            return body
        question = contenu_de(dernier)
        colle = suite_de(question)
        etat = {"action": action, "nom": "", "donnees": b"", "texte": colle}
        try:
            if action == "audio":
                ajout = ("\n\n---\nConsigne de Hibou (jointe automatiquement) : écris le texte d'un résumé qui sera lu à voix haute, 300 mots au plus. Phrases "
                         "courtes, ton de quelqu'un qui explique à un collègue, du plus important au détail. Ni titre, ni liste, "
                         "ni tableau, ni commande à taper (dis ce qu'elle fait), ni renvoi de source. Commence par à quoi sert ce que le document décrit. N'invente rien. Heures, durées, dates et quantités toujours en chiffres, recopiées du document (« 7 h 45 », « 90 jours »), jamais en toutes lettres. Aucun outil d'export : le son est fait tout seul.")
            elif action == "remplir":
                etat["nom"], etat["donnees"], _ = await self.fichier(body, user, (".docx", ".docm", ".dotx", ".xlsx", ".xlsm"))
                if not etat["donnees"]:
                    return body
                _, _, texte, zones = zones_de(etat["nom"], etat["donnees"])
                if not zones:
                    return body   # pas un formulaire : demande ordinaire
                etat["zones"] = len(zones)
                etat["libelles"] = [z[3] if hasattr(z[0], "tag") else z[4] for z in zones]
                ajout = (f"\n\n---\nConsigne de Hibou (jointe automatiquement) : remplis le modèle « {etat['nom']} » ci-dessous. Ses zones sont numérotées [[1]], [[2]]… "
                         "Réponds seulement par une ligne par zone, « numéro = valeur », sans rien avant ni après et sans appeler d'outil. Prends les valeurs dans ma "
                         "demande, la conversation et les autres documents joints ; n'invente rien : « ? » quand l'information manque. Case à cocher ☐ : oui ou non."
                         f"\n\n{texte[:60000]}")
            elif action == "retablir":
                lignes = table_de(messages)
                if not lignes:
                    return body
                if not colle:
                    etat["nom"], etat["donnees"], etat["texte"] = await self.fichier(body, user, None)
                etat["lignes"], ajout = lignes, "\n\n---\nConsigne de Hibou : réponds seulement « Noms remis. »"
            else:
                # Fichier joint à ce message : c'est lui, même suivi d'une longue consigne.
                if len(colle) < 80 or RE_JOINTS.match(str(dernier.get("content"))):
                    etat["nom"], etat["donnees"], etat["texte"] = await self.fichier(body, user, None)
                    etat["texte"] = (texte_du_fichier(etat["nom"], etat["donnees"]) if etat["donnees"] else "") or etat["texte"]
                    etat["plus"] = [x.strip(" «»\"'.") for x in re.split(r",|;| et ", re.split(r"(?i)\baussi\b", question, maxsplit=1)[1])] if re.search(r"(?i)\baussi\b", question) else []
                if not etat["texte"]:   # texte court, ou « Anonymise aussi … » après un texte collé
                    etat["texte"] = next((t for m in reversed(messages) if m.get("role") == "user" and demande(contenu_de(m)) == "anonymiser"
                                          and len(t := suite_de(contenu_de(m))) >= (80 if etat.get("plus") else 15)), "")
                if not etat["texte"]:
                    return body
                # Numéros continués d'un document à l'autre : sinon, « [Personne 1] » du premier revenait avec le nom du second.
                etat["lignes"] = table_de(messages)
                deja = Table()
                reperer(etat["texte"], deja)
                liste = candidats(poser(etat["texte"], [(a, b, "…") for a, b, _ in masque(deja)(etat["texte"])]))
                etat["noms"] = [n for n, _ in liste]
                extraits = dict(liste)
                # Le document n'est pas nommé : un petit modèle le réclamait au lieu de classer.
                ajout = ("Voici des noms numérotés, chacun suivi de l'extrait où il apparaît. Classe-les tous, une ligne par numéro, sous la forme « numéro genre ». Genres : personne, organisation, lieu, projet, ou courant pour un mot de tous les jours, un "
                         "produit du commerce ou un terme technique (Windows, Cisco, DNS). Exemple :\n1 personne\n2 courant\n\nRien d'autre, aucun outil.\n\n"
                         + "\n".join(f"{i}. {n} — « {extraits[n]} »" for i, n in enumerate(etat["noms"], 1) if extraits[n]))
                dernier["content"] = ""   # le texte n'est pas renvoyé en entier au modèle
        except Exception as e:   # noqa: BLE001 — fichier illisible : dit à la personne
            etat, ajout = None, f"\n\n---\nConsigne de Hibou : le fichier joint n'a pas pu être lu ({type(e).__name__}). Dis-le à la personne en une phrase."
        if etat:
            __metadata__["hibou_document"] = etat
            for ou in (body, body.get("metadata") or {}):
                if action != "audio" and ou.get("files"):   # pas de recherche dans un document déjà lu en entier ; pour un modèle, les autres fichiers restent
                    ou["files"] = [f for f in ou["files"] if action == "remplir" and (f.get("file") or {}).get("filename") != etat["nom"]]
        c = dernier.get("content")
        if isinstance(c, list):
            c.append({"type": "text", "text": ajout})
        else:
            dernier["content"] = (c or "") + ajout
        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": {"anonymiser": "Noms et adresses repérés…", "retablir": "Noms remis à leur place…",
                                                                                "audio": "Texte à lire…", "remplir": "Zones du modèle repérées…"}[action], "done": True}})
        return body

    async def outlet(self, body: dict, __user__: dict = None, __metadata__: dict = None, __event_emitter__=None) -> dict:
        etat, m = (__metadata__ or {}).pop("hibou_document", None), (body.get("messages") or [{}])[-1]
        for nom, part in (__metadata__ or {}).pop("hibou_extraits", None) or []:   # à la fin : le dernier état reste affiché au-dessus de la réponse
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": f"« {nom} » est trop long pour être lu en entier : {part} % lus, du début à la fin.", "done": True}})
        if not etat or m.get("role") != "assistant" or not (__user__ or {}).get("id"):
            return body
        try:
            texte = await self.resultat(etat, contenu_de(m), __user__, __event_emitter__)
        except Exception as e:   # noqa: BLE001 — jamais un document à moitié traité présenté comme fait
            texte = f"Le document n’a pas pu être traité ({type(e).__name__}). Rien n’a été produit."
        m["content"] = texte
        morceaux_ = [t for x in m.get("output") or [] if x.get("type") == "message" for t in x.get("content") or [] if t.get("type") == "output_text"]
        for i, t in enumerate(morceaux_):
            t["text"] = texte if i == len(morceaux_) - 1 else ""
        return body

    async def resultat(self, etat: dict, reponse: str, user: dict, emetteur) -> str:
        nom = etat["nom"]
        racine, _, ext = nom.rpartition(".")
        if etat["action"] == "audio":
            texte = a_dire(reponse)
            if len(texte) < 80:
                return reponse   # une question en retour
            dire = lambda t, fini: emetteur({"type": "status", "data": {"description": t, "done": fini}})
            await dire("Lecture du résumé par la voix…", False)   # plusieurs secondes après la fin du texte
            try:
                ident = await joindre("resume-audio.wav", await asyncio.to_thread(parler, texte[:6000]), user, emetteur)
            except (ImportError, IndexError):
                return reponse.rstrip() + "\n\nLa voix n’est pas installée sur ce serveur : voici seulement le texte."
            finally:
                await dire("Lecture terminée.", True)
            return f"<audio>\n/api/v1/files/{ident}/content\n</audio>\n\n{reponse}"   # forme lue par Open WebUI 0.14 : l'adresse est entre les balises
        if etat["action"] == "remplir":
            valeurs = valeurs_de(reponse, etat["zones"], etat.get("libelles") or ())
            if not valeurs:
                return "Je n’ai trouvé aucune valeur à inscrire dans ce modèle. Donne-moi les informations dans ta demande, ou joins le document qui les contient."
            zones = zones_de(nom, etat["donnees"])[3]
            await joindre(f"{racine} rempli.{ext.replace('dotx', 'docx')}", remplir(nom, etat["donnees"], valeurs), user, emetteur)
            net = lambda x: str(x).replace("|", "\\|")
            manque = [net(z[-1] if len(z) == 5 and not hasattr(z[0], "tag") else z[3]) for i, z in enumerate(zones, 1) if i not in valeurs]
            libelle = lambda i: net(zones[i - 1][3] if hasattr(zones[i - 1][0], "tag") else zones[i - 1][4]) or f"Zone {i}"
            return (f"« {nom} » est rempli, avec sa mise en page : le fichier est joint à cette réponse.\n\n| Zone | Inscrit |\n| --- | --- |\n"
                    + "\n".join(f"| {libelle(i)} | {net(v)} |" for i, v in sorted(valeurs.items()))
                    + (f"\n\nReste à compléter : {', '.join(dict.fromkeys(x for x in manque if x))}." if manque else ""))
        if etat["action"] == "retablir":
            changer = lambda t: retablir(t, etat["lignes"])
            if etat["donnees"] and nom.lower().endswith(BUREAU):
                await joindre(f"{racine} complet.{ext}", changer_fichier(nom, etat["donnees"], changer)[0], user, emetteur)
                return "Les vrais noms sont remis : le fichier est joint à cette réponse."
            return poser(etat["texte"], changer(etat["texte"])) or "Colle le texte reçu après « Remets les vrais noms : », ou joins le fichier."
        table = Table(etat.get("lignes") or [])
        for x in etat.get("plus") or []:
            table.ajouter("Terme", x)
        reperer(etat["texte"], table)
        if not (etat.get("plus") and etat.get("lignes")):
            for genre, n in classement(reponse, etat["noms"], await asyncio.to_thread(references)):
                table.ajouter(genre, n)
        from open_webui.models.users import Users   # les collègues, connus du chat, même si le modèle les a oubliés
        u = await _att(Users.get_users())
        for x in u.get("users", []) if isinstance(u, dict) else u or []:
            if x.name and " " in x.name.strip() and re.search(rf"(?i)(?<!\w){re.escape(x.name.strip())}(?!\w)", etat["texte"]):
                table.ajouter("Personne", x.name)
        if not table.reperes:
            return "Je n’ai trouvé ni nom, ni adresse, ni numéro à masquer. Relis quand même avant d’envoyer : dis « Anonymise aussi … » pour ajouter un mot."
        changer, remarques = masque(table), []
        if etat["donnees"] and (ext.lower() and nom.lower().endswith(BUREAU + TEXTE)):
            produit, remarques = changer_fichier(nom, etat["donnees"], changer)
            reste = oublies(produit, list(table.reperes))
            if reste:
                remarques.append(f"encore présent dans une partie rarement affichée du fichier (nom de feuille, propriété) : {', '.join(reste)}")
        else:
            produit = poser(etat["texte"], changer(etat["texte"])).encode()
            if nom:
                remarques.append("la mise en page du PDF ou du fichier d’origine n’est pas gardée")
                ext = "txt"
        gardes = [n for n in etat.get("noms") or [] if n not in table.reperes and not changer(n)]
        gardes = gardes[:40] + ([f"et {len(gardes) - 40} autres"] if len(gardes) > 40 else [])
        if re.search(rf"(?i)(?<![a-zé])(?:{PASSE})\b", etat["texte"]):   # colonne d'un tableau : la valeur n'est pas à côté du mot
            remarques.append("le document parle de mots de passe : vérifie qu’il n’en reste aucun, surtout dans un tableau")
        if nom:
            # Le nom du fichier aussi peut parler : il est nettoyé.
            await joindre(re.sub(r"[\[\]/\\]", "", poser(racine, changer(racine))) + f" anonyme.{ext}", produit, user, emetteur)
            tete = "La version anonymisée est jointe à cette réponse."
        else:
            tete = "Voici la version anonymisée :\n\n" + produit.decode()
        return (f"{tete}\n\n{table_en_markdown(table)}\n\nCette table reste ici, ne l’envoie pas. **Relis avant d’envoyer.**"
                + (f" Mots laissés tels quels : {', '.join(gardes)}. Pour en masquer un : « Anonymise aussi … »." if gardes else "")
                + "".join(f"\n- {r}" for r in remarques)
                + "\n\nQuand tu reçois la réponse, colle-la après « Remets les vrais noms : ».")
