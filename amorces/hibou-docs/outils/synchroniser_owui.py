#!/usr/bin/env python3
"""Recopie la documentation validée (docs/**/*.md) dans la base « Hibou · Documentation » d’Open WebUI.

Lancé par le runner après chaque fusion sur main. Bibliothèque standard uniquement.
Remplacement complet : les anciens fichiers de la base sont supprimés, puis tout est renvoyé,
pour qu’une page renommée ou retirée ne reste pas dans les réponses du chat.

    OWUI_URL=http://open-webui:8080 OWUI_CLE=sk-... python3 outils/synchroniser_owui.py docs
"""
import json, os, pathlib, re, sys, unicodedata, urllib.error, urllib.request, uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import equipes as eq   # pages réservées à une équipe (0.19.0)
import procedures as pr   # procédures réutilisables (0.28.0)

BASE = "Hibou · Documentation"
# Modèles qui interrogent la documentation : leurs bases d'équipe y sont rattachées, Open WebUI n'en sert que ce que la
# personne a le droit de lire (droits de chaque base, vérifiés à chaque recherche).
MODELES = ("hibou", "hibou-documentation")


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
    return site + eq.adresse(relatif)[1:] if site else ""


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


def repartir(pages, reservees):
    """{base : [pages]} : pages publiques dans BASE, chaque page réservée dans la base de chacune de ses équipes. Fonction pure."""
    bases = {BASE: []}
    for rel in pages:
        for e in reservees.get(rel, [None]):
            bases.setdefault(BASE if e is None else f"{BASE} · {e}", []).append(rel)
    return bases


def groupe(nom, groupes):
    """Groupe Open WebUI « hibou:<équipe> » (rempli à la connexion par les groupes de Forgejo), créé s'il manque."""
    g = next((x for x in groupes if x.get("name") == nom), None)
    if g is None:
        g = appel("POST", "/groups/create", {"name": nom, "description": f"Équipe Forgejo {nom.split(':', 1)[-1]} (pages réservées)"})
        groupes.append(g)
    return g["id"]


def rattacher(bases_equipe):
    """Bases d'équipe ajoutées aux modèles qui interrogent la documentation (les anciennes retirées)."""
    for mid in MODELES:
        try:
            m = appel("GET", f"/models/model?id={mid}")
        except urllib.error.HTTPError:
            continue
        k = [x for x in (m.get("meta") or {}).get("knowledge") or [] if not str(x.get("name", "")).startswith(BASE + " · ")]
        m["meta"]["knowledge"] = k + [{"id": b["id"], "name": b["name"], "description": b.get("description", ""), "type": "collection"}
                                      for b in bases_equipe]
        corps = {c: m.get(c) for c in ("id", "base_model_id", "name", "meta", "params", "access_grants", "is_active")}
        appel("POST", "/models/model/update", corps)
    appel("GET", "/models")   # Open WebUI répond d'après sa liste en mémoire, refaite ici : sinon la nouvelle base n'est cherchée qu'au prochain chargement d'une page


def synchroniser_procedures(dossier, site, groupes):
    """Procédures réutilisables → skills du chat (0.28.0, #78) : « /procedure-… » joint la page entière à la question.
    Lisibles de tous, ou des seules équipes de la page. Un skill créé à la main n'est jamais touché."""
    liste, erreurs = pr.procedures(dossier)
    for e in erreurs:
        print(e)
    marque = "hibou-docs"   # étiquette des skills venus d'ici
    presents, manuels = {}, set()
    for s in appel("GET", "/skills/"):
        if marque in ((s.get("meta") or {}).get("tags") or []):
            presents[s["id"]] = s
        else:
            manuels |= {s["id"], s["name"]}
    for p in liste:
        if manuels & {p["id"], p["titre"]}:
            print(f"{p['page']} : non publiée, un skill créé à la main dans le chat porte déjà ce nom.")
            continue
        url = adresse_page(p["page"], site)
        corps = {"id": p["id"], "name": p["titre"], "description": p["description"], "is_active": True, "meta": {"tags": [marque]},
                 "content": p["contenu"] + (f"\nSource : [{p['titre']}]({url})\n" if url else "")}
        acces = [{"principal_type": "group", "principal_id": groupe("hibou:" + e, groupes), "permission": "read"} for e in p["equipes"]] \
            or [{"principal_type": "user", "principal_id": "*", "permission": "read"}]
        if p["id"] not in presents:   # créé sans droits : ouvert seulement une fois les bons posés
            appel("POST", "/skills/create", {**corps, "access_grants": []})
            appel("POST", f"/skills/id/{p['id']}/access/update", {"access_grants": acces})
        else:   # droits d'abord : une page devenue réservée ne reste pas ouverte
            appel("POST", f"/skills/id/{p['id']}/access/update", {"access_grants": acces})
            appel("POST", f"/skills/id/{p['id']}/update", corps)
    for i in set(presents) - {p["id"] for p in liste}:
        appel("DELETE", f"/skills/id/{i}/delete")
        print(f"Procédure « {i} » retirée du chat.")
    print(f"{len(liste)} procédure(s) réutilisable(s) dans le chat.")


def main(dossier):
    if not os.environ.get("OWUI_CLE"):  # installation sans serveur doc : le chat n’a pas de base de documentation
        print("Pas de clé du chat (secret OWUI_CLE) : base de documentation du chat non mise à jour.")
        return
    pages = sorted(p for p in pathlib.Path(dossier).rglob("*.md") if "assets" not in p.parts)
    reservees, _ = eq.equipes(dossier)
    rels = [str(p.relative_to(dossier)).replace(os.sep, "/") for p in pages]
    site = site_url()
    liste = appel("GET", "/knowledge/")
    liste = liste.get("items", liste) if isinstance(liste, dict) else liste
    groupes = appel("GET", "/groups/")
    groupes = groupes.get("items", groupes) if isinstance(groupes, dict) else groupes
    vues = []
    for nom, contenu_base in repartir(rels, reservees).items():
        base = next((k for k in liste if k.get("name") == nom), None)
        acces = [] if nom == BASE else [{"principal_type": "group", "principal_id": groupe("hibou:" + nom.rsplit(" · ", 1)[1], groupes), "permission": "read"}]
        desc = "Documentation validée de hibou-docs" + ("" if nom == BASE else f", pages réservées à l’équipe {nom.rsplit(' · ', 1)[1]}")
        if base is None:
            base = appel("POST", "/knowledge/create", {"name": nom, "description": desc, **({"access_grants": acces} if acces else {})})
        elif acces:
            appel("POST", f"/knowledge/{base['id']}/update", {"name": nom, "description": desc, "access_grants": acces})
        # Remise à zéro (fichiers et vecteurs) : GET /knowledge/{id} ne liste plus ses fichiers, la page déjà présente
        # serait renvoyée et refusée comme doublon (400 DUPLICATE_CONTENT).
        appel("POST", f"/knowledge/{base['id']}/reset")
        for rel in contenu_base:
            nom_f = rel.replace("/", "--")
            contenu = sourcer(pathlib.Path(dossier, rel).read_text(encoding="utf-8"), adresse_page(rel, site)).encode()
            appel("POST", f"/knowledge/{base['id']}/file/add", {"file_id": envoyer(nom_f, contenu)})
            print(f"  {nom_f}")
        print(f"{len(contenu_base)} pages dans « {nom} ».")
        if nom != BASE:
            vues.append(base)
    # Équipe qui n'a plus de page réservée : sa base est supprimée.
    for k in liste:
        if str(k.get("name", "")).startswith(BASE + " · ") and k["id"] not in {b["id"] for b in vues}:
            appel("DELETE", f"/knowledge/{k['id']}/delete")
            print(f"Base « {k['name']} » supprimée (plus de page réservée).")
    rattacher(vues)
    synchroniser_procedures(dossier, site, groupes)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs")
