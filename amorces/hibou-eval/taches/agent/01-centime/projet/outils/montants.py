"""Montants en euros."""


def arrondir(x, decimales=2):
    """Arrondi commercial au centime."""
    return round(x, decimales)


def afficher(x):
    """1234.5 devient « 1 234,50 € »."""
    entier, cents = f"{arrondir(x):,.2f}".split(".")
    return entier.replace(",", " ") + "," + cents + " €"
