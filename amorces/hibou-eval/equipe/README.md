# Questions de l’équipe

Les tâches livrées avec Hibou sont générales. Ici, tu ajoutes les questions que ton équipe pose vraiment, avec ce qu’une bonne réponse doit contenir. Elles sont posées aux modèles chaque dimanche, et leur score compte dans le garde-fou : un nouveau modèle qui répond moins bien à tes questions est signalé.

## Ajouter une question

Crée un fichier dans `equipe/doc/` (posée au serveur doc) ou `equipe/dev/` (posée au serveur dev), par exemple `equipe/doc/duree-conservation.md`, et propose-le par pull request :

```markdown
# Durée de conservation des sauvegardes

## Question

Combien de temps garde-t-on les sauvegardes hebdomadaires, et qui peut les restaurer ?

## Documents

Les sauvegardes quotidiennes sont gardées 14 jours, les hebdomadaires 8 semaines.
La restauration est réservée à l’équipe infrastructure.

## Attendus

- 8 semaines | huit semaines | deux mois
- équipe infrastructure | équipe infra
```

- **Documents** est facultatif : c’est l’extrait que la personne aurait joint. Le modèle n’a ni recherche ni accès à la documentation pendant l’évaluation, donc une question propre à ton entreprise a besoin de son extrait.
- **Attendus** : un élément par ligne, avec ses variantes séparées par `|`. Le score est la part des éléments présents dans la réponse ; majuscules, accents et mise en forme ne comptent pas.
- Choisis des éléments courts et sûrs (un nombre, un nom, une commande), qui ne sont pas déjà dans la question.

Cinq questions par serveur donnent un premier signal ; vingt donnent un score stable. Cinquante au plus sont posées.

## Rendre une question anonyme

Tout membre de l’équipe peut lire ce dépôt. Remplace les noms de personnes, de clients et de machines par des exemples. Le contrôle de la pull request refuse les adresses électroniques, les numéros de téléphone et les adresses IP ; il ne reconnaît pas les noms, c’est à la relecture de les voir. Pour un exemple d’adresse, prends `prenom.nom@exemple.fr` ou `192.0.2.10`.
