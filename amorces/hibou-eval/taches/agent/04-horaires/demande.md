Dans `horaires.py`, écris `lire(texte)`, qui rend la liste des plages d'ouverture en minutes depuis minuit, triées, et les plages qui se touchent ou se chevauchent fusionnées. Exemples : `"9h-12h30, 14h-18h"` donne `[(540, 750), (840, 1080)]`.

- Heures : `9h`, `9h05`, `09:05` ; `24h` est permis, en fin de plage seulement.
- Séparateurs entre plages : virgule, point-virgule ou « et ». Espaces libres partout.
- Une plage qui passe minuit (`22h-2h`) devient deux plages : `(1320, 1440)` et `(0, 120)`.
- Texte vide ou « fermé » (majuscules ignorées) : liste vide.
- Toute autre écriture, une heure impossible (`25h`, `9h60`) ou une plage vide (`9h-9h`) : `ValueError`, avec le morceau fautif dans le message.

Écris aussi `ouvert(texte, heure)` (même écriture d'heure), vrai du début inclus à la fin exclue.
