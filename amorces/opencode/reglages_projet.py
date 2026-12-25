#!/usr/bin/env python3
"""reglages_projet.py <binaire OpenCode> : OPENCODE_DISABLE_PROJECT_CONFIG vaut aussi pour les extensions d'un projet.

OpenCode 1.19 a deux lectures des réglages d'un projet, et la seconde ignore cette variable. Sa liste de fichiers est
vidée dans le binaire, à longueur égale. Texte introuvable (nouvelle version) : arrêt, à revoir avant de livrer.
"""
import re, sys

LISTE = re.compile(rb'(?<=targets:\[)"\.opencode",\.\.\.[\w$]+\.toReversed\(\)(?=\])')


def corriger(b):
    b, n = LISTE.subn(lambda m: b"/*" + b"-" * (len(m[0]) - 4) + b"*/", b)
    return b, n


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as f:
        b, n = corriger(f.read())
    if n != 1:
        sys.exit(f"{sys.argv[1]} : lecture des réglages de projet trouvée {n} fois au lieu d'une.")
    with open(sys.argv[1], "r+b") as f:   # même longueur, mêmes droits
        f.write(b)
