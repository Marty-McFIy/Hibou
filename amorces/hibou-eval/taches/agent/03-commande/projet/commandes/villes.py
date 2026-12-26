from collections import Counter

import sortie


def lancer(carnet, args):
    villes = Counter(p["ville"] for p in carnet if p.get("ville"))
    for ville, n in sorted(villes.items(), key=lambda x: (-x[1], x[0])):
        sortie.ligne(ville, n)
    if not villes:
        sortie.dire("Rien à signaler.")
    return 0 if villes else 1
