# Hibou : documentation du matériel (0.24.0). Lancé toutes les 5 minutes dans le conteneur Open WebUI par hibou-materiel.
# Fichiers déposés dans a-ranger/ du dépôt materiel → le modèle doc en tire constructeur, modèle, type et version →
# rangés dans <constructeur>/<modèle>/ sous un nom normalisé, doublons écartés par empreinte, doutes dans a-verifier/
# avec une question, index (README) par constructeur, fiche texte dans la base « Hibou · Matériel » du chat.
import asyncio, base64, hashlib, inspect, io, json, os, re, sys, types, unicodedata
import requests

FORGE = os.environ.get("FORGE_URL", "").rstrip("/")
H = {"Authorization": f"token {os.environ.get('JETON', '')}"}
DEPOT = os.environ.get("DEPOT_MATERIEL", "hibou/materiel")
OWUI = "http://127.0.0.1:8080/api/v1"
BASE = "Hibou · Matériel"
MAX = int(os.environ.get("MATERIEL_PAR_PASSAGE", "5"))
INDEX = ".hibou/index.json"
TEXTES = ".hibou/texte/"   # texte complet des PDF et Word rangés, lu par Hibou · Infra (0.34.0, N537)
IMAGES = (".png", ".jpg", ".jpeg", ".webp")
EXT = (".pdf", ".docx", ".txt", ".md") + IMAGES
TYPES = {"manuel": "Manuel", "fiche-technique": "Fiche technique", "guide-installation": "Guide d'installation",
         "guide-utilisateur": "Guide utilisateur", "notice": "Notice", "note-de-version": "Note de version",
         "certificat": "Certificat", "schema": "Schéma", "plaque": "Plaque signalétique", "autre": "Document"}
SEUIL = 0.6
HO = None   # en-têtes de la clé d'Open WebUI, posés par main()


def slug(t):
    t = unicodedata.normalize("NFKD", (t or "").lower().replace("’", "-").replace("'", "-")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9.]+", "-", t).strip("-.")[:60]


def a_ranger(chemins):
    """Fichiers de a-ranger/ aux formats lus. Fonction pure, testée par autotest."""
    return sorted(c for c in chemins if c.startswith("a-ranger/") and c.lower().endswith(EXT)
                  and c.rsplit("/", 1)[-1].lower() not in ("readme.md", "lisezmoi.md"))


def lire_reponse(texte):
    """Réponse du modèle → dict normalisé (constructeur, modele, type, version, confiance). Fonction pure, testée."""
    m = re.search(r"\{.*\}", texte or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        d = {}
    t = slug(str(d.get("type") or "autre"))
    try:
        conf = float(d.get("confiance", 0))
    except (TypeError, ValueError):
        conf = 0.0
    return {"constructeur": str(d.get("constructeur") or "").strip()[:60], "modele": str(d.get("modele") or "").strip()[:60],
            "type": t if t in TYPES else "autre", "version": str(d.get("version") or "").strip()[:20], "confiance": conf}


def douteux(r):
    """Constructeur ou modèle manquant, ou confiance trop basse. Fonction pure, testée."""
    vides = ("", "inconnu", "non precise", "n-a", "na", "aucun")
    return slug(r["constructeur"]) in vides or slug(r["modele"]) in vides or r["confiance"] < SEUIL


def chemin_cible(r, ext, existants):
    """<constructeur>/<modèle>/<type>[-<version>][-n].<ext>, sans écraser un fichier existant. Fonction pure, testée."""
    base = f"{slug(r['constructeur'])}/{slug(r['modele'])}/{r['type']}" + (f"-{slug(r['version'])}" if slug(r["version"]) else "")
    c, n = f"{base}{ext}", 2
    while c in existants:
        c, n = f"{base}-{n}{ext}", n + 1
    return c


def chemin_libre(chemin, existants):
    """a-verifier/scan.pdf déjà pris → a-verifier/scan-2.pdf. Fonction pure, testée."""
    base, point, ext = chemin.rpartition(".")
    c, n = chemin, 2
    while c in existants:
        c, n = f"{base}-{n}{point}{ext}", n + 1
    return c


def textes_manquants(index, arbre):
    """PDF et Word rangés dont le texte n'est pas encore à côté. Fonction pure, testée."""
    return sorted(e["chemin"] for e in index.values() if e["chemin"].lower().endswith((".pdf", ".docx"))
                  and e["chemin"] in arbre and f"{TEXTES}{e['chemin']}.txt" not in arbre)


def op_texte(cible, texte):
    """Opération qui pose (ou remplace) le texte d'un document rangé."""
    p = f"{TEXTES}{cible}.txt"; c = contenu(p)
    return {"operation": "update" if c else "create", "path": p, **({"sha": c["sha"]} if c else {}),
            "content": base64.b64encode((texte.strip()[:1000000] or "(aucun texte lisible)").encode()).decode()}


def readmes(index):
    """Index → {chemin: contenu} : README de la racine et un par constructeur. Fonction pure, testée."""
    par = {}
    for e in index.values():
        par.setdefault(slug(e["constructeur"]), []).append(e)
    racine = ["# Documentation du matériel", "",
              "Dépose tes documents (PDF, Word, texte, photo de plaque signalétique) dans `a-ranger/` : toutes les 5 minutes,",
              "Hibou les lit et les range par constructeur et modèle. Doublons écartés ; en cas de doute, le document va dans",
              "`a-verifier/` avec une question. Tout ce qui est rangé est aussi consultable dans le chat (base « Hibou · Matériel »).",
              "Les caractéristiques de base des grandes marques sont déjà là, dans [`fiches-livrees/`](fiches-livrees) (N790) ; le document",
              "du constructeur, plus complet, se dépose comme les autres.", "",
              "| Constructeur | Modèles | Documents |", "| --- | --- | --- |"]
    sortie = {}
    for c in sorted(par):
        docs = par[c]; nom = docs[0]["constructeur"]
        modeles = sorted({d["modele"] for d in docs}, key=str.lower)
        racine.append(f"| [{nom}]({c}/README.md) | {len(modeles)} | {len(docs)} |")
        l = [f"# {nom}", "", "| Modèle | Document | Version | Fichier |", "| --- | --- | --- | --- |"]
        for d in sorted(docs, key=lambda d: (d["modele"].lower(), d["type"], d["version"])):
            f = d["chemin"].split("/", 1)[1]
            l.append(f"| {d['modele']} | {TYPES.get(d['type'], 'Document')} | {d['version'] or '—'} | [{f.rsplit('/', 1)[-1]}]({f}) |")
        sortie[f"{c}/README.md"] = "\n".join(l) + "\n"
    if not par:
        racine.append("| (rien encore) | | |")
    sortie["README.md"] = "\n".join(racine) + "\n"
    return sortie


def api(m, p, **kw):
    r = requests.request(m, f"{FORGE}/api/v1{p}", headers=H, timeout=120, **kw)
    r.raise_for_status()
    return r.json() if r.content else {}


def arbre_complet(base):
    """Toutes les entrées : Forgejo rend 1000 entrées au plus par page (N879)."""
    r, page = [], 1
    while True:
        x = api("GET", f"{base}?recursive=true&per_page=1000&page={page}")
        r += x.get("tree") or []
        if not x.get("truncated") or not x.get("tree"):
            return r
        page += 1


def extraire(nom, donnees):
    n = nom.lower()
    if n.endswith(".pdf"):
        return lire_pdf(donnees)[0]   # noqa: F821  amorces/open-webui/lire_pdf.py, placé devant ce fichier au lancement
    if n.endswith(".docx"):
        import docx
        return "\n".join(p.text for p in docx.Document(io.BytesIO(donnees)).paragraphs)
    if n.endswith(IMAGES):
        return ""
    return donnees.decode("utf-8", "replace")


CONSIGNE = ("Tu ranges la documentation technique du matériel informatique et réseau. D'après le document, réponds par un seul "
            "objet JSON, sans autre texte : {\"constructeur\": nom du fabricant tel qu'écrit, \"modele\": modèle ou gamme précis, "
            "\"type\": un de " + ", ".join(TYPES) + ", \"version\": version ou révision du document ou du micrologiciel, "
            "vide si absente, \"confiance\": nombre de 0 à 1}. N'invente rien : un champ que le document ne dit pas reste vide "
            "et la confiance baisse.")


def analyser(doc, nom, donnees, texte):
    v = doc.VALVES
    if nom.lower().endswith(IMAGES):
        mime = "image/" + ("jpeg" if nom.lower().endswith((".jpg", ".jpeg")) else nom.lower().rsplit(".", 1)[-1])
        contenu = [{"type": "text", "text": f"Fichier : {nom}. Photo d'une plaque signalétique ou d'une étiquette."},
                   {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(donnees).decode()}"}}]
    else:
        contenu = f"Fichier : {nom}\n\n{texte[:6000]}"
    corps = {"temperature": 0, "max_tokens": 200, "chat_template_kwargs": {"enable_thinking": False},
             "messages": [{"role": "system", "content": CONSIGNE}, {"role": "user", "content": contenu}]}
    if isinstance(contenu, list):   # image : même chemin que le chat (modèle de base de « Hibou », qui lit les images)
        if not HO:
            raise RuntimeError("clé d'Open WebUI absente")
        m = requests.get(f"{OWUI}/models/model", params={"id": "hibou"}, headers=HO, timeout=30).json().get("base_model_id")
        r = requests.post(OWUI.replace("/api/v1", "/api") + "/chat/completions", timeout=600, headers=HO, json={**corps, "model": m, "stream": False})
    else:
        r = requests.post(f"{v['llm_url'].rstrip('/')}/chat/completions", timeout=600, headers={"Authorization": f"Bearer {v['cle']}"},
                          json={**corps, "model": v["modele"]})
    r.raise_for_status()
    return lire_reponse(r.json()["choices"][0]["message"].get("content") or "")


def fonction(ident):
    from open_webui.models.functions import Functions
    async def lire():
        f = Functions.get_function_by_id(ident); f = await f if inspect.isawaitable(f) else f
        v = Functions.get_function_valves_by_id(ident); v = await v if inspect.isawaitable(v) else v
        return f, v or {}
    f, v = asyncio.run(lire())
    if not f:
        return None
    mod = types.ModuleType(f"hibou_{ident}"); mod.VALVES = v
    return mod


def owui():
    """Clé d'API d'Open WebUI posée par Hibou (renouvelée à chaque mise à jour de forge)."""
    k = os.environ.get("OWUI_CLE", "")
    if not k:
        raise RuntimeError("clé d'Open WebUI absente")
    return {"Authorization": f"Bearer {k}"}


def vers_chat(ho, e, texte):
    """Fiche texte du document dans la base « Hibou · Matériel » (créée au besoin, lisible par tous)."""
    kbs = requests.get(f"{OWUI}/knowledge/", headers=ho, timeout=30).json()
    kbs = kbs.get("items", kbs) if isinstance(kbs, dict) else kbs
    kb = next((k for k in kbs if k.get("name") == BASE), None)
    if not kb:
        kb = requests.post(f"{OWUI}/knowledge/create", headers=ho, timeout=30,
                           json={"name": BASE, "description": "Documentation du matériel, rangée par constructeur et modèle"}).json()
        requests.post(f"{OWUI}/knowledge/{kb['id']}/access/update", headers=ho, timeout=30,
                      json={"access_grants": [{"principal_type": "user", "principal_id": "*", "permission": "read"}]})
    fiche = (f"# {e['constructeur']} {e['modele']} — {TYPES.get(e['type'], 'Document')}"
             f"{' ' + e['version'] if e['version'] else ''}\n\nConstructeur : {e['constructeur']}\nModèle : {e['modele']}\n"
             f"Source : {FORGE}/{DEPOT}/src/branch/main/{requests.utils.quote(e['chemin'])}\n\n{texte[:200000]}")
    nom = e["chemin"].replace("/", "__") + ".md"
    f = requests.post(f"{OWUI}/files/", headers=ho, timeout=300, files={"file": (nom, fiche.encode(), "text/markdown")}).json()
    r = requests.post(f"{OWUI}/knowledge/{kb['id']}/file/add", headers=ho, timeout=600, json={"file_id": f["id"]})
    if r.status_code == 400 and "uplicate" in r.text:   # même texte déjà dans la base (document remis après un retrait)
        return
    r.raise_for_status()


def contenu(chemin):
    try:
        return api("GET", f"/repos/{DEPOT}/contents/{requests.utils.quote(chemin)}?ref=main")
    except requests.HTTPError:
        return None


def main():
    if not FORGE or not os.environ.get("JETON"):
        print("BILAN ranges=0 a_verifier=0 doublons=0 attente=0"); return 0
    arbre = [e["path"] for e in arbre_complet(f"/repos/{DEPOT}/git/trees/main")
             if e.get("type") == "blob"]
    fichiers = a_ranger(arbre)
    if not fichiers:      # rien à ranger : le texte des documents rangés avant la 0.34.0, quelques-uns par passage
        c = contenu(INDEX) if INDEX in arbre else None
        for p in textes_manquants(json.loads(base64.b64decode(c["content"])), set(arbre))[:MAX] if c else []:
            brut = requests.get(f"{FORGE}/api/v1/repos/{DEPOT}/raw/{requests.utils.quote(p)}?ref=main", headers=H, timeout=300)
            try:
                texte = extraire(p, brut.content) if brut.ok else ""
            except Exception:  # noqa: BLE001 — document abîmé : noté sans texte, il n'est pas relu à chaque passage
                texte = ""
            api("POST", f"/repos/{DEPOT}/contents", json={"branch": "main", "message": f"Texte de {p}", "files": [op_texte(p, texte)]})
            print(f"Texte ajouté : {p}")
        print("BILAN ranges=0 a_verifier=0 doublons=0 attente=0"); return 0
    doc = fonction("documenter_depot")
    if not doc or not doc.VALVES.get("llm_url"):
        print("Matériel : « Documenter un dépôt » non réglé (modèle doc)."); return 1
    c = contenu(INDEX)
    index = json.loads(base64.b64decode(c["content"])) if c else {}
    existants, rg, av, db = set(arbre), 0, 0, 0
    global HO
    try:
        ho = HO = owui()
    except Exception as x:  # noqa: BLE001
        ho = None; print(f"Base du chat indisponible ({x.__class__.__name__}) : rangement seul.")
    for chemin in fichiers[:MAX]:
        nom = chemin.rsplit("/", 1)[-1]; ext = "." + nom.rsplit(".", 1)[-1].lower()
        brut = requests.get(f"{FORGE}/api/v1/repos/{DEPOT}/raw/{requests.utils.quote(chemin)}?ref=main", headers=H, timeout=300)
        brut.raise_for_status()
        emp = hashlib.sha256(brut.content).hexdigest()
        sha = contenu(chemin)["sha"]
        ops = [{"operation": "delete", "path": chemin, "sha": sha}]
        if emp in index and contenu(index[emp]["chemin"]):   # retiré à la main depuis : il se range de nouveau
            db += 1; msg = f"Doublon écarté : {nom} (déjà rangé : {index[emp]['chemin']})"
        else:
            texte, r = "", None
            try:
                texte = extraire(nom, brut.content); r = analyser(doc, nom, brut.content, texte)
            except Exception as x:  # noqa: BLE001
                erreur = x.__class__.__name__
                if ext in IMAGES:   # photo illisible : le nom du fichier donne seulement une suggestion, rangée à vérifier
                    try:
                        sug = analyser(doc, nom + ".txt", b"", "Plaque signalétique. La personne a peut-être écrit dans le nom de la "
                                       f"photo le constructeur puis le modèle : « {nom.rsplit('.', 1)[0]} ».")
                        if sug["constructeur"] or sug["modele"]:
                            erreur += f" ; d'après le nom : {sug['constructeur'] or '?'} / {sug['modele'] or '?'}"
                    except Exception:  # noqa: BLE001
                        pass
                r = r or {"constructeur": "", "modele": "", "type": "autre", "version": "", "confiance": 0, "erreur": erreur}
            if douteux(r):
                av += 1; cible = chemin_libre(f"a-verifier/{nom}", existants); existants.add(cible)
                q = (f"Hibou n'a pas su ranger « {nom} » avec assez de certitude.\n\nCompris : constructeur « {r['constructeur'] or '?'} », "
                     f"modèle « {r['modele'] or '?'} », type « {TYPES.get(r['type'])} », confiance {r['confiance']:.1f}"
                     f"{' (photo non lue : ' + r['erreur'] + ')' if r.get('erreur') and ext in IMAGES else ' (erreur de lecture : ' + r['erreur'] + ')' if r.get('erreur') else ''}.\n\nQuel est le constructeur et le modèle ? "
                     f"Remets le fichier dans a-ranger/ en le renommant « constructeur modèle - {nom} », ou range-le à la main.\n")
                ops += [{"operation": "create", "path": cible, "content": base64.b64encode(brut.content).decode()},
                        {"operation": "create", "path": cible + ".question.txt", "content": base64.b64encode(q.encode()).decode()}]
                msg = f"À vérifier : {nom}"
            else:
                rg += 1; cible = chemin_cible(r, ext, existants); existants.add(cible)
                e = {k: r[k] for k in ("constructeur", "modele", "type", "version")}; e.update(chemin=cible, origine=nom)
                index[emp] = e
                ops.append({"operation": "create", "path": cible, "content": base64.b64encode(brut.content).decode()})
                if ext in (".pdf", ".docx"):
                    ops.append(op_texte(cible, texte))
                msg = f"Rangé : {nom} → {cible}"
                if ho and texte.strip():
                    try:
                        vers_chat(ho, e, texte)
                    except Exception as x:  # noqa: BLE001
                        print(f"{cible} : non envoyé au chat ({x.__class__.__name__} : {str(x)[:160]})")
        api("POST", f"/repos/{DEPOT}/contents", json={"branch": "main", "message": msg, "files": ops})
        print(msg)
    # Index et README réécrits en un commit.
    ops = []
    for p, t in list(readmes(index).items()) + [(INDEX, json.dumps(index, ensure_ascii=False, indent=1) + "\n")]:
        c = contenu(p); b = base64.b64encode(t.encode()).decode()
        if c is None:
            ops.append({"operation": "create", "path": p, "content": b})
        elif base64.b64decode(c["content"]).decode() != t:
            ops.append({"operation": "update", "path": p, "content": b, "sha": c["sha"]})
    if ops:
        api("POST", f"/repos/{DEPOT}/contents", json={"branch": "main", "message": "Index du matériel", "files": ops})
    print(f"BILAN ranges={rg} a_verifier={av} doublons={db} attente={max(0, len(fichiers) - MAX)}")
    return 0


if __name__ == "__main__":
    if os.environ.get("HIBOU_AUTOTEST"):
        assert a_ranger(["a-ranger/x.pdf", "a-ranger/README.md", "dell/r1/manuel.pdf", "a-ranger/y.exe", "a-ranger/p.JPG", "a-ranger/LISEZMOI.md"]) == ["a-ranger/p.JPG", "a-ranger/x.pdf"]
        r = lire_reponse('Voici : {"constructeur": "Exemplia Réseaux", "modele": "XS-24 Pro", "type": "Fiche technique", "version": "2.1", "confiance": 0.9}')
        assert r["type"] == "fiche-technique" and not douteux(r), r
        assert chemin_cible(r, ".pdf", set()) == "exemplia-reseaux/xs-24-pro/fiche-technique-2.1.pdf"
        assert chemin_cible(r, ".pdf", {"exemplia-reseaux/xs-24-pro/fiche-technique-2.1.pdf"}).endswith("-2.1-2.pdf")
        assert chemin_libre("a-verifier/scan.pdf", {"a-verifier/scan.pdf", "a-verifier/scan-2.pdf"}) == "a-verifier/scan-3.pdf"
        assert douteux(lire_reponse("je ne sais pas")) and douteux(lire_reponse('{"constructeur":"A","modele":"","confiance":1}'))
        assert douteux(lire_reponse('{"constructeur":"A","modele":"B","confiance":0.3}'))
        e = dict(r, chemin="exemplia-reseaux/xs-24-pro/fiche-technique-2.1.pdf")
        rd = readmes({"x": e})
        assert textes_manquants({"x": e}, {e["chemin"]}) == [e["chemin"]] and not textes_manquants({"x": e}, {e["chemin"], f".hibou/texte/{e['chemin']}.txt"})
        assert "[Exemplia Réseaux](exemplia-reseaux/README.md)" in rd["README.md"] and "(xs-24-pro/fiche-technique-2.1.pdf)" in rd["exemplia-reseaux/README.md"]
        print("ok"); sys.exit(0)
    sys.exit(main())
