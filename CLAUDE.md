# Hibou : consignes pour Claude Code

Deux IA locales (doc et dev) sur Proxmox, sans Internet. Dépôt **public**. Tout s’écrit en français, au tutoiement
(messages, textes, commits, pull requests). Les règles de code et de version sont dans `CONTRIBUTING.md`, celles de l’apparence
dans `charte/CONTRIBUTING.md` : lis le fichier qui concerne ta tâche.

## Avant de commencer

- `main` est la dernière version publiée. Le travail en cours est sur une autre branche : lis le haut de **son** `HANDOFF.md`
  (`git fetch origin <branche>` puis `git show FETCH_HEAD:HANDOFF.md`), pas celui de `main`.
- Clone partiel : récupère une branche par son nom, avec `git fetch origin <branche>`.

## Fichiers trop gros pour être lus en entier

- `hibou` : 1,1 Mo, 16 000 lignes. Cherche la fonction (`grep -n '^nom() {' hibou`), puis lis seulement cette plage.
- `docs/journal-corrections.md` : 3 400 lignes. Cherche par numéro (`grep -n 'N566' …`) ; idem pour `docs/manuel/Hibou-manuel.md`.

## Vérifier son travail

Moins d’une minute. Lance les contrôles en parallèle, et colle la dernière ligne de chacun dans ton compte rendu :

```bash
set -o pipefail
bash -n hibou && shellcheck -S error hibou
NO_COLOR=1 ./hibou autotest 2>&1 | tail -n 5      # finit par « Configuration cohérente : … »
python3 -B amorces/generer-amorces.py             # « 0 différent(s) »
python3 .github/scripts/liens.py
[ ! -f .github/scripts/fuites.py ] || python3 .github/scripts/fuites.py   # rien de propre à un site
```

Outils nécessaires : `shellcheck rsync zstd jq openssl openssh-client`, et en Python `numpy pillow requests pyyaml 'vtracer>=1,<2'`.
`installer`, `telecharger`, `mettre-a-jour`, `essai` et `diagnostic` demandent un vrai Proxmox : sans banc, écris ce qui reste à
essayer dans `HANDOFF.md` et ne dis pas que c’est fait.

## Pièges

- 26 fichiers d’`amorces/` sont générés : change `amorces/generer-amorces.py`, puis relance-le avec `--ecrire`. Les autres se
  modifient directement.
- Un fichier d’`amorces/open-webui/` modifié : augmente son en-tête `version:`.
- Aucune couleur en dur : `charte/tokens.json`, puis `python3 charte/generer-themes.py`.
- Open WebUI affiche le champ `output` d’un message, pas `content` : un filtre de sortie modifie les deux.
- VM à carte graphique : `qm shutdown` puis `qm start`, jamais `reboot`. Jamais de bridage des cartes.

## À chaque changement

- Une correction = une entrée numérotée dans `docs/journal-corrections.md` (symptôme, cause, diff, preuve) et une ligne au
  `CHANGELOG.md`. Le prochain numéro libre est dans le `HANDOFF.md` de la branche en cours.
- Rien de propre à un site dans un fichier, un commit ou une pull request : ni adresse, ni nom, ni numéro de VM, de VLAN ou de
  stockage. Un défaut de sécurité pas encore installé partout se décrit sans détail.
- `HANDOFF.md` ne garde que la version en cours : état, décisions utiles, essais restants. À la publication, retire ce qui est
  fini ; le détail vit déjà au journal et dans les notes de version.
- Ni fusion dans `main`, ni publication, ni action sur une production sans l’accord écrit du propriétaire.

## Si la conversation est résumée

Garde : la branche et la pull request, les numéros du journal utilisés, les contrôles passés avec leur dernière ligne, les essais
restants au banc et les décisions du propriétaire.
