"""Hibou : fabrique sur la forge les compléments de poste (0.28.0, #79 et #80), avec le domaine, la charte et le certificat du site.

  construire.py SORTIE DOMAINE VERSION CHARTE_CSS CERTIFICAT CLE_EDGE [OFFICE_JS]
  construire.py --autotest

SORTIE (accueil/integrations/) : page d'installation, panneau d'Office, extensions Edge (.crx signée), Firefox (.xpi) et LibreOffice (.oxt),
installateurs. CLE_EDGE : clé RSA de l'extension Edge, créée au premier passage puis gardée (son identifiant en dépend).
"""
import base64, hashlib, html, io, json, os, re, shutil, struct, subprocess, sys, tempfile, uuid, zipfile
import xml.dom.minidom as dom

ICI = os.path.dirname(os.path.abspath(__file__))
LOGO = ('<svg class="hb-logo" viewBox="0 0 120 120" aria-hidden="true" data-etat="veille"><g class="hb-logo__corps"><path class="hb-logo__tete" d="M18 34 L36 12 L52 30 H68 L84 12 L102 34 V74 A42 42 0 0 1 18 74 Z"/>'
        '<circle class="hb-logo__orbite" cx="44" cy="60" r="17"/><circle class="hb-logo__orbite" cx="76" cy="60" r="17"/><g class="hb-logo__regard"><circle class="hb-logo__iris" cx="44" cy="60" r="10"/>'
        '<circle class="hb-logo__iris" cx="76" cy="60" r="10"/><circle class="hb-logo__pupille" cx="44" cy="60" r="4.5"/><circle class="hb-logo__pupille" cx="76" cy="60" r="4.5"/></g>'
        '<path class="hb-logo__bec" d="M54 74 L66 74 L60 88 Z"/></g></svg>')


def lu(*c):
    with open(os.path.join(ICI, *c), encoding="utf-8") as f:
        return f.read()


def octets(*c):
    with open(os.path.join(ICI, *c), "rb") as f:
        return f.read()


def archive(fichiers):
    """ZIP reproductible (mêmes dates) à partir de {chemin: str ou octets}."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, c in sorted(fichiers.items()):
            z.writestr(zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), c, zipfile.ZIP_DEFLATED)
    return b.getvalue()


def openssl(*a, entree=None):
    return subprocess.run(["openssl", *a], input=entree, capture_output=True, check=True).stdout


def champ(n, b):
    """Champ protobuf de type octets."""
    def varint(x):
        o = b""
        while x > 127:
            o, x = o + bytes([x & 127 | 128]), x >> 7
        return o + bytes([x])
    return varint(n << 3 | 2) + varint(len(b)) + b


def crx(zip_, cle):
    """Paquet CRX3 : en-tête protobuf (clé publique, signature, identifiant), puis le ZIP."""
    pub = openssl("pkey", "-in", cle, "-pubout", "-outform", "DER")
    signe = champ(1, hashlib.sha256(pub).digest()[:16])
    sig = openssl("dgst", "-sha256", "-sign", cle, entree=b"CRX3 SignedData\0" + struct.pack("<I", len(signe)) + signe + zip_)
    tete = champ(2, champ(1, pub) + champ(2, sig)) + champ(10000, signe)
    return b"Cr24" + struct.pack("<II", 3, len(tete)) + tete + zip_


SANS_AGIR = "Sur ce serveur, Hibou répond à tes questions, mais son modèle est trop petit pour modifier un document ou agir dans une page."


def menus(actions, version):
    """Menu « Hibou » de Writer, de Calc et d'Impress."""
    o, n = [], 0
    logiciels = {"writer": ("com.sun.star.text.TextDocument", "Modifier le document…"), "calc": ("com.sun.star.sheet.SpreadsheetDocument", "Agir dans le classeur…"), "impress": ("com.sun.star.presentation.PresentationDocument", "Modifier la présentation…")}
    for ou, (contexte, agir) in logiciels.items():
        for a in [x for x in actions if ou in x["ou"]] + [{"id": "question", "libelle": "Poser une question…"}, {"id": "agir", "libelle": agir}, {"id": "consignes", "libelle": "Mes consignes…"}]:
            n += 1
            o.append(f'<node oor:name="M{n:02}" oor:op="replace"><prop oor:name="URL"><value>service:fr.hibou.Demander?{a["id"]}</value></prop>'
                     f'<prop oor:name="Title"><value>{html.escape(a["libelle"])}</value></prop><prop oor:name="Target"><value>_self</value></prop>'
                     f'<prop oor:name="Context"><value>{contexte}</value></prop></node>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<oor:component-data xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" oor:name="Addons" oor:package="org.openoffice.Office">'
            '<node oor:name="AddonUI"><node oor:name="OfficeMenuBar"><node oor:name="fr.hibou.menu" oor:op="replace"><prop oor:name="Title"><value>Hibou</value></prop>'
            f'<prop oor:name="Context"><value>{",".join(c for c, _ in logiciels.values())}</value></prop>'
            f'<node oor:name="Submenu">{"".join(o)}</node></node></node></node></oor:component-data>\n')


def construire(sortie, domaine, version, charte, certificat, cle, office=None):
    if not re.fullmatch(r"[a-z0-9.-]+", domaine) or not re.fullmatch(r"\d+(\.\d+){1,2}", version):
        raise SystemExit("Domaine ou version inattendus : compléments de poste non fabriqués.")
    if not os.path.exists(cle):
        openssl("genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", cle)
        os.chmod(cle, 0o600)
    pub = openssl("pkey", "-in", cle, "-pubout", "-outform", "DER")
    der = openssl("x509", "-in", certificat, "-outform", "DER")
    base = f"https://accueil.{domaine}/integrations"
    mots = {"DOMAINE": domaine, "VERSION": version, "LOGO": LOGO, "ID": str(uuid.uuid5(uuid.NAMESPACE_URL, base)),   # un identifiant Office par site
            "EDGE": "".join(chr(97 + int(c, 16)) for c in hashlib.sha256(pub).hexdigest()[:32]), "FIREFOX": f"hibou@{domaine}",
            "EMPREINTE": ":".join(re.findall("..", hashlib.sha256(der).hexdigest().upper())), "CA_DER": base64.b64encode(der).decode()}
    poser = lambda t: re.sub(r"@([A-Z_]+)@", lambda m: mots.get(m[1], m[0]), t)
    agir = json.loads(lu("agir.json"))
    del agir["systeme"]   # consigne du modèle hibou-agir, posée par le script hibou
    # Modèle mesuré insuffisant (mesurer.py) : Hibou répond, il n'agit pas, et le dit.
    sans = os.environ.get("HIBOU_SANS_AGIR") == "1"
    reglages = {"domaine": domaine, **json.loads(lu("actions.json")), "agir": None if sans else agir, "sans_agir": SANS_AGIR if sans else "", "vision": os.environ.get("HIBOU_SANS_VISION") != "1"}
    icones = {f"icones/{n}": octets("icones", n) for n in sorted(os.listdir(os.path.join(ICI, "icones")))}
    with open(charte, encoding="utf-8") as f:
        css = f.read()
    panneau = {"panneau.html": poser(lu("panneau", "panneau.html")), "panneau.css": lu("panneau", "panneau.css"), "panneau.js": lu("panneau", "panneau.js"), "gestes.js": lu("panneau", "gestes.js"), "agir.js": lu("panneau", "agir.js"),
               "client.js": lu("panneau", "client.js"), "config.js": f"window.HIBOU = {json.dumps(reglages, ensure_ascii=False)};\n", **icones}

    # Navigateurs : même code, un manifeste chacun.
    commun = json.loads(poser(lu("navigateur", "manifest.json")))
    ext = {**panneau, "charte.css": css, "hote.js": lu("navigateur", "hote.js"), "fond.js": lu("navigateur", "fond.js")}
    edge = {**commun, "key": base64.b64encode(pub).decode(), "minimum_chrome_version": "116", "background": {"service_worker": "fond.js"},
            "side_panel": {"default_path": "panneau.html"}, "permissions": [*commun["permissions"], "sidePanel", "debugger"], "update_url": f"{base}/navigateur/edge.xml"}
    firefox = {**commun, "background": {"scripts": ["fond.js"]}, "sidebar_action": {"default_title": "Hibou", "default_panel": "panneau.html", "default_icon": "icones/32.png", "open_at_install": False},
               "browser_specific_settings": {"gecko": {"id": mots["FIREFOX"], "strict_min_version": "128.0", "update_url": f"{base}/navigateur/firefox.json"}}}
    zip_edge = archive({**ext, "manifest.json": json.dumps(edge, ensure_ascii=False, indent=1)})

    # LibreOffice
    lo = {n: poser(lu("libreoffice", *n.split("/"))) for n in ("composant.py", "pythonpath/hibou_client.py", "pythonpath/hibou_gestes.py", "META-INF/manifest.xml", "description.xml")}
    lo.update({"Addons.xcu": menus(reglages["actions"], version), "config.json": json.dumps(reglages, ensure_ascii=False), "icones/48.png": icones["icones/48.png"]})

    accueil = poser(lu("index.html"))
    if sans:
        accueil = re.sub(r"<p class=\"note\" data-agir>.*</p>", lambda m: f"<p class=\"note\">{SANS_AGIR}</p>", accueil)
    f = {"index.html": accueil, "connecte.html": poser(lu("connecte.html")), "installer.ps1": poser(lu("installer.ps1")), "installer.sh": poser(lu("installer.sh")),
         "navigateur/hibou-edge.zip": zip_edge, "navigateur/hibou-edge.crx": crx(zip_edge, cle),
         "navigateur/hibou-firefox.xpi": archive({**ext, "manifest.json": json.dumps(firefox, ensure_ascii=False, indent=1)}),
         "navigateur/edge.xml": f'<?xml version="1.0" encoding="UTF-8"?>\n<gupdate xmlns="http://www.google.com/update2/response" protocol="2.0"><app appid="{mots["EDGE"]}"><updatecheck codebase="{base}/navigateur/hibou-edge.crx" version="{version}"/></app></gupdate>\n',
         "navigateur/firefox.json": json.dumps({"addons": {mots["FIREFOX"]: {"updates": [{"version": version, "update_link": f"{base}/navigateur/hibou-firefox.xpi"}]}}}),
         "libreoffice/hibou.oxt": archive(lo)}
    if office:   # Office.js absent du bundle : pas de panneau Word et Excel, l'installateur le voit
        f.update({f"bureautique/{n}": c for n, c in panneau.items()})
        f["bureautique/panneau.html"] = f["bureautique/panneau.html"].replace("</head>", '<script src="office/office.js"></script>\n</head>').replace('href="charte.css"', 'href="/charte.css"')
        f.update({"bureautique/hote.js": lu("bureautique", "hote.js"), "bureautique/manifest.xml": poser(lu("bureautique", "manifest.xml"))})

    neuf = sortie.rstrip("/") + ".n"
    shutil.rmtree(neuf, ignore_errors=True)
    for n, c in f.items():
        os.makedirs(os.path.dirname(os.path.join(neuf, n)), exist_ok=True)
        with open(os.path.join(neuf, n), "wb") as s:
            s.write(c.encode() if isinstance(c, str) else c)
    if office:
        shutil.copytree(office, os.path.join(neuf, "bureautique", "office"))
    subprocess.run(["chmod", "-R", "a+rX", neuf], check=True)
    shutil.rmtree(sortie, ignore_errors=True)
    os.rename(neuf, sortie)
    return mots, f


def autotest():
    """Tout se fabrique, rien n'est resté à remplacer, aucune couleur en dur, aucune adresse extérieure."""
    with tempfile.TemporaryDirectory() as d:
        c = lambda n: os.path.join(d, n)
        openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=essai", "-days", "2", "-keyout", c("k"), "-out", c("ca.crt"))
        open(c("charte.css"), "w").write(":root{}")
        os.mkdir(c("office")); open(c("office/office.js"), "w").close()
        a = (c("s"), "hibou.lan", "0.28.0", c("charte.css"), c("ca.crt"), c("edge.pem"), c("office"))
        mots, f = construire(*a)
        assert construire(*a)[0]["EDGE"] == mots["EDGE"] and re.fullmatch("[a-p]{32}", mots["EDGE"]), "identifiant Edge instable"
        os.environ["HIBOU_SANS_AGIR"] = "1"   # modèle trop petit : ni bascule, ni consignes, et une phrase qui le dit
        try:
            _, g = construire(*a)
        finally:
            del os.environ["HIBOU_SANS_AGIR"]
        assert SANS_AGIR in g["index.html"] and "coche « Agir »" not in g["index.html"] and "coche « Agir »" in f["index.html"]
        assert '"agir": null' in g["bureautique/config.js"] and SANS_AGIR in g["bureautique/config.js"] and SANS_AGIR not in f["bureautique/config.js"]
        tout = dict(f)
        for n in list(f):
            if n.endswith((".zip", ".xpi", ".oxt", ".crx")):
                with zipfile.ZipFile(io.BytesIO(f[n])) as z:   # un .crx se lit aussi comme un ZIP
                    assert z.testzip() is None, n
                    tout.update({f"{n}!{i}": z.read(i).decode() for i in z.namelist() if not i.endswith(".png")})
        for n, t in tout.items():
            if isinstance(t, bytes):
                continue
            assert not re.search(r"@[A-Z_]{2,}@", t), f"reste à remplacer dans {n}"
            assert not re.search(r"(?<![\w&?])#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b|\brgba?\(", t.replace(LOGO, "")), f"couleur en dur dans {n}"
            externes = {u for u in re.findall(r"https?://([\w.-]+)", t) if not u.endswith("hibou.lan") and u not in ("accueil.", "chat.")} - {"schemas.microsoft.com", "www.w3.org", "openoffice.org", "www.google.com"}   # espaces de noms XML
            assert not externes, f"adresse extérieure dans {n} : {externes}"
            if n.endswith((".xml", ".xcu")):
                dom.parseString(t)
            elif n.endswith(".json"):
                json.loads(t)
            elif n.endswith(".py"):
                compile(t, n, "exec")
        assert f["installer.ps1"].isascii(), "installer.ps1 : ASCII seulement (PowerShell 5)"

    # Texte posé dans un document : ni marques, ni sources, ni tableau en barres.
    sys.path.insert(0, os.path.join(ICI, "libreoffice", "pythonpath"))
    import hibou_client
    assert hibou_client.a_poser("# A [1] **b**\n\n| H | A |\n| --- | :-: |\n| 8 | R |\n\nfin\n\nSources : [x](https://a/b)") == "A b\n\nH\tA\n8\tR\n\nfin"

    # Hibou agit (0.31.0) : seules les actions permises passent ; mêmes cas pour Writer et Calc (Python), Office et les navigateurs (node).
    import hibou_gestes as g
    e = json.loads(lu("essais-agir.json"))
    for nom, plan, types, ecartes in e["document"]["cas"]:
        r = g.document(plan, e["document"]["lignes"], e["document"]["commentaires"], e["document"]["tableaux"])
        assert ([a["type"] for a in r[0]], r[1]) == (types, ecartes), (nom, r)
    for cellule, fin, contenu, bon in e["cellules"]:
        assert (len(g.cellules({"actions": [{"type": "ecrire", "cellule": cellule, "fin": fin, "contenu": contenu}]})[0]) == 1) is bon, (cellule, contenu)
    vu = lambda r: [r[0][0]["titre"], r[0][0].get("apres")] if r[0] else [None, None]
    for a, *attendu in e["classeur"]:
        assert vu(g.cellules({"actions": [a]}, ["Ventes", "Stock"], "Stock")) == attendu, (a, vu(g.cellules({"actions": [a]}, ["Ventes", "Stock"], "Stock")))
    for a, *attendu in e["diapos"]["cas"]:
        assert vu(g.diapos({"actions": [a]}, e["diapos"]["pages"])) == attendu, a
    for formule, attendue in e["formules"]:
        assert g.cellules({"actions": [{"type": "ecrire", "cellule": "A1", "contenu": formule}]})[0][0]["contenu"] == attendue, formule
    agir = json.loads(lu("agir.json"))
    permis = lambda k: {a["properties"]["type"]["const"] for a in agir[k]["schema"]["properties"]["actions"]["items"]["anyOf"]}
    assert permis("document") == {t for _, _, types, _ in e["document"]["cas"] for t in types}, "une action sur un document n'a pas d'essai"
    assert permis("cellules") == {a["type"] for a, titre, _ in e["classeur"] if titre}, "une action sur une feuille n'a pas d'essai"
    assert permis("diapos") == {a["type"] for a, titre, _ in e["diapos"]["cas"] if titre}, "une action sur une présentation n'a pas d'essai"
    if shutil.which("node"):
        subprocess.run(["node", os.path.join(ICI, "essais-agir.js")], check=True)
    subprocess.run([sys.executable, "-I", os.path.join(ICI, "mesurer.py"), "--autotest"], check=True, stdout=subprocess.DEVNULL)

    # Service des clés : une clé par personne, retirée avec elle.
    import sqlite3
    import cles
    with tempfile.TemporaryDirectory() as d:
        cles.WEBUI = os.path.join(d, "w.db")
        b = sqlite3.connect(cles.WEBUI)
        b.executescript("""CREATE TABLE "user" (id TEXT, email TEXT, created_at INT); CREATE TABLE api_key (id TEXT, user_id TEXT, key TEXT, created_at INT, updated_at INT);
                           INSERT INTO "user" VALUES ('1', 'Alice@hibou.lan', 2), ('2', 'bob@hibou.lan', 3), ('0', 'installation@hibou.lan', 1);
                           INSERT INTO api_key VALUES ('k', '0', 'sk-synchro', 1, 1);""")
        b.close()
        # Un jeton d'accès (« pat », « limite » sans droit de lire le compte) ne donne pas de clé, quelle que soit la façon de le présenter.
        alice = {"login": "Alice", "email": "alice@hibou.lan"}
        b64 = lambda t: "Basic " + base64.b64encode(t.encode()).decode()
        forge = {"Bearer a.b.c": alice, "Bearer pat": alice, "token pat": alice, "token limite": {}, "token a.b.c": alice, b64("alice:mdp"): alice, b64("alice:été"): alice,
                 **{b64(t): alice for t in ("alice:pat", "alice:limite", "alice:a.b.c", "pat:x-oauth-basic", "pat:")}}
        cles.compte = forge.get
        for a in ("Bearer a.b.c", b64("alice:mdp"), b64("alice:été")):
            assert cles.courriel(a) == "alice@hibou.lan", a
        for a in ("Bearer pat", "token pat", "token a.b.c", "Bearer x.y.z", "Basic ?", b64("alice:faux"), b64("alice:mdp\n"), *(b64(t) for t in ("alice:pat", "alice:limite", "alice:a.b.c", "pat:x-oauth-basic", "pat:"))):
            assert cles.courriel(a) is None, "jeton d'accès accepté : " + a
        qui = {"token a": "alice@hibou.lan", "token b": "bob@hibou.lan", "token c": "carole@hibou.lan", "token d": "dan@ailleurs.lan"}
        cles.courriel = qui.get
        cles.membres = lambda: {"alice@hibou.lan", "bob@hibou.lan", "carole@hibou.lan"}
        code, r = cles.reponse("token a")
        assert code == 200 and re.fullmatch(r"sk-[0-9a-f]{32}", r["cle"]) and cles.reponse("token a")[1] == r, (code, r)
        assert cles.reponse("token b")[1] != r
        assert [cles.reponse(x)[0] for x in (None, "token z", "token d", "token c")] == [401, 401, 403, 409]
        assert cles.purger(set()) == 0 and cles.purger({"bob@hibou.lan"}) == 1 and cles.purger({"bob@hibou.lan"}) == 0
        b = sqlite3.connect(cles.WEBUI)
        assert b.execute("SELECT count(*) FROM api_key WHERE key = 'sk-synchro'").fetchone() == (1,), "clé de la synchronisation retirée"
        b.close()
        neuve = cles.reponse("token a")[1]
        assert neuve != r, "la clé retirée ne doit pas revenir"


if __name__ == "__main__":
    sys.path.insert(0, ICI)
    if sys.argv[1:] == ["--autotest"]:
        autotest()
    elif len(sys.argv) in (7, 8):
        construire(*sys.argv[1:])
    else:
        raise SystemExit(__doc__)
