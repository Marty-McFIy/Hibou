"""Génère tokens.css et les thèmes Hibou (Forgejo, Open WebUI, OpenCode, VSCodium, Mermaid, ntfy, Uptime Kuma) depuis tokens.json.

Tout est lu et écrit dans charte/, à côté de ce script, sauf le schéma d'architecture, écrit dans docs/images/ : python3 charte/generer-themes.py (demande cairosvg, pour les PNG).
"""
import io, json, re, pathlib, zipfile, cairosvg

ICI = pathlib.Path(__file__).resolve().parent

t = json.loads((ICI / "tokens.json").read_text(encoding="utf-8"))
brut = {x["name"]: x["value"] for x in t["color"]["tokens"]}

def val(nom, theme):
    v = brut[nom]
    v = v.get(theme, next(iter(v.values()))) if isinstance(v, dict) else v
    m = re.fullmatch(r"\{(.+)\}", v)
    return val(m.group(1), theme) if m else v.upper()

C = {th: {n: val(n, th) for n in brut} for th in ("nuit", "brume")}
O = {th: {x["name"]: (x["value"][th] if isinstance(x["value"], dict) else x["value"]) for x in t["shadow"]["tokens"]} for th in ("nuit", "brume")}

# Contrôle : texte 4,5:1 sur ses fonds, dans les deux thèmes.
def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
def melange(a, b, p):   # p % de a, le reste de b
    return "#" + "".join(f"{round((int(a[i:i + 2], 16) * p + int(b[i:i + 2], 16) * (100 - p)) / 100):02X}" for i in (1, 3, 5))
for th, c in C.items():
    for txt, fond in [("texte", "fond"), ("texte", "surface"), ("texte", "surface-haute"), ("texte", "fond-creux"), ("texte-doux", "fond"), ("texte-doux", "surface"),
                      ("texte-doux", "surface-haute"), ("texte-doux", "fond-creux"), ("accent-texte", "fond"), ("sur-accent", "accent")]:
        assert ratio(c[txt], c[fond]) >= 4.5, (th, txt, fond, ratio(c[txt], c[fond]))
    # Bords, icônes et marques de graphique : 3:1.
    for trait in ("filet-fort", "accent-fonce", "accent-texte", "succes", "danger", "serie-1", "serie-2", "serie-3"):
        for fond in ("fond", "surface", "surface-haute"):
            assert ratio(c[trait], c[fond]) >= 3, (th, trait, fond, ratio(c[trait], c[fond]))

POLICES = """@font-face { font-family: "Fraunces"; src: url("{p}/Fraunces-variable.woff2") format("woff2"); font-weight: 500 600; font-display: swap; }
@font-face { font-family: "Inter"; src: url("{p}/Inter-variable.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }
@font-face { font-family: "JetBrains Mono"; src: url("{p}/JetBrainsMono-500.woff2") format("woff2"); font-weight: 500; font-display: swap; }
"""
TEXTE = 'Inter, system-ui, sans-serif'
CODE = '"JetBrains Mono", ui-monospace, monospace'
TITRE = 'Fraunces, Georgia, serif'

def ecrire(chemin, contenu):
    p = ICI / chemin
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(contenu if isinstance(contenu, bytes) else contenu.encode("utf-8"))

def logo(nom):
    return (ICI / "assets/Logos" / f"hibou-{nom}").read_bytes()

def logos(dossier):
    for nom in ("favicon.svg", "symbole-sur-nuit.svg", "symbole-sur-brume.svg", "icone-app.svg"):
        ecrire(f"{dossier}/{nom}", logo(nom))

def polices(dossier):
    sources = {f.name: f.read_bytes() for f in (ICI / "fonts").glob("*.woff2")}
    for f in (ICI / dossier).glob("*.woff2"):
        if f.name not in sources:
            f.unlink()   # une police retirée de la charte ne reste pas dans les copies
    for nom, octets in sources.items():
        ecrire(f"{dossier}/{nom}", octets)

def png(nom, taille):
    return cairosvg.svg2png(bytestring=logo(nom), output_width=taille, output_height=taille)

# Icônes de la charte posées sur celles d'un outil, par feuille de style.
def tracer(formes):   # icône au trait, en masque : la couleur est celle du texte
    return ("url(\"data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='1.75' stroke-linecap='round' stroke-linejoin='round'>"
            + formes.replace('"', "'") + "</svg>\") center / contain no-repeat")
def dessin(nom):
    return re.search(r"<svg[^>]*>(.*)</svg>", (ICI / f"assets/Icones/{nom}.svg").read_text(encoding="utf-8"), re.S)[1].replace("></path>", "/>")
def icones(table, repere):   # {icône de la charte: les siennes} : le dessin d'origine s'efface sous le nôtre
    r = [f":is({', '.join(repere(x) for x in siennes)}) {{ background: currentColor; mask: {tracer(dessin(nom))}; }}" for nom, siennes in table.items()]
    tous = ", ".join(repere(x) for siennes in table.values() for x in siennes)
    return "\n".join(r + [f":is({tous}) > * {{ display: none; }}"]) + "\n"
def traces(table, repere):   # même table, mais repere désigne le tracé, pas le svg : on lui donne le nôtre
    # Jamais « svg:has(> path…) » : pendant qu'une réponse s'écrit, le navigateur la relit à chaque mot et le chat se fige (N308).
    def d(nom):
        ds = re.findall(r'<path d="([^"]+)"/>', dessin(nom))
        assert ds and all(x[0] == "M" for x in ds) and dessin(nom).count("<") == len(ds), nom   # mis bout à bout : chacun part d'un point absolu
        return " ".join(ds)
    tous = [repere(x) for siennes in table.values() for x in siennes]
    return "\n".join(["@supports (d: path('M0 0')) {   /* sinon : ses icônes d'origine */",
        ", ".join(tous) + " { fill: none; stroke: currentColor; stroke-width: 1.75; stroke-linecap: round; stroke-linejoin: round; }",
        ", ".join(f"{x} ~ {y}" for x in tous for y in ("path", "circle", "rect", "line")) + " { display: none; }"]
        + [", ".join(f"[viewBox='0 0 {n} {n}'] > {x}".replace("] > [id", "][id") for x in tous) + f" {{ transform: scale({n / 24:.4f}); }}" for n in (16, 20)]
        + [", ".join(repere(x) for x in siennes) + f" {{ d: path('{d(nom)}'); }}" for nom, siennes in table.items()] + ["}"]) + "\n"

# Une règle dont la fin commence par « :is( » est relue pour chaque élément de la page ; écrite en liste, le navigateur la range par
# classe ou par balise et ne la lit que là. Même effet, et un chat qui reste fluide pendant qu'une réponse s'écrit (N308).
def couper(s, sep):   # aux séparateurs hors parenthèses, crochets et guillemets
    morceaux, debut, prof, guil = [], 0, 0, None
    for i, x in enumerate(s):
        if i and s[i - 1] == "\\": continue
        if guil: guil = None if x == guil else guil
        elif x in sep and not prof: morceaux.append(s[debut:i]); debut = i + 1
        elif x in "\"'": guil = x
        elif x in "([": prof += 1
        elif x in ")]": prof -= 1
    return morceaux + [s[debut:]]
def aplatir(css):
    def liste(sel):
        fin = couper(sel, " >~+")[-1]
        if not fin.startswith(":is("): return [sel]
        dedans = couper(fin[4:], ")")[0]
        n = len(sel) - len(fin)
        return [x for a in couper(dedans, ",") for x in liste(sel[:n] + a.strip() + fin[4 + len(dedans) + 1:])]
    def regle(m):
        coms, sel = re.match(r"((?:\s|/\*(?:[^*]|\*(?!/))*\*/)*)(.*)", m[1], re.S).groups()
        return m[0] if sel.startswith("@") or ":is(" not in sel else coms + ", ".join(y for x in couper(sel, ",") for y in liste(x.strip())) + " {"
    return re.sub(r"((?:/\*(?:[^*]|\*(?!/))*\*/|[^{};/])+)\{", regle, css, flags=re.S)
assert aplatir("a:hover :is(.b, p:not(.c, .d)):focus {}") == "a:hover .b:focus, a:hover p:not(.c, .d):focus {}"
assert aplatir("/* a */ b { c: d } /* e, f */ :is(g, h) {}") == "/* a */ b { c: d } /* e, f */ g, h {}"

# ─── tokens.css ─────────────────────────────────────────────────────────────
def css(v):   # « {nom} » → var(--nom)
    return re.sub(r"\{(.+)\}", r"var(--\1)", v)

def par_theme(famille, th):
    return [f'  --{x["name"]}:{css(x["value"][th] if isinstance(x["value"], dict) else x["value"])};' for x in t[famille]["tokens"]]

ty = t["type"]
familles = [f"  --font-{k}:{v};" for k, v in ty["families"].items()]
unis = [f'  --{x["name"]}:{x["value"]};' for k, v in t.items() if k not in ("color", "shadow", "type") and isinstance(v, dict) for x in v["tokens"]]
styles = [f'.{s["name"]}{{font-family:var(--font-{g["family"]});font-size:{s["fontSize"]};line-height:{s["lineHeight"]};font-weight:{s["fontWeight"]};'
          + (f'letter-spacing:{s["letterSpacing"]}; text-transform:uppercase;' if "letterSpacing" in s else "") + "}"   # seules les étiquettes sont espacées, et en capitales
          for g in ty["groups"] for s in g["styles"]]
bloc = lambda th: "\n".join(par_theme("color", th) + par_theme("shadow", th))
ecrire("tokens.css", "\n".join(["/* Hibou — généré depuis tokens.json (ne pas modifier à la main) */",
    *(f'@font-face{{font-family:"{f["family"]}";src:url("{f["file"]}") format("woff2");font-weight:{f["weight"]};font-style:{f["style"]};font-display:swap}}' for f in ty["fonts"]),
    ':root,[data-theme="nuit"]{', bloc("nuit"), "}", '[data-theme="brume"]{', bloc("brume"), "}",
    ":root{", *unis, *familles, "}", *styles]) + "\n")

# ─── Forgejo ────────────────────────────────────────────────────────────────
FJ = "forgejo/public/assets"
# Forgejo tire son interface de deux gammes de gris (« steel » la nuit, « zinc » le jour) : les voici sur les jetons.
GRIS = {"nuit": ("steel", {"fond": "900 850 800", "surface": "750", "surface-haute": "700 650 600", "filet": "550", "filet-fort": "500 450 400",
                           "texte-doux": "350 300 250 200", "texte": "150 100"}),
        "brume": ("zinc", {"surface-haute": "50 150", "surface": "100", "filet": "200 250", "filet-fort": "300 350 400 450",
                           "texte-doux": "500 550 600 650", "texte": "700 750 800 850 900"})}
# Puis chaque variable « --color-… », par jeton. Ouvert ou réussi : succes ; fermé ou en échec : danger ; en cours : accent-texte ; fusionné ou en attente : neutre.
FORGE = {
    "fond": "body nav-bg secondary-nav-bg footer header-wrapper primary-contrast white",   # white : le texte posé sur une couleur
    "fond-creux": "input-background input-toggle-background markup-code-block markup-code-inline code-bg",
    "surface": "box-body box-header card secondary-bg warning-bg info-bg light markup-table-row diff-inactive diff-moved-row-bg",
    "surface-haute": "box-body-highlight menu nav-hover-bg hover active button reaction-bg indicator-offline-20 indicator-idle-20 indicator-active-20",
    "filet": "secondary light-border timeline expand-button info-border label-bg label-bg-alt label-hover-bg label-active-bg",
    "filet-fort": "secondary-dark-1 input-border warning-border",
    "texte": "text text-dark text-light input-text label-text selection-fg error-text success-text warning-text info-text",
    "texte-doux": "text-light-1 text-light-2 text-light-3 indicator-offline yellow-badge thin-blue",
    "accent": "accent",
    "accent-texte": "primary primary-dark-1 primary-dark-2 primary-dark-3 primary-dark-4 primary-light-1 primary-light-2 input-border-hover indicator-active highlight-fg",
    # primary-light-3 est le fond d'une sélection dans l'éditeur de fichiers, primary-light-6 celui d'un champ prérempli : jamais l'ambre plein.
    "accent-doux": "primary-light-3 primary-light-4 primary-light-5 primary-light-6 primary-light-7 primary-alpha-10 primary-alpha-20 small-accent selection-bg highlight-bg reaction-active-bg reaction-hover-bg yellow-badge-bg yellow-badge-hover-bg",
    "succes": "success-border green-badge indicator-idle",
    "succes-doux": "success-bg green-badge-bg green-badge-hover-bg diff-added-row-bg diff-added-row-border diff-added-word-bg",
    "danger": "error-border red-badge orange-badge thin-red-highlight",
    "danger-doux": "error-bg error-bg-active error-bg-hover red-badge-bg red-badge-hover-bg orange-badge-bg orange-badge-hover-bg diff-removed-row-bg "
                   "diff-removed-row-border diff-removed-word-bg"}
NUANCES = {"succes": "green teal olive", "danger": "red orange", "accent-texte": "blue", "texte-doux": "yellow violet purple pink brown gold grey"}
TOUJOURS_NUIT = {"fond-creux": "console-bg", "surface": "console-hover-bg", "surface-haute": "console-active-bg console-menu-bg tooltip-bg", "filet": "console-border",
                 "filet-fort": "console-menu-border", "texte": "console-fg tooltip-text", "texte-doux": "console-fg-subtle"}   # journaux et infobulles
# Coloration du code (classes de Chroma) : la même répartition que dans OpenCode et VSCodium.
CHROMA = {"texte-doux": "c c1 ch cm cp cpf cs go gu o p w", "accent-texte": "k kc kd kn kp kr kt ow nt", "succes": "s s1 s2 sa sb sc sd se sh si sr ss sx dl",
          "danger": "m mb mf mh mi mo il gr gt err", "texte": "bp n na nb nc nd ne nf ni nl nn no nv nx vc vg vi gd ge gh gi gp gs"}
# Éditeur de fichiers : CodeMirror nomme ses classes dans l'ordre où il les crée (relevé dans la 17.0.5) ; si l'ordre change, les
# rôles se décalent, mais toutes ces couleurs se lisent sur le fond.
CM = {"accent-texte": "p q 13", "texte": "r s t", "texte-doux": "v y", "succes": "w x", "danger": "u z"}
editeur_forge = lambda c: "\n".join(f".cm-editor :is({', '.join('.ͼ' + n for n in ns.split())}) {{ color: {c[j]}; }}" for j, ns in CM.items()) + f"""
.cm-editor .cm-content {{ caret-color: {c["texte"]}; }}
.cm-editor .cm-cursor {{ border-left-color: {c["texte"]}; }}
.cm-editor :is(.cm-activeLine, .cm-activeLineGutter) {{ background: {c["surface"]}80; }}
.cm-editor .cm-gutters {{ background: {c["fond-creux"]}; color: {c["texte-doux"]}; }}
.cm-editor .cm-selectionLayer .cm-selectionBackground {{ background: {c["accent-doux"]} !important; }}
.cm-editor :is(.cm-searchMatch, .cm-matchingBracket) {{ background: {c["accent-doux"]}; outline: 1px solid {c["filet-fort"]}; }}
.cm-editor .cm-searchMatch-selected {{ outline: 2px solid {c["accent-fonce"]}; }}
.cm-editor .cm-nonmatchingBracket {{ background: {c["danger-doux"]}; }}
.cm-editor :is(.cm-panels, .cm-tooltip) {{ background: {c["surface-haute"]}; color: {c["texte"]}; border-color: {c["filet"]}; }}
.cm-editor .cm-tooltip-autocomplete ul li[aria-selected] {{ background: {c["accent-doux"]}; color: {c["texte"]}; }}
.cm-editor .cm-foldPlaceholder {{ background: {c["surface-haute"]}; color: {c["texte"]}; border-color: {c["filet-fort"]}; }}"""
ICONES_FORGE = icones({
    "menu": ["three-bars"], "plus": ["plus"], "personnes": ["person", "people", "organization"], "info": ["info", "question"], "serveur": ["server"], "recherche": ["search"],
    "verrou": ["lock"], "oeil": ["eye"], "code": ["code"], "disque": ["database"], "historique": ["history"], "copier": ["copy"], "dossier": ["file-directory-fill", "file-directory"],
    "document": ["file"], "ecrire": ["pencil"], "telecharger": ["download"], "corbeille": ["trash"], "fermer": ["x"], "reglages": ["gear", "tools"], "valider": ["check"],
    "chevron-bas": ["triangle-down", "chevron-down"], "chevron-droit": ["chevron-right"], "alerte": ["alert"], "accueil": ["home"], "rafraichir": ["sync"],
    "message": ["comment", "comment-discussion"], "bouclier": ["shield"], "eclair": ["zap"]}, lambda n: f"svg.octicon-{n}")
def forgejo(th):
    c, o, base = C[th], O[th], "forgejo-dark" if th == "nuit" else "forgejo-light"
    par = lambda noms, jetons, suffixes=("",): {f"--color-{n}{s}": jetons[j] for j, ns in noms.items() for n in ns.split() for s in suffixes}
    gamme, crans = GRIS[th]
    v = {f"--{gamme}-{n}": c[j] for j, ns in crans.items() for n in ns.split()}
    v |= {f"--color-{n}-alpha-{p}": f"{c[j]}{round(p * 2.55):02X}" for n, j in (("primary", "accent-texte"), ("secondary", "filet")) for p in range(10, 100, 10)}
    v |= par(NUANCES, c, ("", "-light", "-dark-1", "-dark-2")) | {k.replace("-color-", "-color-thin-"): x for k, x in par(NUANCES, c).items()} | par(FORGE, c) | par(TOUJOURS_NUIT, C["nuit"])
    variables = "\n".join(f"  {k}: {x};" for k, x in v.items())
    pas = (("light-4", "fond", 45), ("light-2", "fond", 70), ("", "fond", 100), ("dark-2", "texte", 75), ("dark-4", "texte", 50))
    calendrier = " ".join(f"--color-primary{'-' * bool(n)}{n}: {melange(c['serie-1'], c[j], x)};" for n, j, x in pas)
    brume = "" if th == "nuit" else """img[src$="/logo.svg"] { content: url("../img/logo-brume.svg"); }
"""
    code = "\n".join(f".chroma :is({', '.join('.' + n for n in ns.split())}) {{ color: {c[j]}; }}" for j, ns in CHROMA.items())
    return f"""/* Hibou {th.capitalize()} — thème Forgejo généré depuis tokens.json. */
@import url("./theme-{base}.css");
{POLICES.replace("{p}", "../fonts")}
gitea-theme-meta-info {{ --theme-display-name: "Hibou {th.capitalize()}"; }}

:root {{
  --is-dark-theme: {"true" if th == "nuit" else "false"};
  --fonts-proportional: {TEXTE};
  --fonts-monospace: {CODE};
  --border-radius: 8px;
  --border-radius-medium: 14px;
{variables}
}}

/* Action principale : ambre et sur-accent, jamais de blanc sur l’ambre. */
.ui.primary.button, .ui.primary.buttons .button {{
  background: {c["accent"]}; color: {c["sur-accent"]};
  box-shadow: {o["relief-accent"]};
  transition: transform 160ms cubic-bezier(0.2, 0.8, 0.2, 1);
}}
.ui.primary.button:is(:hover, :focus, :active), .ui.primary.buttons .button:is(:hover, :focus, :active) {{ background: {c["accent"]}; color: {c["sur-accent"]}; }}
.ui.primary.button:hover {{ transform: translateY(-1px); }}
.ui.primary.button:active {{ transform: translateY(2px); box-shadow: {o["creux"]}; }}
.button.primary {{ --button-background: {c["accent"]}; --button-background-hover: {c["accent"]}; --button-border-color: {c["accent-fonce"]}; --button-color: {c["sur-accent"]}; }}
:is(#repo-clone-https, #repo-clone-ssh).primary {{ background: {c["accent-doux"]}; color: {c["texte"]}; box-shadow: none; transform: none; }}
#review-box .review-comments-counter {{ background: {c["sur-accent"]} !important; color: {c["accent"]}; }}
.ui.segment, .ui.attached.segment, .ui.card, .ui.cards > .card {{ box-shadow: none; }}
.ui.dropdown .menu, .ui.modal, .tippy-box {{ box-shadow: {o["relief-3"]}; }}
input, textarea, .ui.input input, .ui.form input, .ui.form textarea {{ box-shadow: {o["creux"]}; }}
:focus-visible {{ outline: none; box-shadow: {o["anneau-focus"]} !important; }}
/* Un lien de navigation garde la couleur du texte ; dans un texte, il est en accent et souligné. L’ambre va à l’action principale, à l’état actif et au focus. */
a {{ color: {c["texte"]}; }}
.text.primary {{ color: inherit !important; }}
:is(.markup, .comment-body, .ui.message) a:not(.ui) {{ color: {c["accent-texte"]}; text-decoration: underline; text-underline-offset: .2em; }}
/* Fraunces pour les vrais titres (22 px et plus) ; un en-tête de cadre reste en Inter. */
h1, h2, :is(h1, h2).ui.header, .markup :is(h1, h2) {{ font-family: {TITRE}; font-weight: 500; }}
/* Bouton coloré : encre « fond ». Danger : au trait, comme dans la charte. */
.ui:is(.green, .teal, .blue, .yellow, .purple).button:not(.basic) {{ color: {c["fond"]}; }}
.ui:is(.red, .orange).button:not(.basic) {{ background: transparent; color: {c["danger"]}; box-shadow: inset 0 0 0 1px {c["danger"]}; }}
.ui:is(.red, .orange).button:not(.basic):hover {{ background: {c["danger-doux"]}; color: {c["texte"]}; }}
:is(form input[type=checkbox]):checked::after {{ background: {c["sur-accent"]}; }}
:is(form, .markup) input[type=checkbox] {{ border-radius: 30%; }}   /* la proportion de hb-case ; 8 px en feraient un rond */
.svg:is(.octicon-file-directory-fill, .octicon-file-submodule) {{ color: {c["texte-doux"]} !important; }}
.CodeMirror-selected {{ background: {c["accent-doux"]} !important; }}
/* Calendrier d’activité : une donnée, donc serie-1, du plus pâle au plus fort. */
#user-heatmap {{ --color-secondary-alpha-60: {c["filet"]}; {calendrier} }}
.ui.toggle.checkbox input:not(:checked) ~ label::after {{ background: {c["texte-doux"]}; }}
.attention-warning {{ --attention-color: {c["danger"]}; }}
mark {{ background: {c["accent-doux"]}; color: {c["texte"]}; }}
/* Différences : un mot changé est souligné, le texte garde le contraste de sa ligne. */
.added-code {{ box-shadow: inset 0 -2px 0 {c["succes"]}; }}
.removed-code {{ box-shadow: inset 0 -2px 0 {c["danger"]}; }}
{code}
{editeur_forge(c)}
{ICONES_FORGE}.chroma .gi {{ background: {c["succes-doux"]}; }}
.chroma .gd {{ background: {c["danger-doux"]}; }}
{brume}.terminal, .job-step-container {{ background: {C["nuit"]["fond-creux"]}; color: {C["nuit"]["texte"]}; }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; animation: none !important; }} }}
"""

ecrire(f"{FJ}/css/theme-hibou-nuit.css", forgejo("nuit"))
ecrire(f"{FJ}/css/theme-hibou-brume.css", forgejo("brume"))
ecrire(f"{FJ}/css/theme-hibou-auto.css", """/* Hibou Auto — suit le réglage clair ou sombre du poste. */
@import url("./theme-hibou-nuit.css") (prefers-color-scheme: dark);
@import url("./theme-hibou-brume.css") (prefers-color-scheme: light);
gitea-theme-meta-info { --theme-display-name: "Hibou Auto"; }
""")
polices(f"{FJ}/fonts")
ecrire(f"{FJ}/img/logo.svg", logo("symbole-sur-nuit.svg"))
ecrire(f"{FJ}/img/logo-brume.svg", logo("symbole-sur-brume.svg"))
ecrire(f"{FJ}/img/favicon.svg", logo("favicon.svg"))
ecrire(f"{FJ}/img/logo.png", png("symbole-sur-nuit.svg", 512))
ecrire(f"{FJ}/img/favicon.png", png("favicon.svg", 180))
ecrire(f"{FJ}/img/apple-touch-icon.png", png("icone-app.svg", 180))
ecrire(f"{FJ}/img/avatar_default.png", png("icone-app.svg", 256))

# ─── Open WebUI ─────────────────────────────────────────────────────────────
# Jusqu'à la 0.13.4, l'interface se teinte par --color-gray-*, une gamme pour les deux thèmes. Depuis la 0.13.5, elle lit
# --app-base-0 (clair) à --app-base-1000 (foncé), une gamme par thème. On pose les deux : le bundle prend la dernière image.
n, b = C["nuit"], C["brume"]
gamme = {"50": b["surface-haute"], "100": b["surface"], "200": b["fond"], "300": b["fond-creux"], "400": b["filet"],
         "500": n["texte-doux"], "600": b["texte-doux"], "700": n["filet"], "800": n["surface-haute"], "850": n["surface"],
         "900": n["fond"], "950": n["fond"]}
echelles = {
    "brume": ("fond", "surface-haute", "surface-haute", "filet", "filet-fort", "texte-doux", "texte-doux", "texte-doux", "texte", "texte", "texte", "texte", "texte", "texte"),
    "nuit": ("texte", "texte", "texte", "texte", "texte", "texte-doux", "texte-doux", "texte-doux", "filet", "surface-haute", "surface", "fond", "fond", "fond-creux")}
crans = ("0", "50", "100", "200", "300", "400", "500", "600", "700", "800", "850", "900", "950", "1000")
echelle = lambda th: " ".join(f"--app-base-{k}: {C[th][j]};" for k, j in zip(crans, echelles[th], strict=True))
gris = "\n".join(f"  --color-gray-{k}: {v};" for k, v in gamme.items())
INVITE = ":is(#message-input-container, #chat-input-container:not(#message-input-container *))"   # 0.13.5, puis avant
BLOC = ".rounded-2xl.my-0\\.5.overflow-clip"   # bloc de code ; sans « :has », relu à chaque mot (N308)

# Teintes de Tailwind (états, étiquettes, bandeaux) : chaque famille prend un état de la charte. Pâles et foncées s'échangent d'un thème à l'autre.
FAMILLES = {"danger": ("red rose", "danger-doux"), "accent-texte": ("orange amber yellow", "accent-doux"), "succes": ("green emerald teal lime", "succes-doux"),
            "serie-1": ("blue sky cyan indigo", "surface-haute"), "texte-doux": ("purple violet pink fuchsia", "surface-haute")}
def teintes(th):
    c, vives = C[th], range(4, 11) if th == "brume" else range(7)
    return " ".join(f"--color-{f}-{k}: {c[j if i in vives else doux]};" for j, (fs, doux) in FAMILLES.items() for f in fs.split()
                    for i, k in enumerate((50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950)))
# Texte des réponses (Tailwind Typography) : la même valeur pour ses deux jeux, le thème est déjà choisi ici.
PROSE = {"texte": "body headings lead bold code kbd links pre-code", "texte-doux": "quotes counters captions bullets", "filet": "hr quote-borders th-borders td-borders kbd-shadows", "fond-creux": "pre-bg"}
prose = lambda th: " ".join(f"--tw-prose-{s}{k}: {C[th][j]};" for j, ks in PROSE.items() for k in ks.split() for s in ("", "invert-"))
# Coloration du code : CodeMirror numérote ses classes dans l'ordre de chargement (« one dark » en Nuit, sa palette par défaut en Brume).
CM_CHAT = {"nuit": {"accent-texte": "p", "texte": "q r t u 11", "danger": "s 12 14", "texte-doux": "v w", "succes": "13"},
           "brume": {"accent-texte": "b", "texte": "7 g h i j k l", "danger": "c d f n", "succes": "e", "texte-doux": "5 m"}}
HLJS = {"accent-texte": "keyword doctag template-tag template-variable selector-tag literal", "texte": "title attr attribute variable built_in symbol name subst section emphasis strong type operator property params",
        "danger": "number deletion", "succes": "string regexp addition", "texte-doux": "comment code formula quote meta bullet"}
# Ses icônes n'ont pas de nom : on les reconnaît au début de leur tracé.
ICONES_CHAT = traces({
    "ecrire": ["M14.3632 5.65156", "M16.862 4.487"], "recherche": ["M17 17L21 21", "m21 21-5.197"], "document": ["M4 19V5C4 3.89543 4.89543", "M19.5 14.25v-2.625"],
    "chevron-droit": ["M9 6L15 12L9 18", "m8.25 4.5 7.5 7.5"], "chevron-bas": ["m19.5 8.25-7.5", "M6 9L12 15L18 9"], "plus": ["M6 12H12M18 12", "M12 4.5v15m7.5", "M10.75 4.75a"],
    "message": ["M8 10L12 10L16"], "copier": ["M19.4 20H9.6C9", "M15.666 3.888A2.25"], "telecharger": ["M6 20L18 20", "M3 16.5v2.25A2.25"], "rafraichir": ["M21.1679 8C19", "M16.023 9.348"],
    "reglages": ["M10.5 6h9.75M10.5", "M12 15C13.6569 15 15"], "fermer": ["M6.75827 17.2426", "M6.28 5.22a.75.75 0 00", "M6 18 17.94 6", "M6 18 18 6M6"], "info": ["M12 11.5V16.5", "m11.25 11.25.041"],
    "verrou": ["M16 12H17.4C17"], "disque": ["M5 12V18C5 18", "M4 6V12C4 12"], "modele": ["M4 7.5C4 5.57"], "infra": ["M14 11.9976C14"], "corbeille": ["m14.74 9-.346", "M20 9L18.005"],
    "envoyer": ["M8 14a.75.75 0 0 1-.75-.75V4.56"], "arreter": ["M2.25 12c0-5.385"], "valider": ["m4.5 12.75 6 6", "M5 13L9 17L19 7", "m5 12 4.7 4.5"], "oeil": ["M8 9.5a1.5", "M2.036 12.322"],
    "dossier": ["M2.25 12.75V12"], "resumer": ["M10 6.5h10M10 12h10"], "code": ["M17.25 6.75 22.5"], "historique": ["M12 6v6h4.5", "M12 6L12 12L18 12"], "alerte": ["M12 9v3.75"]},
    lambda d: f'path[d^="{d}"]')

def owui(th):   # règles d'un thème, sélecteur préfixé par sa racine
    c, o, h = C[th], O[th], "html.dark" if th == "nuit" else "html:not(.dark)"
    return f"""
/* ── {th.capitalize()} ── */
{h} {{ {echelle(th)} }}
{h} {{ {teintes(th)} }}
{h} :is(.bg-red-500, .bg-sky-500, .bg-blue-500, .bg-blue-600).text-white {{ color: {c["fond"]}; }}
{h} :is(.text-\\[\\#4f6f93\\], .text-\\[\\#4f7a5a\\], .text-\\[\\#6e7781\\], .text-\\[\\#8b949e\\]) {{ color: {c["texte-doux"]}; }}   /* couleurs écrites en dur : rôles, états */
{h} :is(#auth-page, #auth-container) {{ background: {c["fond"]}; }}
{h} :is(.prose, .markdown-prose, .markdown-prose-sm, .markdown-prose-xs, .input-prose, .input-prose-sm) {{ {prose(th)} }}
{h}, {h} body {{ background: {c["fond"]}; color: {c["texte"]}; }}
/* Barre latérale à plat ; la conversation ouverte porte une tranche d’ambre de 2 px, le reste est en couleur de texte. */
{h} #sidebar {{ --app-base-50: {c["fond"]}; --app-base-950: {c["fond"]}; background: {c["fond"]} !important; color: {c["texte"]}; }}
{h} #sidebar > div {{ border-color: {c["filet"]} !important; }}
{h} #sidebar .selected {{ background: {c["surface-haute"]}; }}
{h} #sidebar .selected::before {{ background: {c["accent-texte"]}; }}
{h} #sidebar .bg-sky-500 {{ background: {c["texte"]}; }}
/* Un lien dans un texte, une source : ambre et souligné. Ailleurs, la couleur du texte. */
{h} :is(.markdown-prose, .markdown, .marked) a {{ color: {c["accent-texte"]}; }}
{h}::selection {{ background: {c["accent-doux"]}; color: {c["texte"]}; }}   /* sur la racine, d’où il s’hérite : posé partout, il fige le chat (N308) */
/* Invite posée ; son bord passe à l’ambre quand elle a le focus (Hibou écoute). */
{h} {INVITE} {{ background: {c["surface-haute"]} !important; border: 1px solid {c["filet-fort"]} !important; box-shadow: {o["relief-1"]} !important; }}
{h} {INVITE}:focus-within {{ border-color: {c["accent-fonce"]} !important; box-shadow: {o["relief-1"]}, {o["lueur"]} !important; }}
{h} #send-message-button:not(:disabled) {{ box-shadow: {o["relief-accent"]}; }}
{h} {INVITE} button:is(.dark\\:bg-base-0, .dark\\:bg-white):not(#send-message-button) {{ background: transparent; color: {c["texte-doux"]}; }}
/* Bulle de question, code et bandeau. Le code prend fond-creux : clair en Brume, sombre en Nuit. */
{h} .chat-user .rounded-3xl {{ background: {c["surface-haute"]}; }}
{h} {BLOC} {{ background: {c["fond-creux"]}; border-color: {c["filet"]}; color: {c["texte"]}; }}
{h} .cm-gutters {{ color: {c["texte-doux"]} !important; }}
{h} .cm-editor, {h} .cm-line {{ color: {c["texte"]}; }}
{h} .cm-editor :is(.cm-activeLine, .cm-activeLineGutter) {{ background: {c["surface"]}; }}
{h} .cm-editor .cm-selectionBackground {{ background: {c["accent-doux"]} !important; }}
{h} .cm-editor .cm-cursor {{ border-left-color: {c["accent-texte"]}; }}
{chr(10).join(f"{h} .cm-editor :is({', '.join('.ͼ' + n for n in ns.split())}) {{ color: {c[j]}; }}" for j, ns in CM_CHAT[th].items())}
{chr(10).join(f"{h} :is({', '.join('.hljs-' + n for n in ns.split())}) {{ color: {c[j]}; }}" for j, ns in HLJS.items())}
{h} .hljs-addition {{ background: {c["succes-doux"]}; }}
{h} .hljs-deletion {{ background: {c["danger-doux"]}; }}
{h} .codespan {{ background: {c["surface"]}; color: {c["texte"]}; }}
{h} [role="menu"] {{ background: {c["surface-haute"]}; border-color: {c["filet"]}; box-shadow: {o["relief-3"]}; }}
{h} .no-drag-region.backdrop-blur-xl {{ background: {c["surface"]}; color: {c["texte"]}; }}
/* Schémas Mermaid : Open WebUI impose le thème « dark » ou « default », on repeint le SVG. */
{h} svg[aria-roledescription] :is(.node, .actor-man) :is(rect, circle, ellipse, polygon, path), {h} svg[aria-roledescription] :is(rect.actor, .labelBox, .note, .entityBox, .stateGroup rect) {{ fill: {c["surface-haute"]} !important; stroke: {c["filet-fort"]} !important; }}
{h} svg[aria-roledescription] .cluster rect {{ fill: {c["surface"]} !important; stroke: {c["filet"]} !important; }}
{h} svg[aria-roledescription] :is(.flowchart-link, .messageLine0, .messageLine1, .actor-line, .loopLine, .relation, .transition, .relationshipLine) {{ stroke: {c["texte-doux"]} !important; }}
{h} svg[aria-roledescription] :is(.marker, .arrowheadPath, .arrowMarkerPath, marker path) {{ fill: {c["texte-doux"]} !important; stroke: {c["texte-doux"]} !important; }}
{h} svg[aria-roledescription] :is(text, tspan, .nodeLabel, .edgeLabel, .cluster-label, foreignObject span, foreignObject p) {{ fill: {c["texte"]} !important; color: {c["texte"]} !important; }}
{h} svg[aria-roledescription] :is(.edgeLabel, .edgeLabel p, .labelBkg) {{ background-color: {c["fond"]} !important; }}
{h} svg[aria-roledescription] .edgeLabel rect {{ fill: {c["fond"]} !important; }}
/* Focus clavier : anneau plein, 2 px décollés de 2 px. */
{h} :focus-visible {{ box-shadow: {o["anneau-focus"]} !important; }}
"""

ecrire("open-webui/custom.css", aplatir(f"""/* Hibou — Open WebUI, généré depuis tokens.json. Monté sur /app/build/static/custom.css (Open WebUI 0.13). */
{POLICES.replace("{p}", "/static/hibou")}
:root {{
{gris}
  /* Noir et blanc purs d’avant la 0.13.5 (calques, panneaux, écran de connexion). */
  --color-black: {n["fond"]};
  --color-white: {b["fond"]};
}}
html:not(.dark) {{ --color-gray-400: {b["texte-doux"]}; --color-gray-500: {b["texte-doux"]}; }}
html, body {{ font-family: {TEXTE}; }}
code, pre, kbd, .font-mono, .cm-scroller {{ font-family: {CODE} !important; }}
h1, h2, .text-2xl, .text-3xl {{ font-family: {TITRE}; font-weight: 500; }}
/* Fraunces pour les titres seulement : étiquettes, boutons et descriptions qu’ils contiennent restent en Inter. */
:is(h1, h2, .text-2xl, .text-3xl) :is(.text-xs, .text-sm, .text-base, p, button) {{ font-family: {TEXTE}; font-weight: 400; }}

/* Envoyer : l’action principale, le seul bouton d’ambre. */
#send-message-button:not(:disabled) {{ background: {n["accent"]} !important; color: {n["sur-accent"]} !important; }}
{INVITE} {{ border-radius: 22px !important; }}
/* Le champ lui-même est transparent : bord et focus sont portés par le conteneur, sinon double cadre. */
{INVITE} :is(#chat-input, textarea, .ProseMirror) {{ box-shadow: none !important; outline: none !important; background: transparent !important; }}
/* Page de connexion : une seule action principale. */
#auth-page form button[type="submit"], #auth-container form button[type="submit"] {{ background: {n["accent"]} !important; color: {n["sur-accent"]} !important; font-weight: 600; }}
{ICONES_CHAT}#sidebar .selected {{ position: relative; }}
#sidebar .selected::before {{ content: ""; position: absolute; inset: 6px auto 6px 0; width: 2px; }}
#sidebar-new-chat-button {{ white-space: nowrap; }}
#sidebar-new-chat-button:not(:hover) > :last-child {{ display: none; }}   /* l’aide au raccourci prend la place du libellé français */
#sidebar a[href^="/c/"] > div[aria-hidden="true"] {{ display: none; }}   /* l’heure : les groupes « Aujourd’hui », « Hier » suffisent, un lecteur d’écran la lit encore */
:is(.markdown-prose, .markdown, .marked) a {{ font-weight: inherit; text-decoration: underline; text-underline-offset: .2em; }}
/* Un seul fond pour l’en-tête, les numéros de ligne et le code. */
{BLOC} {{ border-radius: 8px; }}
{BLOC} :is(.bg-base-0, .bg-base-50, .bg-white, .bg-gray-50, pre, .hljs, .cm-editor, .cm-gutters, .cm-gutterElement, .cm-activeLine) {{ background: transparent !important; border-color: transparent !important; }}
.no-drag-region.backdrop-blur-xl [class*="uppercase"] {{ background: none; color: inherit; text-transform: none; font-weight: 600; }}
:focus-visible {{ outline: 2px solid transparent !important; }}
{owui("brume")}{owui("nuit")}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; animation: none !important; }} }}
"""))
polices("open-webui/hibou")
logos("open-webui/hibou")
for nom, svg, taille in [("favicon.png", "favicon.svg", 32), ("favicon-96x96.png", "favicon.svg", 96),
                         ("favicon-dark.png", "favicon.svg", 96), ("apple-touch-icon.png", "icone-app.svg", 180),
                         ("logo.png", "icone-app.svg", 512), ("splash.png", "symbole-sur-brume.svg", 512),
                         ("splash-dark.png", "symbole-sur-nuit.svg", 512)]:
    ecrire(f"open-webui/static/{nom}", png(svg, taille))
ecrire("open-webui/static/favicon.svg", logo("favicon.svg"))
# Panneau « Créations » (0.27.0) : jetons et composants de la charte dans un shadow DOM, où « :root » s’écrit « :host ». Les polices viennent de custom.css.
ecrire("open-webui/hibou/creations.css", "/* Hibou — panneau « Créations », généré : tokens.css et components/bundle.css. */\n"
       + re.sub(r"@font-face\{[^}]*\}\n", "", (ICI / "tokens.css").read_text(encoding="utf-8")).replace(":root", ":host")
       + (ICI / "components/bundle.css").read_text(encoding="utf-8"))

# ─── OpenCode ───────────────────────────────────────────────────────────────
# Le terminal reste nuit dans les deux thèmes : une seule valeur par clé.
p = C["nuit"]
cle = {
    "primary": p["accent"], "secondary": p["texte-doux"], "accent": p["accent"],
    "error": p["danger"], "warning": p["danger"], "success": p["succes"], "info": p["texte"],
    "text": p["texte"], "textMuted": p["texte-doux"],
    "background": p["fond"], "backgroundPanel": p["surface"], "backgroundElement": p["surface-haute"],
    "border": p["filet"], "borderActive": p["accent"], "borderSubtle": p["filet"],
    "diffAdded": p["succes"], "diffRemoved": p["danger"], "diffContext": p["texte-doux"], "diffHunkHeader": p["texte-doux"],
    "diffHighlightAdded": p["succes"], "diffHighlightRemoved": p["danger"],
    "diffAddedBg": p["succes-doux"], "diffRemovedBg": p["danger-doux"], "diffContextBg": p["fond"],
    "diffLineNumber": p["texte-doux"], "diffAddedLineNumberBg": p["succes-doux"], "diffRemovedLineNumberBg": p["danger-doux"],
    "markdownText": p["texte"], "markdownHeading": p["texte"], "markdownLink": p["accent"], "markdownLinkText": p["accent"],
    "markdownCode": p["succes"], "markdownBlockQuote": p["texte-doux"], "markdownEmph": p["texte"], "markdownStrong": p["texte"],
    "markdownHorizontalRule": p["filet"], "markdownListItem": p["texte-doux"], "markdownListEnumeration": p["texte-doux"],
    "markdownImage": p["texte"], "markdownImageText": p["texte-doux"], "markdownCodeBlock": p["texte"],
    "syntaxComment": p["texte-doux"], "syntaxKeyword": p["accent"], "syntaxFunction": p["texte"], "syntaxVariable": p["texte"],
    "syntaxString": p["succes"], "syntaxNumber": p["danger"], "syntaxType": p["texte"], "syntaxOperator": p["texte-doux"],
    "syntaxPunctuation": p["texte-doux"],
}
for nom, v in cle.items():
    assert re.fullmatch(r"#[0-9A-F]{6}", v), nom
ecrire("opencode/themes/hibou.json", json.dumps({"$schema": "https://opencode.ai/theme.json",
    "theme": {k: {"dark": v, "light": v} for k, v in cle.items()}}, indent=2, ensure_ascii=False) + "\n")

# Page web : OpenCode n'y accepte que ses propres thèmes. Caddy sert ce fichier à la place de son thème « ayu » (même format,
# desktop-theme.json) ; OpenCode en déduit les teintes qui ne sont pas données ici.
PAGE_WEB = {
    "overrides": {
        "texte": "text-base text-strong syntax-primitive syntax-variable syntax-property syntax-type syntax-object markdown-heading markdown-text markdown-strong markdown-emph markdown-code "
                 "markdown-image markdown-code-block",
        "texte-doux": "text-weak text-weaker syntax-comment syntax-operator syntax-punctuation markdown-block-quote markdown-list-item markdown-list-enumeration markdown-image-text",
        "accent-texte": "syntax-keyword markdown-link markdown-link-text", "succes": "syntax-string syntax-regexp", "danger": "syntax-constant",
        "fond-creux": "background-stronger", "filet": "markdown-horizontal-rule surface-disabled", "accent": "icon-strong-base", "sur-accent": "icon-invert-base",
        "surface": "surface-base surface-base-hover surface-base-active surface-raised-base-hover surface-raised-base-active"},
    "v2Overrides": {
        "fond": "v2-background-bg-deep v2-background-bg-base", "surface-haute": "v2-background-bg-layer-01 v2-background-bg-layer-02", "surface": "v2-background-bg-layer-03",
        "accent": "v2-background-bg-contrast v2-background-bg-accent", "sur-accent": "v2-text-text-contrast v2-icon-icon-contrast",
        "texte": "v2-text-text-base", "texte-doux": "v2-text-text-muted v2-text-text-faint v2-icon-icon-base v2-icon-icon-muted",
        "accent-texte": "v2-text-text-accent v2-text-text-accent-hover v2-icon-icon-accent", "filet": "v2-border-border-muted v2-border-border-base v2-background-bg-layer-04",
        "filet-fort": "v2-border-border-strong", "anneau": "v2-border-border-focus"}}
page_web = lambda c: {"palette": {"neutral": c["fond"], "ink": c["texte"], "primary": c["accent"], "accent": c["accent"], "interactive": c["accent"], "info": c["texte-doux"],
                                  "success": c["succes"], "warning": c["danger"], "error": c["danger"], "diffAdd": c["succes"], "diffDelete": c["danger"]},
                      **{bloc: {k: c[j] for j, cles in v.items() for k in cles.split()} for bloc, v in PAGE_WEB.items()}}
ecrire("opencode/page-web.js", "export default " + json.dumps({"name": "Hibou", "id": "ayu", "light": page_web(C["brume"]), "dark": page_web(C["nuit"])}, indent=1, ensure_ascii=False) + ";\n")

# ─── VSCodium ───────────────────────────────────────────────────────────────
# Une extension de thème (Hibou Nuit, Hibou Brume), posée avec l'éditeur, et les réglages qui la choisissent selon le poste.
EDITEUR = {
    "fond": "editor.background activityBar.background sideBar.background sideBarSectionHeader.background titleBar.activeBackground titleBar.inactiveBackground "
            "statusBar.background statusBar.noFolderBackground tab.activeBackground tab.inactiveBackground tab.border editorGroupHeader.tabsBackground panel.background "
            "activityBarBadge.foreground editorGutter.background breadcrumb.background tab.unfocusedActiveBackground "
            "tab.unfocusedInactiveBackground tab.hoverBackground tab.activeBorder statusBar.inactiveBackground",
    "texte": "foreground editor.foreground activityBar.foreground activityBarBadge.background sideBar.foreground sideBarTitle.foreground sideBarSectionHeader.foreground "
             "titleBar.activeForeground tab.activeForeground panelTitle.activeForeground list.activeSelectionForeground list.inactiveSelectionForeground list.hoverForeground "
             "input.foreground dropdown.foreground button.secondaryForeground badge.foreground quickInput.foreground menu.foreground menu.selectionForeground "
             "notifications.foreground editorLineNumber.activeForeground statusBar.debuggingForeground statusBarItem.remoteForeground "
             "gitDecoration.modifiedResourceForeground statusBarItem.prominentForeground statusBarItem.prominentHoverForeground commandCenter.foreground "
             "commandCenter.activeForeground editorWidget.foreground editorSuggestWidget.foreground editorSuggestWidget.selectedForeground quickInputList.focusForeground "
             "quickInputList.focusIconForeground banner.foreground textPreformat.foreground",
    "texte-doux": "descriptionForeground activityBar.inactiveForeground titleBar.inactiveForeground statusBar.foreground tab.inactiveForeground panelTitle.inactiveForeground "
                  "input.placeholderForeground editorLineNumber.foreground gitDecoration.ignoredResourceForeground editorGutter.modifiedBackground icon.foreground "
                  "breadcrumb.foreground banner.iconForeground notificationsInfoIcon.foreground editorBracketHighlight.foreground1 editorBracketHighlight.foreground2 "
                  "editorBracketHighlight.foreground3",
    "surface": "editor.lineHighlightBackground menu.selectionBackground textPreformat.background quickInputList.focusBackground editorSuggestWidget.selectedBackground",
    "surface-haute": "list.activeSelectionBackground list.inactiveSelectionBackground list.hoverBackground dropdown.background button.secondaryBackground badge.background "
                     "editorWidget.background quickInput.background menu.background notifications.background statusBar.debuggingBackground statusBarItem.remoteBackground "
                     "statusBarItem.prominentBackground statusBarItem.prominentHoverBackground editorSuggestWidget.background editorHoverWidget.background "
                     "dropdown.listBackground quickInputTitle.background notificationCenterHeader.background breadcrumbPicker.background banner.background",
    "fond-creux": "input.background commandCenter.background commandCenter.activeBackground",
    "filet": "activityBar.border sideBar.border sideBarSectionHeader.border titleBar.border statusBar.border editorGroupHeader.tabsBorder editorGroup.border panel.border "
             "editorWidget.border menu.border notifications.border editorIndentGuide.background1 widget.border editorSuggestWidget.border "
             "editorHoverWidget.border commandCenter.border",
    "filet-fort": "input.border dropdown.border editorIndentGuide.activeBackground1 commandCenter.activeBorder tree.indentGuidesStroke",
    "anneau": "focusBorder list.focusOutline activityBar.activeFocusBorder statusBar.focusBorder statusBarItem.focusBorder editorSuggestWidget.focusOutline",
    "accent": "button.background button.hoverBackground extensionButton.prominentBackground extensionButton.prominentHoverBackground progressBar.background",
    "accent-fonce": "button.border",
    "sur-accent": "button.foreground extensionButton.prominentForeground",
    "accent-texte": "activityBar.activeBorder tab.activeBorderTop panelTitle.activeBorder textLink.foreground textLink.activeForeground list.highlightForeground editorCursor.foreground "
                    "activityBarTop.activeBorder editorSuggestWidget.highlightForeground quickInputList.focusHighlightForeground notificationLink.foreground editorLink.activeForeground",
    "accent-doux": "editor.selectionBackground editor.findMatchBackground",
    "succes": "gitDecoration.addedResourceForeground gitDecoration.untrackedResourceForeground editorGutter.addedBackground",
    "danger": "errorForeground editorError.foreground gitDecoration.deletedResourceForeground editorGutter.deletedBackground "
              "editorBracketHighlight.unexpectedBracket.foreground"}
VOILES = "editor.findMatchHighlightBackground editor.rangeHighlightBackground editor.wordHighlightBackground editor.wordHighlightStrongBackground editor.wordHighlightTextBackground"
# Le terminal reste nuit dans les deux thèmes, comme partout dans Hibou ; ses 16 couleurs sont celles des états et des séries.
TERMINAL = {"fond": "background ansiBlack", "texte": "foreground ansiWhite ansiBrightWhite", "accent": "ansiYellow ansiBrightYellow", "accent-doux": "selectionBackground", "succes": "ansiGreen ansiBrightGreen",
            "danger": "ansiRed ansiBrightRed", "serie-1": "ansiBlue ansiBrightBlue", "serie-2": "ansiMagenta ansiBrightMagenta", "texte-doux": "ansiCyan ansiBrightCyan ansiBrightBlack"}
couleurs = lambda th: {**{k: C[th][j] for j, cles in EDITEUR.items() for k in cles.split()}, **{k: C[th]["accent-doux"] + "99" for k in VOILES.split()},   # voiles : l'éditeur les superpose
                       **{f"terminal.{k}": C["nuit"][j] for j, cles in TERMINAL.items() for k in cles.split()}, "terminalCursor.foreground": C["nuit"]["accent"],
                       **{f"scrollbarSlider.{k}ackground": C[th]["filet-fort"] + a for k, a in (("b", "66"), ("hoverB", "99"), ("activeB", "CC"))}}
# Icônes de fichiers : celles de la charte, par famille. Le dossier et le document servent de repli.
FICHIERS = {
    "code": "py js mjs cjs ts tsx jsx java kt go rs c h cpp hpp cs php rb lua swift scala html css scss vue svelte xml",
    "terminal": "sh bash zsh fish ps1 psm1 bat cmd", "reglages": "json jsonc yaml yml toml ini conf cfg env properties editorconfig", "resumer": "md markdown txt rst adoc log",
    "disque": "sql db sqlite sqlite3 parquet csv tsv", "infra": "tf tfvars hcl", "verrou": "pem key crt cer csr lock", "oeil": "png jpg jpeg gif svg webp ico pdf", "telecharger": "zip gz tgz tar 7z xz zst deb rpm vsix whl"}
NOMS = {"serveur": "dockerfile containerfile compose.yaml compose.yml docker-compose.yml docker-compose.yaml caddyfile", "code": "makefile justfile jenkinsfile", "verrou": "package-lock.json yarn.lock poetry.lock go.sum cargo.lock"}
def icone_fichier(nom, th):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{C[th]["texte-doux"]}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">{dessin(nom)}</svg>\n')
def table_icones(suffixe):
    d = lambda n: n + suffixe
    return {"file": d("document"), "folder": d("dossier"), "folderExpanded": d("dossier"), "rootFolder": d("dossier"), "rootFolderExpanded": d("dossier"),
            "fileExtensions": {e: d(n) for n, es in FICHIERS.items() for e in es.split()}, "fileNames": {e: d(n) for n, es in NOMS.items() for e in es.split()},
            # Pour les fichiers sans extension.
            "languageIds": {"shellscript": d("terminal"), "dockerfile": d("serveur"), "python": d("code"), "makefile": d("code")}}
dessins = sorted({"document", "dossier", *FICHIERS, *NOMS})
icones_fichiers = {"hidesExplorerArrows": False, "iconDefinitions": {n + s: {"iconPath": f"./icones/{n}{s}.svg"} for n in dessins for s in ("", "-brume")},
                   **table_icones(""), "light": table_icones("-brume")}
# Coloration du code : la même répartition que dans OpenCode ; le reste est en « texte ».
COLORATION = {
    "texte-doux": "comment punctuation.definition.comment keyword.operator punctuation markup.quote meta.separator",
    "accent-texte": "keyword storage constant.language constant.character.escape entity.name.tag markup.underline.link keyword.operator.new keyword.operator.expression "
                    "keyword.operator.logical.python keyword.control.anchor.regexp keyword.operator.quantifier.regexp",
    "succes": "string punctuation.definition.string markup.inline.raw markup.inserted",
    "danger": "constant.numeric keyword.other.unit constant.other.color markup.deleted invalid"}
code = lambda th: [{"scope": s.split(), "settings": {"foreground": C[th][j]}} for j, s in COLORATION.items()] + [
    {"scope": ["string.quoted meta.embedded", "string.template meta.embedded", "meta.template.expression"], "settings": {"foreground": C[th]["texte"]}},
    {"scope": ["markup.heading", "markup.bold"], "settings": {"fontStyle": "bold"}}, {"scope": "markup.italic", "settings": {"fontStyle": "italic"}}]
themes = {f"Hibou {th.capitalize()}": {"type": base, "semanticHighlighting": True, "colors": couleurs(th), "tokenColors": code(th)} for th, base in (("nuit", "dark"), ("brume", "light"))}
paquet = {"name": "theme-hibou", "publisher": "hibou", "displayName": "Hibou", "description": "Thèmes Nuit et Brume de Hibou", "version": f"{t['version']}.0.0",
          "engines": {"vscode": "^1.80.0"}, "categories": ["Themes"], "contributes": {"themes": [
              {"label": n, "uiTheme": "vs-dark" if t["type"] == "dark" else "vs", "path": f"./{n}.json"} for n, t in themes.items()],
              "iconThemes": [{"id": "hibou", "label": "Hibou", "path": "./icones.json"}]}}
tampon = io.BytesIO()
with zipfile.ZipFile(tampon, "w") as z:   # sans compression et à date fixe : le même fichier à chaque passage
    for f, contenu in {"package": paquet, "icones": icones_fichiers, **themes}.items():
        z.writestr(zipfile.ZipInfo(f"extension/{f}.json"), json.dumps(contenu, indent=1, ensure_ascii=False))
    for n in dessins:
        for s, th in (("", "nuit"), ("-brume", "brume")):
            z.writestr(zipfile.ZipInfo(f"extension/icones/{n}{s}.svg"), icone_fichier(n, th))
ecrire("vscodium/theme-hibou.vsix", tampon.getvalue())
ecrire("vscodium/reglages.json", json.dumps({
    "update.mode": "none", "extensions.autoCheckUpdates": False, "extensions.autoUpdate": False,
    "window.autoDetectColorScheme": True, "workbench.preferredDarkColorTheme": "Hibou Nuit", "workbench.preferredLightColorTheme": "Hibou Brume", "workbench.iconTheme": "hibou",
    "editor.fontFamily": "'JetBrains Mono', monospace"}, indent=2, ensure_ascii=False) + "\n")

# ─── Mermaid ────────────────────────────────────────────────────────────────
# Schémas rendus en image (site de documentation, exports Word, PDF et PowerPoint) : toujours posés sur un fond clair, donc Brume.
m = C["brume"]
ecrire("mermaid/hibou.json", json.dumps({"theme": "base", "themeVariables": {
    "fontFamily": TEXTE, "background": m["surface-haute"], "textColor": m["texte"], "titleColor": m["texte"], "lineColor": m["texte-doux"],
    "primaryColor": m["surface-haute"], "primaryTextColor": m["texte"], "primaryBorderColor": m["filet-fort"],
    "secondaryColor": m["surface"], "secondaryTextColor": m["texte"], "secondaryBorderColor": m["filet-fort"],
    "tertiaryColor": m["surface"], "tertiaryTextColor": m["texte"], "tertiaryBorderColor": m["filet"],
    "clusterBkg": m["surface"], "clusterBorder": m["filet"], "edgeLabelBackground": m["surface-haute"],
    "actorLineColor": m["filet-fort"], "signalColor": m["texte-doux"], "signalTextColor": m["texte"],
    "noteBkgColor": m["surface"], "noteBorderColor": m["filet-fort"], "noteTextColor": m["texte"],
    "activationBkgColor": m["fond-creux"], "activationBorderColor": m["filet-fort"],
    "pie1": m["serie-1"], "pie2": m["serie-2"], "pie3": m["serie-3"], "pie4": m["texte"], "pieStrokeColor": m["surface-haute"], "pieOuterStrokeColor": m["filet-fort"],
    "pieSectionTextColor": m["texte"]}}, indent=2, ensure_ascii=False) + "\n")

# ─── Commun : jetons CSS pour tout outil maison ─────────────────────────────
# Sans data-theme, la page suit le réglage clair ou sombre du poste. MkDocs Material pose data-md-color-scheme : slate est Nuit, default est Brume.
lignes = lambda th: "\n".join([f'  color-scheme: {"dark" if th == "nuit" else "light"};', *(f"  --{k}: {v};" for k, v in C[th].items()), *(f"  --{k}: {v};" for k, v in O[th].items())])
ecrire("commun/hibou-jetons.css", f"""/* Jetons Hibou, générés depuis tokens.json. data-theme="nuit" ou "brume" sur <html> ; sans rien, le réglage du poste. */
{POLICES.replace("{p}", "./fonts")}
:root {{
{chr(10).join(unis + familles)}
}}
:root, [data-theme="nuit"], [data-md-color-scheme="slate"] {{
{lignes("nuit")}
}}
@media (prefers-color-scheme: light) {{ :root:not([data-theme]) {{
{lignes("brume")}
}} }}
[data-theme="brume"], [data-md-color-scheme="default"], .md-typeset img[src$=".svg"] {{   /* un schéma exporté est dessiné pour un fond clair */
{lignes("brume")}
}}
{chr(10).join(styles)}
""")
polices("commun/fonts")
logos("commun/logos")

# ─── ntfy et Uptime Kuma ────────────────────────────────────────────────────
# Leur page charge cette feuille en dernier (page_erreur et Caddyfile du script hibou, qui pose polices et logos à côté) ; « :root:root:root » l'emporte sur leurs propres règles.
fleche = lambda th: ("url(\"data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16' fill='none' stroke='%23" + C[th]["texte-doux"][1:]
                     + "' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='m2 5 6 6 6-6'/></svg>\")")   # flèche d'une liste déroulante
def outil(titre, nuit, brume, regles):
    r = "\n".join(l if not l or l.startswith(("/*", "@")) else ":root:root:root " + l for l in regles.strip().splitlines())
    return f"""/* Hibou : {titre}, généré depuis tokens.json. */
{POLICES.replace("{p}", "fonts")}
:root {{
{chr(10).join(unis + familles)}
}}
{nuit[0]}{{
{lignes("nuit")}
  --logo: url("symbole-sur-nuit.svg");
  --fleche: {fleche("nuit")};
}}{nuit[1]}
{brume[0]}{{
{lignes("brume")}
  --logo: url("symbole-sur-brume.svg");
  --fleche: {fleche("brume")};
}}{brume[1]}
{r}
"""

# ntfy ne nomme pas ses icônes : on les reconnaît au début de leur tracé.
ICONES_NTFY = traces({
    "menu": ["M3 18h18v-2H3z"], "alerte": ["M12 5.99L19.53"], "fermer": ["M19 6.41"], "message": ["M20 2H4c-1.1"], "reglages": ["M19.14 12.94"], "document": ["M19 3H5c-1.1"],
    "envoyer": ["M2.01 21"], "plus": ["M19 13h-6v6"], "ecrire": ["M3 17.25V21"], "chevron-bas": ["M7.41 15.41", "M7 10l5 5 5-5z"], "valider": ["M9 16.17"], "corbeille": ["M6 19c0 1.1"],
    "oeil": ["M12 4.5C7 4.5"], "copier": ["M16 1H4c-1.1"]}, lambda d: f'path[d^="{d}"]')
chevrons = lambda *y: tracer("".join(f'<path d="M6 {a}l6 {b} 6 {-b}"/>' for a, b in y))
ecrire("outils/ntfy.css", outil("ntfy 2.38", (":root ", ""), ("@media (prefers-color-scheme: light) { :root ", " }"), """
:is(body, main, #splash) { background: var(--fond); color: var(--texte); }
:is(body, button, input, textarea, .MuiTypography-root, .MuiButtonBase-root, .MuiInputBase-root, .MuiFormLabel-root, .MuiListSubheader-root, .MuiTooltip-tooltip) { font-family: var(--font-texte); }
:is(code, pre) { font-family: var(--font-code); }
:is(.MuiTypography-h5, .MuiTypography-h6, .MuiDialogTitle-root) { font-family: var(--font-titre); font-weight: 500; }
:is(.MuiTypography-root, .MuiInputBase-root, .MuiSelect-select, .MuiSelect-select span, .MuiSvgIcon-root, .MuiTableCell-root) { color: inherit; }
a { color: var(--accent-texte); text-decoration: underline; }
/* Bandeau et barre latérale à plat, séparés par un filet. */
.MuiPaper-root { background: var(--surface); color: var(--texte); box-shadow: none; }
.MuiAppBar-root { background: var(--surface); color: var(--texte); box-shadow: none; border-bottom: 1px solid var(--filet); }
.MuiToolbar-root { background: none; }
:is(.MuiAppBar-root, #splash, .MuiTypography-h5) img { content: var(--logo); border-radius: 0; }
.MuiTypography-h5 img { width: 48px; height: 48px; }   /* page sans abonnement : le symbole, pas un carré */
.MuiDrawer-paper { background: var(--fond); color: var(--texte); border-color: var(--filet); }
.MuiListSubheader-root { background: none; color: var(--texte-doux); }
.MuiDivider-root { border-color: var(--filet); }
.MuiListItemButton-root:hover { background: var(--surface); }
.MuiListItemButton-root.Mui-selected { background: var(--surface-haute); box-shadow: inset 2px 0 var(--accent-texte); }
/* Cartes à plat ; fenêtres et menus en relief. */
.MuiCard-root { background: var(--surface); color: var(--texte); border: 1px solid var(--filet); box-shadow: none; }
:is(.MuiDialog-paper, .MuiMenu-paper, .MuiPopover-paper, .MuiSnackbarContent-root) { background: var(--surface-haute); color: var(--texte); border: 1px solid var(--filet); box-shadow: var(--relief-3); }
.MuiDialogContentText-root, :root:root:root .MuiFormHelperText-root, :root:root:root .MuiFormLabel-root, :root:root:root .MuiInputBase-input::placeholder { color: var(--texte-doux); opacity: 1; }
:is(.MuiInput-root, .MuiFilledInput-root)::before { border-bottom-color: var(--filet-fort); }
:is(.MuiInput-root, .MuiFilledInput-root)::after { border-bottom-color: var(--accent-fonce); }
.MuiOutlinedInput-notchedOutline { border-color: var(--filet-fort); }
.MuiOutlinedInput-root.Mui-focused .MuiOutlinedInput-notchedOutline { border-color: var(--accent-fonce); }
/* Actions d'une notification : neutres. */
.MuiButton-root { color: var(--texte); text-transform: none; letter-spacing: 0; font-weight: 600; }
.MuiButton-root:hover { background: var(--surface-haute); }
.MuiButton-root.Mui-disabled { color: var(--texte-doux); }
.MuiButton-contained:not(.Mui-disabled) { background: var(--accent); color: var(--sur-accent); box-shadow: var(--relief-accent); }
.MuiButton-outlined { border-color: var(--filet-fort); }
.MuiBadge-badge { background: var(--texte); color: var(--fond); }
.MuiAlert-root { background: var(--surface-haute); color: var(--texte); border-radius: 0; }
.MuiAlert-icon { color: var(--texte-doux); }
:is(.MuiAlert-colorError .MuiAlert-icon, .Mui-error) { color: var(--danger); }
:is(.MuiSwitch-switchBase, .MuiCheckbox-root, .MuiRadio-root).Mui-checked { color: var(--accent); }
.MuiSwitch-switchBase.Mui-checked + .MuiSwitch-track { background: var(--accent-fonce); }
.MuiCircularProgress-root { color: var(--texte-doux); }
.MuiTableCell-root { border-color: var(--filet); }
.MuiMenuItem-root:hover, :root:root:root .MuiMenuItem-root.Mui-selected { background: var(--surface); }
::selection { background: var(--accent-doux); color: var(--texte); }
.Mui-focusVisible, :root:root:root :is(a, button, [role="button"]):focus-visible { outline: 2px solid transparent; box-shadow: var(--anneau-focus); }
/* Icônes de la charte. Priorité : chevrons vers le haut en danger, vers le bas en neutre. */
path[d^="M7.41 15.41"] { rotate: 180deg; transform-origin: 12px 12px; }
img[src^="data:image/svg"]:not([alt*="ogo"]) { content: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'/>"); width: 20px; height: 20px; background: var(--texte-doux); }
img[src*="c60000"] { background: var(--danger); }
""" + "\n".join(f'img[src^="data:image/svg"][alt$="{p}"] {{ mask: {chevrons(*y)}; }}' for p, y in {5: ((10, -5), (15, -5), (20, -5)), 4: ((12, -5), (18, -5)), 2: ((6, 5), (12, 5)), 1: ((4, 5), (9, 5), (14, 5))}.items())
+ "\n" + ICONES_NTFY))

ecrire("outils/uptime-kuma.css", outil("Uptime Kuma 2", (":root:has(body.dark) ", ""), (":root:not(:has(body.dark)) ", ""), """
/* Relevés dessinés sur un canevas : lit ces variables. */
{ --bs-primary: var(--succes); --bs-danger: var(--danger); --bs-warning: var(--serie-3); --maintenance: var(--serie-1); }
:is(.wrap, .hp-bar-big) { --beat-empty-color: var(--filet-fort); }
:is(body, #app, .dark, .light) { background: var(--fond); color: var(--texte); font-family: var(--font-texte); }
:is(h1, h2, h3, h4, h5, header .title) { font-family: var(--font-titre); font-weight: 500; }
:is(code, pre, .code-editor, .css-editor) { font-family: var(--font-code); }
:is(a:not(.btn), header .title, .nav-link, .table, .list-group-item, .form-label, .page-link) { color: var(--texte); }
:is(.url a, .form-text a, p a, .go-back) { color: var(--accent-texte) !important; }
:is(.form-text, .text-muted, .word, .timespan, .monitor-id, .text-secondary, .frontend-version, .shadow-box p.col-4) { color: var(--texte-doux) !important; }
code { color: var(--texte); }
/* Bandeau à plat ; la page ouverte porte une tranche d'ambre. */
header { background: var(--surface); border-bottom: 1px solid var(--filet) !important; }
header object { display: none; }
header .title::before { content: ""; display: inline-block; width: 32px; height: 32px; margin: 0 12px; background: var(--logo) center / contain no-repeat; vertical-align: middle; }
img[src$="/icon.svg"] { content: var(--logo); }
object[data$="/icon.svg"] { box-sizing: border-box; padding-left: 64px; background: var(--logo) center / contain no-repeat; }
.nav-link:is(:hover, .dropdown-profile-pic *) { background: var(--surface-haute); color: var(--texte); }
.nav-link.active { background: var(--surface-haute); color: var(--texte); box-shadow: inset 0 -2px var(--accent-texte); }
.bottom-nav { background: var(--surface); border-top: 1px solid var(--filet); }
.bottom-nav a.active { color: var(--texte); }
.profile-pic { background: var(--texte) !important; color: var(--fond) !important; }
/* Cartes à plat ; menus et fenêtres en relief. */
:is(.shadow-box:not(.alert), .list-group-item, .sidebar) { background: var(--surface); border: 1px solid var(--filet); box-shadow: none; }
.shadow-box .shadow-box { background: none; border-color: transparent; }
:is(.list-header, .settings-content-header) { background: var(--surface) !important; border-bottom: 1px solid var(--filet) !important; }
:is(.item, .menu-item, .tags-list-row, .tag-monitors-list-row):hover { background: var(--surface-haute) !important; }
:is(.monitor-list .item.active, .active > .menu-item, .menu-item.active) { background: var(--surface-haute) !important; border-color: transparent !important; box-shadow: inset 2px 0 var(--accent-texte); }
:is(.dropdown-menu, .filter-dropdown-menu, .modal-content, .multiselect__content-wrapper, .tooltip-content) { background: var(--surface-haute) !important; color: var(--texte); border-color: var(--filet); box-shadow: var(--relief-3); }
:is(.modal-header, .modal-footer, hr, td, th, tr) { border-color: var(--filet) !important; }
:is(hr, .dropdown-divider) { background-color: var(--filet); opacity: 1; }
.dropdown-item { color: var(--texte); }
:is(.dropdown-item:hover, .dropdown-item:focus, .dropdown-item.active, .multiselect__option--highlight, .multiselect__option--selected) { background: var(--surface) !important; color: var(--texte) !important; }
.multiselect__option--highlight::after { background: none !important; color: var(--texte-doux) !important; }
.multiselect__tag { background: var(--surface-haute) !important; color: var(--texte); }
.fixed-bottom-bar { background: var(--surface); border-top: 1px solid var(--filet); }
/* Champs enfoncés. */
:is(.form-control, .form-select, .form-check-input, .multiselect__tags, .multiselect__input, .multiselect__single, .input-group-text, .code-editor, .css-editor) { background-color: var(--fond-creux); color: var(--texte); border-color: var(--filet-fort); }
:is(.multiselect__input, .multiselect__single) { border-color: transparent; }
:not(.form-floating) > .form-control::placeholder { color: var(--texte-doux); opacity: 1; }
.form-select { background-image: var(--fleche); }
:is(.form-control, .form-select, .form-check-input):focus { border-color: var(--accent-fonce); box-shadow: var(--anneau-focus); }
.form-check-input:checked { background-color: var(--accent-fonce); border-color: var(--accent-fonce); }
/* Ambre : l'action principale de l'écran seulement (ajouter une sonde, sinon enregistrer) ; les autres boutons sont neutres. */
:is(.btn-primary, .btn-normal, .btn-dark, .btn-info, .btn-secondary, .btn-success, .btn-light, .btn-warning, .btn-outline-primary, .btn-outline-normal, .btn-outline-secondary, .btn-outline-warning, .btn-outline-danger, .btn-danger, .filter-dropdown-status) { background: var(--surface-haute); color: var(--texte); border: 1px solid var(--filet-fort); }
:is(.btn-danger, .btn-outline-danger, .text-danger) { color: var(--danger) !important; }
:is(.btn-primary, .btn-normal, .btn-danger, .btn-outline-normal, .filter-dropdown-status, .btn-outline-primary, .btn-outline-danger, .btn-light):is(:hover, .active) { background: var(--surface); }
.btn-check:checked + .btn { background: var(--surface); color: var(--texte); border-color: var(--accent-fonce); box-shadow: inset 0 -2px var(--accent-texte); }
:is([type="submit"], .fixed-bottom-bar .btn, .modal-footer .btn:last-child).btn-primary, :root:not(:has([type="submit"].btn-primary, .fixed-bottom-bar .btn-primary)) .btn-primary[href="/add"] { background: var(--accent); border-color: var(--accent-fonce); color: var(--sur-accent); }
.btn-group .btn { border-color: var(--filet); }
:is(.btn, a, .nav-link):focus-visible { outline: 2px solid transparent; box-shadow: var(--anneau-focus); }
/* États : pastille pleine, toujours avec un mot ou un pourcentage. */
.badge { color: var(--fond) !important; }
.badge.status-pill:is(.running, .paused), .badge.simple-status { background: none !important; color: var(--texte) !important; border-color: var(--filet-fort); }
.badge.bg-primary { background: var(--succes) !important; }
.badge.bg-danger { background: var(--danger) !important; }
.badge.bg-warning { background: var(--serie-3) !important; }
.badge.bg-maintenance { background: var(--serie-1) !important; }
.badge.bg-secondary { background: var(--texte-doux) !important; }
.num { color: var(--texte); }
:is(.text-primary, .status-up, .overall-status .ok, .link-active) { color: var(--succes) !important; }
:is(.status-down, .overall-status .danger, .remove) { color: var(--danger) !important; }
:is(.text-warning, .status-pending, .overall-status .warning) { color: var(--serie-3) !important; }
:is(.status-maintenance, .text-maintenance) { color: var(--serie-1) !important; }
.alert { background: var(--surface-haute) !important; color: var(--texte) !important; border-color: var(--filet-fort); }
.Vue-Toastification__toast { background: var(--surface-haute); color: var(--texte); border: 1px solid var(--filet-fort); box-shadow: var(--relief-3); font-family: var(--font-texte); }
.Vue-Toastification__toast--error { border-color: var(--danger); }
.Vue-Toastification__toast--success { border-color: var(--succes); }
.lost-connection { background: var(--danger) !important; color: var(--fond) !important; }
.lost-connection a { color: var(--fond) !important; }
.btn-period-toggle { color: var(--texte) !important; }
object { color-scheme: light; }
.spinner { color: var(--texte-doux); }
:is(h5.settings-subheading, h5)::after { border-color: var(--filet) !important; }
::-webkit-scrollbar-thumb { background: var(--filet-fort); }
::selection { background: var(--accent-doux); color: var(--texte); }
/* Formes : boutons, champs et cartes de la charte, au lieu des pilules. */
:is(.btn, .form-control, .form-select, .multiselect__tags, .input-group-text, .nav-link, .alert) { border-radius: var(--rayon-md) !important; }
.btn-group > .btn:not(:last-child) { border-top-right-radius: 0 !important; border-bottom-right-radius: 0 !important; }
.btn-group > .btn ~ .btn { border-top-left-radius: 0 !important; border-bottom-left-radius: 0 !important; }
:is(.shadow-box, .modal-content, .dropdown-menu) { border-radius: var(--rayon-lg); }
:is(.item, .menu-item, .dropdown-item) { border-radius: var(--rayon-sm); }
""" + icones({
    "accueil": ["tachometer-alt"], "menu": ["stream", "list"], "maintenance": ["wrench"], "reglages": ["cog"], "chevron-bas": ["angle-down", "chevron-down"], "copier": ["copy", "clone"],
    "corbeille": ["trash"], "fermer": ["times"], "valider": ["check"], "ecrire": ["edit"], "plus": ["plus"], "oeil": ["eye"], "info": ["info-circle", "question-circle"],
    "alerte": ["exclamation-triangle", "exclamation-circle"], "document": ["file"], "message": ["bullhorn"], "historique": ["undo"], "bouclier": ["certificate", "award"]},
    lambda n: f'svg[data-icon="{n}"]')))

# Page web d'OpenCode : ses couleurs viennent de opencode/page-web.js ; ici, ce que son thème ne règle pas.
ecrire("outils/opencode-web.css", ":root::selection { background: var(--accent-doux); color: var(--texte); }\n" + aplatir(outil("OpenCode web 1.19", (':root[data-color-scheme="dark"] ', ""), (':root:not([data-color-scheme="dark"]) ', ""), """
{ --font-family-sans: var(--font-texte); --font-family-text: var(--font-texte); --v2-font-family-sans: var(--font-texte); --font-family-mono: var(--font-code); --font-mono: var(--font-code); }
{ background-color: var(--fond) !important; }
:is(h1, h2) { font-family: var(--font-titre); font-weight: 500; }
/* Le nom du logiciel, en filigrane au-dessus de l'invite, laisse la place au hibou. */
svg[viewBox="0 0 720 129"] { background: var(--logo) center / contain no-repeat; }
svg[viewBox="0 0 720 129"] > * { display: none; }
:is(button, a, [role="button"], [role="option"], [role="tab"]):focus-visible { outline: 2px solid transparent; box-shadow: var(--anneau-focus); }
""" + traces({nom: [p + n for n in siennes for p in ("opencode-icon-", "opencode-v2-icon-")] for nom, siennes in {
    "ecrire": ["edit", "pencil-line"], "dossier": ["folder"], "info": ["help", "info"], "recherche": ["magnifying-glass", "magnifying-glass-menu"], "menu": ["menu"], "plus": ["plus", "plus-small"],
    "reglages": ["settings-gear", "outline-sliders", "sliders"], "chevron-bas": ["chevron-down", "outline-chevron-down"], "chevron-droit": ["chevron-right"], "valider": ["check", "check-small"],
    "fermer": ["close", "close-small", "xmark-small", "outline-xmark"], "copier": ["outline-copy", "copy"], "envoyer": ["arrow-up"], "terminal": ["console", "terminal"], "corbeille": ["trash"],
    "code": ["code"], "oeil": ["eye", "glasses"], "historique": ["reset", "outline-reset"], "message": ["bubble-5", "comment"]}.items()},
    lambda n: f'[id="{n}"] > path:first-child'))))   # dans sa planche d'icônes : une règle, toutes les copies

# ─── Documentation (MkDocs Material) ────────────────────────────────────────
# Repris à la fin de hibou-mkdocs.css par amorces/generer-amorces.py. Presque toutes ses icônes sont des variables ; les autres, des svg.
VARIABLES_MKDOCS = {
    "corriger": ["admonition-icon--note"], "resumer": ["admonition-icon--abstract", "toc-icon"], "info": ["admonition-icon--info", "admonition-icon--question"], "eclair": ["admonition-icon--tip"],
    "valider": ["admonition-icon--success", "tasklist-icon--checked"], "alerte": ["admonition-icon--warning", "admonition-icon--danger", "admonition-icon--failure"], "maintenance": ["admonition-icon--bug"],
    "code": ["admonition-icon--example"], "message": ["admonition-icon--quote"], "copier": ["clipboard-icon", "code-copy-icon"],
    "chevron-droit": ["details-icon", "nav-icon--next", "tabbed-icon--next"], "document": ["search-result-icon"]}
ecrire("commun/mkdocs-icones.css", "/* Icônes de la charte : généré par charte/generer-themes.py. */\nbody[data-md-color-scheme][data-md-color-primary] {\n"
       + "".join(f"  --md-{v}: {tracer(dessin(n)).split(' center /')[0]};\n" for n, vs in VARIABLES_MKDOCS.items() for v in vs) + "}\n"
       + icones({"recherche": ['.md-header__button[for="__search"] svg', '.md-search__icon[for="__search"] svg:first-child'], "menu": ['.md-header__button[for="__drawer"] svg'],
                 "lune": ['.md-header__button[for^="__palette"] svg'], "fermer": ['.md-search__icon[type="reset"] svg']}, str))

# ─── Grafana ────────────────────────────────────────────────────────────────
# Grafana n'accepte aucun thème de l'extérieur : charte/retouches.py pose celui-ci à la place de « Dark » et « Light », au
# déploiement. Même format que ses thèmes intégrés. « css » : couleurs d'origine de ses feuilles et de sa page, par jeton.
# Les tableaux nomment ces teintes (couleurs_charte du script hibou) : elles changent avec le thème. « orange » est neutre, l'ambre étant réservé à l'action.
TEINTES = {"red": "danger", "orange": "texte-doux", "yellow": "serie-3", "green": "succes", "blue": "serie-1", "purple": "serie-2"}
DEGRES = ("super-light-", "light-", "", "semi-dark-", "dark-")
CSS_GRAFANA = {
    "nuit": {"111217": "fond", "181b1f": "surface", "22252b": "surface-haute", "ccccdc": "texte", "d8d9da": "texte", "fff": "texte", "f4f5f8": "texte", "f2f2f2": "texte",
             "343436": "fond-creux", "141414": "fond-creux", "1f1f20": "fond-creux", "282b31": "surface-haute", "303032": "surface-haute", "414350": "filet", "404357": "filet",
             "424345": "filet", "555": "filet-fort", "999": "texte-doux", "8e8e8e": "texte-doux", "d10e5c": "danger", "d44a3a": "danger", "ed2e18": "danger", "1a7f4b": "succes",
             "33a2e5": "accent", "3d71d9": "accent", "6e9fff": "accent-texte", "5794f2": "accent-texte", "f90": "accent", "ecbb13": "accent", "f79520": "accent", "eb7b18": "accent",
             "93c": "serie-2", "7a29a3": "serie-2"},
    "brume": {"fbfbfb": "fond", "fff": "surface-haute", "f4f5f5": "surface", "f4f5f8": "surface", "f2f2f2": "surface", "ececec": "surface", "d8d9da": "filet", "b3b3b3": "filet-fort",
              "24292e": "texte", "161719": "texte", "141414": "texte", "2f363c": "texte", "52545c": "texte", "555": "texte-doux", "999": "texte-doux", "8e8e8e": "texte-doux",
              "e0226e": "danger", "ed2e18": "danger", "e55400": "danger", "1b855e": "succes", "1f62e0": "accent-texte", "6e9fff": "accent-texte", "1f60c4": "accent-texte",
              "3871dc": "accent", "ff9830": "accent", "f90": "accent", "ecbb13": "accent", "f79520": "accent", "93c": "serie-2", "7a29a3": "serie-2"},
}
def grafana(th):
    c = C[th]
    voile = lambda a: f"{c['texte']}{round(a * 255):02X}"   # texte transparent : survol et sélection, sur n'importe quel fond
    plein = {"nuit": c["fond"], "brume": c["surface-haute"]}[th]   # texte posé sur une couleur pleine
    def etat(nom, texte=None, doux=None, sur=plein):
        return {"main": c[nom], "text": c[texte or nom], "border": c[nom], "contrastText": sur, "shade": melange(c[nom], c["texte"], 88)} \
            | ({"transparent": c[doux], "background": c[doux], "subtleBackground": c[doux]} if doux else {})
    accent = etat("accent", "accent-texte", sur=c["sur-accent"]) | {"border": c["accent-fonce"], "shade": melange(c["accent"], c["accent-fonce"], 80), "transparent": c["accent-doux"]}
    neutre = etat("texte-doux", "texte", "surface-haute")   # information, « à surveiller » : sans couleur (l'ambre est réservé à l'action)
    pastille = lambda fond, texte: {"background": c[fond], "border": c[texte], "text": c[texte]}
    clair, fonce = (c["texte"], c["fond"]) if th == "nuit" else (c["surface-haute"], c["texte"])
    teinte = lambda j: [melange(c[j], clair, 45), melange(c[j], clair, 72), c[j], melange(c[j], fonce, 78), melange(c[j], fonce, 60)]
    titre = lambda taille, ligne: {"fontFamily": TITRE, "fontWeight": 500, "fontSize": taille, "lineHeight": ligne, "letterSpacing": 0}
    for fond in ("fond", "surface", "surface-haute"):
        assert ratio(c["accent-texte"], c[fond]) >= 4.5 and ratio(c["danger"], c[fond]) >= 4.5 and ratio(c["succes"], c[fond]) >= 4.5, (th, fond)
    for plat in ("danger", "succes", "texte-doux"):
        assert ratio(plein, c[plat]) >= 4.5, (th, plat)
    return {
        "theme": {
            "name": {"nuit": "Hibou Nuit", "brume": "Hibou Brume"}[th],
            "colors": {
                "mode": {"nuit": "dark", "brume": "light"}[th],
                "primary": accent, "accent": accent, "tertiary": etat("serie-2"),
                "secondary": {"main": c["surface-haute"], "shade": melange(c["surface-haute"], c["texte"], 90), "transparent": voile(.08), "text": c["texte"], "contrastText": c["texte"],
                              "border": c["filet-fort"], "subtleBorder": c["filet"]},
                "info": neutre, "warning": neutre, "error": etat("danger", doux="danger-doux"), "success": etat("succes", doux="succes-doux"),
                "text": {"primary": c["texte"], "secondary": c["texte-doux"], "disabled": c["texte-doux"], "link": c["accent-texte"], "maxContrast": c["texte"]},
                "background": {"canvas": c["fond"], "page": c["fond"], "primary": c["surface"], "secondary": c["surface-haute"], "elevated": c["surface-haute"]},
                "border": {"weak": c["filet"], "medium": c["filet-fort"], "strong": c["filet-fort"]},
                "gradients": {"brandHorizontal": f"linear-gradient({c['accent']}, {c['accent']})", "brandVertical": f"linear-gradient({c['accent']}, {c['accent']})"},
                "action": {"hover": voile(.1), "selected": voile(.12), "selectedBorder": c["accent"], "focus": voile(.12), "disabledBackground": voile(.04), "disabledText": c["texte-doux"]},
                "scrollbar": c["filet-fort"],
            },
            "shape": {"borderRadiusSm": 6, "borderRadius": 8, "borderRadiusLg": 14},
            "shadows": {f"z{n}": O[th][f"relief-{n}"] for n in (1, 2, 3)},
            "typography": {"fontFamily": TEXTE, "fontFamilyMonospace": CODE, "xxl": titre(28, 36), "xl": titre(24, 30), "h1": titre(28, 36), "h2": titre(24, 30)},
            "visualization": {"hues": [{"name": h, "shades": [{"name": d + h, "color": x} | ({"primary": True} if not d else {}) for d, x in zip(DEGRES, teinte(j))]}
                                       for h, j in TEINTES.items()],
                              "palette": [d + h for d in ("", *{"nuit": ("super-light-", "light-"), "brume": ("dark-", "semi-dark-")}[th]) for h in ("blue", "purple", "yellow", "orange")]},
            "components": {"textHighlight": {"text": c["texte"], "background": c["accent-doux"]}, "tooltip": {"borderColor": c["filet"]}, "dropdown": {"borderColor": c["filet"]},
                           "drawer": {"borderColor": c["filet"]}, "overlay": {"background": c["fond-creux"] + "B3"}, "input": {"background": c["fond-creux"]},
                           "codeEditor": {"keyword": c["accent-texte"], "controlKeyword": c["accent-texte"], "type": c["texte"], "function": c["texte"], "number": c["texte"],
                                          "string": c["succes"], "regexp": c["succes"], "heading": c["texte"]},
                           "tag": {"colors": [{"background": c["surface-haute"], "text": c["texte"]}]},
                           "home": {"background": {"fade": c["surface"], "highlight": "transparent", "right": "transparent", "left": "transparent"}},
                           "badge": {n: pastille("surface-haute", "texte") for n in ("blue", "purple", "orange", "darkgrey")}
                           | {"red": pastille("danger-doux", "danger"), "green": pastille("succes-doux", "succes"), "brand": pastille("accent-doux", "accent-texte")}},
        },
        "css": {o: c[j] for o, j in CSS_GRAFANA[th].items()},
    }
for th in C:
    ecrire(f"grafana/{th}.json", json.dumps(grafana(th), ensure_ascii=False, indent=1) + "\n")

# ─── Schéma d'architecture du README et du manuel ───────────────────────────
# « {jeton} » dans la source, un fichier par thème ; Brume est celui du manuel, imprimé.
schema = (ICI / "assets/architecture.svg").read_text(encoding="utf-8")
for th, nom in (("brume", "architecture.svg"), ("nuit", "architecture-nuit.svg")):
    (ICI.parent / "docs/images" / nom).write_text(re.sub(r"\{([a-z-]+)\}", lambda j: C[th][j[1]], schema), encoding="utf-8")
print("ok")
