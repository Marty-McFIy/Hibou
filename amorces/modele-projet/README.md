# Modèle de projet

Dépôt modèle de l’organisation : « Nouveau dépôt », puis « Modèle : modele-projet ». L’agent de dev s’en sert pour
chaque projet qu’il crée.

Ce qu’il apporte :

- `.forgejo/workflows/tests.yml` : à chaque pull request, les tests tournent sur le runner `hibou-ci`.
  - Python : `requirements.txt` ou `pyproject.toml` installés depuis le miroir de forge, puis `pytest`.
  - Node : `npm ci` (ou `npm install`) depuis le miroir, puis `npm test`.
  - Go, Java (Maven ou Gradle), Rust et .NET : `go test`, `mvn test`, `gradle test`, `cargo test`, `dotnet test`, par les miroirs de forge.
  - Cible `make test` si elle existe : elle remplace tout le reste.
  - Contrôles de sécurité à part : secrets oubliés, dépendances à failles connues, configurations et code à risque.
- À chaque fusion sur `main`, la fiche technique du dépôt est réécrite dans son wiki.
- Le relecteur Hibou attend le résultat des tests avant de donner son avis, et explique un échec.

Pour un dépôt existant : copie `.forgejo/workflows/tests.yml` dans ton dépôt.
