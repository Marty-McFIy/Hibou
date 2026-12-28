"""Banc automatique : essais faits à chaque version, avant et après la mise à jour."""
import os
MANUEL = [
    "Poste Windows et poste Linux d’une personne : l’installateur repasse par-dessus l’ancien, `hibou` (`hibou-code` avant la 0.35.0) et l’éditeur s’ouvrent.",
    "Regarder les captures : écrans justes en Nuit, en Brume et au téléphone.",
]
MOT = "marronnier"


def premier_mot():
    """Attente avant le premier mot du modèle, comme la ressent une personne : médiane de trois questions, modèle déjà chargé."""
    durees = []
    for i in range(4):
        _, _, aid, t0 = lancer("hibou", f"Réponds seulement par le nombre {i}.")
        fin = attendre(lambda: aid in debuts or aid in fins, 300, 0.1)
        assert fin, "aucune réponse en 5 min"
        durees.append(time.time() - t0)
        attendre(lambda: aid in fins, 300, 0.5)
    m = sorted(durees[1:])[1]   # la première question charge le modèle
    mesure("Premier mot du chat (s)", f"{m:.1f}")
    return f"{m:.1f} s"


def ancienne():
    """La conversation ouverte avant la mise à jour, sinon None."""
    for page in range(1, 41):   # N898 : toutes les pages ; les essais suivants poussent celle d’avant au-delà de la première
        liste = api("GET", f"/api/v1/chats/?page={page}")
        if not liste:
            return None
        for c in liste:
            for m in api("GET", f"/api/v1/chats/{c['id']}")["chat"]["history"]["messages"].values():
                if m["role"] == "assistant" and MOT in (m.get("content") or "").lower():
                    return c["id"]


def ecrire_avant():
    texte, *_ = discuter("hibou", f"Réponds seulement par le mot : {MOT}.")
    assert MOT in texte.lower(), f"réponse : « {extrait(texte)} »"


def relue():
    c = ancienne()
    assert c, "elle n’est plus dans le chat"
    ecran("conversation-avant", f"{CHAT}/c/{c}")
    return "ouverte, réponse intacte"


def selecteur():
    vus = sorted(m["name"] for m in modeles.values() if not (((m.get("info") or {}).get("meta") or {}).get("hidden")))
    assert set(vus) <= {"Hibou", "Hibou · Code"} and "Hibou" in vus, "proposés : " + ", ".join(vus)
    return ", ".join(vus)


def outils_docs():
    """La mise à jour propose les outils de hibou-docs par une pull request ; les essais suivants les attendent dans main."""
    n = [p["number"] for p in admin_forge("GET", "/repos/hibou/hibou-docs/pulls?state=open&limit=50") if p["head"]["ref"].startswith("hibou/outils-")]
    return f"{accepter(n[0])} fusionnée" if n else "déjà à jour"


def avant(role):
    if role == "a" and not SANS_DOC:
        controle("Avant : une conversation à retrouver", ecrire_avant)
        controle("Avant : premier mot du chat", premier_mot)


def apres(role):
    if role != "a":
        return
    for nom, url in (("accueil", f"https://accueil.{DOMAINE}/"), ("portail", f"https://accueil.{DOMAINE}/espace/"), ("chat", f"{CHAT}/"),
                     ("documentation", f"https://docs.{DOMAINE}/"), ("forge", f"{FORGE}/")):
        ecran(nom, url)
    controle("Outils de hibou-docs proposés par la mise à jour", outils_docs)
    if SANS_DOC:
        return
    controle("Sélecteur : « Hibou » et « Hibou · Code » seulement", selecteur)
    if os.environ.get("HIBOU_BANC_AVANT") == "0":   # passage sans l’étape « avant » : rien à retrouver
        resultat("saute", "Conversation d’avant la mise à jour", "non jouée : ce passage n’a pas l’étape « avant »")
    else:
        controle("Conversation d’avant la mise à jour", relue)
    controle("Premier mot du chat", premier_mot)
