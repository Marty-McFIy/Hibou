import functools

from messages import envoi

lettre = functools.partial(envoi.envoyer, urgent=False)


def diffuser(abonnes, texte):
    for a in abonnes:
        lettre(a, texte)
