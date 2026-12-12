#!/usr/bin/env python3
"""Prépare les sources du site de documentation (GitHub Pages) dans _site_src/, à partir du README et de docs/.

Les pages gardent leurs liens relatifs du dépôt : ce script les réécrit vers leur place sur le site, ou vers GitHub
pour ce qui n'est pas publié sur le site (script, amorces, charte…). Rien n'est modifié dans le dépôt lui-même.
"""
import os
import re
import shutil
import subprocess

DEPOT = "https://github.com/Marty-McFIy/Hibou"
SORTIE = "_site_src"
LIEN = re.compile(r'(!?\[[^\]]*\]\(\s*<?)([^)\s>]+)(>?(?:\s+"[^"]*")?\s*\))|((?:src|href|srcset)=")([^"]+)(")')
EXTERNE = ("http://", "https://", "mailto:", "#", "data:")


def place(chemin: str):
    """Chemin d'un fichier du dépôt sur le site, ou None s'il n'y est pas publié."""
    fixes = {"README.md": "presentation.md", "docs/README.md": "documentation.md", "docs/captures/README.md": "captures/index.md",
             "CHANGELOG.md": "CHANGELOG.md", "CONTRIBUTING.md": "CONTRIBUTING.md", "SECURITY.md": "SECURITY.md"}
    if chemin in fixes:
        return fixes[chemin]
    if chemin.startswith("docs/"):
        return chemin[len("docs/"):]
    if chemin.startswith("charte/assets/Logos/"):
        return "assets/" + os.path.basename(chemin)
    return None


def reecrire(texte: str, source: str) -> str:
    dossier_src, dossier_site = os.path.dirname(source), os.path.dirname(place(source))

    def url(chemin_site):
        """Adresse d'une page sur le site (adresses en dossier : page.md → page/, index.md → dossier/)."""
        if chemin_site.endswith(".md"):
            base = chemin_site[:-3]
            return (os.path.dirname(base) + "/" if os.path.basename(base) == "index" else base + "/").lstrip("/")
        return chemin_site

    def un(cible, html=False):
        if not cible or cible.startswith(EXTERNE) or "{" in cible:
            return cible
        nom, _, ancre = cible.partition("#")
        cible_depot = os.path.normpath(os.path.join(dossier_src, nom))
        p = place(cible_depot) if os.path.isfile(cible_depot) else None
        if p and html:
            # HTML brut : MkDocs ne réécrit pas ses liens ; on vise l'adresse finale, relative à celle de la page.
            rel = os.path.relpath(url(p) or ".", os.path.dirname(url(place(source)).rstrip("/") + "/x") if url(place(source)) else ".")
            rel = rel + "/" if p.endswith(".md") and not rel.endswith("/") else rel
            return rel + ("#" + ancre if ancre else "")
        if p:
            return os.path.relpath(p, dossier_site or ".") + ("#" + ancre if ancre else "")
        sorte = "tree" if os.path.isdir(cible_depot) else "blob"
        return f"{DEPOT}/{sorte}/main/{cible_depot}" + ("#" + ancre if ancre else "")

    def remplacer(m):
        if m.group(2) is not None:
            return m.group(1) + un(m.group(2)) + m.group(3)
        return m.group(4) + un(m.group(5), html=True) + m.group(6)

    # Le code (blocs et morceaux) reste tel quel.
    morceaux = re.split(r"(^(?:```|~~~).*?^(?:```|~~~)[^\n]*$|`[^`\n]*`)", texte, flags=re.S | re.M)
    # <details> (repliables du README et des docs) : sur le site, le Markdown qu'ils contiennent (tableaux, gras, liens) doit être
    # interprété (extension md_in_html), sinon il s'affiche brut ; GitHub, lui, l'interprète sans attribut.
    return "".join(x if i % 2 else re.sub(r"<details>", '<details markdown="1">', LIEN.sub(remplacer, x)) for i, x in enumerate(morceaux))


def manuel(texte: str) -> str:
    """Le manuel a plusieurs titres de niveau 1 (une page PDF par partie) : sur le site, un seul titre et les parties en dessous."""
    lignes, code = [], False
    for ligne in texte.split("\n"):
        if ligne.startswith(("```", "~~~")):
            code = not code
        if not code and re.match(r"#{1,5} ", ligne):
            ligne = "#" + ligne
        lignes.append(ligne)
    texte = "\n".join(lignes)
    fin = texte.find("\n---", 4) if texte.startswith("---") else -1
    tete, corps = (texte[:fin + 4], texte[fin + 4:]) if fin > 0 else ("", texte)
    return tete + "\n\n# Manuel Hibou\n" + corps


def main():
    shutil.rmtree(SORTIE, ignore_errors=True)
    fichiers = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
    for f in fichiers:
        p = place(f)
        if not p:
            continue
        cible = os.path.join(SORTIE, p)
        os.makedirs(os.path.dirname(cible), exist_ok=True)
        if f.endswith(".md"):
            texte = reecrire(open(f, encoding="utf-8").read(), f)
            if f == "docs/manuel/Hibou-manuel.md":
                texte = manuel(texte)
            open(cible, "w", encoding="utf-8").write(texte)
        else:
            shutil.copyfile(f, cible)
    # Couleurs de la charte (nuit, ardoise, ambre) pour le thème du site.
    os.makedirs(os.path.join(SORTIE, "assets"), exist_ok=True)
    open(os.path.join(SORTIE, "assets", "site.css"), "w").write(
        ":root, [data-md-color-scheme=slate], [data-md-color-scheme=default] {\n"
        "  --md-primary-fg-color: #0F1420; --md-primary-fg-color--light: #2F3B52; --md-primary-fg-color--dark: #0F1420;\n"
        "  --md-accent-fg-color: #F2B544; }\n"
        "[data-md-color-scheme=slate] { --md-default-bg-color: #0F1420; --md-typeset-a-color: #F2B544; }\n"
        "[data-md-color-scheme=default] { --md-typeset-a-color: #8A5A00; }\n"
        "img.etroite, .etroite img { max-width: 360px; }\n"
        # Vitrine (site/accueil.html)
        ".hb-hero { background: #0F1420; color: #E8EAF0; text-align: center; padding: 3.5rem 1rem 3rem; }\n"
        ".hb-hero h1 { color: #E8EAF0; font-size: 2.6rem; letter-spacing: .3em; margin: .6rem 0 .2rem; text-transform: uppercase; }\n"
        ".hb-slogan { color: #F2B544; font-size: 1.5rem; font-weight: 700; margin: .3rem 0; }\n"
        ".hb-sous { max-width: 38rem; margin: .6rem auto 1.4rem; opacity: .85; }\n"
        ".hb-hero .md-button { margin: .25rem; color: #E8EAF0; border-color: #8A93A6; }\n"
        ".hb-hero .md-button--primary { background: #F2B544; border-color: #F2B544; color: #0F1420; }\n"
        ".hb-grille { display: grid; grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr)); gap: 1rem; margin: 1.5rem 0; }\n"
        ".hb-grille > * { border: 1px solid var(--md-default-fg-color--lightest); border-radius: .5rem; padding: .2rem 1rem; color: inherit; }\n"
        ".hb-grille h3 { margin-top: .8rem; }\n"
        ".hb-ligne { display: grid; grid-template-columns: 1fr 1.2fr; gap: 1.5rem; align-items: center; }\n"
        ".hb-inverse > img { order: -1; }\n"
        ".hb-ligne img, .hb-galerie img { border-radius: .4rem; box-shadow: 0 2px 12px #0004; width: 100%; }\n"
        ".hb-galerie { display: grid; grid-template-columns: repeat(auto-fit, minmax(22rem, 1fr)); gap: 1rem; }\n"
        ".hb-galerie figure { margin: 0; } .hb-galerie img { height: 14rem; object-fit: cover; object-position: top; }\n"
        "@media (max-width: 45em) { .hb-ligne { grid-template-columns: 1fr; } .hb-inverse > img { order: 0; } }\n")
    # Accueil : vitrine (site/accueil.html), avec la dernière version publiée lue dans le CHANGELOG.
    version = re.search(r"^## (\d+\.\d+\.\d+) — \d", open("CHANGELOG.md", encoding="utf-8").read(), re.M).group(1)
    open(os.path.join(SORTIE, "index.md"), "w", encoding="utf-8").write(
        f"---\ntemplate: accueil.html\nversion: {version}\ntitle: Accueil\nhide: [navigation, toc]\n---\n")
    print(f"Sources du site prêtes dans {SORTIE}/")


if __name__ == "__main__":
    main()
