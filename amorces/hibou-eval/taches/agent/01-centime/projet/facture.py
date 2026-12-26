"""Factures : lignes, total, TVA."""
from outils.montants import arrondir


def total(lignes):
    """Somme des lignes (quantité, prix unitaire), chacune arrondie au centime."""
    return arrondir(sum(arrondir(q * p) for q, p in lignes))


def tva(montant, taux):
    return arrondir(montant * taux / 100)
