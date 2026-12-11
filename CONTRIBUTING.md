# Contribuer

1. Le script `hibou` reste un seul fichier Bash. Avant tout envoi : `bash -n hibou` et `./hibou autotest`.
2. Rien ne se télécharge à l’installation : tout passe par `hibou telecharger` et le bundle.
3. Rien de propre à un site dans le script : un réglage d’installation passe par le menu ou une variable `HIBOU_*`.
   Hibou doit fonctionner de 4 Go à 128 Go de mémoire vidéo, sur une ou plusieurs cartes.
4. Une erreur ne se masque pas (`|| true`, vérification désactivée) : on trouve la cause et on corrige par le plus
   petit changement utile.
5. Chaque correction est notée dans le [journal des corrections](docs/journal-corrections.md) : symptôme, cause, diff,
   test qui la prouve. Le [CHANGELOG](CHANGELOG.md) en garde une ligne.
6. Les textes (messages, consignes, documentation) sont en français, au tutoiement, ton calme, sans point
   d’exclamation ni émoji.
7. Les polices et ressources de la charte restent locales. Pour toucher à la charte :
   [charte/CONTRIBUTING.md](charte/CONTRIBUTING.md).
8. Aucun secret (mot de passe, jeton, clé) dans le dépôt, les journaux ou les rapports : remplace-le par `***`.

Les fonctions encore à valider sont listées dans [docs/FONCTIONNALITES.md](docs/FONCTIONNALITES.md).

## Versions

- Une version par lot : une version mineure (`0.x.0`) regroupe un lot de fonctions, toutes essayées sur le banc d’essai avant
  la publication. Les petites améliorations attendent la version suivante.
- Correctif (`0.x.y`) seulement pour un défaut bloquant : installation ou mise à jour cassée, faille de sécurité, perte de données.
- Sur GitHub, seule la dernière version a une page de version. Les précédentes restent disponibles par leur tag signé
  (`git archive v0.x.y`) et leur détail reste au CHANGELOG.
- Chaque version a ses notes dans `docs/notes-de-version/`, une entrée au CHANGELOG, et ses preuves au journal.
- Avant de publier : CI au vert, `hibou essai` et `hibou diagnostic` réussis sur le banc d’essai.
- L’archive, son empreinte et le tag sont signés (voir [docs/signature.md](docs/signature.md)).
  La publication se lance depuis l’onglet Actions (workflow `publier`, version en entrée) : tag, archive, signatures
  vérifiées avec les clés publiques du dépôt, page de version. Clés privées dans les secrets `HIBOU_CLE_ED25519` et `HIBOU_CLE_MLDSA87`.
- Captures : à chaque version, refaire seulement les écrans qui ont changé, dans `docs/captures/<version>/`, sur le banc d’essai
  (aucun nom, adresse ou document propre à une installation réelle). Mettre à jour la galerie
  [docs/captures/README.md](docs/captures/README.md) (la capture la plus récente de chaque écran) et les liens du README et du manuel,
  puis reconstruire le PDF. Une capture qui ne montre plus l’écran actuel est remplacée, pas gardée « pour mémoire ».

## Tests

`./hibou autotest` vérifie sans matériel la cohérence des paliers, des modèles, des images et de la répartition des cartes.
Toute fonction qui calcule quelque chose sans toucher au système (palier, répartition, migration de configuration) y ajoute
ses cas, y compris le bogue qu’elle corrige. La CI le lance à chaque envoi.
