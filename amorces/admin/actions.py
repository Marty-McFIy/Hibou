"""Hibou : liste fermée des actions de la page d'administration (0.20.0, #62).

Lue des deux côtés : par la page (forge) avant de signer une demande, et par l'hôte Proxmox avant de l'exécuter.
Une action hors de la liste, un paramètre manquant, en trop ou mal formé : refus. commande() donne la ligne « hibou … » à
lancer et ce qui part sur l'entrée standard après la phrase (mot de passe initial, fichier CSV) : jamais dans la ligne.
"""
import re

ID = r"[a-z][a-z0-9-]{1,30}"
EQUIPES = r"doc|dev|doc,dev|dev,doc"
COMPOSANTS = r"[a-z-]+(,[a-z-]+)*"
REGLES = r"[a-z][a-z0-9-]{2,40}=(seul|attendre)(,[a-z][a-z0-9-]{2,40}=(seul|attendre)){0,40}"
PROGRAMMATION_MAX = 7 * 86400   # une mise à jour se programme au plus 7 jours à l'avance
RETARD_MAX = 900                # partie plus de 15 min après l'heure dite (hôte éteint) : refusée, à reprogrammer

ACTIONS = {
    # nom: (libellé, {paramètre: expression}, paramètres facultatifs)
    "comptes-ajouter": ("Ajouter une personne", {"id": ID, "courriel": r"[^@\s|;]+@[^@\s|;]+", "equipes": EQUIPES, "mdp": r"[^|\n]{14,128}"}, {"rang": r"[0-9]{1,4}"}),
    "comptes-importer": ("Ajouter plusieurs personnes (CSV)", {"csv": r"[^\x00]{1,200000}"}, {}),
    "comptes-equipes": ("Changer les équipes", {"id": ID, "equipes": EQUIPES}, {}),
    "comptes-priorite": ("Changer la priorité", {"id": ID, "rang": r"[0-9]{1,4}"}, {}),
    "comptes-nouvelle-cle": ("Nouvelle clé d'API", {"id": ID}, {}),
    "comptes-retirer": ("Retirer une personne", {"id": ID}, {}),
    # N833 : tickets et pages d'une personne donnés à une autre, avant son départ ; comptes de l'annuaire compris.
    "comptes-confier": ("Confier ses tickets et ses pages", {"id": r"[a-z0-9][a-z0-9._-]{1,39}", "autre": r"[a-z0-9][a-z0-9._-]{1,39}"}, {}),
    # N651 : compte de la liste, de Forgejo ou de l'annuaire (point et soulignement permis dans son identifiant).
    "comptes-administrateur": ("Rôle administrateur", {"id": r"[a-z0-9][a-z0-9._-]{1,39}", "donner": r"oui|non"}, {}),
    "composants": ("Composants installés", {"liste": COMPOSANTS}, {}),
    "mettre-a-jour": ("Mettre à jour", {"role": r"forge|doc|dev|tout"}, {}),
    "diagnostic": ("Diagnostic", {}, {}),
    "essai": ("Essai de bout en bout", {}, {}),
    "essai-restauration": ("Essai de restauration", {}, {}),
    "bench": ("Banc d'essai des performances", {}, {"confirmer": r"oui"}),
    "renouveler-secrets": ("Renouveler les secrets", {}, {}),
    # 0.34.0 : renouvellement seul (N532), sauvegarde complète et retour à une sauvegarde (N533). « volume » : nom que Proxmox
    # donne à la sauvegarde ; hibou restaurer le compare à la liste du stockage, il ne sert jamais de chemin.
    "secrets-auto": ("Renouvellement automatique des secrets", {"jours": r"non|30|90|180"}, {}),
    "sauvegarder": ("Sauvegarder forge", {}, {}),
    "restaurer": ("Remettre forge à une sauvegarde", {"volume": r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}:backup/[A-Za-z0-9._:/-]{1,120}", "confirmer": r"restaurer"}, {}),
    "maintenance-annoncer": ("Afficher le bandeau de maintenance", {"message": r"[^\n\x00]{1,300}"}, {}),
    "maintenance-retirer": ("Retirer le bandeau", {}, {}),
    # 0.24.0 (#70) : changements préparés par Hibou · Infra, appliqués ou refusés en un clic, le matin.
    "nuit-appliquer": ("Appliquer un changement préparé", {"id": r"[0-9]{8}-[0-9]{1,4}"}, {}),
    "nuit-refuser": ("Refuser un changement préparé", {"id": r"[0-9]{8}-[0-9]{1,4}"}, {}),
    # 0.25.0 (#71) : retour arrière d'un changement appliqué seul, arrêt d'urgence et reprise.
    "nuit-annuler": ("Revenir en arrière sur un changement appliqué", {"id": r"[0-9]{8}-[0-9]{1,4}"}, {}),
    "nuit-arreter": ("Arrêt d'urgence de Hibou · Infra", {}, {}),
    "nuit-reprendre": ("Reprendre Hibou · Infra", {}, {}),
    # 0.25.0 (#83) : règles « Seul » / « Attendre mon accord » par action typée nommée (jamais de règle générale) ;
    # mise à jour programmée : partie à l'heure dite (« quand », secondes depuis 1970), annulable avant.
    "nuit-autonomie": ("Changer les règles d'autonomie", {"regles": REGLES}, {}),
    "mettre-a-jour-programmee": ("Mise à jour programmée", {"role": r"forge|doc|dev|tout", "quand": r"[0-9]{10}"}, {}),
}
QUI = r"[A-Za-z0-9._@-]{1,64}"
# Réservées au compte administrateur de Hibou : un autre administrateur ne donne ni ne retire ce rôle, et ne remet pas forge à une
# sauvegarde, qui peut ramener un rôle retiré.
RESERVEES = {"comptes-administrateur", "restaurer"}


def verifier(action, params):
    """→ None si la demande est valable, sinon la raison du refus. Fonction pure."""
    if action not in ACTIONS:
        return f"action inconnue : {action!r}"
    if not isinstance(params, dict):
        return "paramètres attendus en objet"
    _, oblig, fac = ACTIONS[action]
    for k in params:
        if k not in oblig and k not in fac:
            return f"paramètre en trop : {k}"
    for k, rx in {**oblig, **fac}.items():
        if k not in params:
            if k in oblig:
                return f"paramètre manquant : {k}"
            continue
        v = params[k]
        if not isinstance(v, str) or not re.fullmatch(rx, v):
            return f"paramètre refusé : {k}"
    return None


def horaire(action, params, maintenant, t):
    """Heure de départ d'une demande : → (prête, raison du refus ou None). Pour l'hôte, avant d'exécuter. Fonction pure.
    Une demande ordinaire part tout de suite (refusée au-delà de 15 min, 6 h pour une mise à jour) ; une demande
    programmée attend son heure, et n'est jamais lancée en retard sans contrôle."""
    if action == "mettre-a-jour-programmee":
        q = int(params.get("quand") or 0)
        if q - t > PROGRAMMATION_MAX:
            return False, "programmée trop loin (7 jours au plus)"
        if maintenant < q:
            return False, None
        if maintenant - q > RETARD_MAX:
            return False, "heure dépassée de plus de 15 min (hôte absent ?) : à reprogrammer"
        return True, None
    if maintenant - t > (21600 if action == "mettre-a-jour" else 900):
        return False, "demande trop ancienne : ignorée (à refaire)"
    return True, None


def commande(action, params, qui=""):
    """→ (arguments de « hibou », lignes pour l'entrée standard après la phrase). Demande déjà vérifiée."""
    p = params
    if action == "nuit-autonomie":
        return ["nuit", "autonomie", p["regles"], qui if re.fullmatch(QUI, qui or "") else "inconnu"], []
    if action == "mettre-a-jour-programmee":
        return ["mettre-a-jour", p["role"]], []
    if action in ("nuit-arreter", "nuit-reprendre"):
        return ["nuit", action.split("-")[1]], []
    if action in ("nuit-appliquer", "nuit-refuser", "nuit-annuler"):   # qui a validé : gardé dans la proposition et le journal
        return ["nuit", action.split("-")[1], p["id"], qui if re.fullmatch(QUI, qui or "") else "inconnu"], []
    if action == "comptes-ajouter":
        return ["comptes", "ajouter", p["id"], p["courriel"], p["equipes"]] + ([p["rang"]] if p.get("rang") else []), [p["mdp"]]
    if action == "comptes-importer":
        return ["comptes", "importer", "@CSV@"], []
    if action in ("comptes-equipes",):
        return ["comptes", "equipes", p["id"], p["equipes"]], []
    if action == "comptes-priorite":
        return ["comptes", "priorite", p["id"], p["rang"]], []
    if action == "comptes-nouvelle-cle":
        return ["comptes", "nouvelle-cle", p["id"]], []
    if action == "comptes-retirer":
        return ["comptes", "retirer", p["id"]], []
    if action == "comptes-confier":
        return ["comptes", "confier", p["id"], p["autre"]], []
    if action == "comptes-administrateur":
        return ["comptes", "administrateur", p["id"], p["donner"], qui if re.fullmatch(QUI, qui or "") else "inconnu"], []
    if action == "composants":
        return ["composants", p["liste"]], []
    if action == "mettre-a-jour":
        return ["mettre-a-jour", p["role"]], []
    if action == "maintenance-annoncer":
        return ["maintenance", "annoncer", p["message"]], []
    if action == "maintenance-retirer":
        return ["maintenance", "retirer"], []
    if action == "secrets-auto":
        return ["renouveler-secrets", "auto", p["jours"]], []
    if action == "restaurer":
        return ["restaurer", "forge", p["volume"]], [p["confirmer"]]
    if action == "bench":
        return ["bench"] + (["--oui"] if p.get("confirmer") == "oui" else []), []
    return [action], []


assert verifier("diagnostic", {}) is None and verifier("rm", {}) and verifier("diagnostic", {"x": "1"})
assert verifier("comptes-retirer", {"id": "bob; rm -rf /"}) and verifier("comptes-retirer", {"id": "bob"}) is None
assert verifier("mettre-a-jour", {"role": "forge"}) is None and verifier("mettre-a-jour", {"role": "forge doc"})
assert commande("comptes-ajouter", {"id": "eve", "courriel": "eve@x.fr", "equipes": "doc", "mdp": "motdepasse-long"}) == \
    (["comptes", "ajouter", "eve", "eve@x.fr", "doc"], ["motdepasse-long"])
assert commande("bench", {"confirmer": "oui"}) == (["bench", "--oui"], []) and commande("bench", {}) == (["bench"], [])
assert commande("secrets-auto", {"jours": "90"}) == (["renouveler-secrets", "auto", "90"], []) and verifier("secrets-auto", {"jours": "1"})
_v = "nas:backup/vzdump-qemu-900-2026_12_24-03_00_00.vma.zst"
assert verifier("restaurer", {"volume": _v}) and verifier("restaurer", {"volume": "/etc/passwd", "confirmer": "restaurer"})
assert verifier("restaurer", {"volume": "pbs:backup/vm/900/2026-12-24T02:00:00Z", "confirmer": "restaurer"}) is None
assert commande("restaurer", {"volume": _v, "confirmer": "restaurer"}) == (["restaurer", "forge", _v], ["restaurer"])
assert verifier("bench", {"confirmer": "non"}) and verifier("bench", {}) is None
assert commande("nuit-appliquer", {"id": "20261215-1"}, "alice") == (["nuit", "appliquer", "20261215-1", "alice"], [])
assert commande("nuit-annuler", {"id": "20261215-1"}, "bob") == (["nuit", "annuler", "20261215-1", "bob"], [])
assert commande("nuit-arreter", {}, "bob") == (["nuit", "arreter"], [])
assert commande("nuit-refuser", {"id": "20261215-1"}, "a b") == (["nuit", "refuser", "20261215-1", "inconnu"], [])
assert verifier("nuit-appliquer", {"id": "../x"}) and verifier("nuit-appliquer", {"id": "20261215-12"}) is None
assert commande("comptes-administrateur", {"id": "bob", "donner": "oui"}, "alice") == (["comptes", "administrateur", "bob", "oui", "alice"], [])
assert commande("comptes-administrateur", {"id": "bob", "donner": "non"}, "a b")[0][-1] == "inconnu"
assert verifier("comptes-administrateur", {"id": "j.dupont", "donner": "oui"}) is None and verifier("comptes-administrateur", {"id": "-x", "donner": "oui"})
assert verifier("comptes-administrateur", {"id": "bob"}) and verifier("comptes-administrateur", {"id": "bob;id", "donner": "non"})
assert commande("comptes-confier", {"id": "j.dupont", "autre": "bob"}) == (["comptes", "confier", "j.dupont", "bob"], []) and verifier("comptes-confier", {"id": "bob", "autre": "-x"})
assert verifier("nuit-autonomie", {"regles": "vlan-ajouter=seul,port-desactiver=attendre"}) is None
assert verifier("nuit-autonomie", {"regles": "*=seul"}) and verifier("nuit-autonomie", {"regles": "a=seul;id"})
assert commande("nuit-autonomie", {"regles": "vlan-ajouter=seul"}, "bob") == (["nuit", "autonomie", "vlan-ajouter=seul", "bob"], [])
assert commande("mettre-a-jour-programmee", {"role": "tout", "quand": "1800000000"}) == (["mettre-a-jour", "tout"], [])
_p = {"quand": "1800000000"}
assert horaire("mettre-a-jour-programmee", _p, 1799999000, 1799990000) == (False, None)            # pas encore l'heure
assert horaire("mettre-a-jour-programmee", _p, 1800000100, 1799990000) == (True, None)             # à l'heure
assert horaire("mettre-a-jour-programmee", _p, 1800001000, 1799990000)[1]                          # en retard : refus
assert horaire("mettre-a-jour-programmee", _p, 1800000000, 1800000000 - 8 * 86400)[1]              # trop loin
assert horaire("diagnostic", {}, 1000, 0)[1] and horaire("diagnostic", {}, 100, 0) == (True, None)
assert horaire("mettre-a-jour", {}, 20000, 0) == (True, None)
