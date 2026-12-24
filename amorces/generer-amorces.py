"""Amorces de la chaîne documentaire Hibou : dépôt hibou-docs, modèles et outil Open WebUI.

    python3 -B amorces/generer-amorces.py            # génère dans un dossier temporaire et liste les écarts avec amorces/
    python3 -B amorces/generer-amorces.py --ecrire   # recopie les fichiers générés dans amorces/ (les autres restent)

Les amorces écrites à la main (outils, essai, autres fonctions Open WebUI…) ne sont jamais effacées : seuls les 26 fichiers
générés sont comparés ou remplacés. Avant la 0.11.0, ce script visait un ancien dossier et effaçait sa cible entière.
"""
import filecmp, json, pathlib, shutil, sys, tempfile, textwrap

RACINE = pathlib.Path(__file__).resolve().parents[1]   # dossier source de Hibou (script, charte, amorces)
AMORCES = RACINE / "amorces"
OUT = pathlib.Path(tempfile.mkdtemp(prefix="hibou-amorces-"))
CHARTE = RACINE / "charte/commun"

def ecrire(chemin, texte):
    p = OUT / chemin
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(texte, bytes):
        p.write_bytes(texte)
    else:
        p.write_text(textwrap.dedent(texte).lstrip("\n"))

# ─── Templates ──────────────────────────────────────────────────────────────
# id, titre, public, sections (titre, consigne)
TEMPLATES = [
    ("procedure", "Procédure", "exploitants", [
        ("Objet", "Une ou deux phrases : ce que la procédure permet de faire et quand l’utiliser."),
        ("Prérequis", "Droits, accès, outils et état attendu du système avant de commencer."),
        ("Étapes", "Liste numérotée. Une action par étape, verbe à l’infinitif (« Vérifier… », « Lancer… »), avec la commande exacte et le résultat attendu."),
        ("Vérification", "Comment constater que l’opération a réussi."),
        ("Retour arrière", "Comment annuler, étape par étape, si quelque chose échoue."),
    ]),
    ("fiche-technique", "Fiche technique", "équipe technique", [
        ("Résumé", "Ce qu’est le composant, en trois phrases au plus."),
        ("Caractéristiques", "Tableau : versions, ressources, ports, dépendances."),
        ("Configuration", "Fichiers et paramètres importants, avec leurs valeurs par défaut."),
        ("Exploitation", "Démarrage, arrêt, journaux, supervision."),
        ("Limites connues", "Ce que le composant ne fait pas ou fait mal, et les contournements."),
    ]),
    ("guide-utilisateur", "Guide utilisateur", "utilisateurs", [
        ("À quoi ça sert", "Le besoin couvert, sans jargon."),
        ("Premiers pas", "Accès, connexion et première action, avec captures si fournies."),
        ("Tâches courantes", "Une sous-section par tâche, en étapes courtes."),
        ("Questions fréquentes", "Questions et réponses brèves."),
        ("Obtenir de l’aide", "Qui contacter et quelles informations donner."),
    ]),
    ("architecture", "Document d’architecture", "équipe technique", [
        ("Contexte", "Le besoin, les contraintes et le périmètre."),
        ("Vue d’ensemble", "Un schéma Mermaid des composants et de leurs liens, puis une phrase de lecture."),
        ("Composants", "Un paragraphe par composant : rôle, technologie, hébergement."),
        ("Flux", "Les échanges principaux, avec un diagramme de séquence Mermaid si utile."),
        ("Sécurité", "Accès, secrets, cloisonnement."),
        ("Décisions et alternatives", "Les choix faits, les options écartées et pourquoi."),
    ]),
    ("decision", "Note de décision", "équipe technique", [
        ("Contexte", "La situation qui impose de décider."),
        ("Options", "Tableau des options avec avantages et inconvénients."),
        ("Décision", "L’option retenue, en une phrase."),
        ("Conséquences", "Ce qui change, ce qu’il faut faire ensuite."),
    ]),
]

for tid, titre, public, sections in TEMPLATES:
    corps = "\n\n".join(f"## {s}\n\n<!-- {c} -->" for s, c in sections)
    noms = ", ".join(json.dumps(s, ensure_ascii=False) for s, _ in sections)
    ecrire(f"hibou-docs/templates/{tid}.md", f"""---
modele: {tid}
titre: {titre}
public: {public}
sections: [{noms}]
---

# Titre du document

{corps}
""")

# ─── Dépôt hibou-docs ───────────────────────────────────────────────────────
ecrire("hibou-docs/README.md", """
# hibou-docs

Documentation produite avec Hibou. Chaque document part d’un template de `templates/` et porte dans son en-tête le champ `modele`.

À chaque pull request, le runner vérifie le style Markdown, la présence des sections du template et la validité des schémas Mermaid. À la fusion dans `main`, le site est publié sur `docs.hibou.lan`.

Une procédure relue peut se lancer d’un mot : ajoute `reutilisable: oui` à son en-tête (et, si tu veux, `description:`). Après la fusion, `/procedure-<nom de la page>` la joint à la question dans le chat et dans Hibou · Code.

Un template modifié ici sert dans le chat dès la fusion. Un nouveau type de document s’ajoute dans le paquet Hibou (`amorces/generer-amorces.py`), pas seulement dans `templates/`.
""")
ecrire("hibou-docs/docs/index.md", """
# Documentation

Bienvenue. Les documents sont classés par type dans le menu.
""")
ecrire("hibou-docs/mkdocs.yml", """
site_name: Hibou · Documentation
site_url: https://docs.hibou.lan/
docs_dir: docs
theme:
  name: material
  language: fr
  font: false
  logo: assets/logos/symbole-sur-nuit.svg
  favicon: assets/logos/favicon.svg
  palette:
    - media: "(prefers-color-scheme: dark)"
      scheme: slate
      toggle: { icon: material/weather-sunny, name: Thème Brume }
    - media: "(prefers-color-scheme: light)"
      scheme: default
      toggle: { icon: material/weather-night, name: Thème Nuit }
  features: [navigation.sections, navigation.top, search.highlight, content.code.copy]
extra_css:
  - assets/hibou-jetons.css
  - assets/hibou-mkdocs.css
markdown_extensions:
  - admonition
  - tables
  - toc: { permalink: true }
  - pymdownx.superfences
  - pymdownx.details
plugins:
  - search: { lang: fr }
""")
ecrire("hibou-docs/docs/assets/hibou-jetons.css", (CHARTE / "hibou-jetons.css").read_bytes())
ecrire("hibou-docs/docs/assets/hibou-composants.css", (RACINE / "charte/components/bundle.css").read_bytes())   # page « Alerte sans procédure »
ecrire("hibou-docs/outils/mermaid.json", (RACINE / "charte/mermaid/hibou.json").read_bytes())
for f in (CHARTE / "fonts").iterdir():
    ecrire(f"hibou-docs/docs/assets/fonts/{f.name}", f.read_bytes())
for f in (CHARTE / "logos").iterdir():
    ecrire(f"hibou-docs/docs/assets/logos/{f.name}", f.read_bytes())
ecrire("hibou-docs/docs/assets/hibou-mkdocs.css", """
/* Material for MkDocs aux couleurs de Hibou : slate = Nuit, default = Brume (hibou-jetons.css suit le même attribut).
   Deux attributs : passe devant l’indigo de Material sans toucher au mkdocs.yml des dépôts déjà amorcés. */
body[data-md-color-scheme][data-md-color-primary] {
  --md-default-bg-color: var(--fond);
  --md-default-fg-color: var(--texte);
  --md-default-fg-color--light: var(--texte-doux);
  --md-default-fg-color--lighter: var(--filet-fort);
  --md-default-fg-color--lightest: var(--filet);
  --md-primary-fg-color: var(--fond);
  --md-primary-fg-color--dark: var(--fond);
  --md-primary-bg-color: var(--texte);
  --md-primary-bg-color--light: var(--texte-doux);
  --md-accent-fg-color: var(--accent-texte);
  --md-accent-fg-color--transparent: var(--accent-doux);
  --md-typeset-color: var(--texte);
  --md-typeset-a-color: var(--accent-texte);
  --md-code-bg-color: var(--fond-creux);
  --md-code-fg-color: var(--texte);
  /* Coloration du code : la même répartition que dans l’éditeur et l’agent de code (charte/OUTILS.md). */
  --md-code-hl-color: var(--accent-doux);
  --md-code-hl-comment-color: var(--texte-doux);
  --md-code-hl-operator-color: var(--texte-doux);
  --md-code-hl-punctuation-color: var(--texte-doux);
  --md-code-hl-keyword-color: var(--accent-texte);
  --md-code-hl-string-color: var(--succes);
  --md-code-hl-number-color: var(--danger);
  --md-code-hl-special-color: var(--danger);
  --md-code-hl-function-color: var(--texte);
  --md-code-hl-constant-color: var(--texte);
  --md-code-hl-name-color: var(--texte);
  --md-code-hl-variable-color: var(--texte);
  --md-code-hl-generic-color: var(--texte);
  --md-mermaid-node-bg-color: var(--surface-haute);
  --md-mermaid-node-fg-color: var(--filet-fort);
  --md-mermaid-edge-color: var(--texte-doux);
  --md-mermaid-label-fg-color: var(--texte);
  --md-mermaid-sequence-label-fg-color: var(--texte);
  --md-mermaid-sequence-note-fg-color: var(--texte);
  --md-footer-bg-color: var(--fond);
  --md-footer-bg-color--dark: var(--fond);
  --md-footer-fg-color: var(--texte);
  --md-footer-fg-color--light: var(--texte-doux);
  --md-footer-fg-color--lighter: var(--texte-doux);
  --md-shadow-z1: none;
  --md-shadow-z2: none;
  --md-text-font-family: var(--font-texte);
  --md-code-font-family: var(--font-code);
}
/* À plat : un filet sous l’en-tête, un autre au-dessus du pied. */
.md-header { border-bottom: 1px solid var(--filet); box-shadow: none !important; }
.md-footer { border-top: 1px solid var(--filet); }
.md-tabs { border-bottom: 1px solid var(--filet); }
[data-md-color-scheme="default"] .md-logo img { content: url("logos/symbole-sur-brume.svg"); }
.md-typeset h1, .md-typeset h2, .md-header__topic { font-family: var(--font-titre); font-weight: 500; color: var(--texte); }
.md-typeset h3 { font-size: 1.1em; font-weight: 600; }
.mermaid { --md-default-fg-color--lightest: var(--surface); --md-default-fg-color--lighter: var(--filet); }   /* groupes d’un schéma */
.md-typeset a { text-decoration: underline; text-underline-offset: .2em; }
.md-typeset :is(.headerlink, .md-button) { text-decoration: none; }
/* Navigation en couleur de texte ; la page ouverte porte une tranche d’ambre de 2 px. */
.md-nav__link:is(:hover, :focus, .md-nav__link--active) { color: var(--texte); }
.md-nav__item > .md-nav__link--active { font-weight: 600; }
@media screen and (min-width: 76.25em) { .md-nav__item > .md-nav__link--active { margin-left: -10px; padding-left: 8px; border-left: 2px solid var(--accent-texte); } }
.md-typeset :is(pre > code, .highlight) { border-radius: var(--rayon-md); }
.md-typeset img[src$=".svg"] { padding: var(--espace-3); border-radius: var(--rayon-md); background: var(--surface-haute); }
.md-code__button { color: var(--texte-doux); }
.md-search__form { border-radius: var(--rayon-md) !important; background: var(--fond-creux); }
.md-typeset summary::after { color: var(--texte-doux) !important; }
.md-search-result h2 { font-family: var(--font-texte) !important; font-weight: 600 !important; }
.md-search-result__meta { background: var(--surface); }
@media screen and (max-width: 76.2344em) { .md-nav--primary .md-nav__title { background: var(--surface); } }
.md-typeset :is(.admonition, details) { border: 1px solid var(--filet) !important; border-radius: var(--rayon-md); background: var(--surface); box-shadow: none; }
.md-typeset :is(.admonition-title, summary) { background: none !important; }
.md-typeset :is(.admonition-title, summary)::before { background-color: var(--texte-doux) !important; }
.md-typeset :is(.warning, .danger, .failure, .bug) > :is(.admonition-title, summary)::before { background-color: var(--danger) !important; }
.md-search__input::placeholder { color: var(--texte-doux); opacity: 1; }
/* Focus clavier : anneau plein, 2 px décollés de 2 px. Mouvement arrêté sur demande du système. */
:focus-visible { outline: 2px solid transparent !important; border-radius: 2px; box-shadow: var(--anneau-focus) !important; }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
""" + (CHARTE / "mkdocs-icones.css").read_text(encoding="utf-8"))
ecrire("hibou-docs/.markdownlint-cli2.yaml", """
config:
  default: true
  MD013: false          # pas de limite de longueur de ligne
  MD033: false          # commentaires de consigne et balises simples autorisés
  MD041: false          # l’en-tête YAML précède le titre
globs: ["docs/**/*.md"]
""")
ecrire("hibou-docs/outils/verifier_sections.py", '''
"""Vérifie que chaque document contient les sections de son template, dans l'ordre."""
import pathlib, re, sys, yaml

import procedures   # même dossier (outils)

def entete(texte):
    m = re.match(r"^---\\n(.*?)\\n---\\n", texte, re.S)
    return (yaml.safe_load(m.group(1)) or {}) if m else {}

templates = {p.stem: entete(p.read_text()) for p in pathlib.Path("templates").glob("*.md")}
erreurs = 0
for doc in sorted(pathlib.Path("docs").rglob("*.md")):
    texte = doc.read_text()
    tid = entete(texte).get("modele")
    if not tid:
        continue
    if tid not in templates:
        print(f"{doc} : template inconnu « {tid} ». Choisis parmi {', '.join(sorted(templates))}.")
        erreurs += 1
        continue
    titres = [t.strip() for t in re.findall(r"^## (.+)$", texte, re.M)]
    attendues = templates[tid]["sections"]
    manquantes = [s for s in attendues if s not in titres]
    if manquantes:
        print(f"{doc} : sections manquantes : {', '.join(manquantes)}.")
        erreurs += 1
    elif [t for t in titres if t in attendues] != attendues:
        print(f"{doc} : sections dans le désordre. Ordre attendu : {', '.join(attendues)}.")
        erreurs += 1
    if "<!--" in texte:
        print(f"{doc} : il reste des consignes du template à remplacer.")
        erreurs += 1

for e in procedures.procedures("docs")[1]:
    print(e)
    erreurs += 1

print(f"{erreurs} problème(s)." if erreurs else "Sections conformes.")
sys.exit(1 if erreurs else 0)
''')
ecrire("hibou-docs/outils/rendre_schemas.sh", """
#!/usr/bin/env bash
# Valide chaque schéma Mermaid et le remplace par une image SVG avant la construction du site.
set -euo pipefail
shopt -s globstar nullglob
n=0
for f in docs/**/*.md; do
  grep -q '^```mermaid' "$f" || continue
  mmdc -q -p /etc/puppeteer.json -c outils/mermaid.json -i "$f" -o "$f" -e svg -b transparent
  n=$((n + 1))
done
echo "Schémas rendus dans $n document(s)."
""")
ecrire("hibou-docs/.forgejo/workflows/documentation.yml", """
name: Documentation
on:
  push:
    branches: [main]
  pull_request:

jobs:
  documentation:
    runs-on: hibou-docs
    steps:
      # Pas d’action externe : on récupère le dépôt directement depuis Forgejo.
      - name: Récupérer le dépôt
        run: |
          branche="${GITHUB_HEAD_REF:-$GITHUB_REF_NAME}"
          git clone --depth 1 --branch "$branche" "http://jeton:${{ github.token }}@forgejo:3000/${{ github.repository }}.git" depot
      - name: Style Markdown
        working-directory: depot
        run: markdownlint-cli2
      - name: Sections des templates
        working-directory: depot
        run: python3 outils/verifier_sections.py
      - name: Schémas Mermaid
        working-directory: depot
        run: bash outils/rendre_schemas.sh
      # Pages réservées à une équipe (0.19.0) : hors du menu, et la carte .equipes.json dit à Caddy qui peut les lire.
      - name: Construire le site
        working-directory: depot
        run: |
          python3 outils/equipes.py config
          mkdocs build --strict -f mkdocs-equipes.yml -d ../site
          python3 outils/equipes.py carte ../site
      # Alerte → procédure (0.14.0) : /alertes/<NomAlerte>/ mène à la page qui déclare l'alerte, sinon propose de la rédiger.
      - name: Pages des alertes
        working-directory: depot
        run: python3 outils/alertes.py ../site
      - name: Publier
        if: github.event_name == 'push'
        run: rsync -a --delete site/ /publication/
      # Partage réseau (composant « partage ») : copie lisible sans serveur (liens vers des fichiers, recherche hors ligne)
      # et sources Markdown. Sans le volume /partage, rien à faire.
      - name: Copie hors ligne pour le partage réseau
        if: github.event_name == 'push'
        working-directory: depot
        run: |
          [ -d /partage ] || { echo "Pas de partage réseau sur cette forge."; exit 0; }
          # Le compte « lecture » du partage voit tout : les pages réservées à une équipe n'y vont pas.
          rm -rf ../partage-src && cp -a . ../partage-src && cd ../partage-src && python3 outils/equipes.py retirer docs
          { echo 'INHERIT: mkdocs.yml'; echo 'use_directory_urls: false'; echo 'plugins:'; echo '  - search: { lang: fr }'; echo '  - offline'; } > mkdocs-partage.yml
          mkdocs build -f mkdocs-partage.yml -d ../hors-ligne
          python3 outils/hors_ligne.py ../hors-ligne
          rsync -a --delete ../hors-ligne/ /partage/site/
          rsync -a --delete --exclude 'assets/' docs/ /partage/markdown/
      - name: Mettre à jour la base de connaissances du chat
        if: github.event_name == 'push'
        working-directory: depot
        env:
          OWUI_URL: http://open-webui:8080
          OWUI_CLE: ${{ secrets.OWUI_CLE }}
        run: python3 outils/synchroniser_owui.py docs
      # Procédures réutilisables (0.32.0) : les mêmes que dans le chat, pour Hibou · Code. Sans le volume /procedures, rien à faire.
      - name: Procédures réutilisables pour Hibou · Code
        if: github.event_name == 'push'
        working-directory: depot
        run: |
          [ -d /procedures ] || { echo "Pas de dossier de procédures sur cette forge."; exit 0; }
          python3 outils/procedures.py docs /procedures
""")

# ─── Open WebUI : un modèle par template ────────────────────────────────────
CONSIGNE = """Tu es Hibou, assistant de rédaction technique. Tu écris en français, avec un ton calme, précis et sobre : phrases courtes, aucun point d’exclamation, aucun émoji, aucun superlatif. Tu tutoies la personne. Dans les documents, les étapes et consignes sont à l’infinitif (« Vérifier l’espace libre »), jamais au vouvoiement.

La personne te donne un sujet, et parfois des notes, des captures ou des documents. Tu produis UN document Markdown complet qui suit exactement le template ci-dessous :
- recopie l’en-tête YAML (dont `modele`) en remplaçant seulement `titre`, et ajoute `date: {{{{CURRENT_DATE}}}}` (date du jour, ne l’invente pas) ;
- garde toutes les sections `##`, dans le même ordre et avec les mêmes intitulés ;
- remplace chaque consigne en commentaire `<!-- -->` par le contenu ; n’en laisse aucune ;
- pour un schéma, utilise un bloc ```mermaid valide ;
- si la personne demande un fichier (Word, PDF, PowerPoint, Excel), appelle l’outil exporter_document avec le document complet en Markdown et le format voulu ;
- blocs de code : une ligne vide avant et après, et le langage indiqué (```bash, ```text) ; adresses entre chevrons <https://…> ou dans du code ;
- n’invente ni commande, ni version, ni chiffre : si une information manque, écris « À compléter : » suivi de ce qu’il faut fournir.

Si la personne fournit son propre gabarit (titres, sections, tableaux), suis le sien à la place du template ci-dessous : mêmes titres dans le même ordre, mêmes tableaux, mêmes règles d’écriture ; garde seulement `titre` et `date` dans l’en-tête YAML, sans `modele`. Ne rends jamais un gabarit vide : chaque section est remplie avec les faits donnés, ou porte « À compléter : ».

Avant de rédiger, si le sujet est trop vague pour remplir les sections, pose au plus trois questions. Appuie-toi sur les documents des bases de connaissances (modèles Hibou, recommandations de sécurité) quand ils sont pertinents, et cite-les. Quand le document est prêt, demande à la personne, en la tutoyant, si elle veut le publier dans la documentation (« Veux-tu que je la publie dans la documentation ? »). Publie seulement après son accord explicite, avec l’outil publier_document et le chemin `docs/{dossier}/<nom-en-minuscules-sans-accent>.md`. Pour modifier un document déjà publié, lis-le d’abord (outil lire_document), puis propose la nouvelle version complète (outil mettre_a_jour_document). Ne nomme jamais tes outils dans tes réponses.

Template « {titre} » :

{template}"""

DOSSIERS = {'procedure': 'procedures', 'fiche-technique': 'fiches-techniques', 'guide-utilisateur': 'guides', 'architecture': 'architecture', 'decision': 'decisions'}   # dossier de publication de chaque type de document
modeles = []
DESTINATAIRES = {'équipe technique': 'l’équipe technique'}   # public au singulier : article propre
for tid, titre, public, _ in TEMPLATES:
    tpl = (OUT / f"hibou-docs/templates/{tid}.md").read_text()
    modeles.append({
        "id": f"hibou-{tid}",
        "name": f"Hibou · {titre}",
        "base_model_id": "gemma-4-26b",
        "meta": {"description": f"Rédige un document « {titre} » pour {DESTINATAIRES.get(public, 'les ' + public)}, à partir d’un sujet.",
                 "profile_image_url": "/static/hibou/symbole-sur-nuit.svg",
                 "toolIds": ["publier_forgejo", "exporter_document"],
                 "capabilities": {"vision": True, "citations": True}},
        "params": {"system": CONSIGNE.format(titre=titre, template=tpl, dossier=DOSSIERS[tid]), "temperature": 0.3, "top_p": 0.8},
        "is_active": True,
    })
ecrire("open-webui/modeles-hibou.json", json.dumps(modeles, ensure_ascii=False, indent=2) + "\n")

# Assistant unique « Hibou » : les gabarits lui arrivent par un outil, à la demande (un seul dans le contexte, pas les cinq).
REGLES = "La personne te donne un sujet" + CONSIGNE.split("La personne te donne un sujet", 1)[1].split("Template « {titre} »", 1)[0]
REGLES = REGLES.replace("le template ci-dessous", "le gabarit ci-dessous").replace("{{{{CURRENT_DATE}}}}", "{{CURRENT_DATE}}")
# La consigne d'écriture des documents (infinitif, jamais « vous ») restait dans le premier paragraphe de CONSIGNE (0.11.1, B135).
REGLES = ("Dans le document, les étapes et consignes sont à l’infinitif (« Vérifier l’espace libre ») et le texte ne s’adresse jamais au "
          "lecteur par « vous » ni « tu » (« Pour vérifier l’état, lancer… », pas « vous pouvez lancer… »).\n\n" + REGLES)
GABARITS = {tid: {"titre": titre, "public": DESTINATAIRES.get(public, "les " + public), "dossier": DOSSIERS[tid],
                  "template": (OUT / f"hibou-docs/templates/{tid}.md").read_text()} for tid, titre, public, _ in TEMPLATES}
OUTIL_GABARITS = '''"""
title: Gabarits de la documentation
author: Hibou
version: 1.2.0
description: Donne à l’assistant Hibou le gabarit d’un type de document (procédure, fiche technique, guide, architecture, décision) et ses règles d’écriture.
"""
# Fichier généré par generer-amorces.py depuis hibou-docs/templates : ne pas modifier à la main.
import datetime, json, unicodedata

GABARITS = json.loads(%r)
REGLES = %r
SYNONYMES = {"fiche": "fiche-technique", "guide": "guide-utilisateur", "note": "decision", "note-de-decision": "decision",
             "document-d-architecture": "architecture", "dossier-d-architecture": "architecture", "mode-operatoire": "procedure"}


def normaliser(texte: str) -> str:
    t = unicodedata.normalize("NFKD", texte.lower().replace("’", " ").replace("'", " ")).encode("ascii", "ignore").decode()
    return "-".join(t.split())


async def en_direct(cle: str):
    """Gabarit de hibou-docs (templates/<type>.md) lu au moment de la demande (0.14.0) : une modification fusionnée sert tout
    de suite, sans mise à jour de forge. None si hibou-docs ne répond pas : le gabarit embarqué sert alors."""
    try:
        import base64, inspect, requests
        from open_webui.models.tools import Tools as OutilsOWUI
        v = OutilsOWUI.get_tool_valves_by_id("publier_forgejo")
        v = (await v if inspect.isawaitable(v) else v) or {}
        if not v.get("jeton"):
            return None
        r = requests.get(f"{v.get('forgejo_url', '').rstrip('/')}/api/v1/repos/{v.get('depot', 'hibou/hibou-docs')}/contents/templates/{cle}.md",
                         headers={"Authorization": f"token {v['jeton']}"}, timeout=10)
        return base64.b64decode(r.json().get("content") or "").decode() or None if r.ok else None
    except Exception:  # noqa: BLE001 — hors d'Open WebUI (autotest) ou forge injoignable
        return None


class Tools:
    async def gabarit(self, type_document: str) -> str:
        """
        Donne le gabarit à suivre pour rédiger ou reprendre un document de la documentation, avec ses règles et son dossier de publication.
        :param type_document: procedure, fiche-technique, guide-utilisateur, architecture ou decision.
        """
        cle = normaliser(type_document)
        cle = SYNONYMES.get(cle, cle)
        g = GABARITS.get(cle) or next((v for k, v in GABARITS.items() if k in cle or cle in k), None)
        if not g:
            return "Type inconnu. Types possibles : " + ", ".join(GABARITS) + ". Demande à la personne lequel convient."
        # {{CURRENT_DATE}} n'est remplacé par Open WebUI que dans les consignes système : ici, la date est écrite en clair, et déjà
        # dans l'en-tête du gabarit (le modèle oubliait la ligne ou inventait la date, 0.11.1).
        jour = datetime.date.today().isoformat()
        template = ((await en_direct(cle)) or g["template"]).replace("\\ntitre: ", f"\\ndate: {jour}\\ntitre: ", 1)
        return (f"Gabarit « {g['titre']} » (pour {g['public']}).\\n\\n" + REGLES.replace("{dossier}", g["dossier"])
                + f"\\nGabarit « {g['titre']} » :\\n\\n{template}").replace("{{CURRENT_DATE}}", jour)
''' % (json.dumps(GABARITS, ensure_ascii=False), REGLES)
(OUT / "open-webui/gabarits.py").write_text(OUTIL_GABARITS)

ecrire("open-webui/publier_forgejo.py", '''
"""
title: Publier dans Forgejo
author: Hibou
version: 0.4.4
description: Publie un document Markdown dans hibou-docs, lit un document publié ou en propose une nouvelle version, toujours par pull request.
"""
import base64, datetime, re
import requests
from pydantic import BaseModel, Field


URL_NUE = re.compile(r"(?<![<(`\\[])\\bhttps?://[^\\s<>()`]+[^\\s<>()`.,;:!?]")


# Dossier de publication de chaque gabarit (champ « modele » de l’en-tête) : le site et le runner les attendent là.
DOSSIERS = {"procedure": "procedures", "fiche-technique": "fiches-techniques", "guide-utilisateur": "guides",
             "architecture": "architecture", "decision": "decisions"}


def ranger(chemin: str, contenu: str) -> str:
    """Chemin corrigé d’après le gabarit du document : un petit modèle oublie souvent le dossier (docs/x.md)."""
    m = re.match(r"^---\\n(.*?)\\n---", contenu, re.S)
    gabarit = re.search(r"^modele:\\s*([a-z-]+)\\s*$", m.group(1), re.M) if m else None
    dossier = DOSSIERS.get(gabarit.group(1)) if gabarit else None
    if not dossier or chemin.startswith(f"docs/{dossier}/"):
        return chemin
    return f"docs/{dossier}/{chemin.rsplit('/', 1)[-1]}"


def normaliser(md: str) -> str:
    """Règles du runner (markdownlint) qu'un petit modèle oublie : langage et lignes vides autour des blocs de code,
    adresses nues entre chevrons, un seul saut de ligne final. Un bloc de code placé sous une étape numérotée est
    indenté sous elle : sinon la liste s'arrête au bloc et l'étape suivante (« 4. ») est refusée (MD029) et mal
    numérotée sur le site. Le texte lui-même n'est pas touché."""
    sortie, dans_bloc, fermeture, etape, retrait = [], False, "", "", ""
    lignes = md.replace("\\r\\n", "\\n").split("\\n")
    for i, l in enumerate(lignes):
        m = re.match(r"^(\\s*)(`{3,}|~{3,})(.*)$", l)
        if m and not dans_bloc:
            dans_bloc, fermeture = True, m.group(2)
            retrait = etape if not m.group(1) else ""
            if sortie and sortie[-1].strip():
                sortie.append("")
            sortie.append(retrait + (l if m.group(3).strip() else f"{m.group(1)}{m.group(2)}text"))
            continue
        if m and dans_bloc and m.group(2).startswith(fermeture[0]) and len(m.group(2)) >= len(fermeture) and not m.group(3).strip():
            dans_bloc = False
            sortie.append(retrait + l)
            if i + 1 < len(lignes) and lignes[i + 1].strip():
                sortie.append("")
            continue
        if dans_bloc:
            l = retrait + l if l.strip() else l
        else:
            n = re.match(r"^\\d+\\.\\s+", l)
            if n:
                etape = " " * len(n.group(0))
            elif l.strip() and not l.startswith((" ", "\\t")):
                etape = ""
            # Hors code en ligne : les segments entre accents graves restent tels quels.
            l = "`".join(p if k % 2 else URL_NUE.sub(lambda u: f"<{u.group(0)}>", p) for k, p in enumerate(l.split("`")))
        sortie.append(l)
    return tableaux(espacer("\\n".join(sortie))).rstrip("\\n") + "\\n"


def cellules(l: str) -> list:
    """Cellules d'une ligne de tableau : une barre échappée (\\\\|) ou dans du code en ligne n'est pas un séparateur."""
    l = l.strip()
    if l.startswith("|"):
        l = l[1:]
    if l.endswith("|") and not l.endswith("\\\\|"):
        l = l[:-1]
    sortie, cur, code, i = [], "", False, 0
    while i < len(l):
        c = l[i]
        if c == "\\\\" and i + 1 < len(l):
            cur += l[i:i + 2]; i += 2; continue
        if c == "`":
            code = not code
        if c == "|" and not code:
            sortie.append(cur.strip()); cur = ""
        else:
            cur += "\\\\|" if c == "|" else c   # GFM coupe aussi dans le code en ligne
        i += 1
    return sortie + [cur.strip()]


def tableaux(md: str) -> str:
    """Tableaux au style « compact » de markdownlint (0.22.0, MD055, MD056, MD060) : barres en début et fin, une espace
    de chaque côté des cellules, séparateurs « --- » (deux-points d'alignement gardés), autant de cellules que l'en-tête.
    Un modèle écrit souvent « |a|b| » : la CI refusait alors la pull request. Hors blocs de code."""
    lignes, dans_bloc, i = md.split("\\n"), False, 0
    sep = re.compile(r"^\\s*\\|?\\s*:?-+:?\\s*(\\|\\s*:?-+:?\\s*)*\\|?\\s*$")
    while i < len(lignes):
        l = lignes[i]
        if re.match(r"^\\s*(`{3,}|~{3,})", l):
            dans_bloc = not dans_bloc
        elif not dans_bloc and "|" in l and i + 1 < len(lignes) and "|" in lignes[i + 1] and sep.match(lignes[i + 1]) \\
                and "-" in lignes[i + 1]:
            entete = cellules(l)
            n = len(entete)
            def ligne(c):
                c = (c + [""] * n)[:n] if len(c) < n else c[:n - 1] + [" | ".join(c[n - 1:])] if len(c) > n else c
                return "|" + "|".join(f" {x} " if x else " " for x in c) + "|"   # cellule vide : une seule espace
            al = [(":" if s.startswith(":") else "") + "---" + (":" if s.endswith(":") and len(s) > 1 else "")
                  for s in cellules(lignes[i + 1])]
            al = (al + ["---"] * n)[:n]
            lignes[i], lignes[i + 1] = ligne(entete), "| " + " | ".join(al) + " |"
            j = i + 2
            while j < len(lignes) and lignes[j].strip() and "|" in lignes[j]:
                lignes[j] = ligne(cellules(lignes[j])); j += 1
            if i > 0 and lignes[i - 1].strip():
                lignes.insert(i, ""); j += 1   # MD058 : lignes vides autour du tableau
            if j < len(lignes) and lignes[j].strip():
                lignes.insert(j, "")
            i = j
            continue
        i += 1
    return "\\n".join(lignes)


def espacer(md: str) -> str:
    """Titres et listes au goût de markdownlint (0.14.0) : puce « - » suivie d'un espace (MD004, MD030), sous-liste à puces
    indentée de 2 (MD007), lignes vides autour des titres (MD022) et des listes (MD032). Hors blocs de code et tableaux."""
    sortie, dans_bloc, prec_liste = [], False, False
    puce = re.compile(r"^(\\s*)([*+-]|\\d+[.)])\\s+(?=\\S)")
    for l in md.split("\\n"):
        if re.match(r"^\\s*(`{3,}|~{3,})", l):
            dans_bloc = not dans_bloc
            sortie.append(l); prec_liste = False
            continue
        if dans_bloc:
            sortie.append(l); continue
        m = puce.match(l)
        if m and not re.match(r"^\\s*[*+-]\\s*[*+-]\\s*[*+-]\\s*$", l):   # pas une ligne de séparation « * * * »
            retrait, marque = m.group(1), m.group(2)
            if marque in "*+":
                marque = "-"
            if marque == "-" and len(retrait) >= 4 and len(retrait) % 4 == 0 and not (sortie and re.match(r"^\\s*\\d+[.)] ", next(
                    (x for x in reversed(sortie) if x.strip() and len(x) - len(x.lstrip()) < len(retrait)), ""))):
                retrait = " " * (len(retrait) // 2)   # sous-liste d'une liste à puces : 4 → 2
            if not prec_liste and sortie and sortie[-1].strip() and not sortie[-1].startswith((" ", "\\t")):
                sortie.append("")
            sortie.append(f"{retrait}{marque} " + l[m.end():]); prec_liste = True
            continue
        if re.match(r"^#{1,6}\\s", l):
            if sortie and sortie[-1].strip():
                sortie.append("")
            sortie.append(l); sortie.append(""); prec_liste = False
            continue
        if prec_liste and l.strip() and not l.startswith((" ", "\\t")):
            sortie.append("")   # fin de liste sans ligne vide
        if not l.strip():
            prec_liste = False   # la ligne vide ferme déjà la liste
            if sortie and not sortie[-1].strip():
                continue   # une seule ligne vide de suite (MD012)
        sortie.append(l)
        if l.strip():
            prec_liste = prec_liste and l.startswith((" ", "\\t"))
    return "\\n".join(sortie)


class Tools:
    class Valves(BaseModel):
        forgejo_url: str = Field("https://forge.hibou.lan", description="Adresse de Forgejo.")
        depot: str = Field("hibou/hibou-docs", description="Dépôt cible, organisation/nom.")
        jeton: str = Field("", description="Jeton du compte hibou-redac (donné par « hibou configurer »).")

    def __init__(self):
        self.valves = self.Valves()

    def _api(self, methode, chemin, **kw):
        r = requests.request(methode, f"{self.valves.forgejo_url}/api/v1/repos/{self.valves.depot}{chemin}",
                             headers={"Authorization": f"token {self.valves.jeton}"}, timeout=30, **kw)
        r.raise_for_status()
        return r.json() if r.content else {}

    def publier_document(self, titre: str, chemin: str, contenu: str, __user__: dict = {}) -> str:
        """
        Publie un document Markdown dans Forgejo et ouvre une pull request à relire.
        :param titre: Titre du document, utilisé pour la pull request.
        :param chemin: Chemin du fichier dans le dépôt, sous docs/, terminé par .md (ex. docs/procedures/sauvegarde-forgejo.md).
        :param contenu: Le document Markdown complet, en-tête YAML compris.
        :return: L’adresse de la pull request, ou ce qu’il faut corriger.
        """
        if not self.valves.jeton:
            return "Aucun jeton configuré. Renseigne-le dans les réglages de l’outil."
        if not re.fullmatch(r"docs/[a-z0-9][a-z0-9/_-]*\\.md", chemin) or ".." in chemin:
            return "Chemin refusé. Utilise docs/<dossier>/<nom-en-minuscules>.md, sans espace ni accent."
        contenu = normaliser(contenu)
        if not contenu.startswith("---"):
            return "Le document doit commencer par son en-tête YAML (modele, titre)."
        chemin = ranger(chemin, contenu)
        if "<!--" in contenu:  # gabarit renvoyé tel quel : le runner le refuserait, autant le dire avant d’ouvrir la PR
            return "Le document contient encore des consignes du template (<!-- … -->). Remplace chacune par le contenu, puis publie à nouveau."
        auteur = (__user__ or {}).get("name") or "inconnu"
        courriel = (__user__ or {}).get("email") or ""
        # Une branche par personne (redaction/<personne>/…) ; le site docs montre tout ce qui est fusionné dans main.
        personne = re.sub(r"[^a-z0-9-]", "-", (courriel.split("@")[0] or auteur).lower()).strip("-")[:30] or "inconnu"
        branche = f"redaction/{personne}/" + re.sub(r"[^a-z0-9-]", "-", chemin[5:-3])[:50].rstrip("-") + datetime.datetime.now().strftime("-%Y%m%d%H%M")
        try:
            self._api("POST", "/branches", json={"new_branch_name": branche, "old_branch_name": "main"})
            self._api("POST", f"/contents/{chemin}", json={
                "branch": branche, "message": f"Rédaction : {titre}",
                **({"author": {"name": auteur, "email": courriel}} if courriel else {}),
                "content": base64.b64encode(contenu.encode()).decode()})
            pr = self._api("POST", "/pulls", json={
                "head": branche, "base": "main", "title": titre,
                "body": f"Demandé par {auteur}" + (f" ({courriel})" if courriel else "") + ", rédigé avec Hibou. Le runner vérifie le style, les sections et les schémas."})
        except requests.HTTPError as e:
            try:   # branche créée juste avant le refus : elle resterait vide dans hibou-docs
                self._api("DELETE", "/branches/" + requests.utils.quote(branche, safe=""))
            except requests.HTTPError:
                pass
            existe = False
            if e.response is not None and e.response.status_code == 422:   # 422 : fichier déjà là, ou autre refus (à dire tel quel)
                try:
                    existe = bool(self._api("GET", f"/contents/{chemin}?ref=main"))
                except requests.HTTPError:
                    pass
            if not existe:
                detail = (e.response.text[:200] if e.response is not None else str(e)).strip()
                return f"Forgejo a refusé la publication de {chemin} ({detail}). Vérifie le jeton et le dépôt dans les réglages de l’outil."
            return "Ce fichier existe déjà : lis-le avec lire_document, puis propose une nouvelle version avec mettre_a_jour_document."
        return f"J’ai ouvert la pull request : {pr.get('html_url')} (document : {chemin})"

    def _branche(self, chemin, courriel, auteur, prefixe=""):
        personne = re.sub(r"[^a-z0-9-]", "-", (courriel.split("@")[0] or auteur).lower()).strip("-")[:30] or "inconnu"
        return f"redaction/{personne}/{prefixe}" + re.sub(r"[^a-z0-9-]", "-", chemin[5:-3])[:50].rstrip("-") + datetime.datetime.now().strftime("-%Y%m%d%H%M")

    def lire_document(self, chemin: str) -> str:
        """
        Lit un document déjà publié dans la documentation (branche main de hibou-docs), pour le relire ou le mettre à jour.
        :param chemin: Chemin du fichier dans le dépôt, sous docs/, terminé par .md (ex. docs/procedures/sauvegarde-forgejo.md).
        :return: Le contenu Markdown du document, ou la raison de l’échec.
        """
        if not re.fullmatch(r"docs/[a-z0-9][a-z0-9/_-]*\\.md", chemin) or ".." in chemin:
            return "Chemin refusé. Utilise docs/<dossier>/<nom-en-minuscules>.md."
        try:
            r = self._api("GET", f"/contents/{chemin}?ref=main")
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                return "Ce document n’existe pas dans la documentation publiée."
            return f"Forgejo a refusé la lecture ({e})."
        return base64.b64decode(r.get("content", "")).decode()

    def mettre_a_jour_document(self, titre: str, chemin: str, contenu: str, resume: str = "", __user__: dict = {}) -> str:
        """
        Propose une nouvelle version d’un document déjà publié, par une pull request à relire. Lis-le d’abord avec lire_document.
        :param titre: Titre du document.
        :param chemin: Chemin du fichier existant, sous docs/, terminé par .md.
        :param contenu: Le document Markdown complet, en-tête YAML compris, dans sa nouvelle version.
        :param resume: Ce qui change, en une ou deux phrases.
        :return: L’adresse de la pull request, ou ce qu’il faut corriger.
        """
        if not self.valves.jeton:
            return "Aucun jeton configuré. Renseigne-le dans les réglages de l’outil."
        if not re.fullmatch(r"docs/[a-z0-9][a-z0-9/_-]*\\.md", chemin) or ".." in chemin:
            return "Chemin refusé. Utilise docs/<dossier>/<nom-en-minuscules>.md."
        contenu = normaliser(contenu)
        if not contenu.startswith("---"):
            return "Le document doit commencer par son en-tête YAML (modele, titre)."
        if "<!--" in contenu:
            return "Le document contient encore des consignes du template (<!-- … -->). Remplace chacune par le contenu, puis propose à nouveau."
        auteur = (__user__ or {}).get("name") or "inconnu"
        courriel = (__user__ or {}).get("email") or ""
        branche = self._branche(chemin, courriel, auteur, "maj-")
        try:
            sha = self._api("GET", f"/contents/{chemin}?ref=main").get("sha")
        except requests.HTTPError:
            return "Ce document n’existe pas encore : publie-le comme un nouveau document."
        try:
            self._api("POST", "/branches", json={"new_branch_name": branche, "old_branch_name": "main"})
            self._api("PUT", f"/contents/{chemin}", json={
                "branch": branche, "sha": sha, "message": f"Mise à jour : {titre}",
                "content": base64.b64encode(contenu.encode()).decode(),
                **({"author": {"name": auteur, "email": courriel}} if courriel else {})})
            pr = self._api("POST", "/pulls", json={
                "head": branche, "base": "main", "title": f"Mise à jour : {titre}",
                "body": (resume + "\\n\\n" if resume else "") + f"Demandé par {auteur}" + (f" ({courriel})" if courriel else "")
                        + ", rédigé avec Hibou. Le runner vérifie le style, les sections et les schémas."})
        except requests.HTTPError as e:
            try:   # pas de branche vide laissée dans hibou-docs
                self._api("DELETE", f"/branches/{requests.utils.quote(branche, safe='')}")
            except requests.RequestException:
                pass
            return f"Forgejo a refusé la mise à jour ({e}). Vérifie le jeton et le dépôt dans les réglages de l’outil."
        return f"J’ai ouvert la pull request de mise à jour : {pr.get('html_url')}"
''')
generes = sorted(p.relative_to(OUT) for p in OUT.rglob("*") if p.is_file())
ecarts = [f for f in generes if not (AMORCES / f).exists() or not filecmp.cmp(OUT / f, AMORCES / f, shallow=False)]
if "--ecrire" in sys.argv:
    for f in ecarts:
        (AMORCES / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(OUT / f, AMORCES / f)
    print(f"{len(generes)} fichiers générés, {len(ecarts)} recopié(s) dans {AMORCES}")
else:
    print(f"{len(generes)} fichiers générés dans {OUT}, {len(ecarts)} différent(s) de {AMORCES}" + "".join(f"\n  {f}" for f in ecarts))
shutil.rmtree(OUT, ignore_errors=True) if "--ecrire" in sys.argv or not ecarts else None
sys.exit(1 if ecarts and "--ecrire" not in sys.argv else 0)
