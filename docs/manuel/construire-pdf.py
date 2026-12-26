#!/usr/bin/env python3
"""Construit docs/Hibou-manuel.pdf depuis docs/manuel/Hibou-manuel.md, aux couleurs de la charte.

Prérequis (machine connectée) :
    python3 -m venv /tmp/manuel && /tmp/manuel/bin/pip install markdown playwright "fonttools[woff]" pypdf
    /tmp/manuel/bin/playwright install chromium
    /tmp/manuel/bin/python docs/manuel/construire-pdf.py

Netteté : textes et schémas restent vectoriels ; une capture s'imprime sur 174 mm au plus. Le script liste en fin de fabrication
celles qui ont moins de NET points par pouce : à refaire en densité 4 (administration : docs/manuel/captures-admin.py).
"""
import asyncio, html, json, pathlib, re, struct, tempfile
import markdown
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from playwright.async_api import async_playwright
from pypdf import PdfReader

ICI = pathlib.Path(__file__).resolve().parent
RACINE = ICI.parent.parent
SOURCE = ICI / "Hibou-manuel.md"
SORTIE = RACINE / "docs" / "Hibou-manuel.pdf"
POLICES = RACINE / "charte" / "commun" / "fonts"
LARGEUR, HAUTEUR = 173.6, 150   # mm : place d'une figure dans la page, filet compris
NET = 400                     # points par pouce : net jusqu'à un zoom de 400 % sur un écran ordinaire
# Bas d'écran vide : part de la hauteur gardée dans le PDF (la capture du dépôt reste entière).
GARDER = {
    "charte-3/admin-infra-nuit.png": .62, "0.23.0/chat-accueil.png": .80, "0.23.0/chat-modeles.png": .76,
    "0.23.0/chat-recherche-code.png": .75, "0.23.0/chat-connaissances.png": .36, "0.23.0/chat-traduire.png": .55,
    "0.23.0/forge-pull-request-fichiers.png": .56, "0.23.0/docs-page-reservee.png": .42, "0.23.0/espace-chat.png": .80,
    "0.23.0/espace-code.png": .48, "0.23.0/supervision-agent.png": .79, "0.20.0/terminal-hibou-code.png": .90,
}
LOGO = RACINE / "charte" / "assets" / "Logos" / "hibou-symbole-sur-brume.svg"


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
    h = markdown.markdown(md, extensions=["tables", "fenced_code", "attr_list", "toc"],
                          extension_configs={"toc": {"slugify": lambda t, s: re.sub(r"\W+", "-", t.lower()).strip("-")}})
    # Image seule dans un paragraphe → figure avec légende (texte alternatif).
    def figure(m):
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))   # attributs dans n'importe quel ordre
        # Un schéma SVG est mis dans la page : il y trouve les polices de la charte.
        image = (ICI / a["src"]).read_text(encoding="utf-8") if a["src"].endswith(".svg") else capture(a["src"], floues)
        return f'<figure class="{a.get("class", "")}">{image}<figcaption>{a.get("alt", "")}</figcaption></figure>'
    h = re.sub(r'<p><img ([^>]*?) ?/?></p>', figure, h)
    # Titres de partie : page à part.
    h = re.sub(r'<h1 class="partie" id="([^"]+)">(.*?)</h1>', r'<h1 class="partie" id="\1"><span class="filet"></span>\2</h1>', h)
    return h


def sommaire(h, pages):
    lignes = []
    for niveau, ident, titre in re.findall(r'<h([12])[^>]*id="([^"]+)"[^>]*>(?:<span class="filet"></span>)?(.*?)</h\1>', h):
        if niveau == "1":
            classe = "partie" if titre.startswith("Partie") else "chapitre"
            lignes.append(f'<li class="{classe}"><a href="#{ident}">{titre}</a><span>{pages.get(html.unescape(re.sub("<[^>]+>", "", titre)), "")}</span></li>')
    return "<ol class=\"sommaire\">" + "".join(lignes) + "</ol>"


CSS = """
@font-face { font-family: Fraunces; src: url("%(f)s/Fraunces-600.ttf"); font-weight: 600; }
@font-face { font-family: Inter; src: url("%(f)s/Inter-400.ttf"); font-weight: 400; }
@font-face { font-family: Inter; src: url("%(f)s/Inter-600.ttf"); font-weight: 600; }
@font-face { font-family: Inter; src: url("%(f)s/Inter-700.ttf"); font-weight: 700; }
@font-face { font-family: "JetBrains Mono"; src: url("%(p)s/JetBrainsMono-500.woff2"); }
@page { size: A4; margin: 20mm 18mm 22mm 18mm;
  @bottom-left { content: "Manuel Hibou %(v)s"; font: 8.5pt Inter, sans-serif; color: {texte-doux}; }
  @bottom-right { content: counter(page) " / " counter(pages); font: 600 8.5pt Inter, sans-serif; color: {texte}; }
  @top-left { content: "Hibou"; font: 600 8pt Inter, sans-serif; color: {texte-doux}; } }
@page couverture { margin: 0; @bottom-left { content: none; } @bottom-right { content: none; }
  @top-left { content: none; } }
@page partie { @top-left { content: none; } }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font: 10pt/1.55 Inter, sans-serif; color: {texte}; margin: 0; }
.couverture { page: couverture; height: 297mm; background: {fond}; position: relative; break-after: page; }
.couverture .bandeau { background: {nuit}; height: 22mm; display: flex; align-items: center; padding: 0 18mm;
  color: {brume}; font: 600 11pt Fraunces, serif; }
.couverture .contenu { position: absolute; top: 62mm; left: 22mm; right: 22mm; }
.couverture img { width: 46mm; }
.couverture .nom { font: 600 40pt Fraunces, serif; margin: 10mm 0 2mm; }
.couverture .devise { color: {texte-doux}; font: 600 11pt Inter, sans-serif; }
.couverture .filet { width: 30mm; height: 1pt; background: {filet-fort}; margin: 18mm 0 8mm; }
.couverture .titre { font: 600 24pt Fraunces, serif; margin: 0 0 4mm; }
.couverture .sous { font-size: 11.5pt; color: {texte-doux}; }
.couverture .pied { position: absolute; bottom: 18mm; left: 22mm; right: 22mm; border-top: 0.6pt solid {filet};
  padding-top: 4mm; font-size: 8.5pt; color: {texte-doux}; }
.page-sommaire { break-after: page; }
.page-sommaire h2 { font: 600 20pt Fraunces, serif; margin: 0 0 8mm; }
.sommaire { list-style: none; padding: 0; margin: 0; }
.sommaire li { display: flex; justify-content: space-between; align-items: baseline; padding: 1.6mm 0; border-bottom: 0.5pt solid {filet}; }
.sommaire li.partie { margin-top: 5mm; border-bottom: none; font: 600 11pt Fraunces, serif; color: {texte}; }
.sommaire span { color: {texte-doux}; font: 600 9pt Inter, sans-serif; }
.sommaire a { color: inherit; text-decoration: none; }
h1 { string-set: chapitre content(); font: 600 21pt/1.2 Fraunces, serif; margin: 0 0 6mm; break-before: page; color: {texte}; }
h1::after { content: ""; display: block; width: 18mm; height: 1pt; background: {filet-fort}; margin-top: 3mm; }
h1.partie { page: partie; break-after: page; padding-top: 85mm; font-size: 30pt; }
h1.partie::after { display: none; }
h1.partie .filet { display: block; width: 30mm; height: 1pt; background: {filet-fort}; margin-bottom: 8mm; }
h1.partie + p { display: none; }
h2 { font: 600 13.5pt Fraunces, serif; margin: 7mm 0 2.5mm; break-after: avoid; color: {texte}; }
h3 { font: 600 11pt Inter, sans-serif; margin: 5mm 0 2mm; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
a { color: {accent-texte}; }
code { font: 500 8.6pt "JetBrains Mono", monospace; background: {surface}; padding: 0.3pt 2.5pt; border-radius: 2.5pt; color: {texte}; }
pre { background: {fond-creux}; color: {texte}; border-radius: 4pt; padding: 3.5mm 4.5mm; break-inside: avoid; }
/* Rien ne dépasse de la page : Chromium réduirait sinon tout le manuel pour faire entrer la ligne ou l’image la plus large. */
pre { white-space: pre-wrap; overflow-wrap: anywhere; }
img { max-width: 100%%; }
pre code { background: none; color: inherit; padding: 0; font-size: 8.4pt; line-height: 1.55; }
td code { overflow-wrap: anywhere; }
table { width: 100%%; border-collapse: collapse; margin: 3mm 0 5mm; font-size: 8.8pt; break-inside: auto; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th { background: {surface}; color: {texte}; border-bottom: 0.8pt solid {filet-fort}; text-align: left; font-weight: 600; padding: 2mm 2.5mm; }
td { padding: 1.8mm 2.5mm; border-bottom: 0.5pt solid {filet}; vertical-align: top; }
tbody tr:nth-child(even) td { background: {surface-haute}; }
blockquote { margin: 4mm 0; padding: 3mm 4.5mm; background: {surface}; border: 0.5pt solid {filet}; border-radius: 4pt; }
blockquote p { margin: 0; }
figure { margin: 5mm 0 6mm; break-inside: avoid; text-align: center; }
figure svg { width: 100%%; height: auto; }
.capture { margin: 0 auto; overflow: hidden; border-radius: 4pt; border: 0.5pt solid {filet}; }
.capture img { display: block; width: 100%%; }
figcaption { font-size: 8.5pt; color: {texte-doux}; margin-top: 2.5mm; }
"""


def jeton(nom):
    """Valeur d'un jeton en Brume : le manuel est imprimé (charte/tokens.json fait foi)."""
    v = {x["name"]: x["value"] for x in json.loads((RACINE / "charte/tokens.json").read_text(encoding="utf-8"))["color"]["tokens"]}[nom]
    v = v["brume"] if isinstance(v, dict) else v
    return jeton(v[1:-1]) if v.startswith("{") else v


def polices(dossier):
    """Graisses fixes tirées des polices variables : Chromium n'intègre au PDF comme vraies polices que des polices fixes
    (une police variable devient des dessins « Type 3 », mal espacés et moins nets à l'écran)."""
    for nom, axes in (("Inter", {"wght": 400}), ("Inter", {"wght": 600}), ("Inter", {"wght": 700}), ("Fraunces", {"wght": 600, "opsz": 28})):
        f = instancer.instantiateVariableFont(TTFont(POLICES / f"{nom}-variable.woff2"), axes)
        f.flavor = None
        f.save(pathlib.Path(dossier) / f"{nom}-{axes['wght']}.ttf")


def document(meta, h, fixes, pages):
    v = meta.get("version", "")
    css = re.sub(r"\{([a-z-]+)\}", lambda m: jeton(m[1]), CSS) % {"p": POLICES.as_uri(), "f": pathlib.Path(fixes).as_uri(), "v": v}
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>{html.escape(meta['title'])}</title>
<style>{css}</style></head><body>
<section class="couverture">
  <div class="bandeau">Hibou</div>
  <div class="contenu">
    <img src="{LOGO.as_uri()}" alt="">
    <div class="nom">Hibou</div>
    <div class="devise">Tes données restent chez toi. Tes IA aussi.</div>
    <div class="filet"></div>
    <div class="titre">{html.escape(meta['title'])}</div>
    <div class="sous">{html.escape(meta.get('subtitle', ''))}<br>Proxmox VE 9 · réseau isolé · cartes NVIDIA de 4 à 128 Go</div>
  </div>
  <div class="pied">Hibou {v} · édition du {meta.get('date', '')} · licence MIT</div>
</section>
<section class="page-sommaire"><h2>Sommaire</h2>{sommaire(h, pages)}</section>
{h}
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
                    pages = {x.title: pdf.get_destination_page_number(x) + 1 for x in pdf.outline if not isinstance(x, list)}
                await b.close()
    finally:
        page_html.unlink(missing_ok=True)
    print(f"{SORTIE.relative_to(RACINE)} : {SORTIE.stat().st_size // 1024} Ko")
    if floues:
        print(f"Captures à refaire en densité 4 (moins de {NET} points par pouce) :", *floues, sep="\n  ")


asyncio.run(main())
