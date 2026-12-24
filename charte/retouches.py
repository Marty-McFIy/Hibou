"""Pose la charte dans les fichiers d'un outil qui n'accepte aucun thème : python3 retouches.py grafana|uptime-kuma <origine> <sortie>.

Lancé par « hibou » au déploiement, sans Internet : l'image de l'outil est copiée, seuls les fichiers écrits dans <sortie> y sont
remplacés. Un repère introuvable (nouvelle version) arrête tout, code 1 : l'outil garde alors son habillage d'origine.
"""
import base64, gzip, hashlib, json, pathlib, re, shutil, sys

CHARTE = pathlib.Path(__file__).resolve().parent
NUIT, BRUME = "nuit", "brume"

# Icônes de la charte, et noms Unicons qu'elles remplacent ; les autres gardent leur dessin, au trait lui aussi.
ICONES = {
    "accueil": "home-alt", "alerte": "bell exclamation-triangle", "bouclier": "shield", "chevron-bas": "angle-down", "chevron-droit": "angle-right", "code": "brackets-curly",
    "copier": "copy", "corbeille": "trash-alt", "disque": "database", "document": "file-alt", "dossier": "folder", "eclair": "bolt", "ecrire": "pen edit", "fermer": "times",
    "historique": "history", "info": "info-circle", "lune": "moon", "menu": "bars", "message": "comment-alt", "oeil": "eye", "personnes": "users-alt", "plus": "plus",
    "rafraichir": "sync", "recherche": "search", "reglages": "cog sliders-v-alt", "serveur": "server-network", "telecharger": "download-alt", "valider": "check", "verrou": "lock",
}


def une_fois(texte, motif, par, quoi):
    texte, n = re.subn(motif, par, texte)
    if n != 1:
        sys.exit(f"repère « {quoi} » trouvé {n} fois")
    return texte


def icone(nom):
    """Icône de la charte dont la couleur suit le texte ; les attributs vont sur un groupe, l'outil impose les siens à <svg>."""
    svg = (CHARTE / f"assets/Icones/{nom}.svg").read_text(encoding="utf-8")
    traits = re.search(r"<svg[^>]*>(.*)</svg>", svg, re.S)[1]
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" stroke-width="1.75" '
            f'stroke-linecap="round" stroke-linejoin="round">{traits}</g></svg>')


def teinter(texte, table):
    """Remplace les couleurs d'origine, transparence gardée (#rrggbb, #rgb, #rrggbbaa)."""
    def une(m):
        h = m[1].lower()
        return table[h] if h in table else table[h[:6]] + h[6:] if len(h) == 8 and h[:6] in table else m[0]
    return re.sub(r"#([0-9a-fA-F]{3,8})\b", une, texte)


def grafana(public, sortie):
    build, hors = public / "build", sortie / "build"
    (hors / "hibou").mkdir(parents=True)
    themes = {t: json.loads((CHARTE / f"grafana/{t}.json").read_text(encoding="utf-8")) for t in (NUIT, BRUME)}
    manifeste = (build / "assets-manifest.json").read_text(encoding="utf-8")
    entrees = json.loads(manifeste)["entrypoints"]

    def remplacer(chemin, contenu):
        # Les fichiers sont gardés un an par le navigateur et contrôlés par empreinte : nouveau contenu, nouveau nom.
        nonlocal manifeste
        nom, donnees = pathlib.Path(chemin).name, contenu.encode("utf-8")
        neuf = re.sub(r"\.[0-9a-f]{16}\.", f".{hashlib.sha256(donnees).hexdigest()[:16]}.", nom)
        ancienne = "sha384-" + base64.b64encode(hashlib.sha384((build / nom).read_bytes()).digest()).decode()
        if neuf == nom or ancienne not in manifeste:
            sys.exit(f"{nom} : empreinte absente du manifeste")
        (hors / neuf).write_bytes(donnees)
        manifeste = manifeste.replace(nom, neuf).replace(ancienne, "sha384-" + base64.b64encode(hashlib.sha384(donnees).digest()).decode())

    # Thèmes : là où Grafana fabrique « Dark » et « Light » (sans autre réglage que « mode »), les nôtres.
    repere = 'colors:{mode:"dark"}'
    trouves = [c for c in entrees["app"]["assets"]["js"] if repere in (build / pathlib.Path(c).name).read_text(encoding="utf-8")]
    if len(trouves) != 1:
        sys.exit(f"fichier des thèmes trouvé {len(trouves)} fois")
    js = (build / pathlib.Path(trouves[0]).name).read_text(encoding="utf-8")
    nuit, brume = (json.dumps(themes[t]["theme"], ensure_ascii=False) for t in (NUIT, BRUME))
    js = une_fois(js, r"(function \w+\((\w+)=\{\}\)\{)(?=let [^;]{0,80}\{name:\w+,colors:\w+=\{\},spacing:)",
                  lambda m: f'{m[1]}if(Object.keys({m[2]}.colors||{{}}).every(e=>"mode"===e)){m[2]}={m[2]}.colors?.mode==="light"?{brume}:{nuit};', "fabrique des thèmes")
    noms = {"orange": "primary.text", "orangeDark": "primary.text", "yellow": "primary.main", "variable": "primary.text", "blue95": "primary.text", "blue85": "primary.text",
            "blue80": "primary.text", "blue77": "primary.text", "purple": "tertiary.main", **{n: "error.main" for n in ("red", "red88", "redBase", "redShade")},
            **{n: "success.main" for n in ("greenBase", "greenShade")}}
    js = une_fois(js, r"(name:(\w+)\.name,palette:\{\.\.\.)(\w+),",
                  lambda m: f"{m[1]}({m[3]}={{...{m[3]}," + ",".join(f"{n}:{m[2]}.colors.{c}" for n, c in noms.items()) + "}),", "ancienne palette")
    js = une_fois(js, r'e\+"img/icons/":"public/build/img/icons/"', 'e+"img/icones-hibou/":"public/build/img/icones-hibou/"', "dossier des icônes")
    js = une_fois(js, r'static AppTitle="Grafana";static LoginTitle="[^"]*"', 'static AppTitle="Hibou · Supervision";static LoginTitle="Hibou · Supervision"', "titre")
    remplacer(trouves[0], js)

    # Feuilles : couleurs restées en dur, polices.
    polices = "".join(f'@font-face{{font-family:"{f}";src:url(hibou/{n}) format("woff2");font-weight:{p};font-display:swap}}' for f, n, p in (
        ("Fraunces", "Fraunces-variable.woff2", "500 600"), ("Inter", "Inter-variable.woff2", "100 900"), ("JetBrains Mono", "JetBrainsMono-500.woff2", "500")))
    for entree, theme in (("dark", NUIT), ("light", BRUME)):
        for feuille in entrees[entree]["assets"]["css"]:
            css = (build / pathlib.Path(feuille).name).read_text(encoding="utf-8")
            remplacer(feuille, polices + teinter(css, themes[theme]["css"]))
    for p in (CHARTE / "commun/fonts").glob("*.woff2"):
        shutil.copy(p, hors / "hibou")
    (hors / "assets-manifest.json").write_text(manifeste, encoding="utf-8")

    # Page d'attente : fond, texte et logo avant l'arrivée de l'interface.
    page = teinter((public / "views/index.html").read_text(encoding="utf-8"), themes[BRUME]["css"] | themes[NUIT]["css"])
    (sortie / "views").mkdir()
    (sortie / "views/index.html").write_text(page, encoding="utf-8")

    # Icônes : dossier à part, les anciennes sont gardées un an par le navigateur.
    shutil.copytree(build / "img/icons", hors / "img/icones-hibou")
    for nom, unicons in ICONES.items():
        for u in unicons.split():
            for d in ("unicons", "solid", "mono"):
                f = hors / f"img/icones-hibou/{d}/{u}.svg"
                if f.exists():
                    f.write_text(icone(nom), encoding="utf-8")

    # Logo et icônes d'onglet : le nom du logo porte une empreinte qui change à chaque version.
    logo = CHARTE / "commun/logos/icone-app.svg"
    logos = [p for p in (*build.glob("static/img/grafana_icon.*.svg"), *build.glob("img/grafana_icon.svg"))]
    if len(logos) < 2:
        sys.exit("logo introuvable")
    for p in logos + [*build.glob("static/img/grot-*.svg"), *build.glob("static/img/*login*.svg"), *build.glob("img/login_background_*.svg"), *build.glob("img/g8_login_*.svg")]:
        cible = hors / p.relative_to(build)
        cible.parent.mkdir(parents=True, exist_ok=True)
        if "login" in p.name:   # fond de la page de connexion : uni
            cible.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
        else:
            shutil.copy(logo, cible)
    shutil.copy(CHARTE / "open-webui/static/favicon.png", hors / "img/fav32.png")
    shutil.copy(CHARTE / "open-webui/static/apple-touch-icon.png", hors / "img/apple-touch-icon.png")


def uptime_kuma(dist, sortie):
    # Mêmes noms de fichiers : le navigateur les redemande à chaque visite. Kuma sert la copie .gz quand elle existe (jamais la .br : Caddyfile).
    (sortie / "assets").mkdir(parents=True)
    jetons = {t: json.loads((CHARTE / f"grafana/{t}.json").read_text(encoding="utf-8"))["theme"]["colors"]["background"]["canvas"] for t in (NUIT, BRUME)}

    def poser(chemin, texte):
        donnees = texte.encode("utf-8")
        (sortie / chemin).write_bytes(donnees)
        (sortie / f"{chemin}.gz").write_bytes(gzip.compress(donnees, mtime=0))

    # Courbe des temps de réponse, dessinée sur un canevas : couleurs lues dans la feuille de la charte, donc selon le thème.
    (courbe,), (appli,) = dist.glob("assets/PingChart-*.js"), dist.glob("assets/index-*.js")
    js = courbe.read_text(encoding="utf-8")
    couleurs = {"#5CDD8B": ("serie-1", ""), "#5CDD8B06": ("serie-1", "10"), "#4ABF74": ("serie-1", ""), "#4ABF7438": ("serie-1", "38"), "#21b55a": ("serie-2", ""), "#1E7A4214": ("serie-2", "14"),
                "#126331": ("texte-doux", ""), "#2F9C5914": ("texte-doux", "14"), "rgba(23,71,245,0.41)": ("serie-1", "69"), "rgba(23 ,71, 245, 0.41)": ("serie-1", "69"),
                "rgba(245, 182, 23, 0.41)": ("serie-3", "69"), "rgba(220, 53, 69, 0.41)": ("danger", "69")}
    for c, (jeton, voile) in couleurs.items():
        if f'"{c}"' not in js:
            sys.exit(f"courbe : couleur {c} introuvable")
        js = js.replace(f'"{c}"', f'hibou("{jeton}","{voile}")')
    selon = lambda clair, sombre, jeton: re.subn(rf'this\.\$root\.theme==="light"\?"{re.escape(clair)}":"{re.escape(sombre)}"', f'hibou("{jeton}")', js)
    for clair, sombre, jeton in (("rgba(0,0,0,0.1)", "rgba(255,255,255,0.1)", "filet"), ("rgba(12,12,18,1.0)", "rgba(220,220,220,1.0)", "texte"), ("rgba(212,232,222,1.0)", "rgba(32,42,38,1.0)", "surface-haute")):
        js, n = selon(clair, sombre, jeton)
        if not n:
            sys.exit(f"courbe : couleurs {clair} introuvables")
    js = une_fois(js, r'this\.color="#666"', 'this.color=hibou("texte-doux")', "couleur des graduations")
    poser(f"assets/{courbe.name}", js + '\nfunction hibou(n,a=""){return getComputedStyle(document.documentElement).getPropertyValue("--"+n).trim()+a}\n')

    js = appli.read_text(encoding="utf-8")
    # Le nom dans les bandeaux et à la connexion ; « À propos » et le pied des pages publiques gardent celui du logiciel.
    js = re.sub(r'(?<!"fs-4 fw-bold")(\},)"Uptime Kuma"(?=\)\],-1\)|,-1\))', r'\1"Hibou · État"', js)
    js = une_fois(js, r'("span",\w+,\w+\()\w+\.\$t\("Uptime Kuma"\)', r'\1"Hibou · État"', "nom dans le bandeau")
    js = une_fois(js, r'("content",)"#161B22"', rf'\1"{jetons[NUIT]}"', "bandeau du navigateur, sombre")
    js = une_fois(js, r'("content",)"#5cdd8b"', rf'\1"{jetons[BRUME]}"', "bandeau du navigateur, clair")
    poser(f"assets/{appli.name}", js)
    poser("index.html", une_fois((dist / "index.html").read_text(encoding="utf-8"), "<title>Uptime Kuma</title>", "<title>Hibou · État</title>", "titre de la page"))
    m = json.loads((dist / "manifest.json").read_text(encoding="utf-8"))
    m |= {"name": "Hibou · État", "short_name": "Hibou · État", "description": "Ce qui répond, ce qui ne répond plus.", "theme_color": jetons[NUIT], "background_color": jetons[NUIT]}
    poser("manifest.json", json.dumps(m, ensure_ascii=False))


if __name__ == "__main__":
    outil, origine, sortie = sys.argv[1:]
    {"grafana": grafana, "uptime-kuma": uptime_kuma}[outil](pathlib.Path(origine), pathlib.Path(sortie))
