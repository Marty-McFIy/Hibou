#!/usr/bin/env python3
"""Construit docs/Hibou-manuel.pdf depuis docs/manuel/Hibou-manuel.md, aux couleurs de la charte.

Prérequis (machine connectée) :
    python3 -m venv /tmp/manuel && /tmp/manuel/bin/pip install markdown playwright pymdown-extensions "fonttools[woff]" pypdf
    /tmp/manuel/bin/playwright install chromium
    /tmp/manuel/bin/python docs/manuel/construire-pdf.py

Netteté : textes et schémas restent vectoriels ; une capture s'imprime sur 148 mm au plus. Le script liste en fin de fabrication
celles qui ont moins de NET points par pouce : à refaire en densité 4 (administration : docs/manuel/captures-admin.py).
"""
import asyncio, html, json, pathlib, re, struct, tempfile
import markdown
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from playwright.async_api import async_playwright
from pypdf import PdfReader
from urllib.parse import unquote

ICI = pathlib.Path(__file__).resolve().parent
RACINE = ICI.parent.parent
SOURCE = ICI / "Hibou-manuel.md"
SORTIE = RACINE / "docs" / "Hibou-manuel.pdf"
POLICES = RACINE / "charte" / "commun" / "fonts"
LARGEUR, HAUTEUR = 147.6, 128   # mm : place d'une figure dans la page, filet compris
NET = 400                     # points par pouce : net jusqu'à un zoom de 400 % sur un écran ordinaire
# Bas d'écran vide : part de la hauteur gardée dans le PDF (la capture du dépôt reste entière).
GARDER = {
    "administration/serveurs.png": .66, "administration/infra.png": .485, "0.23.0/chat-schema.png": .72, "charte-3/accueil-brume.png": .60,
    "charte-3/chat-brume.png": .50, "charte-3/code-brume.png": .55, "charte-3/forge-brume.png": .80, "charte-3/alerte-brume.png": .72,
}
LOGO = RACINE / "charte" / "assets" / "Logos"
ICONES = {"Conseil": "valider", "À savoir": "info", "Attention": "alerte"}   # encadrés : le premier mot en gras choisit l'habillage


def entete(texte):
    """En-tête YAML minimal (clé: "valeur") → dictionnaire, et le reste du texte."""
    m = re.match(r"^---\n(.*?)\n---\n", texte, re.S)
    meta = {k: v.strip().strip('"') for k, v in re.findall(r"^(\w+):\s*(.*)$", m.group(1), re.M)}
    return meta, texte[m.end():]


def capture(src, floues):
    """Balise d'une capture : largeur imprimée, bas vide coupé ; ajoute à floues celles qui manquent de pixels."""
    nom = src.removeprefix("../captures/")
    l, h = struct.unpack(">II", (ICI / src).read_bytes()[16:24])   # en-tête PNG
    garder = GARDER.get(nom, 1)
    mm = min(LARGEUR, HAUTEUR * l / (h * garder))
    ppp = round(l / mm * 25.4)
    if ppp < NET:
        floues.append(f"{nom} : {ppp} points par pouce")
    return f'<div class="capture" style="width:{mm:.1f}mm;aspect-ratio:{l}/{h * garder:.0f}"><img src="{src}" alt=""></div>'


def corps_html(md, floues):
    h = markdown.markdown(md, extensions=["tables", "pymdownx.superfences", "pymdownx.highlight", "attr_list", "toc", "sane_lists"],
                          extension_configs={"pymdownx.highlight": {"use_pygments": False}, "toc": {"slugify": lambda t, s: re.sub(r"\W+", "-", t.lower()).strip("-")}})
    h = h.replace(r"\|", "|")   # barre échappée dans un tableau
    # Espaces insécables du français (hors commandes) : jamais de « ou de : seuls en bout de ligne.
    h = re.sub(r"(<pre.*?</pre>|<code>.*?</code>)|« | (?=[»:;?·])", lambda m: m[1] or m[0].replace(" ", "\u00a0"), h, flags=re.S)
    # Image seule dans un paragraphe → figure avec légende (texte alternatif).
    def figure(m):
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))   # attributs dans n'importe quel ordre
        # Un schéma SVG est mis dans la page : il y trouve les polices de la charte.
        image = (ICI / a["src"]).read_text(encoding="utf-8") if a["src"].endswith(".svg") else capture(a["src"], floues)
        return f'<figure>{image}<figcaption>{a.get("alt", "")}</figcaption></figure>'
    h = re.sub(r'<p><img ([^>]*?) ?/?></p>', figure, h)
    # Un court tableau, une courte suite d'étapes, une phrase qui annonce la suite : jamais coupés de ce qui va avec.
    h = re.sub(r"<table>(?=(?:(?!</table>).)*</table>)", lambda m: '<table class="court">' if h[m.end():h.index("</table>", m.end())].count("<tr>") <= 12 else m[0], h, flags=re.S)
    h = re.sub(r"<p>(?=(?:(?!</p>).)*(?::</p>|</p>\s*<(?:table|pre|p><strong>[^<]*:</strong></p>\s*<pre)))", '<p class="annonce">', h, flags=re.S)
    h = re.sub(r"<ol>(?=(?:(?!</?ol|<pre).)*</ol>)", '<ol class="court">', h, flags=re.S)
    # « **Sur l’hôte de forge :** » juste avant une commande → bandeau du bloc.
    h = re.sub(r"<p[^>]*><strong>([^<]+?)\s*:</strong></p>\s*(<pre.*?</pre>)", r'<div class="commande"><div class="ou">\1</div>\2</div>', h, flags=re.S)
    # « > **Conseil.** … » → encadré.
    def encadre(m):
        icone = (RACINE / "charte/assets/Icones" / f"{ICONES[m[1]]}.svg").read_text(encoding="utf-8")
        return f'<blockquote class="{ICONES[m[1]]}">{re.sub(r"#[0-9A-F]{6}", "currentColor", icone)}<p><strong>{m[1]}.</strong>'
    return re.sub(rf"<blockquote>\s*<p><strong>({'|'.join(ICONES)})\.</strong>", encadre, h)


def decouper(h):
    """[(titre, identifiant, contenu)] : une entrée par titre de niveau 1 (partie, chapitre ou annexe)."""
    return [(t, i, c) for i, t, c in re.findall(r'<h1[^>]*id="([^"]+)"[^>]*>(.*?)</h1>(.*?)(?=<h1|\Z)', h, re.S)]


def liste(entrees, pages, classe):
    return f'<ol class="{classe}">' + "".join(f'<li><a href="#{i}">{t}</a><span>{pages.get(i, "")}</span></li>' for t, i in entrees) + "</ol>"


def est_partie(titre):
    return titre.startswith("Partie ") or titre == "Annexes"


def nom_seul(titre):
    return re.sub(r"^(\d+|Annexe [A-Z])\. |^Partie [A-Z] — ", "", titre)


def renvois(h, sections):
    """« chapitre 8 » et « annexe C » deviennent des liens (le Markdown les garde en texte : les ancres diffèrent d'un site à l'autre)."""
    cibles = {m[1].lower(): i for t, i, _ in sections if (m := re.match(r"(\d+|Annexe [A-Z])\.", t))}
    def lien(m):
        cle = m[2] if m[2].isdigit() else f"annexe {m[2].lower()}"
        assert cle in cibles, f"renvoi sans cible : {m[0]}"
        return f'<a class="renvoi" href="#{cibles[cle]}">{m[0]}</a>'
    morceaux = re.split(r"(<pre.*?</pre>|<[^>]+>)", h, flags=re.S)
    return "".join(x if x.startswith("<") else re.sub(r"\b(chapitre|annexe) (\d+|[A-Z])\b", lien, x) for x in morceaux)


def corps(h, pages):
    """Pages de partie, ouvertures de chapitre, et sommaire (un groupe par partie)."""
    sections, page, regles = decouper(h), [], []
    groupes = [["", "", []]]
    for t, i, _ in sections:
        if est_partie(t):
            groupes.append([t, i, []])
        else:
            groupes[-1][2].append((t, i))
    for n, (t, i, c) in enumerate(sections):
        if est_partie(t):
            entrees = next(g[2] for g in groupes if g[1] == i)
            page.append(f'<section class="partie"><p class="rang">{t.split(" — ")[0] if " — " in t else ""}</p><h1 id="{i}">{nom_seul(t)}</h1>{c}{liste(entrees, pages, "plan")}</section>')
            continue
        # Ouverture : « *Pour qui.* Phrase d'accroche. », puis la liste des titres de niveau 2.
        m = re.match(r"\s*<p><em>(.*?)\.?</em>\s*(.*?)</p>", c, re.S)
        assert m, f"ouverture manquante : {t}"
        titres = [(x, y) for y, x in re.findall(r'<h2[^>]*id="([^"]+)"[^>]*>(.*?)</h2>', c)]
        rang = f"Chapitre {t.split('.')[0]}" if t[0].isdigit() else t.split(".")[0]
        page.append(f'<section class="chapitre" style="page: s{n}"><header><p class="rang">{rang}<span>{m[1]}</span></p><h1 id="{i}">{nom_seul(t)}</h1>'
                    f'<p class="accroche">{m[2]}</p>{liste(titres, pages, "plan") if len(titres) > 1 else ""}</header>{renvois(c[m.end():], sections)}</section>')
        regles.append(f'@page s{n} {{ @bottom-left {{ content: "{html.unescape(nom_seul(t))}"; }} }}')
    sommaire = "".join((f'<h3><a href="#{i}">{t}</a></h3>' if t else "") + liste(e, pages, "sommaire") for t, i, e in groupes)
    return "".join(page), sommaire, "\n".join(regles)


CSS = """
@font-face { font-family: Fraunces; src: url("%(f)s/Fraunces-600.ttf"); font-weight: 600; }
@font-face { font-family: Inter; src: url("%(f)s/Inter-400.ttf"); font-weight: 400; }
@font-face { font-family: Inter; src: url("%(f)s/Inter-600.ttf"); font-weight: 600; }
@font-face { font-family: "JetBrains Mono"; src: url("%(p)s/JetBrainsMono-500.woff2"); }
@page { size: A4; margin: 22mm 22mm 23mm 40mm;
  @bottom-left { font: 8.5pt Inter, sans-serif; color: {texte-doux}; content: ""; }
  @bottom-right { content: counter(page); font: 600 9pt Inter, sans-serif; color: {texte}; } }
@page pleine { margin: 0; @bottom-left { content: none; } @bottom-right { content: none; } }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font: 10pt/1.58 Inter, sans-serif; color: {texte}; margin: 0; }
p { margin: 0 0 3.2mm; }
p, li { orphans: 3; widows: 3; }
a { color: {accent-texte}; text-decoration: none; }
.renvoi { white-space: nowrap; }
strong { font-weight: 600; }

/* Couverture et pages de partie : pleine page */
.couverture, .partie { page: pleine; height: 297mm; box-sizing: border-box; position: relative; break-after: page; }
.couverture { background: {fond}; padding: 62mm 22mm 0 40mm; }
.couverture img { width: 44mm; }
.couverture .nom { font: 600 40pt/1.2 Fraunces, serif; margin: 10mm 0 2mm; }
.couverture .devise { color: {texte-doux}; font: 600 11pt Inter, sans-serif; }
.couverture .titre { font: 600 22pt Fraunces, serif; margin: 24mm 0 3mm; }
.couverture .sous { font-size: 11.5pt; color: {texte-doux}; }
.couverture .pied { position: absolute; bottom: 20mm; left: 40mm; right: 22mm; font-size: 9pt; color: {texte-doux}; }
.partie { background: {nuit}; color: {brume}; padding: 84mm 22mm 0 40mm; }
.partie .rang { color: {ambre}; font: 600 11pt Inter, sans-serif; margin: 0 0 3mm; }
.partie h1 { font: 600 34pt/1.15 Fraunces, serif; margin: 0 0 6mm; }
.partie > p:not(.rang) { font-size: 12pt; max-width: 120mm; margin-bottom: 14mm; }
.partie a, .partie span { color: {brume}; }

/* Listes de titres avec leur page */
ol.plan, ol.sommaire { list-style: none; padding: 0; margin: 0; }
ol.plan li, ol.sommaire li { display: flex; justify-content: space-between; gap: 8mm; padding: 1.35mm 0; margin: 0; }
ol.plan li::before, ol.sommaire li::before { content: none; }
ol.plan span, ol.sommaire span { font-variant-numeric: tabular-nums; }
ol.plan a, ol.sommaire a { color: inherit; }
.page-sommaire { break-after: page; page: sommaire; }
.page-sommaire h2 { font: 600 26pt Fraunces, serif; margin: 0 0 6mm; }
.page-sommaire h3 { font: 600 9.5pt Inter, sans-serif; margin: 4mm 0 0.6mm; }
.page-sommaire h3 a { color: {accent-texte}; }
ol.sommaire li { font-size: 10pt; padding: 0.75mm 0; }
ol.sommaire span { color: {texte-doux}; }

/* Ouverture de chapitre */
.chapitre { break-before: page; }
.chapitre header { margin: 0 0 11mm; }
.chapitre .rang { font: 600 9.5pt Inter, sans-serif; color: {accent-texte}; margin: 0 0 3mm; display: flex; justify-content: space-between; }
.chapitre .rang span { color: {texte-doux}; font-weight: 400; }
.chapitre h1 { text-wrap: balance; font: 600 27pt/1.18 Fraunces, serif; margin: 0 0 5mm; }
.accroche { font-size: 12.5pt; line-height: 1.55; color: {texte-doux}; margin: 0 0 7mm; }
.chapitre ol.plan { border-top: 0.6pt solid {filet}; border-bottom: 0.6pt solid {filet}; padding: 2mm 0; font-size: 9.5pt; }
.chapitre ol.plan span { color: {texte-doux}; }

h2 { font: 600 16pt/1.25 Fraunces, serif; margin: 11mm 0 3mm; break-after: avoid; }
h3 { font: 600 11pt/1.4 Inter, sans-serif; margin: 7mm 0 1.8mm; break-after: avoid; }
header + h2 { margin-top: 0; }

/* Listes ; une liste numérotée est une suite d'étapes */
ul { margin: 0 0 4mm; padding-left: 5mm; }
li { margin: 0 0 1.4mm; }
li::marker { color: {filet-fort}; }
ol { list-style: none; counter-reset: etape; margin: 1mm 0 5mm; padding: 0; }
ol > li { counter-increment: etape; position: relative; padding-left: 10mm; margin-bottom: 3mm; break-inside: avoid; }
ol > li::before { content: counter(etape); position: absolute; left: 0; top: 0; width: 6mm; height: 6mm; border-radius: 50%%;
  background: {accent-doux}; font: 600 8.5pt/6mm Inter, sans-serif; text-align: center; }
li > p { margin-bottom: 1.5mm; }

/* Commandes */
code { font: 500 8.7pt "JetBrains Mono", monospace; font-variant-ligatures: none; background: {surface}; padding: 0.4pt 2.5pt; border-radius: 2.5pt; overflow-wrap: anywhere; }
/* Rien ne dépasse de la page : Chromium réduirait sinon tout le manuel pour faire entrer la ligne ou l’image la plus large. */
pre { background: {surface}; border-radius: 4pt; padding: 3.6mm 4.5mm; margin: 2mm 0 5mm; break-inside: avoid; white-space: pre-wrap; overflow-wrap: anywhere; }
pre code { background: none; padding: 0; font-size: 8.3pt; line-height: 1.65; }
.commande { break-inside: avoid; margin: 3mm 0 5mm; border-radius: 4pt; overflow: hidden; }
.commande .ou { background: {fond-creux}; font: 600 8.3pt Inter, sans-serif; padding: 1.7mm 4.5mm; }
.commande pre { margin: 0; border-radius: 0; }

/* Tableaux */
table { width: 100%%; border-collapse: collapse; margin: 3mm 0 6mm; font-size: 9pt; line-height: 1.5; }
thead { display: table-header-group; }
tr, table.court, ol.court, p.annonce { break-inside: avoid; }
p.annonce { break-after: avoid; }
th { color: {texte-doux}; border-bottom: 0.8pt solid {filet-fort}; text-align: left; font-weight: 600; padding: 1.6mm 3.5mm 1.6mm 0; }
td:first-child { min-width: 26mm; }
td:first-child code { overflow-wrap: normal; }
td { padding: 2.1mm 3.5mm 2.1mm 0; border-bottom: 0.5pt solid {filet}; vertical-align: top; }

/* Encadrés */
blockquote { position: relative; margin: 4mm 0 5.5mm; padding: 3.2mm 5mm 3.2mm 13mm; background: {surface}; border-radius: 4pt; break-inside: avoid; }
blockquote p { margin: 0 0 1.5mm; } blockquote p:last-child { margin: 0; }
blockquote svg { position: absolute; left: 4.5mm; top: 3.6mm; width: 4.8mm; height: 4.8mm; }
blockquote.valider { background: {succes-doux}; } blockquote.valider svg { color: {succes}; }
blockquote.alerte { background: {danger-doux}; } blockquote.alerte svg { color: {danger}; }

/* Figures */
figure { margin: 5mm 0 7mm; break-inside: avoid; }
figure svg { width: 100%%; height: auto; }
.capture { overflow: hidden; border-radius: 4pt; border: 0.5pt solid {filet}; }
.capture img { display: block; width: 100%%; }
figcaption { font-size: 8.7pt; color: {texte-doux}; margin-top: 2mm; }
"""


def jeton(nom):
    """Valeur d'un jeton en Brume : le manuel est imprimé (charte/tokens.json fait foi)."""
    v = {x["name"]: x["value"] for x in json.loads((RACINE / "charte/tokens.json").read_text(encoding="utf-8"))["color"]["tokens"]}[nom]
    v = v["brume"] if isinstance(v, dict) else v
    return jeton(v[1:-1]) if v.startswith("{") else v


def polices(dossier):
    """Graisses fixes tirées des polices variables : Chromium n'intègre au PDF comme vraies polices que des polices fixes
    (une police variable devient des dessins « Type 3 », mal espacés et moins nets à l'écran)."""
    for nom, axes in (("Inter", {"wght": 400}), ("Inter", {"wght": 600}), ("Fraunces", {"wght": 600, "opsz": 28})):
        f = instancer.instantiateVariableFont(TTFont(POLICES / f"{nom}-variable.woff2"), axes)
        f.flavor = None
        f.save(pathlib.Path(dossier) / f"{nom}-{axes['wght']}.ttf")


def document(meta, h, fixes, pages):
    v = meta.get("version", "")
    contenu, sommaire, regles = corps(h, pages)
    css = re.sub(r"\{([a-z-]+)\}", lambda m: jeton(m[1]), CSS) % {"p": POLICES.as_uri(), "f": pathlib.Path(fixes).as_uri()} + regles
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>{html.escape(meta['title'])}</title>
<style>{css}</style></head><body>
<section class="couverture">
  <img src="{(LOGO / 'hibou-symbole-sur-brume.svg').as_uri()}" alt="">
  <div class="nom">Hibou</div>
  <div class="devise">Tes données restent chez toi. Tes IA aussi.</div>
  <div class="titre">{html.escape(meta['title'])}</div>
  <div class="sous">{html.escape(meta.get('subtitle', ''))}</div>
  <div class="pied">Version {v} · édition du {meta.get('date', '')} · licence MIT</div>
</section>
<section class="page-sommaire"><h2>Sommaire</h2>{sommaire}</section>
{contenu}
</body></html>"""


async def main():
    meta, md = entete(SOURCE.read_text(encoding="utf-8"))
    floues, pages = [], {}
    h = corps_html(md, floues)
    page_html = ICI / ".manuel.html"   # à côté du Markdown : les chemins relatifs des images restent justes
    try:
        with tempfile.TemporaryDirectory() as fixes:
            polices(fixes)
            async with async_playwright() as p:
                b = await p.chromium.launch()
                for _ in range(2):   # deuxième passage : numéros de page au sommaire
                    page_html.write_text(document(meta, h, fixes, pages), encoding="utf-8")
                    pg = await b.new_page()
                    await pg.goto(page_html.as_uri()); await pg.evaluate("document.fonts.ready"); await pg.wait_for_timeout(800)
                    await pg.pdf(path=str(SORTIE), format="A4", print_background=True, prefer_css_page_size=True, tagged=True, outline=True)
                    await pg.close()
                    pdf = PdfReader(SORTIE)
                    pages = {unquote(i).lstrip("/"): pdf.get_destination_page_number(d) + 1 for i, d in pdf.named_destinations.items()}
                await b.close()
    finally:
        page_html.unlink(missing_ok=True)
    print(f"{SORTIE.relative_to(RACINE)} : {SORTIE.stat().st_size // 1024} Ko")
    if floues:
        print(f"Captures à refaire en densité 4 (moins de {NET} points par pouce) :", *floues, sep="\n  ")


asyncio.run(main())
