# Règles du projet

- Une commande = un module dans `commandes/`, inscrit dans `commandes/__init__.py`, avec sa ligne dans `aide.txt` (ordre alphabétique).
- Une commande reçoit le carnet (liste de dictionnaires) et ses arguments ; elle écrit avec `sortie.dire`, jamais `print`.
- Elle rend 0 si elle a trouvé quelque chose, 1 sinon, après avoir dit « Rien à signaler. ».
- Une ligne de résultat s'écrit avec `sortie.ligne(gauche, droite)`. À égalité, ordre alphabétique.
