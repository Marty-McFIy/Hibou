from messages.envoi import envoyer as prevenir


def bienvenue(personne):
    prevenir(personne, "Bienvenue", urgent=False)


def mot_de_passe(personne):
    prevenir(personne, "Ton mot de passe expire demain", urgent=True)
