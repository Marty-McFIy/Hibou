"""Essai de bout en bout de Hibou, comme une personne : connexion par Forgejo, chat, réponses sourcées, export,
chaîne de documentation (pull request, runner, relecture). Lancé par « hibou essai » dans le conteneur Open WebUI,
avec un compte d’essai temporaire. Mot de passe sur l’entrée standard, jamais affiché.

Sortie : une ligne par contrôle, « R<TAB>ok|attention|echec<TAB>libellé<TAB>détail », lue par le script hibou.
Usage : hibou_essai.py <domaine> <compte> <ca.crt> <modèles attendus, séparés par des virgules> [--sans-dev] [--sans-doc]
        [--sans-relecture] [--agent <url> <dépôt>] [--composants <liste>]
        [--banc <fichier d’essais> <avant|apres> <a|b>] : seulement les essais de ce fichier (« hibou banc »), avec ceux de versions/_outils.py"""
import base64, datetime, hashlib, http.cookiejar, json, os, re, ssl, sys, time, urllib.error, urllib.parse, urllib.request, uuid

import socketio
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

DOMAINE, COMPTE, CA, ATTENDUS = sys.argv[1:5]
SANS_DEV = "--sans-dev" in sys.argv
SANS_DOC = "--sans-doc" in sys.argv   # installation sans serveur doc : ni bases de connaissances, ni fichiers joints (embeddings)
SANS_RELECTURE = "--sans-relecture" in sys.argv   # pas de serveur dev installé : les PR sont notifiées, pas relues
AGENT = sys.argv[sys.argv.index("--agent") + 1:sys.argv.index("--agent") + 3] if "--agent" in sys.argv else None
# Composants installés (0.11.0, écran « Composants ») ; absent : tous. Les contrôles des composants absents sont « sautés ».
BANC = sys.argv[sys.argv.index("--banc") + 1:sys.argv.index("--banc") + 4] if "--banc" in sys.argv else None
COMPOSANTS = set(sys.argv[sys.argv.index("--composants") + 1].split(",")) if "--composants" in sys.argv else None


def present(c):
    return COMPOSANTS is None or c in COMPOSANTS


class Saute(Exception):
    """Contrôle sauté : composant non installé."""
MDP = sys.stdin.readline().strip()
FORGE, CHAT, U = f"https://forge.{DOMAINE}", f"https://chat.{DOMAINE}", "http://127.0.0.1:8080"
ctx = ssl.create_default_context(cafile=CA)
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx), urllib.request.HTTPCookieProcessor(jar))
TOK, TOK_T, sio = None, 0, None


def resultat(etat, libelle, detail=""):
    print(f"R\t{etat}\t{libelle}\t{detail}", flush=True)


def page(u, data=None):
    # Formulaires : Forgejo 14 et plus protègent du CSRF par Sec-Fetch-Site / Origin, plus de champ _csrf (gardé s'il existe).
    o = urllib.parse.urlsplit(u)
    h = {"Origin": f"{o.scheme}://{o.netloc}", "Sec-Fetch-Site": "same-origin"} if data else {}
    try:
        r = op.open(urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data else None, headers=h), timeout=60)
        return r.geturl(), r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.geturl(), e.read().decode(errors="replace")


def cookie(nom):
    return next((c.value for c in jar if c.name == nom), None)


CLE = ec.generate_private_key(ec.SECP256R1())   # clé du « navigateur » : Open WebUI 0.14 y attache la session en HTTPS


def renouveler():
    """Jeton du chat, comme la page (Open WebUI 0.14) : 15 minutes de validité, renouvelé par le cookie et la signature d'un défi.
    Première fois : c'est ce qui ouvre la session après le retour de Forgejo (sinon elle expire en 2 minutes)."""
    global TOK, TOK_T
    corps = {"request_id": str(uuid.uuid4()), **({"socket_id": sio.get_sid()} if sio and sio.connected else {})}
    def demander():
        return op.open(urllib.request.Request(f"{CHAT}/api/v1/auths/sessions/refresh/browser", data=json.dumps(corps).encode(), method="POST",
                       headers={"Content-Type": "application/json", "Origin": CHAT, "Sec-Fetch-Site": "same-origin"}), timeout=60).read()
    try:
        demander()
    except urllib.error.HTTPError as e:
        if e.code != 428:
            raise
        defi = json.loads(e.read())["detail"]
        a, b = decode_dss_signature(CLE.sign(defi["challenge"].encode(), ec.ECDSA(hashes.SHA256())))
        b64 = lambda x: base64.b64encode(x).decode()
        corps["proof"] = {"issued_at": defi["issued_at"], "signature": b64(a.to_bytes(32, "big") + b.to_bytes(32, "big"))}
        if defi["register"]:
            corps["proof"]["public_key"] = b64(CLE.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint))
        demander()
    TOK, TOK_T = cookie("token"), time.time()
    if sio and sio.connected:   # la connexion en direct suit le nouveau jeton
        sio.call("session:refresh", corps["request_id"], timeout=30)


def api(m, p, corps=None, base=U, auth=None, delai=900):
    if not auth and time.time() - TOK_T > 600:
        renouveler()
    h = {"Content-Type": "application/json", "Authorization": auth or f"Bearer {TOK}"}
    r = urllib.request.Request(base + p, method=m, data=json.dumps(corps).encode() if corps is not None else None, headers=h)
    with (op if base.startswith("https") else urllib.request.build_opener()).open(r, timeout=delai) as f:
        return json.loads(f.read() or b"null")


def forgejo(m, p, corps=None):
    auth = "Basic " + base64.b64encode(f"{COMPTE}:{MDP}".encode()).decode()
    return api(m, p, corps, base=f"{FORGE}/api/v1", auth=auth, delai=60)


# ─── Connexion par Forgejo ────────────────────────────────────────────────
# Première connexion dans l’ordre d’une vraie personne (N177) : d’abord la connexion unique des sites (PKCE), accord donné,
# puis le chat, dont l’écran « Autoriser » s’affiche à son tour dans la même session Forgejo.
def entrer(u, compte=COMPTE):
    """Page demandée, connexion et accord sur la forge compris → (adresse d’arrivée, page)."""
    url, html = page(u)
    if "/user/login" in url:
        csrf = re.search(r'name="_csrf" value="([^"]+)"', html)
        url, html = page(url, {**({"_csrf": csrf.group(1)} if csrf else {}), "user_name": compte, "password": MDP})
    if "/login/oauth/grant" in html:
        champs = dict(re.findall(r'name="(_csrf|client_id|state|scope|nonce|redirect_uri|granted)" value="([^"]*)"', html))
        champs["granted"] = "true"
        url, html = page(f"{FORGE}/login/oauth/grant", champs)
    return url, html


t = time.time()
entrer(f"https://code.{DOMAINE}/oauth2/start?rd=%2F")
url, html = entrer(f"{CHAT}/oauth/oidc/login")
if cookie("refresh_token"):
    renouveler()
if not TOK:
    resultat("echec", "Connexion au chat par Forgejo", f"première connexion refusée, arrivé sur {urllib.parse.urlsplit(url).path}{'?' + urllib.parse.urlsplit(url).query[:80] if 'error' in url else ''}")
    sys.exit(1)
if not BANC:   # une connexion par fichier d’essais : dite une fois, par « hibou essai »
    resultat("ok", "Connexion au chat par Forgejo", f"{time.time() - t:.1f} s")

modeles = {m["id"]: m for m in api("GET", "/api/models")["data"]}
visibles = set(modeles)
manquants = [m for m in ATTENDUS.split(",") if m and m not in visibles]
if manquants or not BANC:
    resultat("echec" if manquants else "ok", "Modèles Hibou visibles", ("manquent : " + ", ".join(manquants)) if manquants else f"{len(visibles)} modèles")


# ─── Chat, comme la page web (WebSocket) ───────────────────────────────────
# Le chat n’accepte que les pages de sa propre adresse (N671) : sans cette origine, il répond 403.
direct = socketio.Client(ssl_verify=False, websocket_extra_options={"origin": CHAT})
fins, repos, bruts, fichiers, derniere, statuts, debuts = set(), set(), {}, {}, {}, {}, set()


@direct.on("events")
def evenement(d):
    t = (d.get("data") or {}).get("type"); donnees = d["data"].get("data") or {}
    if t == "chat:completion" and donnees.get("done"):
        bruts[d.get("message_id")] = "".join(m.get("text") or "" for x in donnees.get("output") or [] if x.get("type") == "message" for m in x.get("content") or [])
        fins.add(d.get("message_id"))
    if t == "chat:active" and not donnees.get("active"):
        repos.add(d.get("message_id"))   # filtres de sortie passés, s'il y en a : la réponse enregistrée est la dernière (voix, document rempli)
    if t == "chat:completion" and not donnees.get("done") and any(v for k, v in donnees.items() if k != "sources"):
        debuts.add(d.get("message_id"))   # le modèle écrit déjà : la demande tient le serveur
    if t in ("files", "chat:message:files"):
        fichiers.setdefault(d.get("message_id"), []).extend(donnees.get("files", []))
    if t == "status" and donnees.get("description"):
        statuts.setdefault(d.get("message_id"), []).append(donnees["description"])


# Par le cookie, comme la page : la connexion peut ainsi suivre le jeton quand il est renouvelé.
direct.connect(U, socketio_path="/ws/socket.io", transports=["websocket"], headers={"Cookie": f"token={TOK}", "Sec-Fetch-Site": "same-origin"})
direct.emit("user-join", {})
sio = direct
time.sleep(1)


def joindre(nom, contenu):
    """Envoie un fichier comme la page (multipart), attend l’extraction de son texte → élément à joindre au message."""
    limite = uuid.uuid4().hex
    corps = (f"--{limite}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{nom}\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() \
        + (contenu if isinstance(contenu, bytes) else contenu.encode()) + f"\r\n--{limite}--\r\n".encode()
    r = urllib.request.Request(U + "/api/v1/files/?process_in_background=false", data=corps, method="POST",
                               headers={"Authorization": f"Bearer {TOK}", "Content-Type": f"multipart/form-data; boundary={limite}"})
    with urllib.request.urlopen(r, timeout=600) as x:
        f = json.loads(x.read())
    for _ in range(30):
        f = api("GET", f"/api/v1/files/{f['id']}")
        if (f.get("data") or {}).get("content") or (f.get("data") or {}).get("status") == "failed":
            break
        time.sleep(2)
    return {"type": "file", "file": f, "id": f["id"], "name": nom, "status": "uploaded"}


def lancer(modele, demande, outils=(), joints=(), reglages=None, suite=False, dossier=None):
    """Envoie une demande comme la page, sans attendre la réponse → (conversation, message de la personne, réponse, début).
    suite : dans la conversation de la demande d’avant (« derniere ») ; dossier : numéro du dossier du chat où ranger la conversation."""
    # Comme la page : outils cochés par défaut sur le modèle (meta.toolIds), que le serveur n’ajoute pas de lui-même.
    outils = list(outils) or ((modeles.get(modele, {}).get("info") or {}).get("meta") or {}).get("toolIds") or []
    uid, aid = str(uuid.uuid4()), str(uuid.uuid4())
    joints = list(joints)
    messages = {uid: {"id": uid, "parentId": None, "childrenIds": [aid], "role": "user", "content": demande, "timestamp": int(time.time()), "models": [modele],
                      **({"files": joints} if joints else {})},
                aid: {"id": aid, "parentId": uid, "childrenIds": [], "role": "assistant", "content": "", "model": modele, "timestamp": int(time.time())}}
    avant = []
    if suite:
        cid, anciens = derniere["cid"], api("GET", f"/api/v1/chats/{derniere['cid']}")["chat"]["history"]["messages"]
        anciens[derniere["aid"]]["childrenIds"].append(uid)
        messages[uid]["parentId"] = derniere["aid"]
        avant = [{"role": m["role"], "content": m["content"]} for m in anciens.values()]
        messages = {**anciens, **messages}
        # Comme la page : les fichiers joints plus tôt repartent avec chaque question (N949).
        joints = list({f["id"]: f for m in messages.values() if m["role"] == "user" for f in m.get("files") or []}.values())
        api("POST", f"/api/v1/chats/{cid}", {"chat": {"messages": list(messages.values()), "history": {"currentId": aid, "messages": messages}}})
    else:
        cid = api("POST", "/api/v1/chats/new", {"chat": {"title": "Essai Hibou", "models": [modele], "messages": list(messages.values()),
                                                         "history": {"currentId": aid, "messages": messages}}, "folder_id": dossier})["id"]
    t0 = time.time()
    api("POST", "/api/chat/completions", {"model": modele, "stream": True, "tool_ids": outils, "chat_id": cid, "id": aid,
                                          "session_id": sio.get_sid(), "parent_id": uid, "user_message": messages[uid],
                                          "messages": avant + [{"role": "user", "content": demande, **({"files": joints} if joints else {})}],
                                          "features": reglages or {}, "background_tasks": {}, **({"files": joints} if joints else {})})
    return cid, uid, aid, t0


def discuter(modele, demande, outils=(), delai=600, joints=(), reglages=None, suite=False, dossier=None):
    """→ (réponse, sources, fichiers, durée)"""
    cid, uid, aid, t0 = lancer(modele, demande, outils, joints, reglages, suite, dossier)
    n = 0
    while time.time() - t0 < delai and aid not in fins:
        time.sleep(2); n += 1
        # Événement de fin perdu (connexion WebSocket coupée pendant une longue réponse) : la conversation enregistrée fait foi.
        if n % 5 == 0:
            try:
                m = api("GET", f"/api/v1/chats/{cid}")["chat"]["history"]["messages"].get(aid) or {}
                if m.get("done") and (m.get("content") or m.get("files")):
                    break
            except Exception:  # noqa: BLE001
                pass
    duree = time.time() - t0
    # « Fini » part avant les filtres de sortie ; la voix d'un résumé audio met plus de 3 s à se faire.
    while aid in fins and aid not in repos and time.time() - t0 < duree + 180:
        time.sleep(0.5)
    time.sleep(3)
    rep = api("GET", f"/api/v1/chats/{cid}")["chat"]["history"]["messages"][aid]
    derniere.update(cid=cid, aid=aid, demande=demande, texte=rep.get("content") or "", outils=[x.get("name") for x in rep.get("output") or [] if x.get("type") == "function_call"])
    if os.path.exists("/tmp/hibou_essai_trace"):  # mise au point : « touch /tmp/hibou_essai_trace » dans le conteneur d’Open WebUI
        with open("/tmp/hibou-essai-trace.jsonl", "a", encoding="utf-8") as t:
            t.write(json.dumps({"modele": modele, "demande": demande, "outils": list(outils), "duree": round(time.time() - t0),
                                "reponse": rep}, ensure_ascii=False) + "\n")
    return (rep.get("content") or "").strip(), rep.get("sources") or [], rep.get("files") or fichiers.get(aid, []), duree


def extrait(t):  # court extrait d’une réponse pour le rapport ; sans parenthèses (le détail du rapport est entre parenthèses)
    return " ".join(t.replace("(", "").replace(")", "").split())[:90]


def essai_chat(libelle, modele, demande, sources=False, outils=(), delai=600, joints=()):
    if modele not in visibles:
        resultat("attention", libelle, f"modèle {modele} absent")
        return None
    try:
        texte, src, fich, duree = discuter(modele, demande, outils, delai, joints)
    except Exception as e:  # noqa: BLE001 — chaque contrôle est indépendant
        resultat("echec", libelle, f"{e.__class__.__name__}: {str(e)[:120]}")
        return None
    if not texte and not fich:
        resultat("echec", libelle, f"aucune réponse en {duree:.0f} s")
    elif sources and not src:
        resultat("attention", libelle, f"réponse sans source en {duree:.0f} s : « {extrait(texte)}… »")
    else:
        resultat("ok", libelle, f"{duree:.0f} s" + (f", {len(src)} source(s)" if sources else ""))
    return texte, src, fich


if BANC:   # « hibou banc » : essais propres à une version, avec les fonctions ci-dessus
    for chemin_banc in (os.path.join(os.path.dirname(BANC[0]), "_outils.py"), BANC[0]):
        with open(chemin_banc, encoding="utf-8") as f:
            exec(compile(f.read(), chemin_banc, "exec"), globals())
    globals()[BANC[1]](BANC[2])
    sio.disconnect()
    sys.exit(0)
if SANS_DOC:
    modele_base = sorted(m for m in visibles if not m.startswith("hibou-"))
    essai_chat("Chat (modèle de code, pas de serveur doc)", modele_base[0] if modele_base else "aucun", "Réponds seulement par le mot : bonjour.", delai=300)
else:
    essai_chat("Chat (assistant Hibou)", "hibou", "Réponds seulement par le mot : bonjour.", delai=300)
    essai_chat("Réponse sourcée sur la documentation", "hibou", "D’après notre documentation interne, comment une page arrive-t-elle dans la documentation Hibou ?", sources=True)
    r = essai_chat("Rédaction d’une procédure (gabarit)", "hibou", "Rédige une procédure courte pour redémarrer le service de notifications ntfy sur forge. Ne publie rien.", delai=900)
    procedure = (r, dict(derniere)) if r is not None else (None, {})   # réponse exportée plus bas par le bouton « PDF »
    if r is not None and "modele: procedure" not in r[0]:
        resultat("attention", "Gabarit de la procédure suivi", f"en-tête « modele: procedure » absent : « {extrait(r[0])}… »")
    if "hibou-securite" in visibles:
        essai_chat("Réponse sourcée sur la base sécurité", "hibou", "Que recommande l’ANSSI pour les mots de passe ? Réponds en deux phrases.", sources=True)
    # File d’attente (N18) : une demande longue occupe le modèle ; la suivante doit annoncer « … passe avant la tienne ».
    try:
        # N165 : le renfort sert la première longue sur dev quand dev est libre ; doc reste alors libre et rien n’est à annoncer.
        # Deux longues : l’une sur dev (ou en file), l’autre tient doc. La courte part quand la dernière écrit vraiment
        # (avant, elle demandait sa place trop tôt, ou doc était libre : « aucune annonce » sans défaut de la fonction).
        def attendre_debut(m):
            t = time.time()
            while time.time() - t < 240 and m[2] not in debuts and m[2] not in fins:
                time.sleep(0.5)
        longues = []
        for _ in range(2):
            longues.append(lancer("hibou", "Écris un texte d’environ 800 mots sur la vie des chouettes. N’utilise aucun outil."))
            attendre_debut(longues[-1])
        longue = longues[-1]
        occupe = all(m[2] not in fins for m in longues)
        courte = lancer("hibou", "Réponds seulement par le mot : bonjour.")
        t0 = time.time()
        sans_attente = False   # la courte finit avant les longues : rien n’a attendu
        while time.time() - t0 < 600 and not (all(m[2] in fins for m in longues) and courte[2] in fins):
            if courte[2] in fins and any(m[2] not in fins for m in longues):
                sans_attente = True
            time.sleep(2)
        vus = [x for x in statuts.get(courte[2], []) if "avant la tienne" in x]
        if vus:
            resultat("ok", "Attente annoncée dans le chat", vus[0])
        elif sans_attente:
            resultat("ok", "Attente annoncée dans le chat", "aucune attente : demandes servies en même temps (renfort par dev)")
        else:
            resultat("echec" if occupe else "attention", "Attente annoncée dans le chat",
                     "aucune annonce alors que le modèle était occupé" if occupe else "première demande finie trop tôt, rien à annoncer")
    except Exception as e:  # noqa: BLE001
        resultat("echec", "Attente annoncée dans le chat", f"{e.__class__.__name__}: {str(e)[:120]}")
    # Lettres en tête : un code comme « 1E5432 » est lu comme un nombre par l’extraction des tableurs (→ « inf »).
    code = "HB" + uuid.uuid4().hex[:6].upper()
    CODE_SCAN = str(uuid.uuid4().int)[:6]
    try:  # document joint au message : son texte doit parvenir au modèle
        texte, _, _, duree = discuter("hibou", "Quel est le code de vérification indiqué dans le fichier joint ? Réponds seulement par ce code.",
                                      delai=300, joints=[joindre("essai-hibou.txt", f"Note d’essai Hibou.\nCode de vérification : {code}\n")])
        resultat("ok" if code in texte else "echec", "Fichier joint lu par le modèle", f"{duree:.0f} s" if code in texte else f"le code du fichier n’est pas dans la réponse : « {extrait(texte)} »")
    except Exception as e:  # noqa: BLE001
        resultat("echec", "Fichier joint lu par le modèle", f"{e.__class__.__name__}: {str(e)[:120]}")
    # Formats bureautiques joints : leur texte doit être extrait (le PowerPoint demande un modèle spaCy livré dans le bundle).
    def bureautique(code):
        import io
        sys.path.insert(0, "/app/hibou-py")
        import docx, openpyxl, pptx
        from fpdf import FPDF
        d = docx.Document(); d.add_paragraph(f"Code : {code}"); b = io.BytesIO(); d.save(b); yield "essai.docx", b.getvalue()
        w = openpyxl.Workbook(); w.active["A1"] = code; b = io.BytesIO(); w.save(b); yield "essai.xlsx", b.getvalue()
        p = pptx.Presentation(); sl = p.slides.add_slide(p.slide_layouts[1]); sl.shapes.title.text = "Essai"; sl.placeholders[1].text = f"Code : {code}"
        b = io.BytesIO(); p.save(b); yield "essai.pptx", b.getvalue()
        f = FPDF(); f.add_page(); f.set_font("helvetica", size=12); f.cell(0, 10, f"Code : {code}"); yield "essai.pdf", bytes(f.output())
        # PDF scanné (N10) : une page qui n’est qu’une image, lue par l’OCR. Code en chiffres (pas de confusion 0/O pour l’OCR).
        from PIL import Image, ImageDraw, ImageFont
        im = Image.new("RGB", (1240, 1754), "white"); d = ImageDraw.Draw(im)
        try:
            police = ImageFont.load_default(size=64)
        except TypeError:  # Pillow ancien : police bitmap seulement
            police = ImageFont.load_default()
        d.text((120, 300), "Note scannée", fill="black", font=police)
        d.text((120, 420), f"Code : {CODE_SCAN}", fill="black", font=police)
        b = io.BytesIO(); im.save(b, "PDF", resolution=150); yield "essai-scan.pdf", b.getvalue()


    try:
        lus, rates = [], []
        for nom_f, contenu in bureautique(code):
            attendu, genre = (CODE_SCAN, "PDF scanné") if "scan" in nom_f else (code, nom_f.rsplit(".", 1)[1])
            ((lus if attendu in ((joindre(nom_f, contenu)["file"].get("data") or {}).get("content") or "") else rates)).append(genre)
        resultat("echec" if rates else "ok", "Documents joints Word, Excel, PowerPoint, PDF, PDF scanné",
                 ("illisibles : " + ", ".join(rates)) if rates else "texte extrait des 5 formats, OCR compris")
    except Exception as e:  # noqa: BLE001
        resultat("echec", "Documents joints Word, Excel, PowerPoint, PDF, PDF scanné", f"{e.__class__.__name__}: {str(e)[:120]}")
    # Export : bouton « PDF » sous la réponse (action bouton_exporter), comme un clic dans le chat ; ne dépend pas du modèle.
    r, ids = procedure
    if r is not None and ids:
        cid_p, aid_p = ids["cid"], ids["aid"]
        t0 = time.time()
        try:
            api("POST", "/api/chat/actions/bouton_exporter.pdf", {"model": "hibou", "chat_id": cid_p, "id": aid_p, "session_id": sio.get_sid(),
                                                                  "messages": [{"id": aid_p, "role": "assistant", "content": r[0]}]})
            while time.time() - t0 < 120 and not fichiers.get(aid_p):
                time.sleep(1)
            fich = fichiers.get(aid_p) or []
            if not fich:
                resultat("echec", "Bouton « PDF » sous une réponse", "aucun fichier attaché")
            else:
                fid = fich[0].get("id") or (fich[0].get("file") or {}).get("id")
                req = urllib.request.Request(f"{U}/api/v1/files/{fid}/content", headers={"Authorization": f"Bearer {TOK}"})
                with urllib.request.urlopen(req, timeout=60) as x:
                    debut = x.read()[:5]
                resultat("ok" if debut == b"%PDF-" else "echec", "Bouton « PDF » sous une réponse",
                         f"PDF valide en {time.time() - t0:.0f} s" if debut == b"%PDF-" else f"début {debut!r}")
        except Exception as e:  # noqa: BLE001
            resultat("echec", "Bouton « PDF » sous une réponse", f"{e.__class__.__name__}: {str(e)[:120]}")
        # Bouton « Word » : fichier rempli par le modèle de l’installation (0.11.0) : aucun champ {{…}} laissé, contenu présent.
        t0, avant_w = time.time(), len(fichiers.get(aid_p) or [])
        try:
            api("POST", "/api/chat/actions/bouton_exporter.docx", {"model": "hibou", "chat_id": cid_p, "id": aid_p, "session_id": sio.get_sid(),
                                                                   "messages": [{"id": aid_p, "role": "assistant", "content": r[0]}]})
            nom_f = lambda f: f.get("name") or (f.get("file") or {}).get("filename") or ""
            while time.time() - t0 < 120 and not any(nom_f(f).endswith(".docx") for f in (fichiers.get(aid_p) or [])[avant_w:]):
                time.sleep(1)
            fich = [f for f in (fichiers.get(aid_p) or [])[avant_w:] if nom_f(f).endswith(".docx")][-1:]
            if not fich:
                resultat("echec", "Bouton « Word » sous une réponse", "aucun fichier attaché")
            else:
                import io, zipfile
                fid = fich[0].get("id") or (fich[0].get("file") or {}).get("id")
                req = urllib.request.Request(f"{U}/api/v1/files/{fid}/content", headers={"Authorization": f"Bearer {TOK}"})
                with urllib.request.urlopen(req, timeout=60) as x:
                    z = zipfile.ZipFile(io.BytesIO(x.read()))
                texte = re.sub(r"<[^>]+>", "", "".join(z.read(n).decode() for n in z.namelist() if re.match(r"word/(document|header\d*|footer\d*)\.xml", n)))
                reste = re.findall(r"\{\{[A-Z_]+\}\}", texte)
                resultat("echec" if reste or len(texte) < 200 else "ok", "Bouton « Word » sous une réponse",
                         f"champs non remplis : {', '.join(reste)}" if reste else f"Word valide en {time.time() - t0:.0f} s, {len(texte)} caractères")
        except Exception as e:  # noqa: BLE001
            resultat("echec", "Bouton « Word » sous une réponse", f"{e.__class__.__name__}: {str(e)[:120]}")
        # Bouton « Publier » sous la même réponse (action bouton_publier) : pull request ouverte dans hibou-docs, puis fermée.
        t0, pr_pub, avant = time.time(), None, len(statuts.get(aid_p, []))
        try:
            if not present("documentation"):
                raise Saute("composant documentation non installé")
            api("POST", "/api/chat/actions/bouton_publier.publier", {"model": "hibou", "chat_id": cid_p, "id": aid_p, "session_id": sio.get_sid(),
                                                                     "messages": [{"id": aid_p, "role": "assistant", "content": r[0]}]})
            while time.time() - t0 < 60 and not pr_pub:   # l’action répond quand la pull request est ouverte ou refusée
                prs = forgejo("GET", "/repos/hibou/hibou-docs/pulls?state=open&limit=50")
                pr_pub = next((x for x in prs if x["head"]["ref"].startswith(f"redaction/{COMPTE}/")), None)
                if pr_pub or len(statuts.get(aid_p, [])) > avant + 1:
                    break
                time.sleep(2)
            vu = statuts.get(aid_p, [])[avant:]   # statuts arrivés après le clic (ceux du bouton PDF sont déjà comptés)
            if pr_pub:
                resultat("ok", "Bouton « Publier » sous une réponse", f"pull request n° {pr_pub['number']} en {time.time() - t0:.0f} s")
            else:
                # Réponse du modèle sans en-tête Hibou : le bouton refuse, à raison ; c’est le modèle qu’il faut regarder.
                resultat("attention" if vu and not vu[-1].startswith(("Forgejo", "Publication indisponible", "Aucun jeton")) else "echec",
                         "Bouton « Publier » sous une réponse", (vu[-1] if vu else "aucun statut")[:150])
        except Saute as e:
            resultat("saute", "Bouton « Publier » sous une réponse", str(e))
        except Exception as e:  # noqa: BLE001
            resultat("echec", "Bouton « Publier » sous une réponse", f"{e.__class__.__name__}: {str(e)[:120]}")
        finally:
            try:
                if pr_pub:
                    forgejo("PATCH", f"/repos/hibou/hibou-docs/pulls/{pr_pub['number']}", {"state": "closed"})
                    forgejo("DELETE", f"/repos/hibou/hibou-docs/branches/{urllib.parse.quote(pr_pub['head']['ref'], safe='')}")
            except urllib.error.HTTPError:
                pass
# « Hibou · Documenter un dépôt » (0.11.0) : fiche technique et architecture d’un dépôt, en pull request dans hibou-docs, puis fermée.
# Deux chemins : le modèle du sélecteur, et l’assistant « Hibou » à qui on le demande (outil documenter_depot).
if not SANS_DOC and present("documentation"):
    cible = "modele-projet" if present("ci") else "hibou-infra"
    for modele, demande, libelle in (("documenter_depot.documenter", cible, "Documenter un dépôt"),
                                     ("hibou", f"Documente le dépôt {cible}.", "Documenter un dépôt depuis Hibou")):
        pr_doc = None
        try:
            rep, _, _, duree = discuter(modele, demande, delai=900)
            prs = forgejo("GET", "/repos/hibou/hibou-docs/pulls?state=open&limit=50")
            pr_doc = next((x for x in prs if x["head"]["ref"].startswith(f"redaction/{COMPTE}/documenter-")), None)
            if pr_doc:
                noms = [f["filename"] for f in forgejo("GET", f"/repos/hibou/hibou-docs/pulls/{pr_doc['number']}/files")]
                resultat("ok" if len(noms) == 2 else "attention", libelle,
                         f"{cible} : pull request n° {pr_doc['number']}, {len(noms)} document(s), {duree:.0f} s")
            else:
                resultat("echec", libelle, f"pas de pull request : « {extrait(rep)} »")
        except Exception as e:  # noqa: BLE001
            resultat("echec", libelle, f"{e.__class__.__name__}: {str(e)[:120]}")
        finally:
            try:
                if pr_doc:
                    forgejo("PATCH", f"/repos/hibou/hibou-docs/pulls/{pr_doc['number']}", {"state": "closed"})
                    forgejo("DELETE", f"/repos/hibou/hibou-docs/branches/{urllib.parse.quote(pr_doc['head']['ref'], safe='')}")
            except urllib.error.HTTPError:
                pass
sio.disconnect()


# ─── OpenCode : connexion unique, instance personnelle ─────────────────────
t = time.time()
url, html = page(f"https://code.{DOMAINE}/oauth2/start?rd=%2F")
if "/login/oauth/grant" in html:
    champs = dict(re.findall(r'name="(_csrf|client_id|state|scope|nonce|redirect_uri|granted)" value="([^"]*)"', html))
    champs["granted"] = "true"
    url, html = page(f"{FORGE}/login/oauth/grant", champs)
if urllib.parse.urlsplit(url).netloc == f"code.{DOMAINE}" and "n’est pas déployé" in html:
    # Installation sans serveur dev : la connexion passe, la page le dit.
    resultat("ok", "Connexion à code. par Forgejo", f"{time.time() - t:.1f} s, agent de code non déployé (annoncé)")
elif urllib.parse.urlsplit(url).netloc == f"code.{DOMAINE}" and "Pas d’espace OpenCode" in html:
    # Le compte d’essai passe la connexion et le contrôle d’équipe, mais n’a pas d’instance : réponse attendue.
    resultat("ok", "Connexion à OpenCode par Forgejo", f"{time.time() - t:.1f} s, droits vérifiés")
elif urllib.parse.urlsplit(url).netloc == f"code.{DOMAINE}" and "oauth2" not in urllib.parse.urlsplit(url).path and ("<html" in html.lower() or html.lower().startswith("<!doctype html")):
    # Charte : la page d'accueil d'OpenCode est un court relais (thème, puis la session) sans balise <html>.
    resultat("ok", "Connexion à OpenCode par Forgejo", f"{time.time() - t:.1f} s")
else:
    resultat("echec", "Connexion à OpenCode par Forgejo", f"arrivé sur {urllib.parse.urlsplit(url).netloc}{urllib.parse.urlsplit(url).path}")


# ─── Supervision : connexion unique à Grafana ──────────────────────────────
if not present("supervision"):
    resultat("saute", "Connexion à Grafana par Forgejo", "composant supervision non installé")
else:
    t = time.time()
    url, html = page(f"https://supervision.{DOMAINE}/login/generic_oauth")
    if "/login/oauth/grant" in html:
        champs = dict(re.findall(r'name="(_csrf|client_id|state|scope|nonce|redirect_uri|granted)" value="([^"]*)"', html))
        champs["granted"] = "true"
        url, html = page(f"{FORGE}/login/oauth/grant", champs)
    moi = None
    try:
        with op.open(f"https://supervision.{DOMAINE}/api/user", timeout=30) as r:
            moi = json.loads(r.read())
    except urllib.error.HTTPError:
        pass
    if moi and moi.get("login"):
        resultat("ok", "Connexion à Grafana par Forgejo", f"{time.time() - t:.1f} s")
    else:
        resultat("echec", "Connexion à Grafana par Forgejo", f"arrivé sur {urllib.parse.urlsplit(url).path}")


# ─── Chaîne de documentation ───────────────────────────────────────────────
horodatage = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
branche, chemin = f"essai/{horodatage}", f"docs/essais/essai-{horodatage}.md"
contenu = f"""---
modele: procedure
titre: Essai automatique {horodatage}
---

# Essai automatique {horodatage}

## Objet

Vérifier la chaîne de documentation de Hibou.

## Prérequis

- Aucun.

## Étapes

1. Ouvrir une pull request.
2. Attendre le runner.

Rôles des serveurs :
|Serveur|Rôle|Commande|
|-|:-:|-|
|forge|Forgejo|`hibou etat \\| less`|
|doc|Open WebUI|

## Vérification

Le runner valide la page.

## Retour arrière

Fermer la pull request.
"""
pr = None
try:
    if not present("documentation"):
        raise Saute("composant documentation non installé")
    # 0.22.0 : tableau compact comme en écrit un modèle ; passé par la mise en forme de l’outil de publication, la CI doit l’accepter.
    try:
        import types
        # Même code que l’outil installé : copié à côté de l’essai (le module open_webui n’est pas importable hors du serveur).
        with open("/tmp/hibou_publier_forgejo.py", encoding="utf-8") as f:
            m = types.ModuleType("hibou_publier_forgejo"); exec(compile(f.read(), "publier_forgejo", "exec"), m.__dict__)
        contenu = m.normaliser(contenu)
    except Exception as e:  # noqa: BLE001 : le runner dira si le tableau passe
        print(f"I\tmise en forme de publication indisponible : {e.__class__.__name__}", flush=True)
    forgejo("POST", "/repos/hibou/hibou-docs/branches", {"new_branch_name": branche, "old_branch_name": "main"})
    forgejo("POST", f"/repos/hibou/hibou-docs/contents/{chemin}", {"branch": branche, "message": "Essai automatique Hibou",
                                                                    "content": base64.b64encode(contenu.encode()).decode()})
    pr = forgejo("POST", "/repos/hibou/hibou-docs/pulls", {"head": branche, "base": "main", "title": f"Essai automatique {horodatage}",
                                                          "body": "Ouverte et fermée par « hibou essai ». Rien à faire."})
    resultat("ok", "Pull request de documentation", f"n° {pr['number']}")
    t0, etat = time.time(), "pending"
    while time.time() - t0 < 600 and etat in ("pending", ""):
        time.sleep(10)
        etat = forgejo("GET", f"/repos/hibou/hibou-docs/commits/{pr['head']['sha']}/status").get("state") or ""
    resultat({"success": "ok", "pending": "echec", "": "echec"}.get(etat, "echec"), "Runner de documentation",
             f"{etat or 'aucun statut'} en {time.time() - t0:.0f} s")
    t0, avis = time.time(), []
    relecture = not SANS_RELECTURE and present("relecteur")
    while relecture and time.time() - t0 < (900 if not SANS_DEV else 120) and not avis:
        time.sleep(15)
        avis = [a for a in forgejo("GET", f"/repos/hibou/hibou-docs/pulls/{pr['number']}/reviews") if a["user"]["login"] == "hibou-relecteur"]
    if not present("relecteur"):
        resultat("saute", "Relecture automatique", "composant relecteur non installé")
    elif SANS_RELECTURE:
        print("I\tpas de serveur dev : relecture automatique non installée", flush=True)
    elif not avis:
        resultat("echec", "Relecture automatique", "aucun avis de hibou-relecteur")
    elif (avis[0].get("body") or "").startswith("Relecture automatique impossible"):   # pas un mot du modèle dans un avis normal
        resultat("attention" if SANS_DEV else "echec", "Relecture automatique", "relecteur sans serveur dev : avis d’impossibilité posté")
    else:
        resultat("ok", "Relecture automatique", f"avis en {time.time() - t0:.0f} s")
    if not present("notifications"):
        resultat("saute", "Notification « PR à relire » (ntfy)", "composant notifications non installé")
        resultat("saute", "Alertes réservées aux administrateurs", "composant notifications non installé")
    else:
        # Notifications d’équipe : la PR doit apparaître dans le sujet hibou-pr ; le sujet des alertes reste aux administrateurs.
        url, html = page(f"https://alertes.{DOMAINE}/oauth2/start?rd=%2F")
        if "/login/oauth/grant" in html:
            champs = dict(re.findall(r'name="(_csrf|client_id|state|scope|nonce|redirect_uri|granted)" value="([^"]*)"', html))
            champs["granted"] = "true"
            page(f"{FORGE}/login/oauth/grant", champs)
        _, flux = page(f"https://alertes.{DOMAINE}/hibou-pr/json?poll=1&since=30m")
        vus = [json.loads(l).get("title", "") for l in flux.splitlines() if l.startswith("{")]
        trouve = any(f"#{pr['number']}" in t and "hibou-docs" in t for t in vus)
        resultat("ok" if trouve else "echec", "Notification « PR à relire » (ntfy)", f"{len(vus)} message(s) récents" if trouve else "absente du sujet hibou-pr")
        try:
            op.open(f"https://alertes.{DOMAINE}/hibou/json?poll=1", timeout=30).read()
            resultat("echec", "Alertes réservées aux administrateurs", "le sujet hibou est lisible par un compte doc/dev")
        except urllib.error.HTTPError as e:
            resultat("ok" if e.code == 403 else "echec", "Alertes réservées aux administrateurs", f"HTTP {e.code}")
except Saute as e:
    resultat("saute", "Chaîne de documentation", str(e))
except urllib.error.HTTPError as e:
    resultat("echec", "Chaîne de documentation", f"HTTP {e.code} {e.read()[:150].decode(errors='replace')}")
finally:
    try:
        if pr:
            forgejo("PATCH", f"/repos/hibou/hibou-docs/pulls/{pr['number']}", {"state": "closed"})
        forgejo("DELETE", f"/repos/hibou/hibou-docs/branches/{urllib.parse.quote(branche, safe='')}")
    except urllib.error.HTTPError:
        pass


# ─── Tests et relecture d'une pull request de code ─────────────────────────
def ci_relecture(depot):
    """Dépôt créé depuis modele-projet : une pull request avec un test en échec doit être signalée par le relecteur."""
    pr, t0 = None, time.time()
    try:
        forgejo("POST", f"/repos/hibou/{depot}/branches", {"new_branch_name": "essai-ci", "old_branch_name": "main"})
        test = "def test_echec_volontaire():\n    assert 1 + 1 == 3, 'échec voulu par hibou essai'\n"
        forgejo("POST", f"/repos/hibou/{depot}/contents/tests/test_echec.py", {"branch": "essai-ci", "message": "Test en échec (essai)",
                                                                             "content": base64.b64encode(test.encode()).decode()})
        pr = forgejo("POST", f"/repos/hibou/{depot}/pulls", {"head": "essai-ci", "base": "main", "title": "Essai : test en échec",
                                                            "body": "Ouverte et fermée par « hibou essai »."})
        avis = []
        while time.time() - t0 < 1500 and not avis:   # tests (runner hibou-ci), puis relecture par le modèle de dev
            time.sleep(15)
            avis = [a for a in forgejo("GET", f"/repos/hibou/{depot}/pulls/{pr['number']}/reviews") if a["user"]["login"] == "hibou-relecteur"]
        corps = (avis[0].get("body") or "") if avis else ""
        if not avis:
            resultat("echec", "Tests et relecture d’une pull request de code", "aucun avis de hibou-relecteur")
        elif "**Tests** : tests en échec" in corps:   # sous la ligne « **Risque … » depuis N818 (N944)
            resultat("ok", "Tests et relecture d’une pull request de code", f"test en échec signalé dans l’avis, {time.time() - t0:.0f} s")
        elif "**Tests**" in corps:
            resultat("echec", "Tests et relecture d’une pull request de code", next(l for l in corps.splitlines() if "**Tests**" in l)[:120])
        else:
            resultat("echec", "Tests et relecture d’une pull request de code", "avis sans le résultat des tests (runner hibou-ci ?)")
    finally:
        if pr:
            forgejo("PATCH", f"/repos/hibou/{depot}/pulls/{pr['number']}", {"state": "closed"})


# ─── Agent de code : un ticket traité de bout en bout ──────────────────────
def agent(url, depot):
    mdp = hashlib.sha256(f"opencode:{MDP}".encode()).hexdigest()[:48]   # mot de passe de l’instance, tiré de celui du compte (hibou essai)

    def oc(m, p, corps=None):
        r = urllib.request.Request(f"{url}/api{p}", method=m, data=json.dumps(corps).encode() if corps is not None else None,
                                   headers={"Content-Type": "application/json", "Authorization": "Basic " + base64.b64encode(f"opencode:{mdp}".encode()).decode()})
        with urllib.request.urlopen(r, timeout=60) as f:
            d = f.read()
            return json.loads(d).get("data") if d else None
    t0 = time.time()
    for _ in range(30):  # l’instance temporaire démarre
        try:
            oc("GET", "/info"); break
        except Exception:
            time.sleep(2)
    else:
        resultat("echec", "Agent de code", "l’instance OpenCode d’essai ne répond pas"); return
    # Session ouverte dans le dépôt cloné par « hibou essai » : chaque commande y démarre (N936).
    sid = oc("POST", "/session", {"title": "Essai Hibou", "location": {"directory": f"/workspace/{depot}"}})["id"]
    oc("POST", f"/session/{sid}/prompt", {"text":
        f"Dans le dépôt hibou/{depot} : regarde les tickets ouverts, traite le ticket n° 1, puis ouvre une pull request."})
    time.sleep(3)
    while time.time() - t0 < 1200:
        actives = oc("GET", "/session/active") or {}
        for s in {sid, *actives}:   # par session : /permission/request ne voit que le dossier par défaut
            for demande in oc("GET", f"/session/{s}/permission") or []:   # ce que la personne accepterait : une fois, rien de refusé d’office
                oc("POST", f"/session/{s}/permission/{demande['id']}/reply", {"decision": "once"})
        if sid not in actives:
            break
        time.sleep(3)
    prs = [p for p in forgejo("GET", f"/repos/hibou/{depot}/pulls?state=all") if p["head"]["ref"] != "essai-ci"]
    if not prs:
        # Ce que l’agent a dit en dernier (erreur du serveur de modèles, ou texte) : la raison, plutôt qu’un simple « n’a pas abouti ».
        fin = ""
        try:
            for m in oc("GET", f"/session/{sid}/message?order=desc&type=assistant") or []:   # OpenCode 2 : du plus récent au plus ancien
                fin = (m.get("error") or {}).get("message") or \
                    " ".join(x.get("text", "") for x in m.get("content") or [] if x.get("type") == "text")
                if fin:
                    break
        except Exception:  # noqa: BLE001
            pass
        resultat("attention", "Agent de code", f"pas de pull request après {time.time() - t0:.0f} s (le modèle n’a pas abouti"
                 + (f" : « {extrait(fin)} »)" if fin else ")")); return
    pr = prs[0]
    fichiers = forgejo("GET", f"/repos/hibou/{depot}/pulls/{pr['number']}/files")
    if not fichiers:   # diff de la pull request calculé après sa création : une seconde lecture avant de conclure
        time.sleep(10)
        fichiers = forgejo("GET", f"/repos/hibou/{depot}/pulls/{pr['number']}/files")
    lie = "#1" in (pr.get("body") or "")
    if not fichiers:
        commits = forgejo("GET", f"/repos/hibou/{depot}/pulls/{pr['number']}/commits") or []
        resultat("echec", "Agent de code", f"pull request vide (branche {pr['head']['ref']} → {pr['base']['ref']}, "
                 f"{len(commits)} commit(s) : {extrait(' / '.join((c.get('commit') or {}).get('message', '').split(chr(10))[0] for c in commits[:3]))})")
    else:
        resultat("ok" if lie else "attention", "Agent de code (ticket → pull request)",
                 f"{time.time() - t0:.0f} s, {len(fichiers)} fichier(s)" + (", ticket lié" if lie else ", ticket non lié"))


if AGENT and not SANS_DEV and not SANS_RELECTURE and not (present("ci") and present("relecteur")):
    resultat("saute", "Tests et relecture d’une pull request de code", "composants tests (CI) et relecture requis")
elif AGENT and not SANS_DEV and not SANS_RELECTURE:
    try:
        ci_relecture(AGENT[1])
    except Exception as e:  # noqa: BLE001
        resultat("echec", "Tests et relecture d’une pull request de code", f"{e.__class__.__name__}: {str(e)[:120]}")
if AGENT and not SANS_DEV:
    try:
        agent(*AGENT)
    except Exception as e:  # noqa: BLE001
        resultat("echec", "Agent de code", f"{e.__class__.__name__}: {str(e)[:120]}")
