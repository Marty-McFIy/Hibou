#!/usr/bin/env python3
"""Remplit la base « Hibou · Sécurité » d’Open WebUI avec les documents de securite/ (ANSSI, CNIL, NIST, OWASP…, ajouts).

PDF, ou Markdown pour les guides publiés sur GitHub (fiches OWASP, guide RGPD du développeur).

Lancé en tâche de fond sur forge par « hibou installer forge » ou « mettre-a-jour forge » (systemctl status hibou-securite).
N’envoie que les documents absents de la base : une relance reprend où elle s’était arrêtée. Bibliothèque standard uniquement.
0.26.0 : chaque ajout fige le chat le temps de son insertion (Chroma), d’autant plus longtemps que le disque est chargé. Le chargeur
n’ajoute donc qu’au repos : la nuit (PLAGE, 20 h à 6 h par défaut), sans réponse en cours ni demande depuis 10 minutes (Prometheus),
disque calme (pression d’entrées-sorties), par morceaux d’environ 8 Ko (environ 2 s de gel au banc). Le chat est sondé pendant
chaque ajout : un gel de plus de LENT secondes met le chargement en pause 30 minutes. La base déjà chargée est gardée telle quelle ; il peut falloir plusieurs nuits.

    OWUI_URL=http://open-webui:8080 OWUI_CLE=sk-… BASE_ID=… python3 charger_securite.py /securite
"""
import io, json, os, pathlib, re, sys, threading, time, urllib.error, urllib.parse, urllib.request, uuid

try:  # présent dans l’image d’Open WebUI, où ce chargeur est lancé
    import logging, pypdf
    logging.getLogger("pypdf").setLevel(logging.ERROR)   # polices incomplètes : avertissements sans effet sur le texte
except ImportError:
    pypdf = None


CLES = os.environ.get("CLES_FICHIER", "/etc/hibou/securite.env")


def cle_relue():
    """N761 : la clé du chat est renouvelée à chaque passage de Hibou, parfois au milieu d’un chargement de plusieurs heures.
    Sur un refus (401), on relit la clé du jour dans securite.env (monté en lecture seule)."""
    try:
        for ligne in open(CLES, encoding="utf-8"):
            if ligne.startswith("OWUI_CLE=") and ligne.strip()[9:] != os.environ.get("OWUI_CLE"):
                os.environ["OWUI_CLE"] = ligne.strip()[9:]
                return True
    except OSError:
        pass
    return False


def appel(methode, chemin, corps=None, type_corps="application/json", delai=900, relu=False):
    donnees = json.dumps(corps).encode() if isinstance(corps, (dict, list)) else corps
    req = urllib.request.Request(os.environ["OWUI_URL"].rstrip("/") + "/api/v1" + chemin, donnees, method=methode,
                                 headers={"Authorization": f"Bearer {os.environ['OWUI_CLE']}", "Content-Type": type_corps})
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            texte = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 401 and not relu and cle_relue():
            return appel(methode, chemin, corps, type_corps, delai, relu=True)
        raise
    return json.loads(texte) if texte.strip() else {}


def presents(base, ids=None):
    """Noms des fichiers de la base ; ids, si donné, reçoit nom → identifiants (un nom peut être là plusieurs fois)."""
    noms, page, vus = set(), 1, 0
    while True:
        r = appel("GET", f"/knowledge/{base}/files?page={page}")
        items = r.get("items", []) if isinstance(r, dict) else r
        for f in items:
            n = (f.get("meta") or {}).get("name") or f.get("filename")
            noms.add(n)
            if ids is not None:
                ids.setdefault(n, []).append(f.get("id"))
        vus += len(items)
        if not items or vus >= (r.get("total", 0) if isinstance(r, dict) else 0):
            return noms
        page += 1


SUFFIXE = re.compile(r"(\.pdf|\.md| · partie \d+ sur \d+\.md)$")


def nettoyer(base, lignes, nom):
    """N755 : retire de la base ce que l’index ne contient plus (doublons et titres faux des versions précédentes) et
    les copies en double d’un même fichier, un à la fois, au repos du chat comme les ajouts. Rien n’est retiré si l’index
    paraît incomplet."""
    if len(lignes) < 100:
        print(f"Index de {len(lignes)} documents seulement : nettoyage de la base sauté.", flush=True)
        return 0
    ids, titres = {}, {nom(t) for _, t, *_ in lignes}
    presents(base, ids)
    a_retirer = []
    for n, liste in ids.items():
        garde = bool(SUFFIXE.search(n or "")) and SUFFIXE.sub("", n or "") in titres
        a_retirer += [(n, i) for i in (liste[1:] if garde else liste)]
    print(f"Nettoyage : {len(a_retirer)} fichier(s) de la base absents de l’index ou en double.", flush=True)
    retires, dernier = 0, 0
    for n, i in a_retirer:
        attendre_repos(dernier)
        try:
            _, dernier = gel_pendant(lambda: appel("POST", f"/knowledge/{base}/file/remove", {"file_id": i}))
            retires += 1
        except Exception as e:
            print(f"  non retiré : {n} ({e})", flush=True)
    print(f"Nettoyage terminé : {retires} retiré(s).", flush=True)
    return retires


def texte_pdf(titre, contenu):
    """Texte du PDF en Markdown, page par page, ou None s’il n’a pas de couche texte (scanné : Open WebUI le lira par OCR).

    Envoyé en PDF, un document reçoit l’OCR de chacune de ses images, même quand son texte est déjà là : un rapport illustré
    (Panorama de la cybermenace) a fait monter Open WebUI à plus de 10 Go et l’a fait tuer faute de mémoire."""
    if pypdf is None:
        return None
    try:
        pages = [(p.extract_text() or "").strip() for p in pypdf.PdfReader(io.BytesIO(contenu)).pages]
    except Exception:
        return None
    if sum(len(p) for p in pages) < 100 * len(pages):  # moins de 100 caractères par page en moyenne : scanné
        return None
    return (f"# {titre}\n\n" + "\n\n".join(f"## Page {i}\n\n{p}" for i, p in enumerate(pages, 1) if p)).encode()


PROM = os.environ.get("PROM_URL", "http://prometheus:9090")
MORCEAU = int(os.environ.get("MORCEAU_OCTETS", 8_000))
PLAGE = os.environ.get("PLAGE", "20-6")            # heures locales de chargement, « 0-24 » : toute la journée
LENT = float(os.environ.get("LENT", 5))           # gel du chat au-delà duquel le chargement fait une pause
PRESSION = float(os.environ.get("PRESSION_IO", 10))  # % du temps passé à attendre le disque (moyenne sur 10 s)
MOI = ""   # adresse du compte du chargeur : ses propres ajouts ne comptent pas comme une personne au travail
def calme():
    exclus = "relecteur|opencode|renfort-doc|open-webui" + ("|" + re.escape(MOI).replace("\\", "\\\\") if MOI else "")
    # Écart du total sur 10 minutes, et non increase() : la première demande d’une personne crée sa série, qu’increase() ignore.
    f = f'hibou_llm_requetes_total{{utilisateur!~"{exclus}"}}'
    return (f'sum(max_over_time(hibou_llm_en_cours[2m])) + clamp_min((sum({f}) or vector(0)) - (sum({f} offset 10m) or vector(0)), 0)')
def au_repos():
    """True si personne n’utilise le chat ; None si Prometheus ne répond pas (supervision absente)."""
    try:
        with urllib.request.urlopen(PROM + "/api/v1/query?query=" + urllib.parse.quote(calme()), timeout=10) as r:
            res = json.load(r)["data"]["result"]
        return not res or float(res[0]["value"][1]) == 0
    except Exception:
        return None
def dans_plage(heure=None):
    debut, fin = (int(x) for x in PLAGE.split("-"))
    h = time.localtime().tm_hour if heure is None else heure
    return debut <= h < fin if debut < fin else (h >= debut or h < fin)
def disque_calme(chemin="/proc/pressure/io"):
    """True si le disque est calme ; sans mesure (noyau ancien), considéré calme."""
    try:
        ligne = open(chemin).readline()           # some avg10=… avg60=… avg300=… total=…
        return float(re.search(r"avg10=([\d.]+)", ligne).group(1)) < PRESSION
    except Exception:
        return True
def attendre_repos(duree_dernier):
    """Attend que les trois conditions tiennent ensemble, vérifiées juste avant l’ajout : nuit, disque calme, chat au repos.
    duree_dernier : gel du chat pendant le dernier ajout. Sans Prometheus : pause au moins aussi longue que ce gel."""
    annonce = False
    if duree_dernier > LENT:
        print(f"Chat figé {duree_dernier:.0f} s pendant le dernier ajout : pause de 30 minutes.", flush=True); time.sleep(1800)
    while True:
        if not dans_plage():
            time.sleep(300); continue
        if not disque_calme():   # souvent l’écriture du dernier ajout, finie en quelques secondes ; ou une sauvegarde
            time.sleep(30); continue
        etat = au_repos()
        if etat is None:
            time.sleep(max(5, duree_dernier))
            if dans_plage() and disque_calme():
                return
            continue
        if etat:
            return
        if not annonce:
            print("Chat utilisé : chargement en pause jusqu’à 10 minutes sans demande.", flush=True); annonce = True
        time.sleep(60)
def gel_pendant(action):
    """Lance action() en sondant /health du chat toutes les 0,5 s ; rend (résultat, plus long temps de réponse en secondes)."""
    fin, pire = threading.Event(), [0.0]
    def sonder():
        while not fin.is_set():
            d = time.time()
            try:
                urllib.request.urlopen(os.environ["OWUI_URL"].rstrip("/") + "/health", timeout=120).read()
            except Exception:
                pass
            pire[0] = max(pire[0], time.time() - d); fin.wait(0.5)
    t = threading.Thread(target=sonder, daemon=True); t.start()
    try:
        r = action()
    finally:
        fin.set(); t.join(130)          # sonde en cours comprise
    return r, pire[0]
def morceaux(texte):
    """Texte découpé en morceaux d’au plus MORCEAU octets, aux limites de page, sinon de paragraphe."""
    if len(texte) <= MORCEAU:
        return [texte]
    t = texte.decode("utf-8", "replace")
    blocs, parts, cour = re.split(r"(?=\n## Page )|(?<=\n\n)", t), [], ""
    for b in blocs:
        if cour and len((cour + b).encode()) > MORCEAU:
            parts.append(cour); cour = ""
        while len(b.encode()) > MORCEAU:          # paragraphe géant : coupé net
            k = MORCEAU // 4; parts.append(b[:k]); b = b[k:]
        cour += b
    if cour.strip():
        parts.append(cour)
    return [x.encode() for x in parts]
def envoyer(nom, contenu):
    borne = uuid.uuid4().hex
    sorte = "text/markdown" if nom.endswith(".md") else "application/pdf"
    corps = (f"--{borne}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{nom}\"\r\n"
             f"Content-Type: {sorte}\r\n\r\n").encode() + contenu + f"\r\n--{borne}--\r\n".encode()
    # Extraction du texte avant la réponse, sinon l’ajout à la base arrive avant elle (« content is empty »).
    return appel("POST", "/files/?process_in_background=false", corps, f"multipart/form-data; boundary={borne}")["id"]


def main(dossier):
    global MOI
    base = os.environ["BASE_ID"]
    try:   # compte de la clé = propriétaire de la base, qu’il a créée (/auths/ est refusé à une clé d’API)
        MOI = appel("GET", "/users/" + appel("GET", f"/knowledge/{base}")["user_id"]).get("email") or ""
    except Exception:
        MOI = ""
    if au_repos() is None:
        print("Supervision injoignable : repos du chat non lu, chargement la nuit seulement, pause après tout gel.", flush=True)
    if not MOI:
        print("Compte du chargeur inconnu : ses propres ajouts retarderont le suivant de 10 minutes.", flush=True)
    lignes = [l.split("\t") for l in (dossier / "INDEX.tsv").read_text().splitlines() if l.strip()]
    # Nom affiché comme source dans le chat : le titre, avec .md (texte) ou .pdf (scanné, lu par OCR). Avant la 0.11.0, tout en .pdf.
    nom = lambda titre: titre.replace("/", "-").strip()
    nettoyer(base, lignes, nom)
    deja = presents(base)
    def fini(titre):  # entier, ou dernier morceau présent (les morceaux s’ajoutent dans l’ordre)
        if {nom(titre) + ".pdf", nom(titre) + ".md"} & deja:
            return True
        return any(m and m.group(1) == m.group(2) for m in (re.fullmatch(re.escape(nom(titre)) + r" · partie (\d+) sur (\d+)\.md", x or "") for x in deja))
    a_faire = [(chemin, titre) for chemin, titre, *_ in lignes if not fini(titre) and (dossier / chemin).exists()]
    print(f"{len(lignes)} documents, {len(lignes) - len(a_faire)} déjà dans la base, {len(a_faire)} à ajouter.", flush=True)
    t0, echecs, ignores, dernier = time.time(), 0, 0, 0
    for n, (chemin, titre) in enumerate(a_faire, 1):
        try:
            contenu = (dossier / chemin).read_bytes()
            texte = texte_pdf(titre, contenu) if chemin.endswith(".pdf") else contenu
            if not texte and pypdf and not chemin.startswith(("ajouts/", "autres/")):
                # Sources automatiques : un PDF sans texte est une affiche ou un dessin vectoriel (rapports CERT-FR illustrés),
                # pas un scan. L’OCR y passait plus de 10 min pour ne rien trouver. Les ajouts gardent l’OCR (scans).
                print(f"[{n}/{len(a_faire)}] ignoré, sans texte : {titre}", flush=True)
                ignores += 1
                continue
            parts = morceaux(texte) if texte else [None]
            for k, part in enumerate(parts, 1):
                nom_part = nom(titre) + (".pdf" if part is None else ".md" if len(parts) == 1 else f" · partie {k} sur {len(parts)}.md")
                if nom_part in deja:
                    continue
                attendre_repos(dernier)              # entre deux morceaux : s’arrête dès que quelqu’un écrit
                envoi = lambda: appel("POST", f"/knowledge/{base}/file/add",
                                      {"file_id": envoyer(nom_part, contenu if part is None else part)})
                _, dernier = gel_pendant(envoi)   # plus long gel du chat pendant cet ajout
            print(f"[{n}/{len(a_faire)}] {titre} ({len(parts)} morceau(x), {time.time() - t0:.0f} s)", flush=True)
        except Exception as e:
            echecs += 1
            print(f"[{n}/{len(a_faire)}] non ajouté : {titre} ({e})", flush=True)
    print(f"Terminé : {len(a_faire) - echecs - ignores} ajouté(s), {ignores} ignoré(s) sans texte, {echecs} échec(s), "
          f"{time.time() - t0:.0f} s.", flush=True)


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/securite"))
