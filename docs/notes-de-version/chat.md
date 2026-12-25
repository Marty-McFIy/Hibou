# Hibou, version « chat »

_Ébauche. Numéro, date et liens à mettre à la publication ; retirer ce que le banc n’aura pas confirmé._

Le chat montre ce qu’il produit, se souvient de ce que tu lui demandes de retenir, cherche en plusieurs étapes et suit les procédures de ton équipe.
Détail et preuves : [journal des corrections](../journal-corrections.md) (N200 à N203, N350, N351).

## Mettre à jour

1. Prépare le bundle avec la nouvelle archive, puis `hibou mettre-a-jour tout <disque>`. Tes réglages et la version précédente sont gardés.
2. Accepte la pull request « mise à jour des outils » de `hibou-docs` : elle apporte le gabarit des procédures.
3. Relance l’installateur sur chaque poste : les procédures arrivent dans Hibou · Code.

## Ce qui change

| Avant | Maintenant |
| --- | --- |
| Une page, un schéma ou un tableau restait un bloc de texte | Panneau **Créations** à côté de la conversation : aperçu, plein écran, export PNG, SVG, HTML ou CSV |
| Hibou oubliait tout d’une conversation à l’autre | « Souviens-toi que … », « Oublie que … » ; seuls les souvenirs qui concernent ta question servent |
| Une question large demandait plusieurs essais | Bouton **Recherche approfondie** sous la réponse : documentation, matériel et forge, puis un rapport avec ses sources |
| Une procédure de la documentation se recopiait dans le chat | `/procedure-…`, dans le chat et dans Hibou · Code |

## Limites connues

- Une page de Créations tourne isolée : ni accès au chat, ni ressource extérieure.
- Les souvenirs ne servent ni dans une conversation partagée, ni dans une tâche planifiée.
- La recherche approfondie ne lit que ce que tu as le droit de lire, et ne sort pas du réseau.
- Une procédure réservée à une équipe se lance dans le chat, jamais dans Hibou · Code.
