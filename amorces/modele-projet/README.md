# Modèle de projet

Dépôt modèle de l’organisation : « Nouveau dépôt », puis « Modèle : modele-projet ». L’agent de dev s’en sert pour
chaque projet qu’il crée.

Ce qu’il apporte :

- `.forgejo/workflows/tests.yml` : à chaque pull request, les tests tournent sur le runner `hibou-ci`.
  - Python : `requirements.txt` ou `pyproject.toml` installés depuis le miroir de forge, puis `pytest`.
  - Node : `npm ci` (ou `npm install`) depuis le miroir, puis `npm test`.
  - Cible `make test` si elle existe : elle passe avant le reste.
- Le relecteur Hibou attend le résultat des tests avant de donner son avis, et explique un échec.

Pour un dépôt existant : copie `.forgejo/workflows/tests.yml` dans ton dépôt.
