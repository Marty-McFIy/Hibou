"""Devis : remise puis total."""
from outils.montants import afficher, arrondir


def avec_remise(montant, pourcent):
    return arrondir(montant * (100 - pourcent) / 100)


def resume(montant, pourcent):
    return f"Total après remise : {afficher(avec_remise(montant, pourcent))}"
