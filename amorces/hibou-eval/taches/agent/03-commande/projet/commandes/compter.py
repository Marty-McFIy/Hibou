import sortie


def lancer(carnet, args):
    sortie.dire(f"{len(carnet)} personnes" if carnet else "Rien à signaler.")
    return 0 if carnet else 1
