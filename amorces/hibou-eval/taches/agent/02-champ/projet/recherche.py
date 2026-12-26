"""Recherche sans tenir compte des majuscules."""


def chercher(articles, mot):
    mot = mot.lower()
    return [a for a in articles if mot in a.code.lower() or mot in a.nom.lower() or mot in a.emplacement.lower()]
