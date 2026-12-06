#!/usr/bin/env python3
"""Remplit la base « Hibou · Sécurité » d’Open WebUI avec les documents de securite/ (ANSSI, CNIL, NIST, OWASP…, ajouts).

PDF, ou Markdown pour les guides publiés sur GitHub (fiches OWASP, guide RGPD du développeur).

Lancé en tâche de fond sur forge par « hibou installer forge » ou « mettre-a-jour forge » (systemctl status hibou-securite).
N’envoie que les documents absents de la base : une relance reprend où elle s’était arrêtée. Bibliothèque standard uniquement.

    OWUI_URL=http://open-webui:8080 OWUI_CLE=sk-… BASE_ID=… python3 charger_securite.py /securite
"""
import io, json, os, pathlib, sys, time, urllib.request, uuid

try:  # présent dans l’image d’Open WebUI, où ce chargeur est lancé
    import logging, pypdf
    logging.getLogger("pypdf").setLevel(logging.ERROR)   # polices incomplètes : avertissements sans effet sur le texte
except ImportError:
    pypdf = None


def appel(methode, chemin, corps=None, type_corps="application/json", delai=900):
    donnees = json.dumps(corps).encode() if isinstance(corps, (dict, list)) else corps
    req = urllib.request.Request(os.environ["OWUI_URL"].rstrip("/") + "/api/v1" + chemin, donnees, method=methode,
                                 headers={"Authorization": f"Bearer {os.environ['OWUI_CLE']}", "Content-Type": type_corps})
    with urllib.request.urlopen(req, timeout=delai) as r:
        texte = r.read()
    return json.loads(texte) if texte.strip() else {}


def presents(base):
    noms, page = set(), 1
    while True:
        r = appel("GET", f"/knowledge/{base}/files?page={page}")
        items = r.get("items", []) if isinstance(r, dict) else r
        noms |= {(f.get("meta") or {}).get("name") or f.get("filename") for f in items}
        if not items or len(noms) >= (r.get("total", 0) if isinstance(r, dict) else 0):
            return noms
        page += 1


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


def envoyer(nom, contenu):
    borne = uuid.uuid4().hex
    sorte = "text/markdown" if nom.endswith(".md") else "application/pdf"
    corps = (f"--{borne}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{nom}\"\r\n"
             f"Content-Type: {sorte}\r\n\r\n").encode() + contenu + f"\r\n--{borne}--\r\n".encode()
    # Extraction du texte avant la réponse, sinon l’ajout à la base arrive avant elle (« content is empty »).
    return appel("POST", "/files/?process_in_background=false", corps, f"multipart/form-data; boundary={borne}")["id"]


def main(dossier):
    base = os.environ["BASE_ID"]
    deja = presents(base)
    lignes = [l.split("\t") for l in (dossier / "INDEX.tsv").read_text().splitlines() if l.strip()]
    # Nom affiché comme source dans le chat : le titre, avec .md (texte) ou .pdf (scanné, lu par OCR). Avant la 0.11.0, tout en .pdf.
    nom = lambda titre: titre.replace("/", "-").strip()
    a_faire = [(chemin, titre) for chemin, titre, *_ in lignes
               if not {nom(titre) + ".pdf", nom(titre) + ".md"} & deja and (dossier / chemin).exists()]
    print(f"{len(lignes)} documents, {len(lignes) - len(a_faire)} déjà dans la base, {len(a_faire)} à ajouter.", flush=True)
    t0, echecs, ignores = time.time(), 0, 0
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
            fid = envoyer(nom(titre) + (".md" if texte else ".pdf"), texte or contenu)
            appel("POST", f"/knowledge/{base}/file/add", {"file_id": fid})
            print(f"[{n}/{len(a_faire)}] {titre} ({time.time() - t0:.0f} s)", flush=True)
        except Exception as e:
            echecs += 1
            print(f"[{n}/{len(a_faire)}] non ajouté : {titre} ({e})", flush=True)
    print(f"Terminé : {len(a_faire) - echecs - ignores} ajouté(s), {ignores} ignoré(s) sans texte, {echecs} échec(s), "
          f"{time.time() - t0:.0f} s.", flush=True)


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/securite"))
