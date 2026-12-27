#!/usr/bin/env python3
"""Vérifie, sans réseau, les liens locaux et les images de tous les fichiers Markdown du dépôt (fichier ou dossier existant),
et que le badge de version du README porte le numéro du script."""
import os
import re
import subprocess
import sys
from urllib.parse import unquote

LIEN = re.compile(r'!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)|(?:src|href|srcset)="([^"]+)"')
EXTERNE = ("http://", "https://", "mailto:", "#", "data:")


def fichiers_markdown():
    sortie = subprocess.run(["git", "ls-files", "*.md"], capture_output=True, text=True, check=True).stdout
    return [f for f in sortie.splitlines() if not f.startswith("amorces/hibou-docs/templates/")]


def sans_code(texte):
    """Retire les blocs et morceaux de code : un exemple de lien n'est pas un lien."""
    texte = re.sub(r"^(```|~~~).*?^\1", "", texte, flags=re.S | re.M)
    return re.sub(r"`[^`\n]*`", "", texte)


def main():
    erreurs = 0
    for f in fichiers_markdown():
        dossier = os.path.dirname(f)
        for m in LIEN.finditer(sans_code(open(f, encoding="utf-8").read())):
            cible = m.group(1) or m.group(2)
            if not cible or cible.startswith(EXTERNE) or "{" in cible or "<" in cible:
                continue
            chemin = os.path.normpath(os.path.join(dossier, unquote(cible.split("#", 1)[0].split("?", 1)[0])))
            if chemin and not os.path.exists(chemin):
                print(f"{f} : lien cassé vers {cible}")
                erreurs += 1
    version = re.search(r'^VERSION_HIBOU="([^"]+)"', open("hibou", encoding="utf-8").read(), re.M).group(1)
    badge = "docs/images/badge-version.svg"
    if set(re.findall(r"v(\d+\.\d+\.\d+)", open(badge, encoding="utf-8").read())) != {version}:
        print(f"{badge} : numéro à remplacer par v{version}")
        erreurs += 1
    print(f"{len(fichiers_markdown())} fichiers Markdown relus, {erreurs} erreur(s).")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
