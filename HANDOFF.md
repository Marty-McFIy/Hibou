# Relais de Hibou

_À lire avant de travailler sur une branche ; à tenir à jour en fin d’étape._

## Idées pour le chat, après la 0.28.0 (branche `claude/project-thread-9a3c3u`, base : `claude/project-thread-06cjfl`)

Une idée à la fois, chacune dans son commit. Journal : N770 à N799. À refusionner avec la 0.28.0 quand elle change.
**Rien n’est essayé sur un serveur Hibou ni sur une carte** : vrai Open WebUI 0.14.3 (pip) réglé par la vraie `amorcer_open_webui`, vrai Qwen3.5 4B sur processeur.

- N770 : outils du modèle ramenés de 17 à 10. N771 : ticket prérempli et `/en-procedure`, dans `gabarit_auto`.
- N772 : `calculs.py` (tableau joint, Python du navigateur). N773, N774 : `documents.py` (anonymiser, remplir). N775 : dictée, dossier `voix/` du bundle.
  N779 : résumé audio, dans `documents.py`, voix `voix/lecture/` et module `piper` de `owui-py/`. N776 : quiz, dans `gabarit_auto` et `creations.js`. N777 : présentation et fiche de révision. N778 (fichiers joints) vient de la 0.28.0.

**À essayer au banc**

1. Temps du premier mot, compte ordinaire, premier message d’une conversation : avant et après N770. Une question de documentation cite toujours ses sources.
2. « Fais-en un ticket dans <dépôt> », puis le lien : formulaire rempli, y compris quand la personne n’est pas encore connectée à la forge. `/en-procedure`, puis « Publier ».
3. `telecharger` : `voix/dictee/` (4 fichiers), `voix/lecture/` (2 fichiers) et `owui-py/piper_tts-*.whl` présents, taille du bundle ; mise à jour de forge depuis un bundle sans `voix/`, puis avec : micro absent, puis présent.
   Dicter depuis le portail et depuis `chat.<domaine>`, sous Chrome, Edge et Firefox ; mémoire de forge pendant une dictée.
4. Tableur de plusieurs milliers de lignes, puis CSV au format français : total comparé à celui d’Excel, graphique affiché. Premier calcul derrière le portail (CSP).
5. Anonymiser un vrai Word avec en-tête, tableau et commentaires ; ouvrir le résultat dans Word ; « Remets les vrais noms : ». Remplir un vrai formulaire Word et un Excel.
6. « Fais un quiz » et « Fais une présentation » à partir d’une procédure de `hibou-docs`, avec chaque palier de modèle ; PowerPoint au modèle de l’entreprise.
7. « Fais un résumé audio » : `onnxruntime` présent dans l’image, lecteur visible derrière le portail, temps de calcul sur la VM forge.

## Idées pour Hibou · Code et ses agents : état au 26/12/2026 (branche `claude/project-thread-ve3uke`)

Pour après la 0.28.0. Part de la branche chat (0.28.0) et contient aussi OpenCode 2 (PR 106), dont ces fonctions dépendent. Journal : N800 à N829.
Essais faits hors banc : vraie Forgejo 17.0.5, vrai OpenCode 2.6.7 dans une image réduite, petit modèle 4B sur processeur.

N809 (veille et gitleaks) sera aussi nécessaire à la 1.0.0 dès qu’OpenCode 2 la rejoint : sans lui, sa CI est rouge.

**À essayer au banc, avec les vrais modèles**

1. N800 : une pull request à cas piégés (cas déjà traité ailleurs dans le fichier) ; `docker logs` du relecteur : remarques écartées et leur preuve ;
   durée de la relecture avant et après, toujours sous 5 minutes.
2. N801 : `hibou-plan` sur un vrai ticket ; corriger le plan en commentaire, puis `hibou`. Le code suit-il le plan corrigé ?
3. N803 : relecture en trois remarques (une juste, une question, une fausse) sur cette pull request : réponse dans chaque fil, CI verte ensuite, pas de
   boucle avec le relecteur. Puis `hibou` sur une pull request ouverte depuis OpenCode, avec des remarques du relecteur.
4. N802 : demander une fonction qui existe dans un autre dépôt, sans le dire : l’agent lance-t-il `forgejo-chercher` de lui-même et reprend-il le code ?
   Forge sans le chat (dev seul) : service `hibou-recherche` présent.
5. N805 : taille de l’image de l’agent avant et après (environ 350 Mo de plus, non compressés). Une page à corriger (tableau trop large) : l’agent lance-t-il
   `hibou-capture` seul, voit-il le débordement, les images sont-elles dans la pull request ? Essai aussi avec un modèle de dev sans vision.
6. N806, N807 : `systemctl start hibou-agent-nuit` le soir (rien de neuf ne commence entre 5 h et 20 h), deux projets dont un avec une dépendance vulnérable
   présente au miroir et une absente, et un fichier sans test. Corrections justes ? Tests utiles, code intact ? Durée d’une nuit ; gêne pour une personne qui
   travaille tard et pour Hibou · Infra (01:00-05:00).
7. N808 : `hibou evaluer agents`, carte dev libre (45 essais, une à trois heures). Reporter le tableau dans le journal ; si une autre organisation que « natif »
   est à retenir, en faire la valeur par défaut de `HIBOU_AGENTS` et la dire dans les notes. Les cinq projets départagent-ils les modèles de dev, ou sont-ils tous
   réussis ? Dans ce cas, en ajouter de plus durs avant de conclure.
8. N804 : une remarque durable (« toujours … ») et une remarque ponctuelle : une seule règle proposée. Tableau « Agent de code » : relectures comptées.

## Après la 0.28.0, équipe et administration : état au 26/12/2026 (branche `claude/project-thread-ikr2pm`, base : la 0.28.0)

Dix idées acceptées, une par une (N830 à N839), pour après la 0.28.0. Numéros libres : N840 à N859. **Rien n’est essayé sur un serveur Hibou.**

Essais au banc, à faire en un passage après `mettre-a-jour forge`, puis `doc`, puis `dev` :

1. Alerte de secours (N830) : `sudo hibou-secours essai` sur doc et dev, reçu sur un téléphone Android et dans un onglet. Arrêter forge 7 minutes
   (`qm shutdown`) : un message après 5 minutes, un autre au retour. Arrêter `hibou-forge-prometheus-1` 16 minutes : « alertes de forge coupées ». `free -h` de la VM avant et après.
2. Fiche de secours (N831) : `./hibou fiche-secours` sur l’hôte de forge puis sur un autre ; PDF de deux pages, hôtes justes. Forge éteinte : la fiche sort en `.md`.
3. « À activer » (N832) : sur la vue d’ensemble, chaque ligne correspond à l’état réel ; lancer `./hibou fiche-secours`, la ligne disparaît dans les deux minutes ; « Ouvrir » mène au bon onglet.
4. Départ (N833) : un compte d’essai avec un ticket, une page `responsable:`, une pull request, un dépôt cloné et modifié dans Hibou · Code, une tâche programmée : tout est dans `hibou comptes depart` et dans sa fiche ; « Confier » à un autre, puis `comptes retirer`.
5. Règlement sur l’IA (N834) : `hibou conformite --pdf` : section et charte dans la pull request ; fusionner, relancer : charte non reproposée, nombre de passages à compléter juste.
6. Nouveautés (N835) : « Essayer », déconnecté puis connecté par la forge : la demande est dans le champ du chat, pas envoyée.
7. Nouvel arrivant (N836) : mettre `nouveaux: 1` à une page et la fusionner (forge publie en une minute, N860), créer un compte : sur l’accueil, « Pour commencer » s’ouvre et contient la page.
8. Aide aux pannes (N837) : arrêter le conteneur du chat, attendre l’alerte puis la piste ; remplir un disque ; débrancher dev (doc doit répondre à sa place) ; vérifier que Hibou · Code n’est pas ralenti pendant la lecture.
9. Données d’une personne (N838) : `hibou comptes donnees` pour un compte réel ; télécharger depuis l’accueil avec ce compte, puis essayer avec un autre ; vérifier les conversations de Hibou · Code.
10. Bilan du mois (N839) : `hibou bilan` sur forge ; comparer questions, disponibilité et kWh à Grafana ; ouvrir le PDF depuis la page d’administration (une seule page, polices de la charte) ; message reçu par les administrateurs.

À la fusion avec OpenCode 2 : `amorces/admin/donnees.py` et `amorces/supervision/bilan.py` doivent lire ses nouvelles tables (N841) ; d’ici là, ils disent « illisibles » et « non mesuré ».
<!-- essais équipe -->

À chaque nouvelle version : réécrire `amorces/accueil/nouveautes.txt` (l’autotest échoue sinon). À la fusion avec la 1.0.0, vérifier que la première visite (N433) et ces nouveautés ne se répètent pas.
À la fusion avec la 1.0.0 : la même alerte peut aussi partir par le relais de courriel (N430), depuis doc ou dev.

## 0.28.0, version « chat » : état au 26/12/2026 (branche `claude/project-thread-06cjfl`, base : la PR 117)

Suit « fiabilité et exploitation » (0.27.0, PR 117), dont elle part et qu’il faut refusionner ici de temps en temps. Réunit, chacune par une fusion : souvenirs (#74) et recherche approfondie (#75) de l’ancienne 0.26.0, Créations
(#77, PR 94), procédures réutilisables (#78, PR 101). Numéros du journal : N200 à N203, N350, N351, N861 à N865 (relecture) ; libres : N204 à N229.
**Rien n’est essayé sur un serveur Hibou ni avec un vrai modèle** : vrai Open WebUI 0.14.3 (paquet pip), retouché comme sur un serveur, modèle simulé.

- **Retiré à la fusion** : le planificateur maison de la 0.26.0 (`amorces/taches/`, `hibou taches`), remplacé par les automatisations d’Open WebUI (N594), avec les
  droits de la PR 107 : administrateurs, ouvrables par groupe. Jamais publié ; sur une forge d’essai, arrêter aussi `hibou-taches.timer`.
  N162 (.NET 10) : repris par N561.
- **Souvenirs** : `souvenirs.py` se tait dans une conversation partagée, par `conversation_partagee` (N195) et `dossier_partage` (N752), ajoutés aux fichiers d’Open WebUI.
  Si une version d’Open WebUI empêche la seconde retouche, il se tait partout (trace dans le journal du conteneur). L’interrupteur de la personne est allumé d’office en 0.14 : rien n’est retenu sans « Souviens-toi que ».
- **Créations** : panneau `amorces/open-webui/creations.js`, posé par `creations_owui`, consigne `creations_consigne` aux deux modèles, `IFRAME_CSP`, essai en CI.
- **Réglages déjà en base** : ils l’emportent sur les variables ; `amorcer_open_webui` les repose par `/auths/admin/config`.
- **Outils du modèle** : `builtinTools` coupe `skills`, `memory`, `automations`. Suite : N770, sur la branche des idées pour le chat.
- **À la publication** : date dans `CHANGELOG.md`, note de version (ébauche : `docs/notes-de-version/v0.28.0.md`), captures en
  Brume, densité 4 (celles de `docs/captures/0.28.0/` viennent de la 0.13.5), PDF du manuel.

**Un seul passage au banc** (forge ; doc et dev allumés)

1. Bundle, `mettre-a-jour forge` depuis la version fiabilité, `diagnostic`, `essai` ; `/static/hibou/mermaid.min.js` servi ; pull request des outils de
   `hibou-docs` fusionnée. Sur la forge mise à jour : injection d’origine des souvenirs coupée, webhooks des automatisations coupés.
2. Avec un compte ordinaire et les vrais modèles, dans une même suite de conversations :
   - avec un fichier joint : « Rédige une procédure à partir de ce fichier » (gabarit suivi) et « Souviens-toi que … » (N778) ;
   - souvenirs : « souviens-toi que », question liée, question sans rapport (rien de joint), « oublie que », interrupteur coupé ;
   - recherche approfondie (bouton) sur une question couverte par la documentation, le matériel et la forge : les trois dans les sources, puis export PDF ;
   - procédure publiée moins de deux minutes après la fusion (`journalctl -u hibou-publication`) ; publique, par « / » : étapes suivies dans l’ordre ; procédure réservée : invisible pour ce compte, visible pour son équipe ;
   - page, schéma, tableau, puis correction de la page (Hibou, puis Hibou · Code) : bloc html complet, sans CDN ; exports, plein écran, portail ;
   - tâches planifiées, avec un compte administrateur : une simple, une `[notification]`, une `[ticket équipe/dépôt]`, journal, retrait ; le compte
     ordinaire n’en voit pas la page.
3. Hibou · Code : une procédure sur la page web, sur un poste Linux et sur un poste Windows (PowerShell 5.1) ; relecture en 5 minutes au plus.
4. Longue réponse, souvenirs allumés et panneau ouvert : pas de gel. Temps du premier mot avant et après la coupure des outils.
5. `hibou revenir forge`, puis nouvelle mise à jour. Captures, note de version, PDF du manuel.

## Fiabilité et exploitation : état au 26/12/2026 (PR 117, base `main`)

Prochaine version après la 0.26.0 (0.27.0). Réunit, chacune par une fusion : sauvegardes et dépannage (N700 à N705), bonnes pratiques
(PR 115, N670 à N683), avis et idées (PR 116, N730 à N732), alerte, effacement et retraits (PR 107, N590 à N596), rôle administrateur (PR 105, N650 à
N652), reste de la 0.34.0 (PR 104, N530 à N540), modèles candidats (PR 103, N370 à N373), l’assemblage (N750 à N752), la 0.26.0 publiée, le manuel
réécrit (N741), puis N197 et N753. Numéros libres à partir de N754. **Presque rien n’est encore essayé sur un vrai Proxmox ni sur une carte.**

Ébauche des notes de version : `docs/notes-de-version/v0.27.0.md`.

### À la publication

- Remplacer « (0.33.0) » et « (0.34.0) » dans `docs/FONCTIONNALITES.md` par le vrai numéro ; notes de version, PDF du manuel, captures, `VERSION_HIBOU`.

### À garder dans les fusions suivantes

- `hibou-acces` : au retrait du rôle administrateur, `deconnecter`, jamais `couper` (N651) ; l’équipe `administration` compte dans les membres et suit la
  règle des départs en masse (N193, N652). Effacement (N593) : `comptes effacer` après `retirer`, refusé pour une personne de `HIBOU_ADMINISTRATEURS`.
- Open WebUI : `retouche_partage_owui` (N195) puis `dossiers_owui` (N752), dans cet ordre ; un fichier n’est monté qu’une fois, l’autotest le contrôle.
- Les images de `IMAGES` et `EMPREINTES` : la plus récente des deux ; llama-swap ne redescend pas sous v286, les candidats en ont besoin (N373).
- Tout service de compose porte `$DURCI` ; tout service à cartes porte `devices: $(noeuds_gpu …)`. L’autotest refuse un oubli.
- `tutoiement-fr.json` : 688 textes.

### Essais au banc, une seule liste

Chaque étape prouve tous les points entre parenthèses ; ne pas les refaire séparément. Garder un instantané des trois VM avant l’étape 2.
Prévoir trois comptes d’essai : A (équipe doc), B (équipe dev), C (à retirer puis effacer), et une personne de l’annuaire si l’AD d’essai est allumé.

**Mise à jour**

1. `HIBOU_RENFORT=0` dans `config.env`, puis `telecharger` avec les candidats et « La garder ». Attendu : la ligne est toujours là (N683), « Matériel : …
   vulnérabilités » (N540), candidats présents (N370). Remettre ensuite le renfort.
2. `mettre-a-jour forge` depuis la 0.26.0, sur une forge qui a Uptime Kuma, des pouces dans le chat et un compte de chaque sorte. Compte rendu : « 688 textes
   sur 688 », dépôt `hibou-avis` créé, copies de conversations effacées (N731), liste des sondes d’Uptime Kuma écrite et données gardées (N591), partage
   des dossiers posé (N536), base du NIST copiée. Aucun conteneur en boucle (N670).
3. `mettre-a-jour doc` pendant une longue réponse du chat : elle continue à la ligne « Ports 8080… » (N682) ; « Vitesse de … » (N372) ; image de contrôle (N705) ; puis
   `mettre-a-jour dev`. `hibou bench` avant et après : vitesse au moins égale (N670, N372, N373).
4. Arrêt puis démarrage des trois VM : tout repart seul ; `nvidia-smi -L` dans llama-swap et ComfyUI (N670) ; `systemctl is-active nvidia-persistenced`
   (N673) ; `free -g` inchangé, `qm config` avec `startup` et sans `balloon: 0` (N675) ; nouvelle connexion SSH par clé, `passwordauthentication no` (N672).
5. `hibou diagnostic` et `hibou essai` complets, puis supervision de chaque nœud : disques, hôtes, frise « Services de forge » (N590, N674).

**Usage, avec A et B**

6. Se reconnecter ; chat dans le portail, « Hibou · Code », schémas, recherche, exports, Relire, bouton Image ; seulement « Hibou » et « Hibou · Code » dans l’espace
   de travail de l’administrateur (N592, N671). Accueil laissé ouvert plus d’une heure : « Pour toi » toujours rempli (N530).
7. Dossiers : les trois sont là ; A partage avec son équipe (accepté) et avec celle de B (refusé) ; un document réservé reste caché (N536).
   Avant le partage, A demande à Hibou de retenir un mot précis dans ce dossier : après, l’autre personne ne le trouve ni dans la conversation, ni dans une réponse (N752).
8. A donne un avis, B une idée et un 👍 sur l’avis de A ; un pouce commenté dans le chat. Onglet « Avis » : nombres justes, tri par étiquette (N730, N732) ;
   `SELECT count(*) FROM feedback WHERE snapshot IS NOT NULL` : 0 (N731).
9. Tâches planifiées : une `[notification]`, une `[ticket …]`, une vers un dépôt absent (échec signalé) (N594). Les laisser actives : elles servent encore aux étapes 13 et 20.
10. PDF scanné dans `hibou-import`, puis dans `materiel/a-ranger/` (N534) ; tableau de qualité et ticket du lundi (N535, à lancer à la main).
11. Écrans en Nuit et en Brume, et au téléphone : accueil, formulaires, fenêtre de partage, page d’administration. Y prendre les captures.

**Comptes et droits**

12. B reçoit le rôle administrateur par la commande, puis le perd par la page, session ouverte : page et alertes fermées aussitôt, simple utilisateur du chat,
    commentaires des pouces lisibles mais pas les conversations, « Restaurer » refusé (N651, N732, N533). `hibou-admin` : espace OpenCode, conversations d’une autre
    personne (N650). Annuaire : groupe des administrateurs vers le rôle limité, administration de Forgejo retirée (N652).
13. Personne ajoutée depuis la page avec 13 caractères (refusée) puis 14 (acceptée) (N678). C retiré puis effacé, avec un compte Grafana et une tâche planifiée :
    plus rien dans le chat, avis au nom de « Ghost », la tâche ne part plus (N593).
14. `hibou conservation 1` avec une conversation vieillie dans la base, mise à jour, puis `systemctl start hibou-conservation` ; remettre `jamais` (N593).
15. 21 mauvais mots de passe sur le chat en 5 minutes : alerte reçue, tentatives au journal d’audit (N679).

**Pannes et sauvegardes**

16. Arrêter tour à tour le chat, Forgejo, un agent et la documentation : alerte après 5 minutes, puis fin d’alerte (N590). Arrêter ComfyUI et llama-swap, puis
    `hibou diagnostic --panne` sur chaque hôte : la cause s’y lit ; lire le fichier en entier, aucun nom, aucune adresse (N704, N705).
17. Création d’images (#86) : dix images de suite, `mettre-a-jour doc`, arrêt et démarrage de la VM, dix images de nouveau. **Fait au banc (26/12) : 3 × 10 images sur 10, 4 s chacune ; défaut trouvé et corrigé (N758, cartes mélangées après redémarrage), preuve sur deux redémarrages. Hypothèse forte : N758 est la cause du ticket 86 (création d’images perdue après un redémarrage) ; ticket laissé ouvert jusqu’à la preuve chez les personnes touchées.**
18. `hibou essai-restauration`, puis le même par le bouton de la page : comptes, dépôts et conversations annoncés, aucun disque resté (`pvesm list`) (N700, N701, N753).
    Une fois avec le stockage de forge presque plein : l’essai passe sur un autre, ou dit combien il manque (N753).
    Une fois interrompu par Ctrl+C, puis relancé. Arrêt « stockage plein » : voir N701 au journal. `essai-reprise` si le PBS d’essai est allumé (N702).
19. Depuis la page : `sauvegarder`, un document et un pouce ajoutés, puis restaurer cette sauvegarde. Document disparu, sauvegarde de sécurité faite, `hibou-avis` et
    dossiers présents, `diagnostic` propre (N533, N731). Puis `hibou restaurer` sur une forge réinstallée (autre identité, Proxmox VE 9.3) (N753).
20. `renouveler-secrets auto 30` avec une date avancée, lancé **pendant** un essai de restauration : le premier dimanche du mois, les deux se suivent à une demi-heure.
    Les deux réussissent ; doc, dev, connexion unique, agent, postes et tâche `[ticket …]` marchent (N532, N750).

**Hibou · Infra**

21. Équipement réel ou simulé, hors IOS, avec sa vraie documentation dans `materiel` : famille et action proposées, puis relues ; page citée (N537, N538).
    Nuit suivante : `PARC.md`, vulnérabilités, question dans le chat par A et par une personne sans accès (N539, N540).

**Modèles, le soir**

22. dev 8 Go : `hibou comparer-modeles dev`, puis `comparer-modeles-annuler dev`. Pendant l’essai, couper la VM une fois : le modèle en place revient (N371).
23. `hibou comparer-modeles images` : le ComfyUI figé connaît-il Z-Image ? Sinon `HIBOU_ACTUALISER=comfyui`. Bouton Image et `creer_icone` avec le modèle choisi.
24. Deux cartes identiques de 8 Go dans une VM (configuration notée avant, remise après, 30 Go de mémoire) : palier 16 Go, MTP, `tensor`, candidat Qwen4, vision.
25. `systemctl start hibou-integrite-modeles` sur doc et dev, après l’adoption ou le refus d’un candidat : zéro différence, chat utilisable (N676).
26. `hibou evaluer tout`, trois passages avec le réglage actuel, trois avec `--min-p 0` : garder 0 seulement si la note monte.

**Retour et installation neuve, en dernier**

27. `hibou revenir forge`, puis de nouveau `mettre-a-jour forge` : comptes et conversations présents, `feedback` toujours sans copie (N731).
28. Installation neuve de forge avec un bundle qui a un mot de passe de 12 caractères : elle passe (N678). Poste Windows 11 neuf : partage de la documentation, télémétrie
    coupée, `/remote` (N671, N677, N672).

### Si une étape échoue : retour d’un seul point

`hibou revenir <rôle>` annule tout ce qui est dans la VM. Sinon :

| Point | Retour |
| --- | --- |
| Conteneur en échec (N670, N671) | retirer `$DURCI` de son bloc, puis `mettre-a-jour` ; pour un service à cartes, `cap_drop` seulement |
| Noyau et SSH (N672) | effacer `/etc/sysctl.d/60-hibou.conf` et `/etc/ssh/sshd_config.d/10-hibou.conf`, `sysctl --system`, `systemctl reload ssh` |
| Cartes gardées prêtes (N673) | `systemctl disable --now nvidia-persistenced` |
| Services de l’hôte et de forge (N674) | effacer `durci.conf` et `hibou.conf` dans `/etc/systemd/system/<service>.service.d/`, `daemon-reload`, redémarrer |
| Mémoire et ordre des VM (N675) | `qm set <id> --balloon 0`, `qm set <id> --delete startup` |
| Relecture des modèles (N676) | `systemctl disable --now hibou-integrite-modeles.timer` |
| Mots de passe (N678), échecs comptés (N679) | `MDP_MIN=12` ; vider `REFUS` et retirer `refus` du journal d’accès |
| Pare-feu (N682) | `systemctl enable --now` à la place de `restart` dans `pare_feu` |
| Secrets automatiques, conservation | `hibou renouveler-secrets auto non`, `hibou conservation jamais` |
| Modèle candidat | `hibou comparer-modeles-annuler doc`, `dev` ou `images` |

Sans retour possible : copies de conversations des pouces (N731), données effacées par `comptes effacer` et `conservation` (N593). Seule une sauvegarde les ramène.

### Ce que le banc ne peut pas prouver

- **Cartes de 24, 96 et 128 Go**, et la complétion 7B de 32 à 96 Go : `comparer-modeles` et le contrôle à l’installation décident sur les cartes de chacun ; sans
  mesure, le modèle en place reste.
- **La panne d’origine de la création d’images (#86)** : vingt images réussies ne disent pas pourquoi elle s’est arrêtée ailleurs. Il faut le rapport `--panne` du serveur concerné.
- **L’usage à plusieurs** : questions fréquentes et qualité demandent au moins 3 vraies personnes ; fausses alertes de connexion, une semaine normale.
- **La durée** : essais du premier dimanche du mois, renouvellement tous les 90 jours, conservation sur des mois. Lancés à la main ou date avancée seulement.
- **Un vrai Active Directory**, une vraie bascule de haute disponibilité et un vrai parc d’équipements, sauf si le banc en a.
- **La justesse des modèles** : une famille d’équipement écrite d’après une documentation vaut ce que vaut la documentation ; la relecture reste nécessaire.
- **Les vulnérabilités** : comparées à la version seule, donc « possibles » ; VMware ESXi n’est pas comparé.
- **Le contrôle anti-fuite sans les vraies valeurs du site** : le secret GitHub `HIBOU_VALEURS_SITE` est à créer par le propriétaire.
- **Le saut direct depuis la 0.24.0** : à prouver une fois, sur la dernière version, avec une copie remplie.

### Pour les versions suivantes

- **Chat** : assemblée, voir plus haut. Garder `ENABLE_ARTIFACTS=false` avec les Créations, et `dossiers_partage.py` (N596).
- **1.0.0** : tunnel entre les VM et clé propre à Grafana (N680, N681, réservés).
- **Office et navigateur** : leur origine dans `CORS_ALLOW_ORIGIN` et, dans un cadre, dans `frame-ancestors`.
- **À chaque version d’Open WebUI** : `dossiers_partage.py` retouche six fichiers ; texte introuvable, le partage reste fermé et l’installation le dit.

## Socle à jour : état au 24/12/2026 (N560 à N566)

Part de `developpement-0.25.0`, sans rien y ajouter. Open WebUI 0.14.3, .NET 10, Forgejo 18 préparé, veille, paliers non mesurés. Essayé avec les
vraies images hors d’un serveur (détail au journal). Numéro de version donné à la publication ; notes de version, PDF et captures à faire alors.

À essayer au banc, dans l’ordre :

1. `telecharger` (« La garder »), puis `mettre-a-jour forge` depuis la 0.25.0 ; compte rendu : « 682 textes sur 682 ».
2. Se reconnecter ; anciennes conversations, fichiers, bases et modèles présents ; `diagnostic` et `essai` complets.
3. Avec les vrais modèles : exports, Publier, Relire, Traduire, gabarits, recherche dans la documentation, « Hibou · Code ».
4. Laisser le chat ouvert plus de 15 minutes, puis envoyer un message : la session se renouvelle seule.
5. Bandeau de maintenance, questions fréquentes, usage par équipe, inventaire, import en masse.
6. `hibou revenir forge` : retour en 0.13.5, puis nouvelle mise à jour.
7. CI : `modele-dotnet` (.NET 10) et un projet resté en .NET 8.
8. Cartes (N566), sur doc puis dev : `mettre-a-jour`, `docker exec hibou-<rôle>-llama-swap-1 nvidia-smi -L`, `systemctl daemon-reload`, même commande : mêmes
   cartes, sans redémarrage. Pareil pour l’exportateur, et ComfyUI sur doc. Puis arrêt et démarrage de la VM : tous les conteneurs repartent.
   En cas d’échec : `ls -l /dev/nvidia* /dev/char/195:*` et la version de runc.
9. Poste Windows et Linux neufs (N565) : l’éditeur s’ouvre en français la première fois ; un poste déjà installé garde ses réglages.

Passer à Forgejo 18, une fois publiée (prévue le 14/01/2027, avant l’arrêt de la 17 le 28/01/2027) :

- lire ses notes de version ; `IMAGES[forgejo]` en version exacte (`:18.0.x`, jamais `:18` : la veille ne verrait pas ses correctifs) ; migration sur une copie remplie en 17, puis au banc ; pas de retour sans instantané ;
- revérifier les lectures directes de `gitea.db` (usage, audit, conformité), `ACCESS_LOG_TEMPLATE`, les thèmes de la charte (`charte/OUTILS.md`), la
  connexion unique, l’annuaire et les tâches du runner ; clés SSH DSA refusées : prévenir les personnes concernées ;
- la 18 est suivie jusqu’au 29/04/2027 ; la 19, prévue le 15/04/2027, est la prochaine version longue (jusqu’en juillet 2028).

À prévoir : Node 22 (image de l’agent) n’est plus suivi après avril 2027.

## Manuel (N740, N741)

Où ajouter une fonction, et comment l’écrire : règles en commentaire en tête de `docs/manuel/Hibou-manuel.md`. À la publication : `docs/manuel/captures-admin.py`,
puis `docs/manuel/construire-pdf.py` (dépendances en tête de chaque fichier). Le second liste les captures sous 400 points par pouce.

Captures à refaire au banc, fenêtre de 1280 × 800, densité 4 (`deviceScaleFactor: 4`), thème Brume, PNG à 256 couleurs ; ajuster `GARDER` (bas d’écran coupé) dans
`construire-pdf.py` si le cadrage change :

1. Encore sombres dans le manuel : schéma dessiné dans le chat, tableau « LLM en direct ».
2. Retirées parce que floues, à remettre une fois refaites : VSCodium et Continue sous Windows (écran de la VM en 3840 × 2400, échelle 300 %), chapitre 9, « Travailler
   depuis ton éditeur » ; `hibou-code` dans le terminal, même chapitre ; rapport du matin, chapitre 14.
3. Pour la galerie seulement, encore à l’ancienne charte : les écrans du dossier `0.23.0` et le dépôt `materiel`.

## OpenCode 2 : état au 25/12/2026 (N620 à N624, pour la 1.0.0)

Branche partie de `developpement-0.25.0`, 0.25.0 publiée fusionnée. Essayé ici avec le vrai OpenCode 2.6.7, un vrai Caddy, un vrai sshd et un faux modèle ; rien au banc.
À essayer au banc, dans cet ordre :

1. Bundle : l’image `opencode` se construit, `versions.lock` passe de 1.19.6 à 2.6.7 sans rien demander, archives des postes sans `cache`.
2. `mettre-a-jour forge` sur une forge qui a des conversations 1.19.6 : elles s’ouvrent encore dans `code.` ; compte créé dans Forgejo compris.
3. Vrai modèle : une session complète, une image jointe, la compaction, puis `hibou essai` (dont « Hibou · Code garde ses réglages »)
   et un ticket étiqueté `hibou`. Dans un projet qui a un `AGENTS.md`, l’agent le lit avant de travailler.
4. `code.` ouvert dans le portail : onglet Code, retour depuis `/hibou-poste/`, thème Nuit et Brume.
5. Poste Windows (PowerShell 5.1) : installateur par-dessus une 1.19.6 puis par-dessus une 2.x, service d’OpenCode en marche ;
   `hibou-code`, `/remote`, `/remote copier`, et `opencode` seul dans un projet qui a ses réglages. Les scripts n’ont eu ici qu’un contrôle de syntaxe.

Fusionné avec la 0.28.0 (branche des idées pour Hibou · Code) : seules les procédures `procedure-*` sont permises, et OpenCode 2 voit seul une procédure
ajoutée, changée ou retirée (essayé avec la 2.6.7) ; la relecture forcée par `hibou-comptes-forgejo` est retirée.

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
- Vitesse (MTP, mode `tensor`) : traitée par la version « fiabilité et exploitation » (N372).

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
  N260 à N299, charte 3 N300 à N349, relecture générale N400 à N449, fiabilité et exploitation N370 à N373, N530 à N540, N590 à N596, N650 à N652,
  N670 à N683, N700 à N705, N730 à N732, N750 à N753 ; libres à partir de N754.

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

- Poste Windows : Git n'est pas fourni par Hibou ; sans lui, l'éditeur ne peut ni valider ni pousser. À installer depuis le miroir de logiciels du site, en attendant qu'il soit livré avec le poste.
- Éditeur : à la première ouverture, Continue montre une carte qui propose des clés OpenAI, Anthropic ou Gemini. Il suffit de la fermer : Hibou · Code est déjà configuré et répond sans clé.
- Une VM doc ou dev déjà créée garde sa mémoire : à réduire à la main si elle dépasse les trois quarts de l’hôte
  (`qm set <vmid> --memory <Mo>`).
- Questions fréquentes : regroupement jamais observé avec plusieurs vraies personnes.
- Copie hors ligne : `bundle.js` de mkdocs-material garde des références unpkg inutilisées ; le site marche réseau coupé.
- L’avis du modèle (Relire, relecteur) est consultatif ; le 9B peut se tromper.
- Paliers de 16 Go et plus : dimensionnés d’après la taille des poids, à valider sur le matériel (#17).

## Feuille de route (validée par le propriétaire)

- **0.28.0** : version « chat » (#74 à #78) : voir plus haut.
- **Après la 1.0.0** : bureautique (complément Office local et LibreOffice, #79) et navigateur (« Demander à Hibou », #80).
- **0.29.0** : Hibou sur Linux sans Proxmox (#88). **0.30.0** : démonstration Windows par WSL2 (#89), tout en ligne, une commande
  pour installer, une pour tout désinstaller, une seule carte partagée avec l’affichage.
- **Fiabilité et exploitation**, après la 0.26.0 publiée : voir plus haut. Elle reprend les idées de la 0.33.0 et de la 0.34.0.
- **1.0.0** : alertes par courriel (#35), analyse des images à la préparation (#36), premier passage guidé (#37), notifications
  personnelles (#38), évaluation sur les questions de l’équipe (#39), veille des versions en amont (#40).
- **De côté** : double authentification pour tous (#16), mises à jour npm (verrou à régénérer).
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
