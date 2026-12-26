"""
title: Calculs sur un tableau
author: Hibou
version: 0.1.1
description: Tableau joint (Excel ou CSV) : Hibou calcule et trace avec du Python dans le navigateur de la personne, au lieu de compter de tête. Rien à activer.
"""
# N772 : Open WebUI livre un interpréteur Python (Pyodide) qui tourne dans le navigateur, sans réseau. Il fallait l'activer à la main à chaque
# question, et le modèle ne savait ni où était le fichier ni comment le lire. Ce filtre l'active quand un tableau est joint et donne au modèle
# la ligne de lecture exacte (feuille, séparateur, décimale, ligne d'en-tête) avec les premières lignes.
import csv
import inspect
import io
import re
import unicodedata

LUS = (".xlsx", ".xlsm", ".csv", ".tsv")   # shortcut: .xls et .ods ne se lisent pas dans Pyodide, à ajouter s'il reçoit xlrd et odfpy
FEUILLES, LIGNES, COLONNES = 6, 4, 25


# Graphiques à la charte : trois séries du thème Brume, puis le texte (charte/tokens.json, contrôlé par autotest). Court : le modèle le recopie.
STYLE = 'plt.style.use({"figure.autolayout": True, "axes.prop_cycle": plt.cycler(color=["#155097", "#A0628F", "#688A35", "#0F1420"])})'


def ligne_entete(lignes: list) -> int:
    """Rang de la ligne de titres : la première des dix premières assez remplie (un titre au-dessus n'a qu'une case). Le coin en haut à gauche
    d'un tableau croisé est souvent vide : il compte comme rempli, sinon la première ligne de données passait pour les titres et manquait au total."""
    pleines = [bool(l[1:]) and any(c != "" for c in l[1:]) + sum(c != "" for c in l[1:]) for l in lignes[:10]] or [0]
    assez = max(pleines) - (max(pleines) > 3)   # une case de titre oubliée
    return next(i for i, n in enumerate(pleines) if n >= assez)


def separateur(texte: str) -> str:
    """Celui qui donne le même nombre de colonnes au plus de lignes : une virgule de commentaire ou de décimale n'en est pas un."""
    def note(s):
        n = [len(l) for l in csv.reader(texte.splitlines()[:20], delimiter=s)] or [1]
        m = max(sorted(set(n), reverse=True), key=n.count)
        return (n.count(m), m) if m > 1 else (0, 1)
    return max(";,\t|", key=note)


# Demandes faites par documents.py dans le fichier lui-même : mêmes formes que sa fonction demande (comparées par autotest).
RE_FAIT_AILLEURS = re.compile(r"\b(anonymise[rs]?|pseudonymiser?)\b|\b(remets|remettre|remet|retablis|retablir|restaurer?)\b.*\b(noms|valeurs|donnees|informations)\b|"
                              r"(\b(remplis|remplir|completer|renseigner?)|(^|, ?|\b(et|puis|alors|maintenant) )complete)(-(le|la|les)\b|\b.{0,40}\b"
                              r"(modele|formulaire|trame|fiche|tableau|gabarit|document|fichier|classeur|cerfa|questionnaire)\b)")


def fait_ailleurs(texte: str) -> bool:
    t = unicodedata.normalize("NFKD", re.split(r"[.?!:\n]", (texte or "").strip(), maxsplit=1)[0][:200].lower().replace("’", "'")).encode("ascii", "ignore").decode()
    return not re.match(r"(ou|comment|pourquoi|quand|qui|que|quel|quelle|est-ce)\b", t) and bool(RE_FAIT_AILLEURS.search(t))


def montrer(lignes: list, debut: int) -> str:
    return "\n".join(" | ".join(str(int(c) if isinstance(c, float) and c.is_integer() else c)[:40].replace("\n", " ") for c in l[:COLONNES]) for l in lignes[debut:debut + LIGNES])


def dates(lignes: list, n: int) -> str:
    """Conversion des colonnes de dates écrites en texte : sans elle, « par mois » échoue au premier essai."""
    if len(lignes) < n + 2:
        return ""
    r = ""
    for titre, v in zip(lignes[n], lignes[n + 1]):
        m = isinstance(v, str) and re.match(r"(\d{4}-\d\d-\d\d)|\d\d?/\d\d?/\d{4}", v.strip())
        if m and str(titre).strip():
            r += f"\ndf[{titre!r}] = pd.to_datetime(df[{titre!r}]" + (")" if m[1] else ", dayfirst=True)")
    return r


def apercu(nom: str, donnees: bytes) -> str:
    """Ligne de lecture pandas et premières lignes de chaque feuille. Fonction pure, testée par autotest."""
    chemin = f"/mnt/uploads/{nom}"
    if nom.lower().endswith((".csv", ".tsv")):
        try:
            texte, code = donnees.decode("utf-8-sig"), "utf-8-sig"
        except UnicodeDecodeError:
            texte, code = donnees.decode("cp1252", "replace"), "cp1252"
        debut = texte[:20000]
        sep = "\t" if nom.lower().endswith(".tsv") else separateur(debut)
        lignes = list(csv.reader(io.StringIO(debut), delimiter=sep))
        n = ligne_entete(lignes)
        virgule = sep != "," and re.search(r"(^|[;\t|\"])-?\d[\d \u00a0\u202f]*,\d+($|[;\t|\"])", debut, flags=re.M)
        # Excel sépare les milliers par une espace insécable (U+00A0 ou U+202F) : pandas gardait du texte et sum() collait les nombres (son moteur rapide ne lit pas ce séparateur).
        milliers = re.search(r"(?:^|[;\t|\"])-?\d{1,3}([ \u00a0\u202f])\d{3}(?!\d)", debut, flags=re.M)
        options = (f", sep={sep!r}, encoding={code!r}" + (f", skiprows={n}" if n else "") + (', decimal=","' if virgule else "")
                   + ("" if not milliers else ', thousands=" "' if milliers[1] == " " else f', thousands={milliers[1]!r}, engine="python"'))
        return f"df = pd.read_csv({chemin!r}{options}){dates(lignes, n)}\n{len(texte.splitlines()) - n - 1} lignes. Début :\n{montrer(lignes, n)}"
    from python_calamine import CalamineWorkbook   # celui d'Open WebUI
    classeur, morceaux = CalamineWorkbook.from_filelike(io.BytesIO(donnees)), []
    for f in classeur.sheet_names[:FEUILLES]:
        lignes = classeur.get_sheet_by_name(f).to_python(skip_empty_area=False)
        n = ligne_entete(lignes)
        if lignes:
            morceaux.append(f"df = pd.read_excel({chemin!r}, sheet_name={f!r}" + (f", header={n}" if n else "") + f"){dates(lignes, n)}\n"
                            f"{len(lignes) - n - 1} lignes. Début :\n{montrer(lignes, n)}")
    reste = classeur.sheet_names[FEUILLES:]
    return "\n\n".join(morceaux) + (f"\n\nAutres feuilles : {', '.join(reste)}" if reste else "")


def consigne(apercus: list) -> str:
    return ("\n\n---\nConsigne de Hibou (jointe automatiquement) : un tableau est joint. Pour tout total, comptage, moyenne, tri, comparaison ou graphique, "
            "appelle l'outil execute_code avec du Python ; ne calcule jamais de tête. Le fichier est déjà en place. Importe pandas "
            "(pd), puis lis-le avec ces lignes exactes :\n\n" + "\n\n".join(apercus) +
            "\n\nMontre avec print() les seuls résultats utiles. Graphique demandé : importe matplotlib.pyplot (plt), écris d'abord " + STYLE + ", donne "
            "un titre et des axes en français, sans jamais écrire color=, puis plt.show() ; il s'affiche tout seul sous ta réponse : ne redonne pas ses valeurs en tableau. En cas d'erreur, corrige le code et relance. Réponds ensuite en français avec les chiffres obtenus, en disant ce que tu as calculé. "
            "Tu ne vois que le début du tableau : pour une ligne précise, cherche-la aussi avec du code.")


RE_IMAGE = re.compile(r"!\[Output Image\]\((/[^)\s]+|https?://[^)\s]+)\)")


def images_oubliees(sorties: list, reponse: str) -> str:
    """Graphiques produits par l'outil et absents de la réponse (le petit modèle recopie mal une adresse). Fonction pure, testée par autotest."""
    vus = dict.fromkeys(u for t in sorties for u in RE_IMAGE.findall(t))
    return "".join(f"\n\n![Graphique]({u})" for u in vus if u not in reponse)


async def _att(x):
    return await x if inspect.isawaitable(x) else x


class Filter:
    async def inlet(self, body: dict, __user__: dict = None, __metadata__: dict = None, __event_emitter__=None) -> dict:
        fichiers = body.get("files") or (body.get("metadata") or {}).get("files") or []
        dernier = next((m for m in reversed(body.get("messages") or []) if m.get("role") == "user"), None)
        # Le calcul se fait dans la page ouverte : sans elle (automatisation, API), rien n'est promis.
        if not fichiers or not dernier or not (__metadata__ or {}).get("session_id"):
            return body
        c = dernier.get("content")
        texte = " ".join(p.get("text") or "" for p in c if isinstance(p, dict)) if isinstance(c, list) else c or ""
        texte = re.sub(r"\A\s*<attached_files>.*?</attached_files>\s*", "", texte, flags=re.S)   # N778 : ajouté par Open WebUI 0.14
        if fait_ailleurs(texte):
            return body   # fait par documents.py dans le fichier lui-même
        from open_webui.models.files import Files
        from open_webui.storage.provider import Storage
        apercus = []
        for f in fichiers:
            fid = (f.get("file") or {}).get("id") or f.get("id")
            info = await _att(Files.get_file_by_id(fid)) if fid and f.get("type") == "file" else None
            if info is None or not (info.filename or "").lower().endswith(LUS) or info.user_id != (__user__ or {}).get("id"):
                continue
            try:
                with open(await _att(Storage.get_file(info.path)), "rb") as h:
                    apercus.append(apercu(info.filename, h.read()))
                # Type que la recherche d'extraits ignore : sinon des centaines de lignes en désordre s'ajoutent à la question (9 000 jetons mesurés).
                f["type"] = "filesystem"
            except Exception:   # noqa: BLE001 — tableau illisible : laissé à Open WebUI, qui en donne le texte
                continue
        if not apercus:
            return body
        body["features"] = {**(body.get("features") or {}), "code_interpreter": True}
        ajout = consigne(apercus)
        if isinstance(c, list):
            c.append({"type": "text", "text": ajout})
        else:
            dernier["content"] = (c or "") + ajout
        return body

    async def outlet(self, body: dict, __user__: dict = None) -> dict:
        m = (body.get("messages") or [{}])[-1]
        if m.get("role") != "assistant":
            return body
        sorties, textes = [], []
        for x in m.get("output") or []:
            if x.get("type") == "function_call_output":
                o = x.get("output")
                sorties += [o] if isinstance(o, str) else [p.get("text") or "" for p in o or [] if isinstance(p, dict)]
            elif x.get("type") == "message":
                textes += [t for t in x.get("content") or [] if isinstance(t, dict) and t.get("type") == "output_text"]
        ajout = images_oubliees(sorties, m.get("content") or "")
        if ajout and textes:
            m["content"] = (m.get("content") or "").rstrip() + ajout
            textes[-1]["text"] = (textes[-1].get("text") or "").rstrip() + ajout
        return body
