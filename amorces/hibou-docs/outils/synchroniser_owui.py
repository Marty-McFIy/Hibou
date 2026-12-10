#!/usr/bin/env python3
"""Recopie la documentation validée (docs/**/*.md) dans la base « Hibou · Documentation » d’Open WebUI.

Lancé par le runner après chaque fusion sur main. Bibliothèque standard uniquement.
Remplacement complet : les anciens fichiers de la base sont supprimés, puis tout est renvoyé,
pour qu’une page renommée ou retirée ne reste pas dans les réponses du chat.

    OWUI_URL=http://open-webui:8080 OWUI_CLE=sk-... python3 outils/synchroniser_owui.py docs
"""
import json, os, pathlib, re, sys, unicodedata, urllib.request, uuid

BASE = "Hibou · Documentation"


def appel(methode, chemin, corps=None, type_corps="application/json"):
    url = os.environ["OWUI_URL"].rstrip("/") + "/api/v1" + chemin
    donnees = json.dumps(corps).encode() if isinstance(corps, (dict, list)) else corps
    req = urllib.request.Request(url, donnees, method=methode,
                                 headers={"Authorization": f"Bearer {os.environ['OWUI_CLE']}", "Content-Type": type_corps})
    with urllib.request.urlopen(req, timeout=300) as r:
        texte = r.read()
    return json.loads(texte) if texte.strip() else {}


def envoyer(nom, contenu):
    """Téléversement multipart, sans bibliothèque externe."""
    borne = uuid.uuid4().hex
    corps = (f"--{borne}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{nom}\"\r\n"
             f"Content-Type: text/markdown\r\n\r\n").encode() + contenu + f"\r\n--{borne}--\r\n".encode()
    # Extraction du texte avant la réponse : en arrière-plan, l’ajout à la base qui suit arrive avant elle
    # et Open WebUI le refuse (« The content provided is empty »).
    return appel("POST", "/files/?process_in_background=false", corps, f"multipart/form-data; boundary={borne}")["id"]


def ancre(titre):
    """Ancre d'un titre, comme la table des matières de mkdocs (slugify de Python-Markdown). Fonction pure."""
    t = unicodedata.normalize("NFKD", re.sub(r"[`*_]", "", titre)).encode("ascii", "ignore").decode()
    t = re.sub(r"[^\w\s-]", "", t).strip().lower()
    return re.sub(r"[-\s]+", "-", t)


def adresse_page(relatif, site):
    """procedures/x.md → <site>procedures/x/ (adresses en dossiers de mkdocs). Fonction pure."""
    r = relatif[:-3]
    r = "" if r == "index" else r[:-5] if r.endswith("/index") else r + "/"
    return site + r if site else ""


def sourcer(texte, url):
    """Sources précises (0.14.0) : sous chaque titre, « Source : [Page › Section](adresse#ancre) ». Fonction pure.
    Chaque extrait retrouvé par le chat porte ainsi la page, la section et son lien : Hibou les cite tels quels."""
    if not url:
        return texte
    m = re.search(r"^titre:\s*(.+)$", texte, re.M)
    h1 = re.search(r"^#\s+(.+)$", texte, re.M)
    page = (m.group(1).strip().strip("\"'") if m else h1.group(1).strip() if h1 else url.rstrip("/").rsplit("/", 1)[-1])
    sortie, code, vus = [], False, {}
    for ligne in texte.split("\n"):
        sortie.append(ligne)
        if ligne.lstrip().startswith("```"):
            code = not code
        t = None if code else re.match(r"^(#{1,4})\s+(.+?)\s*#*\s*$", ligne)
        if t:
            a = ancre(t.group(2))
            n = vus.get(a, 0)
            vus[a] = n + 1
            a = f"{a}_{n}" if n else a
            lien = url if len(t.group(1)) == 1 else f"{url}#{a}"
            nom = page if len(t.group(1)) == 1 else f"{page} › {t.group(2)}"
            sortie.append(f"\nSource : [{nom}]({lien})")
    return "\n".join(sortie)


def site_url():
    """Adresse du site (site_url de mkdocs.yml), vide si absente."""
    try:
        m = re.search(r"^site_url:\s*(\S+)", open("mkdocs.yml", encoding="utf-8").read(), re.M)
    except OSError:
        return ""
    return (m.group(1).strip("\"'").rstrip("/") + "/") if m else ""


def main(dossier):
    if not os.environ.get("OWUI_CLE"):  # installation sans serveur doc : le chat n’a pas de base de documentation
        print("Pas de clé du chat (secret OWUI_CLE) : base de documentation du chat non mise à jour.")
        return
    pages = sorted(p for p in pathlib.Path(dossier).rglob("*.md") if "assets" not in p.parts)
    site = site_url()
    liste = appel("GET", "/knowledge/")
    liste = liste.get("items", liste) if isinstance(liste, dict) else liste
    base = next((k for k in liste if k.get("name") == BASE), None)
    if base is None:
        base = appel("POST", "/knowledge/create", {"name": BASE, "description": "Documentation validée de hibou-docs"})
    # Remise à zéro (fichiers et vecteurs) : GET /knowledge/{id} ne liste plus ses fichiers, la page déjà présente
    # serait renvoyée et refusée comme doublon (400 DUPLICATE_CONTENT).
    appel("POST", f"/knowledge/{base['id']}/reset")
    for p in pages:
        nom = str(p.relative_to(dossier)).replace("/", "--")
        rel = str(p.relative_to(dossier)).replace(os.sep, "/")
        contenu = sourcer(p.read_text(encoding="utf-8"), adresse_page(rel, site)).encode()
        appel("POST", f"/knowledge/{base['id']}/file/add", {"file_id": envoyer(nom, contenu)})
        print(f"  {nom}")
    print(f"{len(pages)} pages dans « {BASE} ».")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs")
