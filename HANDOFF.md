# Relais de Hibou

_À lire avant de travailler sur une branche ; à tenir à jour en fin d’étape._

## 0.35.0 : état au 29/12/2026 (PR 128, base : `main`)

Entre la 0.28.0 et la 1.0.0, choix du propriétaire du 26/12, OpenCode 2 compris. Réunit, chacune par une fusion : chat (PR 124, N770 à N780, N884 à N886),
Hibou · Code et ses agents (PR 126, N800 à N809, avec OpenCode 2, N620 à N624, puis usine logicielle, N810 à N824), équipe et administration (PR 123, N830 à N841) ; accord entre les trois : N887, N888 ;
fiches des grands équipementiers livrées d’avance (PR 129) : N790, N791, N889 ; pages réservées, un dépôt par équipe (PR 133) : N844 ; carte du réseau et suites de Hibou · Infra (PR 130) : N850 à N859, N842, N843, puis N845, N846.
Numéros libres : N782 à N789, N792 à N799, N828, N829, N847 à N849 ; banc : N920 à N941 pris, libre à partir de N942. Contient la 0.28.0 publiée
le 29/12 (corrections du banc N896 à N919 et N932 à N941 comprises). Reste : le banc, avec `hibou banc` pour une partie (voir ci-dessous).
**Rien n’est essayé sur un serveur Hibou, sur une carte ni avec le vrai modèle de dev.**

Essayé hors banc : vrai Open WebUI 0.14.3, vraie Forgejo 17.0.5, vrai OpenCode 2.6.7, Qwen3.5 4B sur processeur, chaque partie à part ; puis ensemble : contrôles
de `CLAUDE.md`, `compose.yaml` et `Caddyfile` produits par `installer_forge` (acceptés par Docker et Caddy 2.11.9), archive d’une personne et bilan sur une base
d’OpenCode reprise par la 2.6.7, scripts des postes Windows avec PowerShell 7 sous Linux et le vrai OpenCode (N888).

- **OpenCode 2** : N801, N803, N804, N806, N807 et N808 passent par l’agent réécrit pour son interface. Rien n’y dépend du reste de la 1.0.0.
- **Base d’OpenCode** : la 2 recopie les conversations dans `session_v2`, `session_message` et `session_part`, et laisse `session`, `message` et `part` en
  place, figées. Un programme qui lit les anciennes ne voit aucune erreur, seulement rien de neuf (N887).
- **Où** : `gabarit_auto` (N771, N776, N777), `calculs.py` (N772), `documents.py` (N773, N774, N779), dossier `voix/` du bundle (N775, N779).
- **Usine logicielle (N810 à N822)** : `amorces/agent/suites.py` (après un ticket ou une fusion), `apercus.py`, `nuit.py`, et `outils/`, copié dans l’image de l’agent. Essayée hors banc
  avec les vrais Forgejo, runner, Caddy, oauth2-proxy et OpenCode, modèle simulé : ce que vaut le travail du vrai modèle de dev reste à voir au banc.
- **Fiches d’équipements** : `amorces/materiel/fiches/` est produit par `amorces/materiel/fiches.py`, commandes en tête du fichier ; à refaire de temps en temps, puis relire le diff.
- **Pages réservées (N844)** : `reserve_installer` puis `amorces/reserve/reserve.py`. La séparation ne se fait qu’une fois : le crochet `hibou-reserve` du dépôt `hibou-docs` sert de repère. `hibou-redac` n’a
  aucun accès à `hibou-equipes` : son jeton sert à tout le chat. Ne pas le lui donner.
- **À la publication** : date du `CHANGELOG.md` et du manuel, notes (ébauche : `docs/notes-de-version/v0.35.0.md`), captures, PDF du manuel, « À valider » de `docs/FONCTIONNALITES.md`.
- **À la fusion avec la 1.0.0** : première visite (N433) et nouveautés (N835) ne doivent pas se répéter ; l’alerte de secours (N830) peut aussi partir par le
  relais de courriel (N430).

### Essais au banc : une mise à jour, huit passages

**`hibou banc` en fait une partie seul** (`amorces/essai/versions/0.35.0.py`, N927), avec les essais des versions d’avant, un résultat par ligne du compte rendu. Le compte B y a son propre projet, retiré à la fin.

| Passage | Fait par `hibou banc` | Reste à la main |
| --- | --- | --- |
| 1 | Mise à jour, diagnostic, essai | État de départ de B et C, `voix/` mis de côté, tailles, `free -h` |
| 2 | Accueil, outils réduits, ticket, `/en-procedure`, fiche d’équipement, anonymisation (texte et Word, aller et retour), modèles Word et Excel, quiz, présentation, fiche de révision, résumé audio réécrit par la dictée, calcul et graphique dans un navigateur | Micro sous Chrome, Edge et Firefox ; fichiers ouverts dans Office ; justesse des textes |
| 3 | Rien | Tout (Windows, `hibou` dans PowerShell et `cmd`, téléphone) |
| 4 | Plan, défaut reproduit et corrigé, avis et risque, aperçu ouvert à dev et refusé à A, remarque reprise, fusion, notes de version, annulation, découpage | Conversations de `code.`, code repris d’ailleurs, captures et film, `hibou-solutions`, lenteurs, vraie base, npm, trois aperçus |
| 5 | Fiche de secours, `conformite --pdf`, archive de B préparée | Le reste |
| 6, 7 | `hibou-nuit` invisible pour A et B | Le reste |
| 8 | Étape `retour`, si elle est demandée | Le reste |

La liste détaillée ci-dessous reste la référence pour ce qui se fait à la main. Essais joués hors banc avec des modèles doc et dev simulés : au premier passage, un échec peut venir de l’essai lui-même.

Après ceux de la 0.28.0. Les points entre parenthèses sont tous prouvés par le passage : ne pas les refaire à part. Une seule mise à jour de chaque VM.
Comptes : A (chat seul), B (équipe dev), C (à faire partir). Les étapes 1, 7 et 8 prennent du temps machine : lance-les, puis passe à la suite.

**1. Avant et pendant la mise à jour**

- Avant : B fait deux conversations dans `code.` et une sur le poste Windows, en 1.19.6 ; C a un ticket, une page `responsable:`, une pull request, un dépôt modifié dans Hibou · Code et
  une tâche programmée. Relève le temps du premier mot (compte A) et `free -h` des trois VM. Instantané des trois VM.
- `telecharger` sur le bundle existant. Attendu : `versions.lock` à OpenCode 2.6.7 sans question, archives des postes sans `cache` (N620) ; `voix/dictee/` 4 fichiers, `voix/lecture/`
  2 fichiers, `owui-py/piper_tts-*.whl` (N775, N779). Note la taille du bundle et de l’image de l’agent (N805, N815).
- `mettre-a-jour forge` avec `voix/` mis de côté : micro absent du chat. Remets `voix/`, relance la même commande : micro présent. Puis `doc`, `dev`, `diagnostic`, `essai`.
  Attendu : aucun échec, « Hibou · Code garde ses réglages » compris ; premier mot plus rapide (N770) ; mémoire de doc et dev presque inchangée (N830).

**2. Chat, compte A, une vingtaine de minutes**

- Accueil : « Essayer » écrit la demande sans l’envoyer, déconnecté puis connecté (N835).
- Question de documentation : sources citées (N770). « Fais-en un ticket dans <dépôt> » : formulaire rempli, y compris sans être connecté à la forge ; `/en-procedure`, puis « Publier » (N771).
- « Combien de ports PoE sur le C9300-48P ? », puis « Et son poids ? », puis « Quel est son débit ? ». Attendu : 48 ports PoE+, 7,59 kg, lien « Source » ouvert dans `fiches-livrees/`
  du dépôt `materiel` ; pour le débit, Hibou dit que la fiche ne le donne pas et renvoie au constructeur, sans inventer (N790, N791).
  Puis « Anonymise ce texte : », un texte qui nomme une personne et ce modèle. Attendu : personne masquée, modèle gardé, aucune fiche dans la réponse ; et « Fais un résumé audio de la procédure … » : deux minutes à écouter, pas une procédure écrite (N889).
- Dictée par le portail et par `chat.<domaine>`, sous Chrome, Edge et Firefox : texte juste, mémoire de forge relevée pendant ce temps (N775).
- Tableur de plusieurs milliers de lignes, puis CSV au format français : total égal à celui d’Excel, graphique affiché (N772, N885).
- Sur le poste Windows, avec Office : Word anonymisé puis « Remets les vrais noms : », formulaire Word, `.dotx` et Excel remplis. Attendu : ouverts sans réparation, aucun nom oublié sans
  être signalé (N773, N774, N884, N886).
- Quiz, présentation, fiche de révision et résumé audio sur une même procédure : bonnes réponses justes, PowerPoint au modèle de l’entreprise, lecteur visible (N776, N777, N779).
  À refaire à chaque palier de modèle, cette ligne seulement.

**3. Poste Windows (PowerShell 5.1), compte B**

- L’installateur en une commande par-dessus la 1.19.6, OpenCode ouvert, puis une seconde fois par-dessus la 2, son service en marche. Attendu : « Cle d'API acceptee », `opencode --version` à
  2.6.7, aucune question en plus du certificat ; le fichier `opencode.exe.ancien-…` disparaît au second passage.
- `hibou`, dans PowerShell puis dans `cmd` : Hibou · Code s’ouvre ; `hibou-code` aussi (N824). `Maj + Tab` change de mode, l’ancienne conversation est là. `/remote` : session pilotée depuis un téléphone, coupée à la fermeture du terminal. `/remote copier` : adresse de la
  conversation, ouverte sur le serveur. `opencode` seul, dans un projet qui a son `opencode.json` : celui du projet est ignoré (N620, N622, N624, N888).

**4. Hibou · Code, compte B**

- `code.` dans le portail, Nuit et Brume : les deux conversations d’avant s’ouvrent ; session complète avec image jointe et compaction ; `AGENTS.md` du projet lu d’abord ; retour depuis `/hibou-poste/` (N620, N623).
- Demande, sans le dire, une fonction qui existe dans un autre dépôt : `forgejo-chercher` lancé, code repris (N802).
- Ticket « tableau trop large sur téléphone » : `hibou-plan`, plan corrigé, puis `hibou`. Attendu : le code suit le plan corrigé, deux images dans la pull request (N801, N805).
- Sur cette pull request, trois remarques (une juste et durable, « toujours … », une question, une fausse). Attendu : trois réponses, CI verte, pas de boucle avec le relecteur, une seule règle proposée
  pour `AGENTS.md`. Puis `hibou` sur une pull request ouverte à la main. Tableau « Agent de code » : relectures comptées (N803, N804).
- Pull request à cas piégés (déjà traités ailleurs dans le fichier) : écartés avec leur preuve dans `docker logs` du relecteur, avis en moins de 5 minutes, « Risque … » en tête et relecteurs
  spécialisés nommés à la fin (N800, N818).
- Un projet avec une page web et des tests, issu de `modele-python`. Ticket qui décrit un bug : attendu « Défaut reproduit » dans le ticket, et un film lisible dans la pull request
  (N810, N819, N820).
- Lien d’aperçu de cette pull request, depuis le poste de B puis avec le compte A. Attendu : ouvert pour B, « Accès réservé » pour A, plus rien après la fusion ; `free -h` de forge relevé
  avec trois aperçus. Une branche qui ajoute une seconde d’attente à une page : signalée (N816, N821).
- `hibou-decoupe` sur un gros ticket, puis `hibou`. Attendu : la deuxième étape ne part qu’après la fusion de la première (N813). `hibou-solutions` sur un autre, en dernier : tableau des trois
  solutions, durée notée (N817).
- Fusionne une pull request qui casse un test. Attendu : annulation proposée en moins de 15 minutes, cause juste ; rien d’écrit sur `main` (N811). Pose ensuite l’étiquette `v1.0.0` :
  notes de version fidèles (N812).
- Projet avec `.hibou/base` à `postgres` : tests verts chez l’agent et dans la CI (N815). `systemctl start hibou-dependances` sur un projet npm figé une version en arrière : pull
  request avec son verrou, CI verte (N814).

**5. Administration**

- « À activer » : chaque ligne vraie, « Ouvrir » mène au bon onglet ; `./hibou fiche-secours` sur deux hôtes : deux pages, hôtes justes, ligne disparue en deux minutes (N831, N832).
- `nouveaux: 1` sur une page, `hibou conformite --pdf`, tout fusionné ; compte neuf : « Pour commencer » contient la page (N836) ; second `conformite` : charte non reproposée (N834).
- `hibou comptes donnees` pour B : conversations d’avant et d’après la mise à jour, lignes du chat dans `journal.json` ; B la télécharge, A ne peut pas (N838, N841, N887).
- `hibou comptes depart` pour C : les cinq choses y sont ; « Confier », puis `comptes retirer` (N833).
- Page d’administration : ajouter D (équipes doc et dev), lui donner une nouvelle clé, la passer dans doc seul, puis la retirer, avec une réponse du chat en cours chez A. Attendu : moins de
  2 minutes à chaque fois, sans « mise à jour complète » ; `docker ps` : chat et forge jamais recréés ; l’espace de code de D s’ouvre dans la minute ; ancienne clé refusée par `llm-dev` ;
  après le retrait seulement, chat relancé une fois A servie (N825, N827).
- `hibou bilan` : questions, demandes de code, disponibilité et kWh égaux à Grafana ; PDF d’une page, message reçu (N839).

- Pages réservées (N844). Avant la mise à jour : une équipe `rh` avec un membre, deux pages réservées dans `hibou-docs` (une par `equipe:`, une par `.equipe`), une pull request ouverte sur l’une d’elles.
  Attendu après : pages dans `hibou-equipes/rh` avec leur historique, mêmes adresses sur `docs.` ; comptes A et B : les pages communes, partout ; le membre lit aussi celles de son équipe,
  propose un changement et le voit en ligne moins de deux minutes après la fusion, contrôles du runner verts. « Publier » sur une page `equipe: rh` : lien vers le bon dépôt. Une ancienne copie de `hibou-docs` : envoi refusé.

**6. Pannes, en dernier dans la journée**

- `sudo hibou-secours essai` sur doc et dev : reçu sur Android et dans un onglet. Arrête le chat, remplis un disque, débranche dev : une piste par alerte, donnée par doc quand dev manque (N837).
- `qm shutdown` de forge, 7 minutes : un message après 5 minutes, un au retour, fiche en `.md`. Prometheus arrêté 16 minutes : « alertes de forge coupées » (N830, N831).

**7. La nuit**

- `systemctl start hibou-agent-nuit` après 20 h : un projet avec deux dépendances vulnérables (une au miroir, une absente), un autre avec un fichier sans test. Attendu : deux pull requests,
  celle des tests ne touche pas au code, l’absente du miroir est seulement signalée ; Hibou · Infra passe à son heure (N806, N807).
- Même nuit, sur le projet web : une page à plus d’une seconde et un bloc copié deux fois. Attendu : un ticket et une pull request pour chacun, tests toujours verts, note du projet et page la plus
  lente dans le tableau « Agent de code » (N821, N822).
- Hibou · Infra, avec ce que le banc a d’équipements (sinon une VM Linux avec `lldpd` et `snmpd`), et le vrai Proxmox. `hibou nuit ajouter` en SNMP puis en SSH, `hibou nuit balayage` sur la plage du banc,
  `hibou nuit essai`. Attendu : `RESEAU.md` et `ADRESSES.md` justes, VM nommées sur leur nœud, constructeur des appareils physiques (`udev` d’Ubuntu 26.04), schéma lisible en Nuit et en Brume. Seconde passe : aucun faux changement (N850, N851, N855).
- `hibou-nuit` après la mise à jour. Attendu : à l’adresse `hibou-administration/hibou-nuit`, historique et tickets compris ; comptes A et B : 404 à l’ancienne et à la nouvelle adresse ; un compte
  passé par `hibou comptes administrateur <identifiant> oui` : le lit, et ne le lit plus après `non` (N843).
- Compte administrateur : « Où est branché <nom d’une VM> ? », « Si je coupe <équipement> ? ». Attendu : la bonne réponse avec la date. Comptes A et B : aucune donnée du réseau (N852, N854, N843).
- `hibou nuit surveiller oui`, branche une machine neuve, `systemctl start hibou-nuit-appareils` hors de la plage. Attendu : une notification avec son port, une seule. Puis `surveiller non` : minuterie arrêtée (N853).
- `SUIVI.md` et `remplacement/` relus : défauts vrais, aucun secret recopié dans `SUIVI.md` (N856, N857). La prévision (N858) demande 14 nuits : à regarder plus tard.
- Ticket « VLAN 30 sur sw1 et sw2, et sur leur lien », étiquette « à préparer », sur deux faux switchs en SSH. Attendu : le vrai modèle propose une suite, pas trois propositions ; « Appliquer » dans la page
  d’administration réussit ; avec le second switch qui refuse la dernière ligne, tout est annulé (N859).
- Équipement en API : `hibou nuit ajouter` avec un chemin qui donne l’état des disques, puis un second sans jeton valide. Attendu : le premier lu, le second « illisible » en tête du rapport (N845).
  Ticket pour une action absente de la liste, manuel de l’équipement dans `materiel` : la pull request cite la page de chaque appel ; manuel retiré : « appel non trouvé dans la documentation » (N846).
- Ensuite, carte dev libre, une à trois heures : `hibou evaluer agents`. Tableau au journal ; si une organisation bat « natif », en faire la valeur par défaut de `HIBOU_AGENTS`. Tous réussis
  partout : ajouter des projets plus durs avant de conclure (N808).

**8. Retour arrière**

- `hibou revenir forge` : chat et conversations de Hibou · Code comme à l’instantané. Puis nouvelle mise à jour : tout est repris.
- Sans VM de chat (dev seul) : `hibou-recherche` tourne (N802). À faire seulement si une telle installation est déjà montée.

Deux points restent sans essai au banc : un modèle de dev sans vision pour les captures (N805), et les petites cartes pour le quiz (N776) si le banc n’a pas le palier.

## 0.28.0, version « chat » : état au 26/12/2026 (branche `claude/project-thread-06cjfl`, base : `main`)

Suit « fiabilité et exploitation » (0.27.0, PR 117), publiée le 27/12/2026 et fusionnée ici. Réunit, chacune par une fusion : souvenirs (#74) et recherche approfondie (#75) de l’ancienne 0.26.0, Créations
(#77, PR 94), procédures réutilisables (#78, PR 101). Numéros du journal : N200 à N203, N350, N351, N204, N861 à N865 (relecture) ; libres : N205 à N229.
**Essayé au banc** (Proxmox, cartes, vrais modèles, 26 au 28/12) : mises à jour des trois rôles, `hibou banc versions` (47 bons, 0 défaut), `hibou essai`, corrections N911 à N919 et N932 ; détail dans le relevé ci-dessous.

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

**Banc automatique** (N920 à N931 pris, N923 à N927 dans la 0.35.0 ; N932 à N941 pris au banc ; libre à partir de N942) : `./hibou banc declarer <domaine>` une fois, puis `./hibou banc` depuis le dossier du nouveau bundle.
Il fait seul les points 1, 2 et 5 ci-dessous (sauf ce qui suit) et prend les captures en Brume densité 4, en Nuit et au téléphone. Reste à la main, rappelé en fin de compte rendu :
exports des Créations ouverts dans leurs logiciels, plein écran et portail ; correction d’une page déjà créée ; tâche `[notification]` ; menu du chat sans « Automatisations » ;
point 3 (postes Windows et Linux) ; point 4 (gel). Premier passage au banc le 27/12, sans `retour` : 43 min, 117 contrôles bons,
1 défaut (N929), compte rendu mal nettoyé (N928). Deuxième passage (`versions` seul) : 35 bons, 2 défauts,
un dans l’essai (N898), un réel : gabarit avec un fichier joint suivi 3 fois sur 5 (N929). Cet essai et les autres réponses libres du modèle donnent maintenant un taux (N931), à rejouer avec `./hibou banc versions`. L’étape `retour` reste à prouver.
Il fait aussi les étapes 7, 8 et 12 de la liste de la 0.27.0. Reste d’elles à la main : document réservé joint à un dossier partagé (7) ; formulaires d’avis et d’idée remplis sur la page d’accueil (8) ;
rôle donné par la commande puis retiré par la page, session de Grafana, espace OpenCode de `hibou-admin`, annuaire (12).
Garde relue à la fusion : refus hors d’un banc déclaré, refaite juste avant la mise à jour et juste avant le retour arrière, et sur les numéros des trois VM. Une déclaration
faite à la main sur une vraie installation l’autoriserait : ne jamais en déclarer une. Un banc déclaré avant cette fusion est à déclarer de nouveau (empreinte changée).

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

### Relevé des essais au banc, 28/12/2026 (liste « Hibou 0.27.0 » ci-dessous, étapes 1 à 28)

- Faites : 1 à 18, 20, 22, 24, 25, 27 ; 2 depuis la 0.25.0 (forge seule, VM temporaire).
- Non jouable au banc : 23 (carte d’images de 8 Go). Reportée à la 0.35.0 : 26 (pas encore d’option `--min-p`).
- En cours : 19 et 28 (forge neuve sur VM temporaire, mot de passe de 12 caractères, puis restauration de la forge en service), 21 (famille PBS
  relue et fusionnée, action à relire), liste propre à la 0.28.0 (points 1 à 5 ci-dessus) et l’étape `retour` de `hibou banc`.
- Image jointe dans un dossier avec gabarit : refusée par la page sur le profil 8 Go (modèle sans vision) ; gabarit, dossier et appel d’outil vérifiés.

## À reprendre en 0.35.0 (relevé du banc 0.28.0, 29/12)

- `hibou banc` sans l’étape « avant » compare avec le relevé « avant » d’un passage précédent sans le dire : le refuser ou l’annoncer (vu au banc : comptes d’essai du passage précédent comptés comme perdus).


- Créations : 9 schémas sur 10 lisibles au banc ; l’échec vient de parenthèses dans une case sans guillemets. Ajouter à la consigne : texte des cases entre guillemets (A["texte"]), puis remesurer.
- « pull request vide » de l’essai : la classer en échec (décision du 29/12), pas en attention.

- Alerte SauvegardeEnRetard du type hors-cluster : double espace dans le message (numéro de VM vide). Paquets nuget microsoft.aspnetcore.app.ref et microsoft.netcore.app.ref absents du miroir : demandés quand un projet vise une autre version de .NET que celle du SDK livré (net8.0 avec le SDK 10, par exemple) ; hors Internet, un tel projet ne se compile pas. Projet demandeur non retrouvé (la mesure hibou_miroir_manquant ne le porte pas : l’y ajouter).

- `hibou nuit` : une lecture `api` qui rend une page HTML, ou déclarée sans chemin, doit sortir « illisible » au rapport du matin au lieu de passer pour bonne. Le chemin d’API est déjà accepté par la 0.35.0 (N845).
- Action préparée la nuit : elle doit citer la page de documentation qui contient l’appel, sinon « appel non trouvé dans la documentation » (le banc a vu une API PBS inventée).
- Sauvegarde hors cluster : l’échec n’est signalé que par l’alerte « sauvegarde ancienne » (26 h après la dernière réussite, soit environ 2 h après la tentative manquée) ; une mesure d’échec immédiate serait plus lisible.
- `cles_preparation` lit $HOME : `: "${HOME:=/root}"` si `hibou` peut tourner sans HOME (aucun service livré ne l’appelle aujourd’hui).
- Sauvegarde de 210 de 50 Go : voir si le miroir (paquets, images), refait depuis le bundle, doit y être.
- `rafraichir-bundle` (outil du banc) prévient quand les sources des images ont changé ; en produit, `hibou mettre-a-jour` pourrait le signaler aussi.

## Hibou 0.27.0 « fiabilité » : état au 27/12/2026 (PR 117, base `main`)

Version 0.27.0. Réunit, chacune par une fusion : sauvegardes et dépannage (N700 à N705), bonnes pratiques (PR 115, N670 à N683), avis et idées
(PR 116, N730 à N732), alerte, effacement et retraits (PR 107, N590 à N596), rôle administrateur (PR 105, N650 à N652), reste de la 0.34.0 (PR 104,
N530 à N540), modèles candidats (PR 103, N370 à N373), l’assemblage (N750 à N752), la 0.26.0 publiée, le manuel réécrit (N741), N197 et N753, puis les
corrections de la relecture et du banc (N754 à N761, N778, N860 à N895). Numéros libres à partir de N896 (N860 à N889 : relecture).
Essayé au banc sur Proxmox avec cartes : mises à jour des trois rôles, restauration et essais de restauration, retraits, partage réseau, Hibou · Infra,
puis `hibou essai` complet sur le bundle final (voir « Corrections de la relecture, essayées au banc le 26/12 »).

Ébauche des notes de version : `docs/notes-de-version/v0.27.0.md`.

### À la publication

- **Règle depuis la 0.28.0** : le relevé avant publication reprend chaque étape de la liste d’essais du relais avec « faite », « en partie » (ce qui manque)
  ou « pas faite ». La version ne sort que si toutes les étapes possibles au banc sont faites, celles des versions précédentes restées en suspens comprises.
- Restées en suspens de la 0.27.0 : 1, 4, 6 à 12, 14 à 16, 20, 22 à 28 pas faites ; 2, 3, 5, 13, 18, 19 et 21 en partie (détail dans le relevé de la 0.28.0).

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

22. dev 8 Go : `hibou comparer-modeles dev` répond « Aucun candidat à mesurer » (N376) ; comparaison et coupure en plein essai déjà faites avec la 0.28.0. `comparer-modeles-annuler` : après l’étape 24.
23. `hibou comparer-modeles images` : le ComfyUI figé connaît-il Z-Image ? Sinon `HIBOU_ACTUALISER=comfyui`. Bouton Image et `creer_icone` avec le modèle choisi.
24. Deux cartes identiques de 8 Go dans une VM (configuration notée avant, remise après) : palier 16 Go, MTP, `tensor`, candidat Qwen4, vision.
25. `systemctl start hibou-integrite-modeles` sur doc et dev, après l’adoption ou le refus d’un candidat : zéro différence, chat utilisable (N676).
26. `hibou evaluer tout`, trois passages avec le réglage actuel, trois avec `--min-p 0` : garder 0 seulement si la note monte.

**Retour et installation neuve, en dernier**

27. `hibou revenir forge`, puis de nouveau `mettre-a-jour forge` : comptes et conversations présents, `feedback` toujours sans copie (N731).
28. Installation neuve de forge avec un bundle qui a un mot de passe de 12 caractères : elle passe (N678). Poste Windows 11 neuf : partage de la documentation, télémétrie
    coupée, `/remote` (N671, N677, N672).

**Corrections de la relecture, essayées au banc le 26/12**

- N872 : après la mise à jour de forge, une clé SSH d’essai ouvre la forge.
- N874 : personne effacée avec un dossier partagé à son équipe et un fichier joint : dossier, partage et fichier gardés plus d’une heure après.
- N875 : tunnel vers Uptime Kuma ouvert avec le conseil affiché, refusé une fois l’ouverture retirée.
- N879 : dépôt `materiel` de plus de 1 100 fichiers, `a-ranger/` vidé et rangé.
- N881 : « comptes effacer » depuis un hôte sans la clé des VM : clé reposée, effacement réussi.
- N890 : effacement d’une personne fini d’un seul passage.
- N778 : gabarit joint avec un fichier joint (filtre installé, ancienne version en échec sur la même demande).
- N878 : faux commutateur coupé juste après l’écriture : proposition « à vérifier », sans erreur ; passe de nuit suivante publiée, l’échec compté.
- N882, N891 : révocation, puis réactivation complète (préparation, compte d’écriture, clés neuves, reprise) ; passe d’essai publiée.
- Partage réseau mis en service : copie hors ligne refaite au passage suivant de la minuterie.
- N892 : essai de restauration réussi (contenu comparé), Ctrl+C sans rien laisser, relance par le service, stockage plein simulé : autre stockage.
- `hibou sauvegarder` puis `hibou restaurer forge` de cette sauvegarde : dépôt créé après la sauvegarde disparu, clé SSH acceptée, diagnostic propre.
- N893 : `hibou diagnostic` jusqu’au bout (aucun échec). N894 : stockage d’origine retrouvé par la restauration (calcul relu sur la forge remise sur SSD).
- N895 : connexion WebSocket de l’essai refusée sans l’origine du chat, acceptée avec.
- Retrait d’une personne de l’équipe administration par l’annuaire : sortie de l’équipe, accès coupés, chat refusé.
- Base « Hibou · Sécurité » : aucun doublon ; chargement au repos, environ 2,5 minutes par document, plusieurs nuits pour les 479.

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
  N670 à N683, N700 à N705, N730 à N732, N750 à N753, N754 à N761, N778, N860 à N895 ; libres à partir de N896.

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

## Bundle d’essai de la 0.35.0 (note du 28/12)

Deux cartes de 8 Go avec HIBOU_PROFIL_DEV=16 : Qwen3.8 27B en place contre Qwen4 35B IQ2, MTP et tensor ; environ 34 Go de plus dans le bundle.

Modèle principal chargé dès le démarrage (N781) : redémarrer doc et dev sans rien demander, attendre trois minutes. Attendu : `/running` le donne « ready », et la première question répond sans
message de chargement.
