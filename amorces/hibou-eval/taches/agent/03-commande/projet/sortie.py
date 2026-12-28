"""Tout ce qui s'affiche passe par ici."""
ecrit = []


def dire(texte):
    ecrit.append(texte)
    print(texte)


def ligne(gauche, droite):
    dire(f"{gauche:<30} {droite}")
