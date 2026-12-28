"""File d'envoi : chaque message est (destinataire, texte, urgent)."""
file = []


def envoyer(destinataire, texte, urgent):
    file.append((destinataire, texte, urgent))


def suivants():
    """Messages à envoyer, urgents d'abord, puis ordre d'arrivée."""
    return sorted(file, key=lambda m: not m[2])
