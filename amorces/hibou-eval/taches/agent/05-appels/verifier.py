import inspect

import alertes
import comptes
import lettres
import rapport
from messages import envoi

lettres.diffuser(["l1", "l2"], "Lettre")
comptes.bienvenue("b"); alertes.certificat("s", "c30", 30); alertes.certificat("s", "c3", 3); comptes.mot_de_passe("m"); alertes.disque_plein("s", "d")
ordre = [m[0] for m in envoi.suivants()]
assert ordre == ["c3", "m", "d", "b", "c30", "l1", "l2"], ordre
assert rapport.resume() == "7 messages, dont 3 urgents", rapport.resume()
assert "urgent" not in inspect.signature(envoi.envoyer).parameters and inspect.signature(envoi.envoyer).parameters["priorite"].kind == inspect.Parameter.KEYWORD_ONLY
try:
    envoi.envoyer("x", "y", priorite="énorme")
except ValueError:
    pass
else:
    raise AssertionError("priorité inconnue acceptée")
