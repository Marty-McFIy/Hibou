# Relais de Hibou

_À lire avant de travailler sur une branche ; à tenir à jour en fin d’étape._

## 1.0.0 : état au 25/12/2026, branche `developpement-1.0.0`

Contient `developpement-0.25.0` publiée. Écrit et essayé hors serveur : #33, #35, #36, #37, #38, #39, #40 (N430 à N441, sauf N438). #17 (paliers de 16 Go et plus)
ne se prépare pas : `hibou essai` et `hibou bench` sur des cartes de cette taille.
#16 (double authentification imposée) est reporté : code et essais gardés sur la branche `claude/project-thread-fq4arx` (commit 5ea3df2), à ne pas fusionner.

À faire au banc, dans l’ordre :

1. Bundle avec `HIBOU_ACTUALISER=prometheus,grafana,ntfy` : `versions.lock` garde sinon les empreintes des versions d’avant. Relever la durée de
   l’analyse des images et relire `ANALYSE-IMAGES.md` (seulement six images essayées ici).
2. `mettre-a-jour forge`, `diagnostic`, `essai`. Vérifier d’abord `systemctl status hibou-moi` : `DynamicUser`, `StateDirectory` et `LoadCredential` n’ont
   jamais tourné sous un vrai systemd (`systemd-analyze verify` seulement)  (N441 compris). Compte rendu de Grafana 13.4.0 : « aux couleurs de Hibou ».
3. `hibou courriel` depuis l’hôte Proxmox, avec un relais d’essai à compte et autorité interne : essai, alerte, rétablissement, mauvais mot de passe, `retirer`.
4. Notifications : pull request d’une autre personne, ticket confié à l’agent, ticket « Pages à revoir », courriel ; visite d’une personne `doc` et d’une `dev`.
5. `hibou-eval` d’une forge déjà installée : pull request des outils, contrôle `questions`, une question fusionnée, `hibou evaluer doc`.
6. Accès de Hibou à la forge (N437) : `mettre-a-jour forge`, `configurer`, `hibou miroir`, `essai` ; ensuite, aucun jeton `hibou-acces-…` sur le compte administrateur.
7. Cluster : `mettre-a-jour cluster` sur trois hôtes, avec et sans `hibou partage` ; `mettre-a-jour noeuds` sur un nœud préparé ; mise à jour programmée
   « tout » depuis la page. Au banc à un seul hôte : la même commande doit donner `mettre-a-jour tout`. Les vraies étapes `installer noeud` et
   `mettre-a-jour tout` à distance n’ont tourné qu’en simulation.

8. Relecture (N867 à N871) : `telecharger` sans accès à github.com ; avis donné puis commit sur une pull request notifiée ; `mettre-a-jour cluster` avec un
   nœud supervisé en échec (annonce retirée, bilan en erreur).

Fusions à prévoir :

- **0.27.0** : `amont_renouveler` avant `moi_installer` (N868) ; compter le port 8096 dans le cloisonnement et `import amont` devant `hibou-moi`.
- **Rôle administrateur** : une nouvelle fonction y prend `ADMIN=…; MDP=…` : la remplacer par `acces_admin`, et `config_curl "$ADMIN" "$MDP"` vers Forgejo par
  `forge_curl` ; sinon la double authentification de l’administrateur la bloque. Même contrôle pour l’effacement des données (`grep -n 'MDP="\$HIBOU_ADMIN_MDP"' hibou`).
- **0.34.0** : renouvellement des jetons : `jeton_neuf` passe maintenant par l’outil de Forgejo, même appel et même résultat.
- **Forgejo 18** : revoir la table `access_token`, écrite par `jetons_effacer`.
- **0.26.0** : `IMAGES` du script (Open WebUI, llama-swap), workflows et scripts de `.github/`.
- **0.27.0** : page d’accueil et `charte/`.
- **0.28.0** : même bloc Caddy de l’accueil et même page (`/integrations/`, port 8095 ; ici `/moi/etat`, port 8096).
- **0.29.0 et 0.30.0** : installation sans Proxmox ; `hibou courriel` y refuse de se lancer (il demande un hôte Proxmox), à adapter.

## Charte 3 : état au 23/12/2026, branche `developpement-charte-3`

Charte posée sur la 0.24.0, puis `developpement-0.25.0` (54181a0) fusionnée dedans. Décision du propriétaire (23/12) : fonctions
de la page d’administration 0.25.0, habillage de la charte 3. Corrections de la charte renumérotées N147 à N154.
Le 23/12, la charte couvre aussi ntfy, Uptime Kuma, oauth2-proxy, les pages réservées, les installateurs, le schéma d’architecture et le
manuel PDF (N300 à N303) : essayé avec les vraies images derrière Caddy, pas encore sur la forge.
Le 24/12, demande du propriétaire « absolument partout, au maximum » : interface de Grafana, icônes de tous les outils, courbes et nom
d’Uptime Kuma, page de l’agent, chat, documentation, VSCodium (N304 à N307). Nouveau : `image_charte` (copies `hibou/grafana:actuel` et
`hibou/uptime-kuma:actuel`), `charte/retouches.py`. Ce qui reste d’origine et pourquoi : `charte/OUTILS.md`. Au banc, vérifier d’abord le
compte rendu de `mettre-a-jour forge` (« aux couleurs de Hibou » pour les deux) et la connexion unique devant Grafana.
Rien n’est encore essayé sur un serveur. Reste, une fois le banc libre : fusionner la fin de la 0.25.0 ; bundle (`telecharger`,
« La garder ») ; `mettre-a-jour forge`, `diagnostic`, `essai` ; pull request « mise à jour des outils » de `hibou-docs`, puis bloc
palette de `amorces/hibou-docs/mkdocs.yml` ; écrans en Nuit et en Brume ; éditeur sous Windows ; captures (celles de
l’administration dans `docs/captures/charte-3/` montrent la page d’avant la fusion), note de version, PDF du manuel.

## 0.25.0 : point de reprise au 23/12/2026

Fait depuis : #87 installation en une commande ; #71 `hibou nuit revoquer` ; /remote « piloter le poste » (N145 : tunnel SSH
sortant vers un compte bridé, relais dans hibou-remote, verrou, clés retirées avec le compte, port 22 documenté ; essayé sur un
poste Linux, Windows à essayer par le propriétaire) ; #91 « Hibou de nuit » devient « Hibou · Infra » (textes lus seulement).
#90 mesures sur 100 exemples à trou tirés de vrais fichiers (20 par langage, une ligne masquée, réponse exacte), carte de 8 Go,
contexte 8192 : 3B Q8 26/100 (PowerShell 0/20), similarité 0,62, délai médian 0,56-0,78 s, p90 0,95 s, 3,8 Go ;
7B Q4_K_M 32-34/100, similarité 0,67-0,68, médian 0,69-0,76 s, p90 1,5 s, 5,1 Go ; 7B Q6_K 34/100, similarité 0,68-0,69,
médian 0,74-0,91 s, p90 1,7-1,8 s, 6,5 Go. Format FIM du 7B validé avec /infill et /v1/completions (celui de Continue).
Les paliers dev de 32 à 96 Go ne sont pas mesurables au banc (pic mémoire avec le contexte principal plein).
#83 fait (23/12 soir, N146) : nouvelle page d’administration à six onglets, déployée à chaud sur la forge d’essai (anciens
page.py et actions.py gardés dans /root/avant-83 sur la VM), captures bureau et téléphone dans docs/captures/0.25.0.
Nouvelles actions nuit-autonomie et mettre-a-jour-programmee ; l’hôte refuse un rejeu (liste /var/lib/hibou/admin-faites)
et décide de l’heure par actions.horaire. Le bundle de l’hôte d’essai n’a pas encore ces changements : à signer et déployer
avant d’essayer ces deux actions de bout en bout (même geste que « Mettre à jour tout »).
Décision du propriétaire (#90, 23/12) : complétion 7B avec contrôle sur la vraie carte et retour automatique au 3B ;
paliers dev 48 et 64 Go en 7B Q8, 32 et 96 Go en 7B Q6_K ; contexte 8192 ; bundle avec les deux modèles.
#90 fait (23/12, N156) : 7B Q8 (48/64 Go) ou Q6_K (32/96 Go) + 3B en repli, controle_completion sur dev, garde au démarrage,
diagnostic et page d’administration. Essais réels au banc avec le palier d’essai HIBOU_COMPLETION_ESSAI=1|2 (0.5B carte/processeur) :
retour au 3B (64k : ne se charge pas ; 16k : marge 891 Mio), 7B gardé (8k : marge 1 059 Mio), coupure simulée. dev remis en palier
8 Go normal ensuite. Vraies cartes 32 à 96 Go : premier contrôle chez le propriétaire. N155 : essai de reprise, PBS injoignable.
Numéros N147 à N154 réservés à la charte 3 (autre branche).
Essai complet du 23/12 soir (banc, bundle signé avec les fichiers de la branche, publié sur le partage de l’hôte) :
« Mettre à jour tout » depuis la page (doc, dev, forge réussis) ; règles d’autonomie par la page (commit dans hibou-nuit) ;
mise à jour programmée : annulée (bandeau retiré) puis une autre partie à l’heure et réussie (N157 : heure du bandeau) ;
rejeu d’une demande signée refusé ; sauvegarde hors cluster et essai de reprise réussis (PBS d’essai rallumé, N155) ;
`hibou nuit revoquer` : jeton Proxmox et ACL supprimés, clés SSH détruites sur forge, arrêt d’urgence ; réactivation ensuite.
Reprise : essai complet de la 0.25.0 (Mettre à jour tout, révocation, captures), essais Windows du propriétaire.

Encore ouvert après la 0.25.0 :

- #86 : cause de la panne de création d’images non prouvée (journaux attendus en janvier, ne pas attendre). Règle : VM à carte
  redémarrée par `qm shutdown` puis `qm start`, jamais `reboot`.
- Vitesse, à essayer au banc (rien de mesuré ici) : MTP sur Qwen4 (gains publiés 0,9 à 1,9×) ; mode `tensor` de llama.cpp pour un
  rôle à plusieurs cartes (18 à 20 % publiés avec deux cartes identiques, mémoire en plus possible).

L’état des versions précédentes est au [CHANGELOG](CHANGELOG.md), dans les [notes de version](docs/notes-de-version) et au
[journal des corrections](docs/journal-corrections.md) ; il n’est plus répété ici.

## Décisions à connaître avant de toucher au code

- **Partage** : un compte unique `lecture`, composant décoché par défaut, SMB3 au minimum, réseaux privés seulement.
- **Copie hors ligne du site** : mkdocs avec le plugin `offline` ; `hors_ligne.py` échoue s’il reste une ressource externe.
- **Questions fréquentes et usage par équipe** : seuil de 3 personnes, ni question brute, ni auteur, ni date (RGPD).
- **Sources** : le lien est ajouté par le filtre de sortie (`ajouter_sources`), jamais laissé au modèle.
- **Open WebUI affiche le champ `output` du message, pas `content`** : un filtre de sortie modifie les deux.
- **Alertes** : pas d’`urlquery` dans le modèle ntfy (refus 400, compté comme réussi par Alertmanager : toutes les alertes perdues).
- **Mémoire laissée à l’hôte** : un quart, 16 Go au minimum. Une VM existante n’est jamais redimensionnée sans le dire.
- **`HIBOU_*` de la ligne de commande avant `config.env`** : relues après le `source` en tête du script.
- **Hibou · Infra** : liste fermée d’actions typées. Une action manquante est proposée par pull request, relue une fois, puis
  réutilisable. Les noms techniques restent `hibou nuit` et `hibou-nuit`.
- **Page d’administration** : l’hôte vient chercher des demandes signées ; jamais de contenu des conversations affiché.
- **Modèles jamais déchargés la nuit** : Hibou · Infra s’en sert. **Jamais de bridage des cartes** : la consommation est mesurée.
- **Pas de fork** d’un autre projet « local-ai ».

## Conventions

`CONTRIBUTING.md` fait foi. En plus :

- **Structure du script** `hibou`, de haut en bas : version et `config.env` ; réglages figés (images, versions, empreintes) ;
  affichage ; menu et configuration ; `telecharger` ; installation par rôle ; composants ; `autotest` ; `aide` ; aiguillage final.
- **Noms** de fonctions et variables en français, sans accents ; réglages en `HIBOU_*` ; Python embarqué en heredocs nommés.
- **Minuterie** : `minuterie <composant> <service> <fonction d’installation>` (attend Forgejo d’office).
- **Composant** : dans `COMPOSANTS`, et `COMPOSANTS_DEFAUT` s’il est coché par défaut ; libellé, dépendances, retrait propre.
- **Amorces** : en-tête `version:` à incrémenter dans chaque fichier Open WebUI. Les fichiers générés se changent dans
  `amorces/generer-amorces.py`, puis `--ecrire`.
- **Couleurs** : aucune en dur, `charte/tokens.json` fait foi (`python3 charte/generer-themes.py`).
- **Rien de propre à un site** dans le dépôt, qui est public : ni adresse, ni nom de machine, de domaine ou de compte réel, ni
  numéro de VM, de VLAN ou de stockage. Secrets : `***`.
- **Numéros du journal** par branche : 0.25.0 et 0.26.0 N158 à N199, 0.27.0 N200 à N229, 0.28.0 N230 à N259, 0.29.0 et 0.30.0
  N260 à N299, charte 3 N300 à N349, relecture générale N400 à N429, 1.0.0 N430 à N499, 0.31.0 N500 à N529.

## Tester depuis le dépôt seul

Prérequis (Ubuntu ou Debian) : `jq`, `rsync`, `openssl`, `ssh-keygen`, `zstd`, `shellcheck`, `python3-venv`.

```bash
bash -n hibou && shellcheck -S error hibou
python3 -m venv /tmp/v && /tmp/v/bin/pip install -q numpy pillow 'vtracer>=1,<2' requests pyyaml
PATH="/tmp/v/bin:$PATH" NO_COLOR=1 ./hibou autotest      # finit par « Configuration cohérente : … »
python3 -B amorces/generer-amorces.py                    # « 0 différent(s) »
python3 .github/scripts/liens.py                         # liens et images de la documentation
```

- Sans `rsync` ou `zstd`, l’autotest s’arrête à « Bundle différentiel » ; sans `requests`, à « Import en masse ».
- `essai`, `diagnostic`, `mettre-a-jour` et `installer` demandent un hôte Proxmox, le bundle et sa phrase de passe.
- Site : `python3 .github/scripts/site.py && mkdocs build` (`mkdocs-material>=9,<10`). PDF : `docs/manuel/construire-pdf.py`.

## Point au 25/12, 0 h 30

- Essais Windows e à h faits (N179 à N183 prouvés) ; tickets 109 (désinstaller le poste) et 110 (Git sur le poste Windows).
- N184 prouvé (témoin intact, contrôle de comportement dans l'autotest).
- Bundle téléchargé de zéro : 29 Go, signé, N179-N184 reportés. Reste : mettre-a-jour forge avec lui, hibou essai complet, captures finales dans docs/captures/0.25.0.
- Toutes les preuves du journal sont remplies.

## Limites connues

- Éditeur : VSCodium 1.143 reste en anglais. Le pack de langue française n'existe qu'en 1.131 et 1.148 (Open VSX comme Microsoft), et VS Code n'applique qu'un pack de sa propre version. Il passera en français avec VSCodium 1.148.
- Poste Windows : Git n'est pas fourni par Hibou ; sans lui, l'éditeur ne peut ni valider ni pousser. À installer depuis le miroir de logiciels du site, en attendant qu'il soit livré avec le poste.
- Éditeur : à la première ouverture, Continue montre une carte qui propose des clés OpenAI, Anthropic ou Gemini. Il suffit de la fermer : Hibou · Code est déjà configuré et répond sans clé.
- Une VM doc ou dev déjà créée garde sa mémoire : à réduire à la main si elle dépasse les trois quarts de l’hôte
  (`qm set <vmid> --memory <Mo>`).
- Questions fréquentes : regroupement jamais observé avec plusieurs vraies personnes.
- Copie hors ligne : `bundle.js` de mkdocs-material garde des références unpkg inutilisées ; le site marche réseau coupé.
- L’avis du modèle (Relire, relecteur) est consultatif ; le 9B peut se tromper.
- Paliers de 16 Go et plus : dimensionnés d’après la taille des poids, à valider sur le matériel (#17).

## Feuille de route (validée par le propriétaire)

- **0.26.0** : mémoire (souvenirs pertinents seulement, plafond d’environ 500 jetons, interrupteur par personne, page pour les
  voir et les effacer, #74) ; recherche approfondie (#75) ; tâches planifiées (#76).
- **0.27.0** : Créations (#77), panneau d’aperçu des schémas, tableaux et pages générés, avec export.
- **0.28.0** : bureautique (complément Office local et LibreOffice, #79) et navigateur (« Demander à Hibou », #80).
- **0.29.0** : Hibou sur Linux sans Proxmox (#88). **0.30.0** : démonstration Windows par WSL2 (#89), tout en ligne, une commande
  pour installer, une pour tout désinstaller, une seule carte partagée avec l’affichage.
- **1.0.0** : alertes par courriel (#35), analyse des images à la préparation (#36), premier passage guidé (#37), notifications
  personnelles (#38), évaluation sur les questions de l’équipe (#39), veille des versions en amont (#40), mise à jour de tout le cluster (#33).
- **À étudier** : Skills (#78). **De côté** : double authentification imposée (#16), mises à jour npm (verrou à régénérer).
  **Écarté** : Projets (doublon des dossiers d’Open WebUI), compte rendu de réunion.

## Principes produit

- Le sélecteur du chat ne montre que « Hibou » et « Hibou · Code ». Une fonction de plus passe par un filtre, un bouton ou une
  lecture automatique, jamais par un modèle ou un outil laissé au choix du modèle.
- Tout en français, au tutoiement. Slogan : « Tes données restent chez toi. Tes IA aussi. »
- Une version mineure par lot, un correctif seulement pour un défaut bloquant.

## Façon de travailler

- Enchaîner les étapes sans attendre de feu vert ; les questions au propriétaire se posent avec des choix proposés.
- Une fonction n’est « faite » qu’essayée sur le banc ; une version n’est publiée qu’avec `hibou essai` réussi et sur message
  écrit du propriétaire. Ni fusion dans `main`, ni production sans son accord.
- Le banc ne reste jamais sans travail : enchaîner, ou le passer au fil suivant. Avant de l’éteindre, vérifier qu’aucune tâche
  ne tourne et que tout est poussé.
- Versions publiées à la chaîne : PDF, captures, README et site refaits seulement pour la dernière.

## Publication

Fusion `--no-ff` sur `main`, tag signé, archive signée (ed25519 et ML-DSA-87) et vérifiée, page précédente retirée, nouvelle page.
Les clés restent sur la machine de signature, jamais dans les secrets GitHub.
