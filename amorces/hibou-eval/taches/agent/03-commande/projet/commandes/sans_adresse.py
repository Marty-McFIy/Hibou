import sortie


def lancer(carnet, args):
    vides = sorted(p["nom"] for p in carnet if not (p.get("adresse") or "").strip())
    for nom in vides:
        sortie.dire(nom)
    if not vides:
        sortie.dire("Rien à signaler.")
    return 0 if vides else 1
