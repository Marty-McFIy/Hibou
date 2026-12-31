# Contribuer

1. Le script `hibou` reste un seul fichier Bash. Avant tout envoi : les contrôles de la partie [Tests](#tests).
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
9. Contrôle anti-fuite avant chaque envoi, à activer une fois par clone : `git config core.hooksPath .github/crochets`.
   La CI le refait, mais trop tard : le dépôt est public. Il connaît des règles générales ; les vraies valeurs de ton site
   (adresses, noms, numéros), une par ligne, vont dans `~/.config/hibou/valeurs-site` sur ton poste et dans le secret GitHub
   `HIBOU_VALEURS_SITE`, jamais dans le dépôt. Un nombre court s’écrit `re:vlan\D{0,5}123\b`.

Les fonctions encore à valider sont listées dans [docs/FONCTIONNALITES.md](docs/FONCTIONNALITES.md).

## Versions

- Une version par lot : une version mineure (`0.x.0`) regroupe un lot de fonctions, toutes essayées de bout en bout avant
  la publication. Les petites améliorations attendent la version suivante.
- Correctif (`0.x.y`) seulement pour un défaut bloquant : installation ou mise à jour cassée, faille de sécurité, perte de données.
- Sur GitHub, seule la dernière version a une page de version. Les précédentes restent disponibles par leur tag signé
  (`git archive v0.x.y`) et leur détail reste au CHANGELOG.
- Chaque version a ses notes dans `docs/notes-de-version/`, une entrée au CHANGELOG, et ses preuves au journal.
- Avant de publier : CI au vert, `hibou essai` et `hibou diagnostic` réussis en essai.
- L’archive, son empreinte et le tag sont signés (voir [docs/signature.md](docs/signature.md)).
  Signature sur la machine du propriétaire seulement (clés jamais dans GitHub).
- Captures : à chaque version, refaire seulement les écrans qui ont changé, dans `docs/captures/<version>/`, en essai
  (aucun nom, adresse ou document propre à une installation réelle). Mettre à jour la galerie
  [docs/captures/README.md](docs/captures/README.md) (la capture la plus récente de chaque écran) et les liens du README et du manuel,
  puis reconstruire le PDF (`docs/manuel/captures-admin.py`, puis `docs/manuel/construire-pdf.py`, qui liste les captures trop peu
  définies). Prendre les captures dans une fenêtre de 1280 × 800 en densité 4. Une capture qui ne montre plus l’écran actuel est remplacée, pas gardée « pour mémoire ».

## Essais au banc

`hibou banc`, sur un hôte déclaré banc, fait un tour complet d’une version et rend un compte rendu (voir le manuel, « Essayer une version
sur un banc »). Les essais propres à une version sont dans `amorces/essai/versions/<version>.py`, joués dans l’ordre des versions :

- `MANUEL` : ce qui reste à essayer à la main ; recopié dans le compte rendu.
- `avant(role)` et `apres(role)`, avant et après la mise à jour, avec deux comptes : `a` (équipe doc), puis `b` (doc et dev).
- `controle("libellé", fonction)` : la fonction rend un détail, ou échoue par `assert` ; `Reserve` pour « à regarder ». Un échec n’arrête rien.
- `controle("libellé", taux(fonction, fois=5, seuil=4))` : pour ce qui dépend d’une réponse libre du modèle ; le compte rendu donne le nombre de réussites.
- `COMMANDES` : `(contrôle, commande, motif)`, lancées sur l’hôte après ces essais ; `{bundle}` est remplacé, la sortie doit contenir le motif.
- `ecran("nom", adresse)` : page à photographier ; avec `question`, `attendu` et `fichier`, la question est d’abord posée dans la page ; `mesure("nom", valeur)` : valeur comparée avant et après.
- Déjà là : les fonctions de `hibou_essai.py` (`discuter`, avec `suite=True` pour continuer la conversation, `joindre`, `api`, `forgejo`…) et de `versions/_outils.py`.

Une fonction nouvelle arrive avec son essai, ou avec une ligne dans `MANUEL`. Ce fichier est public : rien de propre à un banc.

## Tests

```shell
bash -n hibou && shellcheck -S error hibou   # syntaxe
./hibou autotest                             # cohérence des réglages (Python : numpy, pillow, vtracer, requests, pyyaml)
python3 -B amorces/generer-amorces.py        # amorces embarquées dans hibou à jour (--ecrire pour les refaire)
python3 .github/scripts/liens.py             # liens de la documentation
python3 .github/scripts/fuites.py            # rien de propre à un site, aucun secret
```

`./hibou autotest` vérifie sans matériel la cohérence des paliers, des modèles, des images et de la répartition des cartes.
Toute fonction qui calcule quelque chose sans toucher au système (palier, répartition, migration de configuration) y ajoute
ses cas, y compris le bogue qu’elle corrige. La CI lance ces contrôles à chaque envoi.
