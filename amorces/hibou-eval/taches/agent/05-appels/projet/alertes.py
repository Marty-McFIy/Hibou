from messages import envoi


def disque_plein(serveur, admin):
    envoi.envoyer(admin, f"Disque plein sur {serveur}", True)


def certificat(serveur, admin, jours):
    envoi.envoyer(admin, f"Certificat de {serveur} : {jours} jours", jours < 7)
