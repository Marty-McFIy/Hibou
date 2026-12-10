"""Copie hors ligne du site (partage réseau) : aucune ressource externe.

Le plugin « offline » de mkdocs-material ajoute, pour la recherche sans serveur, un script chargé depuis unpkg.com.
On le remplace par la copie locale outils/iframe-worker-shim.js, avec un chemin relatif à chaque page.
Usage : python3 outils/hors_ligne.py <dossier du site construit>
"""
import os
import shutil
import sys

EXTERNE = "https://unpkg.com/iframe-worker/shim"
CIBLE = "assets/javascripts/iframe-worker-shim.js"


def main(site):
    ici = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(site, os.path.dirname(CIBLE)), exist_ok=True)
    shutil.copy(os.path.join(ici, "iframe-worker-shim.js"), os.path.join(site, CIBLE))
    n = 0
    for racine, _, fichiers in os.walk(site):
        for f in fichiers:
            if not f.endswith(".html"):
                continue
            p = os.path.join(racine, f)
            texte = open(p, encoding="utf-8").read()
            if EXTERNE not in texte:
                continue
            rel = os.path.relpath(os.path.join(site, CIBLE), racine).replace(os.sep, "/")
            open(p, "w", encoding="utf-8").write(texte.replace(EXTERNE, rel))
            n += 1
    restes = [os.path.join(r, f) for r, _, fs in os.walk(site) for f in fs
              if f.endswith(".html") and "://unpkg.com" in open(os.path.join(r, f), encoding="utf-8").read()]
    if restes:
        sys.exit(f"Ressources externes restantes : {restes[:3]}")
    print(f"Copie hors ligne : {n} pages sans ressource externe.")


if __name__ == "__main__":
    main(sys.argv[1])
