# Changelog

Toutes les versions, de la plus récente à la plus ancienne. Le détail de chacune est dans `docs/notes-de-version/`, les preuves
dans `docs/journal-corrections.md`. Seule la dernière a une page de version sur GitHub ; les autres restent disponibles par leur tag signé.

## 0.35.0 — à paraître

### Chat

- **Réponses plus rapides** : le modèle reçoit 10 outils d’Open WebUI au lieu de 17, environ 2 100 jetons de moins à lire et à garder en
  mémoire dans chaque conversation. Notes, calendrier et tâches du chat restent dans leurs pages (N770).
- **Suite à donner** : « Fais-en un ticket dans outils », ou `/ticket` : Hibou écrit le ticket à partir de la conversation et donne un lien vers
  le formulaire de la forge déjà rempli ; tu relis et tu le crées. `/en-procedure` tire de la conversation une procédure réutilisable (N771).
- **Calculs sur un tableau** : joins un tableur ou un CSV et pose ta question. Hibou calcule sur toutes les lignes, avec un programme, au lieu de
  lire quelques extraits ; il trace aussi les graphiques, aux couleurs de la charte (N772).
- **Anonymiser** un Word, un Excel, un PowerPoint ou un texte avant de l’envoyer dehors, mise en page gardée ; « Remets les vrais noms » au retour (N773).
- **Remplir un modèle** Word ou Excel joint, sans toucher à sa mise en page ni à ses formules ; ce qui manque est listé (N774).
- **Dictée** : le micro du chat écrit ta question. Le modèle de voix est livré et tourne sur le processeur de forge : 480 Mo de plus dans le bundle (N775).
- **Quiz** : tiré d’un document, avec questions à cocher et corrigé, à côté de la conversation (N776).
- **Présentation et fiche de révision** à partir de documents : PowerPoint à ton modèle, avec ce qu’il faut dire dans les notes (N777).
- **Résumé audio** : deux minutes à écouter, tirées de tes documents et lues par le serveur (N779).
- **Fiches des grands équipementiers livrées d’avance** : 4 716 modèles de 35 marques (Cisco, HPE, Dell, Fortinet, Juniper, Arista, Lenovo, Synology, APC…).
  Cite un modèle, Hibou répond d’après sa fiche : ports, PoE, alimentation, poids, lien du constructeur. À parcourir dans `fiches-livrees/` du dépôt `materiel` (N790, N791).
- **Corrigé à la relecture** : noms et mots de passe oubliés par l’anonymisation (N884), totaux faux sur certains tableaux (N885), modèle `.dotx` (N886),
  consignes mêlées quand un document est anonymisé, résumé en audio (N889) ou d’une technologie datée ou rangé dans un dossier (N780), téléphone en fin de phrase et titre collé au nom dans l’anonymisation (N923, N924).

### Hibou · Code et ses agents

- **OpenCode 2** : Hibou · Code passe au paquet `@opencode/cli`, l’ancien (`opencode-ai`) n’est plus mis à jour. Mêmes modèles, mêmes
  autorisations, mode « auto » et `/remote` compris ; les conversations du serveur et des postes sont reprises. Page web redessinée par
  OpenCode, en français, aux couleurs de Hibou. Postes : relancer l’installateur (N620). Dans le terminal, `Maj + Tab` remplace `Tab` (N888).
- **Dans le terminal d’un poste, `hibou` suffit** pour ouvrir Hibou · Code ; `hibou-code` marche toujours. Postes : relancer l’installateur (N824).
- **Instances OpenCode** : un mot de passe par personne, ajouté par Caddy et jamais montré (N621).
- **/remote copier** : la réponse donne l’adresse directe de la conversation ; une deuxième copie ne remplace plus la première (N622).
- **Réglages** : ceux de Hibou s’appliquent dans tous les projets, sous Windows aussi, sans question à l’ouverture (N624).
- **Relecture plus juste** : chaque remarque du relecteur est contrôlée sur le fichier entier avant d’être publiée ; celles que le code dément
  sont écartées, le doute les garde (N800).
- **Un plan avant le code** : l’étiquette `hibou-plan` sur un ticket demande un plan écrit dans le ticket, sans toucher au code. Il se corrige en
  commentaire, puis l’étiquette `hibou` lance le travail d’après ce plan (N801).
- **L’agent répond aux relectures** : tes remarques sur sa pull request sont corrigées sur la même branche, avec une réponse dans chaque fil. D’office
  pour les pull requests nées d’un ticket ; pour les autres, pose l’étiquette `hibou` sur la pull request (N803).
- **Recherche dans tous les dépôts** : l’agent cherche dans le code, la documentation et les tickets de tous les projets avant d’écrire ce qui existe
  peut-être déjà, et lit le fichier trouvé sans cloner le dépôt (N802).
- **L’agent regarde ses pages web** : il les ouvre au format bureau et téléphone, lit les erreurs de la console, corrige, puis joint les images à la
  pull request. Un navigateur entre dans l’image de l’agent : le bundle grossit (N805).
- **Failles corrigées la nuit** : ce que l’analyse trouve de grave sur la branche principale devient un ticket, puis une pull request de l’agent. Une
  dépendance n’y entre que si le miroir a la version corrigée (N806).
- **Tests manquants, la nuit** : l’agent écrit les tests du fichier le plus souvent modifié qu’aucun test ne cite (N807). Pour ces deux travaux : un par
  semaine et par projet, jamais proposé deux fois ; `HIBOU_AGENT_NUIT=0` les arrête.
- **Agents spécialisés, à mesurer** : un sous-agent « vérificateur » relit le travail avec un œil neuf avant la fin. Il est prêt mais éteint :
  `hibou evaluer agents` compare trois organisations sur cinq petits projets, `HIBOU_AGENTS` applique la meilleure (N808).
- **Règles retenues** : quand une remarque vaut pour tout le dépôt, l’agent propose de l’ajouter à `AGENTS.md`, dans une pull request à relire (N804).
- **Aperçu avant la fusion** : chaque pull request d’une application a son adresse, `https://<projet>-<numéro>.apercu.<domaine>`, réservée à l’équipe dev, refaite à chaque
  envoi et retirée à la fermeture. Trois à la fois, `HIBOU_APERCUS` change ce nombre, 0 s’en passe (N816). Une page devenue nettement plus lente est signalée (N821).
- **Le bug reproduit d’abord** : l’agent écrit un test qui échoue à cause du défaut, puis corrige. Hibou rejoue ce test sur `main` et sur la branche, sans croire l’agent (N810).
- **Gros ticket découpé** : l’étiquette `hibou-decoupe` propose deux à huit petits tickets ; `hibou` les fait dans l’ordre, le suivant une fois le précédent fusionné (N813).
- **Plusieurs solutions comparées** : l’étiquette `hibou-solutions` en écrit trois, l’une après l’autre ; les tests de chacune départagent les autres (N817).
- **Retour arrière d’une fusion** : quand `main` casse, Hibou rejoue les tests avant et après la fusion, puis ouvre la pull request d’annulation avec la cause probable (N811).
- **Notes de version** : une étiquette `v1.2.0` posée sur un projet remplit sa page de version d’après les pull requests fusionnées (N812), même créée depuis la page de la forge (N926).
- **Jamais fusionnée sans toi** : sur un dépôt créé à la main, sans approbation exigée, la pull request de l’agent attend une personne (N925).
- **HibouFactory** : le dépôt de paquets de la forge a son nom, dans la barre du haut de la forge et sur la page d’accueil. Adresses, jetons et réglages
  des postes ne changent pas (N793).
- **Plus de paquets au départ** : Proxmox, équipements réseau et Windows (`proxmoxer`, `napalm`, `pysnmp`, `pywinrm`), formulaires FastAPI, tests React,
  PDF et gros tableaux. Environ 200 Mo de plus dans le bundle. Une liste `miroir.d/` que tu as changée est gardée, et `telecharger` dit ce qui lui manque. Les paquets pip et npm
  déjà bons ne sont plus retéléchargés (N794).
- **npm sans Internet** : `npm install vitest`, `eslint`, `jest`, `vite` ou `jsdom` échouait depuis la forge ; corrigé pour l’agent, les tests et les aperçus (N797).
- **Logos dans la forge** : chaque équipe a le sien devant son nom, en Nuit et en Brume ; une équipe que tu ajoutes reçoit le logo commun. Les organisations
  `hibou-administration` et `hibou-equipes` ont aussi le leur, même sans le chat, et un logo choisi à la main n’est plus remplacé (N795, N796).
- **npm à jour** : la pull request du lundi met aussi à jour `package.json` et son fichier de verrouillage (N814).
- **Vraie base pour les tests** : `.hibou/base` contenant `postgres` ou `mariadb` ouvre une base neuve à chaque passage, chez l’agent comme dans la CI (N815).
- **Relecteurs spécialisés et niveau de risque** : l’avis commence par « Risque faible, moyen ou élevé » et sa raison ; sécurité, données, infrastructure, performances ou interface,
  deux relecteurs de plus au maximum selon les fichiers touchés (N818).
- **Application pilotée et filmée** : l’agent lance l’application, suit un parcours dans un navigateur et joint le film à la pull request (N819). Il lit son journal, ses
  erreurs et ses durées pour trouver une panne (N820).
- **Lenteurs et ménage, la nuit** : la page qui dépasse une seconde, puis un bloc répété, une fonction trop longue ou jamais appelée. Chaque projet a sa note de qualité, de A à
  E, dans le tableau « Agent de code » (N821, N822).

### Équipe et administration

- **Prévenu même si forge tombe** : les alertes partent de forge ; doc et dev la surveillent et préviennent eux-mêmes, après 5 minutes, quand elle s’arrête, quand ses alertes ne partent plus, et à son retour (N830).
- **Fiche de secours à imprimer** : `hibou fiche-secours` donne deux pages à garder près des serveurs : où est quoi, dans quel ordre rallumer, quelle commande selon la panne. Aucun secret dedans (N831).
- **« À activer »** : la page d’administration liste les protections encore coupées, ce que tu risques sans elles, et la commande ou l’onglet pour les mettre en place (N832).
- **Pages réservées : un dépôt par équipe**, dans `hibou-equipes`. L’équipe y écrit, relit et lit ses pages ; même site, mêmes adresses, même chat. La mise à jour y range
  celles de `hibou-docs` avec leur historique, puis chacun clone de nouveau `hibou-docs` (N844).
- **Ajouter, changer ou retirer une personne en moins d’une minute**, au lieu de 17 : seuls ses comptes, ses clés et son espace de code changent, les
  serveurs ne sont plus refaits et le chat n’est plus relancé pour les autres (N825). Corrigé en l’essayant : la première mise à jour s’arrêtait sur les comptes
  (N826), et le dépôt `poste-opencode` d’une personne sortie de l’équipe dev restait (N827).
- **Départ d’une personne sans rien perdre** : `hibou comptes depart`, ou sa fiche dans la page d’administration, montre ce qui repose sur elle (tickets, pages, pull requests, relectures, travail jamais poussé, dépôts, tâches programmées) ; « Confier » donne ses tickets et ses pages à quelqu’un d’autre (N833).
- **Règlement européen sur l’IA** : le dossier de conformité reprend les articles qui concernent une entreprise utilisatrice (4, 5, 6 et 50), à jour du règlement (UE) 2026/1744, et propose une charte d’usage d’une page à compléter (N834).
- **Nouveautés sur la page d’accueil** : deux ou trois par version, avec un exemple de demande déjà écrit dans le chat, à relire puis envoyer (N835).
- **Accueil d’un nouvel arrivant** : page « Pour commencer » tirée de la documentation, proposée 30 jours sur la page d’accueil ; `nouveaux: 1` dans l’en-tête choisit les pages à lire (N836).
- **Aide aux pannes** : quand une alerte part, Hibou réunit journaux, changements récents et procédure, puis propose une cause probable aux administrateurs, avec la ligne qui l’indique (N837).
- **Remettre ses données à une personne** : `hibou comptes donnees <identifiant>` prépare une archive lisible (conversations, fichiers, souvenirs, tickets), qu’elle seule télécharge depuis la page d’accueil pendant 7 jours (N838).
- **Bilan du mois en une page** : le 1er, un PDF dans la page d’administration (usage, documentation, disponibilité, alertes, électricité, à prévoir), comparé au mois précédent, sans aucun nom ; `hibou bilan --afficher` pour le mois en cours (N839).

### Hibou · Infra et ton réseau

- **Carte du réseau** : chaque nuit, équipements, câbles et appareils branchés, avec un schéma. Dans `hibou-nuit`. Lecture seule, en SNMP ou en SSH (N850).
- **Appareils muets** : `hibou nuit balayage <plages>` cherche ce que personne n’a déclaré, sur les seules plages que tu autorises ; aucune au départ (N851).
- **Dans le chat** : « Où est branché ce PC ? », « Qu’est-ce qui tombe si je coupe sw2 ? », « Quelles adresses sont libres ? », pour les seuls administrateurs (N852, N854, N855).
- **`hibou-nuit` réservé aux administrateurs** : configurations, carte, rapports et réponses du chat. Le dépôt passe dans l’organisation `hibou-administration`, historique compris (N843).
- **Appareil inconnu** : signalé le matin avec son port, ou dans l’heure avec `hibou nuit surveiller oui` (N853).
- **Configurations contrôlées** : Telnet ouvert, SNMP « public », ports allumés et vides depuis 30 jours, chacun avec sa correction (N856).
- **Switch de remplacement** : dernière configuration prête à poser, marche à suivre et câbles à rebrancher (N857).
- **Bientôt plein** : disque, mémoire ou ports d’un switch, annoncés jusqu’à 90 jours avant (N858).
- **Changement en plusieurs étapes** : un ticket, plusieurs switchs, une seule validation ; si une étape échoue, tout est annulé (N859).
- **Équipement lu par API** : son chemin de lecture est demandé et accepté ; sans chemin, ou devant une page web, le rapport dit « illisible » au lieu de se taire (N845).
- **Action proposée** : chaque appel est cherché dans la documentation. La page est citée, sinon « appel non trouvé dans la documentation » (N846).

### Corrigé d’après les essais de la 0.28.0

- **Publier dans la documentation** : un second clic n’efface plus la première proposition (N952) ; une espace en fin de ligne ne fait plus refuser la page (N953).
- **Schéma demandé** : dessiné même si la documentation n’en dit rien, et annoncé comme générique (N950).
- **Document tiré d’une création** : « une fiche avec ce schéma et ce tableau » les contient toujours (N958) ; ce qui manque est écrit « À compléter » en clair (N959) ; « tels quels » vaut aussi pour le tableau (N978).
- **Archive `.zip` et schéma draw.io joints** : Hibou ne répond plus qu’il ne voit pas le fichier (N957).
- **`/traduire`, `/corriger`, `/resume`** : seul ton texte est traité ; la traduction n’est plus remplacée par le texte d’origine (N970).
- **Mettre à jour une page publiée** : cite son chemin ou son lien, Hibou la lit en entier, montre ce qui change et ouvre la pull request après ton accord (N971).
- **« Publier » et l’export** : le document part en entier même si le modèle l’a mis dans un bloc de code, sans les phrases du chat ni les renvois aux sources (N977, N987).
- **Import en masse, et fichier repris dans un gabarit par le chat** : un nombre ou un identifiant perdu est signalé, avec sa ligne (N961, N985) ; l’import redemande alors le document une fois, et une partie vide porte « À compléter » (N986).
- **Page réservée à une équipe** : trouvée par le chat dès la publication, même la toute première (N962).
- **Autotest** : deux contrôles, comptes seuls et signature du bundle, vérifient de nouveau chaque étape (N960).
- **Relecteur** : plus de remarque de mise en page ; « bloquant » seulement avec un exemple qui le montre ; chaque remarque est contrôlée, quelle que soit sa présentation (N955).
- **Agent des tickets** : un plan, un découpage ou une réponse présentés autrement sont reconnus ; une réponse vide est relancée une fois, puis expliquée (N963).
- **Chat et forge en français** même quand le navigateur est en anglais ; la langue choisie par la personne passe avant (N964).
- **Agent des tickets** : un défaut qui se voit dans une page est filmé après sa correction, même corrigé dans un autre fichier (N966).
- **Agent des tickets** : les fonctions déjà écrites dans les autres projets lui sont montrées avec le ticket, si tous les lecteurs du projet peuvent déjà les ouvrir (N968).
- **Agent des tickets** : la vraie base du projet lui est rappelée avec son pilote ; des tests verts qui ne s'y connectent jamais sont signalés dans la pull request (N969).
- **Agent des tickets** : un plan va au bout même si le modèle regarde hors du projet (N981, N982) ; le film se fait, et une panne du navigateur est dite telle quelle (N980) ; la CI d'un projet
  n'est plus réécrite sans raison, et passe à la vraie base quand elle date d'avant (N983) ; la source d'une fonction reprise est toujours écrite (N984).
- **Pull requests « mise à jour des outils »** : la fin de la mise à jour de forge et le diagnostic listent celles qui attendent, avec leur lien et ce qui reste éteint sans elles (N983).
- **Mise à jour** : les anciennes images Docker de Hibou sont retirées une fois le contrôle final réussi (N967).
- **Mise à jour depuis la 0.28.0** : ne s'arrête plus sur les réglages d'OpenCode d'une personne créée dans la forge ; son instance web reçoit les nouveaux réglages (N972).
- **Création d'images** : ne tombe plus en panne après une mise à jour ; ComfyUI garde ses modèles, et le diagnostic vérifie qu'il les voit (N975).
- **Dépôt `hibou-docs`** : plus de fichiers compilés par Python (N974).
- **Export Excel** : les nombres, montants et pourcentages sont de vrais nombres (N954).
- **`hibou fiche-secours` et `hibou conformite`** lancés seuls : la clé SSH des VM est lue au besoin, jamais vidée (N951).
- **Installation sur 16, 8 ou 4 Go de carte graphique** : la création de la VM doc ou dev va au bout ; un arrêt imprévu dit toujours où et sur quelle commande (N948).
- **Fichier joint au chat** : Hibou ne répond plus qu’il ne voit pas le document. Résumé, quiz, résumé audio et modèle Word partent du fichier ; « compare ce document à notre procédure » cherche toujours dans la documentation (N798). Un gros fichier entre en entier tant que le modèle peut le contenir ; au-delà, Hibou en lit des extraits du début à la fin et dit quelle part (N947). La suite de la conversation garde le fichier sous les yeux et répond sans le relire ; un détail non lu n’est plus dit absent du document (N949).
- **Projets .NET 8 et 9** : applications et sites se construisent aussi sans Internet. Quand un paquet manque, l’alerte nomme le projet qui le demande (N847).
- **Sauvegarde hors cluster ratée** : l’alerte part tout de suite, sans attendre 26 heures ; elle ne sonne plus après un retrait (N849).
- **Schémas** : le texte des cases est mis entre guillemets, une parenthèse ne les rend plus illisibles (N829).
- **`hibou evaluer tout --min-p 0`** : essaie ce réglage sans toucher aux scores suivis (N828).
- **`hibou banc`** : dit de quand date le relevé auquel il compare (N848). Clés de signature trouvées aussi sans dossier personnel (N782).
- **Bundle partagé déplacé** : `hibou partage exporter` s’arrête et dit quoi faire si le cluster lit encore l’ancien dossier ; la page d’administration suit le nouveau (N783).
- **Renfort** : dev ne reçoit plus de question de doc tant que son modèle se charge (N784). Doc lit aussi ses modèles de recherche dès le démarrage, plus à la première question (N786) ; le journal dit qui occupe le modèle et depuis quand (N785), et, au-delà d’une minute, où est passé le temps : lecture, réponse ou chargement (N787).
- **Première question** : plus d’attente de 2 à 5 minutes après un redémarrage qui recrée le conteneur du modèle ; le code compilé pour la carte est gardé, et préparé dès l’installation (N788). Les contrôles de doc ne sont plus servis par dev (N789).
- **Manuel** : les trois alertes qui manquaient à l’annexe « Noms des alertes » (N792).

### Modèles et vitesse

- **Comparer un modèle candidat** : ceux des paliers 96 et 128 Go sont enfin mesurés, et aucun ne demande plus de mémoire système en plus (N374).
- **dev 8 Go garde Qwen3.5 9B** : Ornith 1.5 9B, mesuré, fait moins bien en code ; il n’est plus dans le bundle, 6 Go de moins (N376).
- **Première question après un redémarrage** : le modèle principal se charge dès le démarrage du serveur, sans attendre quelqu’un (N781).
- **MTP** (plusieurs mots écrits à la fois) essayé sur tout modèle qui le permet, plus seulement Qwen4 (N375).

## 0.28.0 — 29 décembre 2026

- **Créations** (#77) : un panneau s’ouvre à côté de la conversation et montre ce que Hibou a produit : pages web, images SVG, schémas
  Mermaid et tableaux, un onglet par création. Exports PNG et SVG (schémas, images), HTML (pages), tableur CSV (tableaux), copie et
  plein écran. Une page ou une image s’ouvre seule ; schémas et tableaux par le bouton « Créations ». Une page tourne isolée : ni
  accès au chat, ni ressource extérieure. Aux couleurs de la charte 3, en Nuit et en Brume, bureau et téléphone (N200, N201).
- **Aperçu d’origine d’Open WebUI** : il ne s’ouvre plus seul (« Créations » le remplace) et reste au bouton « Aperçu » d’un bloc de
  code ; il ne charge plus de ressource extérieure (N201).
- **Souvenirs utiles** (#74) : « Souviens-toi que … » garde une information, « Oublie que … » l’efface. Hibou ne joint à une question que les
  souvenirs qui la concernent. Rien n’est retenu sans que tu le demandes ; liste et interrupteur dans Réglages, Personnalisation, Mémoire (N202).
- **Recherche approfondie** (#75) : un bouton sous la réponse cherche en plusieurs étapes dans la documentation, le matériel et la forge, puis
  rédige un rapport avec ses sources ; il dit ce qui n’a pas répondu (N203).
- **Procédures réutilisables** (#78) : une page de `hibou-docs` au gabarit « procédure », avec `reutilisable: oui` dans l’en-tête, se lance par
  `/procedure-…`, dans le chat et dans Hibou · Code (page web et postes). La page entière est jointe à la question, sans outil de
  plus pour le modèle du chat. Pages réservées : dans le chat, pour leur équipe seulement ; jamais dans Hibou · Code (N350, N351).
- **Banc automatique** : `hibou banc` fait un tour complet d’une version sur une installation d’essai (mise à jour, diagnostic, essai, essais
  propres à la version, captures, retour arrière) et rend un seul compte rendu, avec ce qui reste à faire à la main. Il refuse de tourner
  ailleurs que sur un banc déclaré (N920). `hibou essai` se connecte de nouveau au chat depuis que celui-ci n’accepte que ses propres pages (N921).
  Il essaie aussi seul les droits, les avis et les dossiers partagés de la 0.27.0 (N930) ; ses demandes partent avec les outils cochés, comme la page (N929).
- **Rapport de panne et compte rendu du banc** : le mot « Hibou » n’est plus remplacé quand un stockage porte ce nom (N928).
- **Corrigé à la relecture** : chaque sous-question de la recherche approfondie arrive au rapport (N861) ; « Oublie que » marche avec l’apostrophe des téléphones,
  « Note que » n’enregistre plus rien, et Hibou dit quand la mémoire est coupée (N862) ; volets d’une page gardés dans les Créations (N863) ; l’aperçu d’origine ne
  s’ouvre plus en double (N864) ; un commentaire dans l’en-tête d’une procédure ne l’empêche plus d’être publiée (N865) ; le gabarit
  et « Souviens-toi que » marchent aussi avec un fichier joint (N778) ; un souvenir utile est rappelé même quand la recherche dans la forge répond aussi (N922).
- **Documents d’un dossier lus d’office** : quand une conversation est dans un dossier, Hibou y cherche lui-même les passages proches de la question,
  avec les droits de la personne qui écrit, et les joint au message ; rien si aucun passage ne convient (N907).
- **Date du jour** dans les conversations et les tâches planifiées, ajoutée une seule fois et sans casser le cache ; la consigne d’un gabarit reste la dernière ligne (N906, N908).
- **Corrigé au banc** : la création d’images et le serveur de modèles arrêtés déclenchent une alerte (N912, N914) ; le refus d’un modèle candidat dit pourquoi (N913) et un candidat sans table de n-grammes s’essaie (N915) ; une coupure pendant l’essai d’un modèle ne laisse plus le serveur sans modèle (N916) ; le chat prévient quand le modèle se charge après un démarrage (N917) ; le bouton « Publier » reconnaît un document dont l’en-tête est affiché en bloc (N932) ; une restauration sur une forge réinstallée n’est plus bloquée par l’ancienne clé SSH (N933) ; une forge restaurée depuis un autre bundle le dit clairement (N934) ; l’agent de code ne tourne plus en boucle sur la même commande et clone seul le dépôt demandé (N935) ; `forgejo-pr` trouve le projet même lancée depuis /workspace (N936) ; « Publier » retire les consignes du gabarit laissées par le modèle et ne refuse plus qu’une partie vide, qu’il nomme (N937) ; dans le panneau des Créations, chaque onglet s’ouvre encore une fois la réponse finie (N938) ; lancé depuis un autre dossier que le bundle qui sert, `hibou` le dit au lieu de reprendre l’ancienne version sans un mot (N939) ; `hibou banc` refuse de partir avec un bundle qui ne sera pas servi (N940) ; le contrôle du contenu de la forge ne compte plus les copies de la documentation publiée (N941) ; depuis l'arrivée des aperçus, Caddy joint de nouveau OpenCode, les alertes et les notifications (N942) ; une VM à trois cartes démarre de nouveau, ses cartes passées sans leur ROM, et une VM qui refuse ses nouvelles cartes retrouve les anciennes (N943) ; un modèle Word se remplit aussi quand le modèle répond par libellés (N799) ; une procédure a toujours sa « description: », la fiche d’un équipement suit les questions de suite, sa référence reste lisible à l’anonymisation, un plan ne se rend plus en questions (N945) ; l’archive des données d’une personne se prépare de nouveau (N946) ; l’essai reconnaît le résultat des tests dans l’avis du relecteur, sous la ligne du risque (N944) ; le chargeur de la base sécurité ne s’affiche plus « unhealthy » ; après un renouvellement des secrets, la documentation dit de relancer l’installation des postes (N918) ; ajouter une personne depuis la page d’administration remarche (N899) ; un gabarit joint est écrit en entier d’un seul coup (N900) ;
  la fin d’une alerte s’annonce « Rétabli : » (N901) ; rapport de panne : masquage complété (N902) ; une annonce de maintenance laissée par une mise à jour
  interrompue est reprise puis retirée (N903) ; les modèles techniques restent cachés du sélecteur (N904) ; les PDF scannés sont lus sans pypdfium2 (N905) ;
  après une restauration de forge, « revenir » dit que seule la sauvegarde de sécurité la défait (N909) ; un partage exporté et les fichiers d’un bundle
  ne sont plus oubliés ni réécrits sur place (N896, N897).

## 0.27.0 — 27/12/2026

**Exploitation et dépannage**

- **Sauvegardes prouvées** : les essais mensuels de restauration et de reprise vérifient les bases et comparent comptes, dépôts, tickets, conversations et fichiers à la forge en service ; une sauvegarde vide ne passe plus (N700).
- **Essai de restauration sans risque pour la forge** : il s’arrête avant de remplir le stockage des VM et ne détruit que la VM qu’il a créée (N701). Il prend d’abord le stockage de forge, puis un autre s’il manque de place, et dit combien il manque (N753).
- **Proxmox VE 9.3** : l’essai de restauration, et la restauration d’une forge réinstallée, passent malgré son nouveau contrôle d’identité des VM ; en cas d’échec, la raison donnée par Proxmox s’affiche (N753).
- **Place demandée par une mise à jour** : les images déjà chargées ne comptent plus ; une marge étroite est annoncée avant de commencer (N197).
- **Sans le chat** : la sauvegarde hors cluster, son essai et la reconstruction marchent aussi quand le chat est décoché (N702).
- **Alertes** : essai de restauration ou de reprise jamais fait, ou trop ancien (N703). Bouton « Essai de restauration » dans la page d’administration.
- **Rapport de panne** : `hibou diagnostic --panne` réunit états et journaux dans un seul fichier à envoyer, sans secret, ni personne, ni adresse (N704).
- **Création d’images** : contrôlée par le diagnostic ; une image de contrôle ratée dit pourquoi (#86, N705).
- **Sauvegarder et remettre forge en un bouton** dans la page d’administration : liste des sauvegardes, état actuel gardé d’abord, mot à taper pour confirmer ; `hibou sauvegarder` en ligne de commande (N533).
- **Secrets renouvelés seuls** : `hibou renouveler-secrets auto 90`, ou un choix dans la page d’administration. La nuit, sans toucher aux clés personnelles ; reporté si un serveur manque ; résultat en notification (N532).
- **Alerte quand un service s’arrête** : le chat, la forge, l’agent de chaque personne et la documentation sont appelés chaque minute depuis forge ; sans réponse pendant 5 minutes, les administrateurs sont prévenus dans ntfy. Frise « Services de forge » dans Grafana (N590).
- **Uptime Kuma retiré** : installé sans aucune surveillance, il est remplacé par cette alerte. Un site qui y avait saisi les siennes garde ses données et reçoit leur liste, avec la commande pour le relancer à part (N591).

**Personnes, avis et données**

- **Rôle administrateur** : `hibou comptes administrateur <identifiant> <oui|non>`, ou la fiche de la personne dans la page d’administration ; rôle limité, sans les conversations du chat ; au retrait, les accès se ferment tout de suite (N651).
- **Compte administrateur de Hibou sans restriction** : il a aussi son espace OpenCode, passe devant dans la file, et reste seul propriétaire, seul administrateur du chat et seul à donner le rôle (N650).
- **Annuaire** : le groupe des administrateurs donne ce rôle limité, et plus l’administration de Forgejo ; un groupe vide le retire (N652).
- **Donner un avis, proposer une idée** : deux boutons sur la page d’accueil et « Avis » dans l’espace de travail ouvrent un court formulaire de la forge (dépôt `hibou-avis`) ; chacun voit ceux de l’équipe, ajoute « moi aussi » (👍) et suit la réponse dans « Pour toi » (N730).
- **Pouces du chat sans copie de la conversation** : Open WebUI joignait à chaque note une copie de tout l’échange ; elle n’est plus gardée. **À savoir avant la mise à jour** : les anciennes copies sont effacées, sans retour possible ; les conversations, les notes, les raisons et les commentaires restent (N731).
- **Page d’administration, onglet « Avis »** : ce qui bloque d’abord, puis ce que le plus de personnes demandent ; pouces du chat et commentaires, sans nom (N732).
- **Effacer les données d’une personne** : `hibou comptes effacer <identifiant>`, après « retirer », montre ce qui part puis efface définitivement ses conversations, fichiers, mémoires, notes, espace de travail et comptes. Ce qu’elle a partagé reste à l’équipe (N593).
- **Durée de conservation des conversations** : `hibou conservation <mois>` efface chaque nuit celles qui n’ont plus d’activité depuis cette durée. Désactivé tant que l’administrateur ne l’a pas choisi (N593).
- **Qualité des réponses** : sujets demandés sans page, questions restées sans réponse et part de ces questions, dans Grafana et dans le ticket « Questions fréquentes ». Jamais en dessous de 3 personnes, sans question ni auteur. L’avis par base citée, vide depuis Open WebUI 0.13.5, est de nouveau rempli (N535).

**Chat et documentation**

- **Publication de la documentation** : faite par forge elle-même dans les minutes qui suivent la fusion, avec une alerte si elle n’aboutit pas ;
  le runner ne fait plus que les contrôles. Les schémas Mermaid restent lisibles par le chat (N860).
- **Tâches planifiées** : les automatisations du chat posent une demande à Hibou à heure fixe ; un nom qui finit par `[notification]` ou `[ticket équipe/dépôt]` envoie aussi la réponse là, et signale un échec (N594).
- **Dossiers du chat** : Procédures, Dépannage et Comptes rendus préparés pour chacun, avec leur consigne (liste à toi dans `dossiers.json` de hibou-docs). Un dossier se partage avec une de ses équipes, jamais plus large ; la fenêtre prévient que tout s’y lit, et chacun ne lit par ce dossier que les documents auxquels il a droit (N536).
- **Dossier partagé, souvenirs gardés pour soi** : chacun ne voit que les siens ; dans un dossier partagé, le chat ne se sert ni des souvenirs ni des conversations privées (N752).
- **PDF scannés** lus dans l’import en masse et dans le dépôt du matériel, par la reconnaissance de caractères déjà présente ; la pull request le signale. Un manuel du matériel est lu en entier, plus seulement ses 8 premières pages (N534).
- **Cinq modèles de rédaction masqués retirés** : « Hibou » joint déjà le gabarit lui-même. Une conversation ouverte avec l’un d’eux se poursuit en choisissant « Hibou » (N592).

**Hibou · Infra et matériel**

- **Dépôt de Hibou · Infra** : `main` n’accepte plus que des changements approuvés, comme les autres dépôts de Hibou (N866).
- **Hibou · Infra suit ta documentation** : avant de préparer un changement, il cherche dans `hibou-docs`, `materiel` et les dépôts de ton choix (`hibou nuit docs`) comment ce matériel se règle, et cite les pages dans le ticket. Une page est une donnée : elle n’ajoute aucun droit, ses passages cachés sont retirés, et une page non relue empêche toute application sans ton accord (N537).
- **D’autres équipements que Cisco et proches** : Hibou décrit une sorte d’équipement inconnue (en SSH ou par API) d’après sa documentation, l’ouvre en pull request, puis s’en sert une fois relue. Valeurs d’avant, contrôle et retour arrière obligatoires ; accès d’écriture d’une API à part, chiffré (N538).
- **Parc matériel** : modèle, numéro de série et version de chaque équipement relevés la nuit (`PARC.md` de hibou-nuit). Dans le chat, un numéro de série, un nom ou une version suffit pour retrouver l’équipement, pour les équipes qui lisent ce dépôt (N539).
- **Vulnérabilités connues du matériel** : base du NIST prise à la préparation du bundle, comparée chaque nuit aux versions relevées, hors Internet. Une nouvelle vulnérabilité grave est annoncée une fois ; version ou modèle inconnu : « non vérifié », jamais « rien » (N540).

**Modèles et vitesse**

- **Modèles candidats par palier** : le bundle peut porter, à côté du modèle en place, celui que la veille propose : 8 Go dev
  (Ornith 1.5 9B), 16 Go (Qwen4 35B-A3B IQ2, 64k), 24 Go (Qwen4 35B-A3B IQ3, 256k), 96 et 128 Go (NemoChonk Nano 95B), images dès
  8 Go (Z-Image-Turbo). Une question à la préparation ; rien ne change à l’installation (N370).
- **`hibou comparer-modeles <doc|dev|images>`** : mesure les deux sur les vraies cartes (contexte, marge, qualité, vitesse), adopte le
  candidat s’il ne fait rien perdre, remet l’ancien sinon ou en cas de coupure. Images : mêmes demandes aux deux, tu choisis.
  `hibou comparer-modeles-annuler` revient en arrière (N371).
- **Vitesse** : à l’installation, Hibou essaie le décodage MTP (Qwen4) et le mode `tensor` (plusieurs cartes) et les garde seulement
  s’ils écrivent au moins 5 % plus vite, sans perte de réponse juste, de lecture ni de marge ; contexte inchangé (N372).
- **Moteur** : llama-swap v286 (llama.cpp b13642). L’ancien décodage spéculatif par second modèle, retiré de llama.cpp, disparaît (N373).

**Corrections de relecture**

- **Dossiers du chat** : rien n’est créé quand la forge ne répond pas (N873) ; un dossier transmis après l’effacement d’une personne garde son partage et ses fichiers (N874).
- **Hibou · Infra** : une déclaration mal formée n’arrête plus la nuit (N877) ; équipement perdu juste après une écriture : retour arrière tenté, rapport gardé (N878).
- **Gros dépôts** : rangement du matériel, import, inventaire et questions fréquentes lisent plus de 1000 fichiers (N879) ; pages mal notées de nouveau signalées (N880).
- **Commandes** : renouvellement des secrets dès 7 jours (N876), effacement d’une personne depuis tout hôte (N881), tunnel vers Uptime Kuma (N875).
- **Forge** : les clés SSH personnelles marchent après une mise à jour (N872) et après une restauration (N892) ; `hibou restaurer` remet forge sur son stockage (N894).
- **Cartes graphiques** : reconnues par leur identifiant, même si leur ordre change au démarrage (N758) ; le chargeur de documents relit sa clé quand elle change (N761).
- **Effacement d’une personne** fini en un seul passage, même quand le chat doit redémarrer (N890) ; gabarit retrouvé avec un fichier joint (N778).
- **Hibou · Infra** : la réactivation après une révocation dit chaque étape, arrêt d’urgence compris (N891).
- **Commandes** : `hibou diagnostic` va jusqu’au bout (N893) ; `hibou essai` retrouve le chat en temps réel (N895).

**Sécurité et réglages**

- **Une page dit ce que Hibou suit** : recommandations de chaque éditeur, de l’ANSSI, de la CNIL, du NIST, de la CISA et du BSI, écarts gardés et raison : `docs/bonnes-pratiques.md`.
- **Conteneurs aux droits réduits**, sans rien changer à l’usage (N670).
- **Applications** : réglages conseillés par Forgejo, Open WebUI, Grafana, Caddy, ntfy, Prometheus et oauth2-proxy. Après la mise à jour, chacun se reconnecte une fois. Le partage réseau de la documentation demande un poste qui chiffre (Windows 10, 11, Linux) (N671).
- **VM** : noyau et SSH réglés selon l’ANSSI, SSH par clé seulement (N672) ; cartes gardées prêtes entre deux demandes (N673).
- **Hôte Proxmox** : services aux droits réduits, mesures servies à forge (N674) ; forge démarre avant doc et dev, mémoire des VM bien mesurée (N675).
- **Modèles relus chaque mois** et comparés au bundle signé, alerte si un fichier a changé (N676).
- **Éditeur du poste** : télémétrie coupée sur un poste neuf (N677).
- **Mots de passe** : 14 caractères au moins pour les nouveaux ; ceux d’aujourd’hui et ceux de l’annuaire continuent de marcher (N678).
- **Échecs de connexion** : le journal d’audit et l’alerte couvrent la forge, le chat et la supervision (N679).
- **Pare-feu des VM** : une règle modifiée est appliquée dès la mise à jour, sans couper les connexions en cours (N682).
- **Renfort coupé à la main** : `HIBOU_RENFORT=0` reste dans `config.env` quand Hibou réécrit ce fichier (N683).
- **Contrôle anti-fuite** du dépôt public, avant l’envoi et dans la CI : adresses, noms internes, numéros, clés, et les vraies valeurs du site sans jamais les écrire (N531).

**Manuel**

- **Manuel réécrit et réorganisé** : quatre parcours (démarrer, utiliser au quotidien, administrer, dépanner) et sept annexes pour la technique.
  Chapitres plus courts, étapes numérotées, endroit où lancer chaque commande, trois encadrés, captures en thème clair ; toutes les commandes,
  tous les réglages et tous les noms d’alerte à la fin (N741).

**README, après la publication**

- **Badges du README** : version, licence et réseau sont des images du dépôt ; ils s’affichent même quand le service shields.io ne répond pas (N910).

## 0.26.0 — 26/12/2026
- **Open WebUI 0.14.3** : outils, boutons, exports, textes en français et charte adaptés. Après la mise à jour, chacun se reconnecte une fois. Les anciens formats `.doc` et `.ppt` ne sont plus lus : les enregistrer en `.docx` ou `.pptx` (N560).
- **.NET 10** : l’agent de code, la CI, le modèle de projet C# et le miroir NuGet quittent .NET 8, qui n’est plus maintenu ; un projet resté en .NET 8 se construit encore (#95, N561).
- **Forgejo 18 préparé** : réglages valables en 17 et en 18, secret retiré de la 18 rendu facultatif (N562).
- **Veille des versions** : outils téléchargés, Open WebUI, llama-swap, Caddy et OpenCode suivis ; les versions correctives de sécurité sont marquées « prioritaire » ; les fins de support éditeur sont annoncées 60 jours avant (#40, N563).
- **Paliers de 16 Go et plus** : signalés « pas encore mesurés » dans le README et le menu (#17, N564).
- **Éditeur du poste en français dès la première ouverture**, sans réglage (#112, N565).
- **Cartes graphiques** : un rechargement de systemd dans la VM ne les retire plus aux modèles en marche (N566).
- **Retrait d’une personne plus fiable** : accès coupés complètement ; une forge lente un instant ne fait plus sortir personne ; départs en masse retenus, annoncés, puis confirmés ; comptes de service et agents de code jamais retirés par erreur (N191 à N194).
- **Diagnostic jusqu’au bout** : un site lent est noté en échec sans arrêter le diagnostic (N190).
- **Mise à jour sans faux message d’erreur** : plus de « curl: (22) 403 » pendant la mise à jour de la forge (N189).
- **Images réétiquetées** : une image dont seule l’étiquette change est bien réenregistrée dans le bundle (N569).
- **Place de l’hôte contrôlée** : une mise à jour refuse avant de commencer si le stockage où grossit le disque de la VM est presque plein (N568).
- **Une personne, une adresse** : statistiques, audit et « Tes derniers documents » ne confondent plus deux personnes au même début d’adresse (N567).
- **Sécurité** : contrôles d’accès renforcés ; conversations partagées : seul le contenu visible est partagé. Mise à jour recommandée.
- **Retrait d’une personne** : le chat et la supervision la retrouvent par l’adresse exacte de son compte ; une coupure non confirmée est signalée et refaite au passage suivant (N187).
- **Alertes** : la page d’une alerte sans procédure affiche un nom lisible (« Base de failles ancienne ») au lieu du nom technique collé (N311).
- **Manuel PDF plus net** : vraies polices, captures de l’administration quatre fois plus fines, numéros de page au sommaire, moins de pages à moitié vides (N740).
- **Site en ligne** : plus de cadre blanc autour du logo, du badge des contrôles et du schéma d’architecture en thème Nuit ; logo et schéma suivent le thème choisi (N760).
- **Base « Hibou · Sécurité »** : chargée la nuit, quand personne n’utilise le chat et que le disque est calme, pour ne plus le figer ; les documents déjà chargés sont gardés (N196).

## 0.25.0 — 25/12/2026
- **Mise à jour** : place libre contrôlée dans la VM avant de commencer, images remplacées supprimées après le contrôle final (N185) ; dev ne laisse plus son modèle sans carte graphique (N186).
- **Comptes** : un retrait ou une nouvelle clé ne touche plus que la personne visée (N184).
- **Postes** : /remote copier explique pourquoi quand Hibou est injoignable, au lieu de ne rien afficher (N183).
- **Postes** : /remote copier dans un OpenCode lancé seul copie la dernière conversation, plus la session vide qu'il vient d'ouvrir (N182).
- **Poste Windows** : guillemets et accents lisibles dans les réponses de /remote (N181).
- **Poste Windows** : la réinstallation passe même quand OpenCode est ouvert (N180).
- **Postes** : relancer l’installateur ne redemande plus les identifiants de la forge tant que l’accès enregistré marche (N179).
- **Poste Windows** : /remote marche aussi quand le dossier de la personne contient un espace (N178).
- **Chat** : la première connexion par Forgejo passe du premier coup, même après la documentation ou Grafana (N177).
- **Comptes** : une personne ajoutée ou revenue n’est plus sortie de ses équipes par la synchronisation de l’annuaire (N176).
- **Forgejo 17.0.5** : corrige CVE-2026-159194 (N175).
- **Forge** : les listes lues par l’API ne s’arrêtent plus à 50 lignes (N174).
- **Poste Windows** : fermer le terminal de hibou-code d’un coup arrête aussi le pilotage depuis la page web (N173).
- **Poste Windows** : installation plus rapide sous PowerShell 5.1, poste affiché une seule fois après une coupure du réseau, message de /remote recopié tel quel (N172).
- **Piloter le poste depuis un téléphone** : boutons d’autorisation toujours visibles, reprise de la session lancée sur le poste, durée de connexion au lieu d’une heure UTC (N171).
- **Bundle plus jamais bloqué après un retour à l’instantané** : la VM redémarrée ne garde plus le verrou des commandes (N170).
- **Ajout d’une personne fiabilisé** : la mise à jour de forge qui suit ne s’annule plus à cause de son espace OpenCode (N169).
- **« Pour toi » reste connecté** : la session de l’accueil se renouvelle seule au lieu d’expirer au bout d’une heure (N530).
- **Nouvelle personne de l’équipe dev** : son dépôt poste-opencode est créé avec son espace OpenCode, en 5 minutes, et retiré quand elle quitte l’équipe ; l’installation du poste ne bute plus sur « dépôt inaccessible » (N166).
- **Certificat sous Windows** : l’installation et la page d’accueil montrent le nom et l’empreinte SHA-1 que Windows affiche, pour comparer avant de répondre Oui (N167).
- **Essai « Attente annoncée »** : il ne signale plus d’échec quand le renfort par dev a servi la première demande (N165).
- **Installation neuve de forge** : elle s’arrêtait sur `hibou-ca.crt` (« cp: -r not specified ») et, sans le composant « État des services », sans message avant la fin (N260, N261).
- **Versions des images figées** : Open WebUI (v0.13.5) et llama-swap (v282, llama.cpp b13235) suivaient une étiquette mouvante (`main`, `cuda`) : étiquette de version et empreinte du registre, contrôlées par la CI, même quand on actualise ; un bundle préparé plus tard, ou l’installation en ligne, reçoit les mêmes (N158).
- **Hibou de nuit devient Hibou · Infra** : nouveau nom dans la page d’administration (onglet « Infra »), les rapports, les notifications, la documentation ; commande `hibou nuit`, dépôt `hibou-nuit` et réglages inchangés (#91).
- **Installation en une commande** : `curl -fsSL https://marty-mcfiy.github.io/Hibou/installer.sh | bash` sur l’hôte Proxmox télécharge la dernière version, vérifie empreinte et signatures (ed25519, ML-DSA-87) puis lance l’installation en ligne ; bouton Copier sur le site, archive et hors ligne inchangés (#87, N144).
- **Bundle partagé** : `mettre-a-jour <rôle|tout> <disque>` copie d’abord le bundle sur le partage NFS (vérifié, réglages gardés, version précédente gardée), puis met à jour depuis le partage (#85, N143).
- **Hibou · Code** : mode « auto » (touche Tab) sans questions, refus de sécurité gardés ; remplace l’acceptation automatique de la page web, grisée sans dossier et absente du terminal (#84, N142).
- **Page d’administration** : « Annonces » devient « Maintenance » (bandeau du chat et notification) ; une demande qui reste en attente parce qu’aucun hôte ne vient la chercher affiche la commande à lancer (`hibou admin-web activer`) (#82).
- **Poste Windows** : `hibou-code` et `hibou-remote` marchent sans changer la stratégie d’exécution de PowerShell (#81, N140).
- **Mise à jour** : le contrôle final crée une petite image quand la création d’images est installée ; une création en panne déclenche le retour automatique (#86, N139). Manuel : VM à cartes redémarrées par arrêt puis démarrage, jamais à chaud.
- **/remote « piloter le poste »** : dans `hibou-code`, `/remote` rend la session pilotable depuis la page web
  (`code.<domaine>/hibou-poste/`), en direct, sur le poste, autorisations des deux côtés ; connexion sortante seule (SSH vers
  un compte qui ne permet que ce tunnel), reconnexion seule, réservé à la personne, journalisé. `/remote copier` garde la
  copie sur le serveur pour un poste éteint (N145).
- **Complétion 7B contrôlée** (#90) : dev 48 et 64 Go en Qwen2.5-Coder 7B Q8, 32 et 96 Go en Q6_K (contexte 8192, format FIM
  et modèles principaux inchangés), 3B dans le bundle en repli. Contrôle sur la vraie carte à chaque installation et mise à jour
  (chargement côte à côte, contexte principal entier, 1 Go de marge, charge simultanée, délai p90) ; retour seul au 3B sinon,
  choix et chiffres dans le compte rendu, le diagnostic et la page d’administration (N156).
- **Essai de reprise hors cluster** : un PBS injoignable n’est plus annoncé « aucune sauvegarde » (N155).
- **Nouvelle page d’administration** (#83) : six onglets (Vue d’ensemble, Personnes, Serveurs, Infra, Maintenance, Demandes),
  polices de la charte intégrées, aucune ressource extérieure, utilisable sur téléphone. Ce qui est à traiter, état des
  serveurs, cartes, sauvegardes, utilisation (des nombres), dernière activité par personne (date et outil seulement), journal
  des accès sans contenu ; « inconnu » quand une mesure manque. Mise à jour programmée (annulable, bandeau, jamais lancée en
  retard), règles « Seul / Attendre mon accord » de Hibou · Infra par demande signée (`hibou nuit autonomie`), confirmation de
  chaque action sensible, rejeu d’une demande déjà faite refusé par l’hôte. Version installée publiée pour la supervision (N146).
- **Hibou · Infra, palier 4** (#71) : règles d’autonomie par action typée et par équipement (`autonomie.json` de
  `hibou-nuit`, relu par pull request) : « seul » applique la nuit sans attendre, « attendre » garde la validation du matin.
  Au départ, tout attend ; un risque élevé n’est jamais appliqué seul par une règle générale. Instantané de la configuration
  avant chaque changement, contrôle puis retour arrière automatique, rapport du matin et ticket qui disent ce qui a été
  appliqué seul. Page d’administration : « Revenir en arrière » sur chaque changement appliqué seul, arrêt d’urgence et reprise.
  `hibou nuit revoquer` retire tous les accès d’un geste (arrêt d’urgence, jetons Proxmox supprimés, clés SSH détruites sur forge).
- **Hibou · Infra** : l’API du bac à sable accepte l’équipement entier comme son nom (N135).
- **Charte 3** : la même marque, plus épurée. Textes alignés sur le dépôt ; ambre réservé à l’action principale, au focus et à l’état
  actif ; titres en Fraunces 500 ; cartes et terminal à plat ; Nuit et Brume montrés à égalité. Treize composants (onglets, tableau,
  jauge, panneau, confirmation, notification, bandeau, case, liste…), cinq icônes, trois couleurs de graphique lisibles par les
  daltoniens, seuils doublés d’une texture. `charte/generer-themes.py` tourne partout (N147).
- **Page d’administration aux couleurs de la charte** : mêmes fonctions, jetons et composants de la charte, Nuit et Brume selon le poste (N148).
- **Alerte sans procédure, accueil, espace de travail, page d’erreur, documentation, site public** : mêmes jetons, deux thèmes selon le
  poste, plus aucune police chargée depuis Internet.
- **Outils tiers** : [une fiche](charte/OUTILS.md) dit ce qui change, par quel fichier, et ce qu’on laisse. Chat épuré ; page web de
  l’agent de code, VSCodium, schémas et tableaux Grafana aux couleurs de Hibou (N149, N150) ; avatars de Hibou dans la forge (N152).
- **Forge** : toutes ses couleurs et sa coloration du code suivent la charte, en Nuit comme en Brume ; l’ambre n’y marque plus que
  l’action principale (N154).
- **Chat** : la dictée et l’appel vocal, sans moteur de voix ici, ne s’affichent plus que pour les administrateurs.
- **Mouvement réduit** : les points d’état et les yeux de l’attente restent visibles (N153).
- **Alertes et état des services** : ntfy et Uptime Kuma prennent les couleurs, les polices et le logo de Hibou, en Nuit et en Brume (N300).
- **Accès refusé** : page réservée à une équipe et connexion interrompue ont la même page d’erreur que le reste, avec quoi faire (N301).
- **Terminal et notifications** : mêmes couleurs dans le script, l’installation en une commande et les installateurs Windows ; plus d’émoji (N302).
- **Manuel PDF et schéma d’architecture** : couleurs de la charte, schéma en Nuit et en Brume, texte du manuel de nouveau à sa taille normale (N303).
- **Supervision** : toute l’interface de Grafana en Nuit et en Brume, en français, avec les polices, les icônes et le logo de Hibou ; les tableaux suivent le thème (N304).
- **Icônes de la charte dans chaque outil** : alertes, état des services, forge, agent de code, chat, documentation. Courbes et nom « Hibou · État »,
  éditeur de fichiers de la forge, code et états du chat aux couleurs de Hibou (N305, N306).
- **VSCodium** : icônes de fichiers et couleurs du terminal de Hibou (N307).
- La charte ne ralentit plus le chat pendant une longue réponse (N308) ; la forge suit le thème du poste pour les nouveaux comptes (N309).
- **Hibou · Infra** : renommer un VLAN déjà présent ne prépare plus sa suppression comme retour arrière (N417).
- **Commandes** : `hibou composants` accepte tous les composants (N411) ; `renouveler-secrets` traite tous les nœuds du cluster (N410) ;
  `partage`, `miroir`, `maintenance` et `certificats` entrent dans le journal d’audit (N402).
- **Contrôles plus honnêtes** : un essai de reprise sans aucun dépôt échoue (N401) ; le dossier de conformité écrit « Non relevé » sans
  mesure et juge le second facteur des administrateurs (N412) ; une panne du serveur n’est plus une faute du modèle (N413).
- **Documents** : fichiers du même nom acceptés à l’import et au rangement du matériel (N406, N416) ; « Documenter un dépôt » voit plus de
  50 dépôts et les commandes Java, Gradle et .NET (N400, N415) ; plus de branche vide après un refus (N414).
- **Réponses sourcées** : température de 0,3 réellement appliquée (N407) ; liens vers le code et inventaire des avis corrigés (N404, N405).
- **Site, documentation, dépôt** : relus en entier ; « Page introuvable » (N409), installation en une commande (N408, N419), manuel
  réorganisé, fichiers inutilisés retirés.

## 0.24.0 — 15/12/2026
- **Hibou de nuit, palier 3 (#70)** : changements réseau préparés la nuit, validés le matin en un clic. Un ticket « à préparer »
  est traduit par le modèle de dev en script Python lancé dans un bac à sable sans réseau ni identifiant (« Code Mode ») ; ses
  lectures passent par un courtier en lecture seule. Seules des **actions typées** (VLAN, description, port en accès,
  activation) peuvent être proposées : Hibou calcule la différence et le retour arrière, la page d’administration (onglet
  Nuit) applique ou refuse, avec contrôle après coup et retour arrière automatique. Action manquante : pull request dans
  `hibou-nuit`, relue une fois.
- **Poste OpenCode** : clés relues par les serveurs doc et dev sans redémarrage (N127) ; `INSTALLER-OPENCODE.cmd` à double-cliquer,
  clé essayée avec la cause en clair, modèle `<…>` refusé (N128).
- **Documentation du matériel** : dépôt `materiel` ; les documents déposés dans `a-ranger/` sont rangés par Hibou par
  constructeur et modèle (type et version dans le nom), doublons écartés, doutes dans `a-verifier/` avec une question,
  index par constructeur, et lisibles dans le chat (base « Hibou · Matériel »).
- **Éditeur sur le poste** : le dépôt `poste-opencode` installe aussi, sans Internet, VSCodium en français si VS Code
  manque, puis Continue (chat, modifications, complétion sur Hibou · Code) ; README et manuel à jour.
- **Page d’administration** : clés d’API de chacun (et clé commune d’OpenCode) masquées, à afficher ou copier, chaque affichage
  journalisé (N129) ; l’hôte prend le nouveau code sans redémarrage (N132).
- **Hibou de nuit** : étiquette en double, port par défaut, retour arrière d’une description vide (N130, N131).
- **Chat** : l’en-tête YAML d’une procédure s’affiche en bloc et non plus en gros titres (N133).
- **Poste** : OpenCode et l’éditeur s’installent séparément (`INSTALLER-EDITEUR.cmd`, `INSTALLER-EDITEUR.sh`) ;
  Continue s’affiche « Hibou · Code », répond sans réflexion et sa complétion marche sur les cartes de 8 Go (N136) ;
  `/remote` sous Windows (N137).
- **Installation du poste en une commande** : `irm http://accueil.<domaine>/postes/installer.ps1 | iex` ou
  `curl -fsSL … /postes/installer.sh | bash` (ou wget) ; certificat vérifié par son empreinte, dépôt `poste-opencode` téléchargé avec le compte
  de la forge (saisie masquée), choix OpenCode, éditeur ou les deux. Fichiers à lancer en majuscules (`INSTALLER-OPENCODE`,
  `INSTALLER-EDITEUR`) ; le ZIP reste possible.
- **Page d’accueil refaite** (tableau de bord) : espace de travail, « Pour toi », tuiles avec les icônes de la charte,
  commandes d’installation à copier, Windows et Linux seulement ; photo de profil de l’administrateur (Forgejo, Open WebUI).
- **Portail sur le domaine nu** : `https://<domaine>/espace/` (et la page d’accueil) ; l’ancienne adresse y renvoie. Gardé sur
  `accueil.<domaine>` si le domaine est celui de l’Active Directory.
- **Portail** : chat. et code. ouverts seuls dans un onglet renvoient au portail, avec le bandeau Hibou | Chat | Code.
- **OpenCode page web** : un dossier `workspace` pour chaque personne, ouvert par défaut, gardé aux mises à jour ; « accepter
  automatiquement les permissions » n’est plus grisé, puisqu’un dossier est ouvert d’office.
- **CI** : les PR « mise à jour des outils » ne sont plus annulées par le redémarrage du runner pendant la mise à jour (N134).
- **Captures** : « Pour toi » n’est plus montré deux fois (même capture que l’accueil), sur le site et dans le manuel.
- **README et site** : la première image est l’animation du chat (GIF, animé sur GitHub).
- **Essai** : « Attente annoncée » n’échoue plus quand le renfort dev sert la demande et que personne n’attend (N138).

## 0.23.0 — 15/12/2026
- **Refonte du dépôt et du site** : README épuré, page d’accueil du site en vitrine (installation en trois étapes, mode sombre automatique), schéma d’architecture redessiné en SVG.
- **Captures** refaites en 3200 × 2000 (PNG sans perte) dans l’espace Hibou (bandeau Chat | Code), anciennes captures retirées : le code est montré avec « Hibou · Code », schéma du fonctionnement de Hibou, avis 👍/👎 dans la supervision qualité, animation de démonstration et recherche du site de documentation refaites ; captures sur téléphone retirées.
- **Chat** : les étapes de recherche s’affichent en français (« Documentation consultée », N124) ; la supervision qualité ne s’arrête plus sur une réponse sans sources (N125).
- **Agent de code** : consigne « corrige le code, jamais le test » ; OpenCode affiche « Hibou · Code » (N126).
- **CI** : les contrôles tournent aussi sur les branches de version (N123).

## 0.22.0 — 14/12/2026
Détail et preuves : `docs/journal-corrections.md` (N103 et suivants). Exploitation et confort.
- **Hibou de nuit, palier 2** : actions sûres faites seul, permises une à une (relance d’un conteneur ou d’une tâche, nettoyage du disque de forge, sauvegarde ratée), journal d’audit et section dans le rapport (N105, #69).
- **Page d’administration** épurée en onglets, et « Mettre à jour tout » sur plusieurs hôtes, chacun pour ses VM (N107, N108).
- **Bundle partagé en NFS** entre les hôtes : `hibou partage exporter` et `publier`, bascule atomique, deux versions gardées (N109).
- **Rust et Gradle** dans l’agent et la CI, modèles `rust` et `java-gradle` (N110).
- **Charte** : appliquée d’office aux exports, lue dans les fichiers joints au chat, bouton « Garder la charte » (N112, N113, N122).
- **Contexte** : doc 24 Go à 256k, compression à 70 %, repli automatique si un modèle ne démarre pas (N115) ; paliers revus pour la mémoire des cartes (N118).
- **Renfort** : une demande « Hibou » va au serveur dev quand il est libre, Hibou · Code garde la priorité (N117, N120, N121).
- **Réglages** de lecture et de génération revus : extraits plus longs, lecture par lots, température 0,3 (N116).
- **Fichiers joints** de toute extension : texte lu, binaire inconnu écarté et signalé, 200 Mo au plus (N119).
- **`hibou bench`** : vitesse selon la taille du prompt, contexte servi, mémoire des cartes, renfort, recherche ; ticket et Grafana (N119).
- **Corrections** : couleurs et messages dans la VM (N103), génération d’images après mise à jour de doc (N104), mise à jour de forge et « Text file busy » (N111), tableaux refusés par la CI de documentation (N114).

## 0.21.0 — 14/12/2026
Détail et preuves : `docs/journal-corrections.md` (N102 et suivants). Hibou de nuit, palier 1.
- **Hibou de nuit** : chaque nuit, lecture seule du cluster Proxmox, des alertes, de l’annuaire et des équipements déclarés (SSH, SNMP, API), historique des configurations, rapport du matin dans Forgejo et ntfy, arrêt d’urgence (N102, #68).

## 0.20.0 — 14/12/2026
Détail et preuves : `docs/journal-corrections.md` (N96 et suivants). Exploitation sûre.
- **Mise à jour avec retour arrière automatique** : erreur en route ou contrôle final raté, la VM revient seule à l’instantané d’avant, compte rendu et ntfy (N96, #67).
- **Secrets renouvelés en une commande** partout, copies du bundle des autres nœuds et sauvegarde hors cluster comprises, avec compte rendu (N97, #61).
- **Essai mensuel de reprise** depuis la sauvegarde hors cluster, résultat au dossier de conformité (N98, #60, #66).
- **Qualité des réponses** par base de connaissances citée, et pages citées dans les 👎 à compléter (N99, #23).
- **Page d’administration** : personnes, composants, mises à jour, diagnostic, essai, secrets depuis le navigateur ; demandes signées, tirées et exécutées par l’hôte Proxmox, compte rendu dans la page (N100, #62).
- **Terminal OpenCode aux couleurs de Hibou** sur le poste comme dans la page : thème de la charte, consignes en français, commande `hibou-code` qui ouvre sur le hibou et le slogan (N101, #73).

## 0.19.0 — 13/12/2026
Détail et preuves : `docs/journal-corrections.md` (N92 et suivants). Documentation et paquets.
- **Âge maximal des pages** par dossier (`.revue-mois`) ou par page (`revue-mois:`), alerte et ticket « Pages à revoir » une fois dépassé (N92, #59).
- **Espace personnel de fichiers** : chacun dépose ses fichiers dans une connaissance privée et le chat les interroge avec « # », invisibles des autres (N93, #57).
- **Miroir étendu** : Maven, NuGet, Cargo, Go, Debian et RPM dans Forgejo, réglages posés pour l’agent et la CI, alerte quand un paquet demandé manque (N94, #55).
- **Modèles de projet** Java (Maven, JUnit) et .NET (xUnit), CI hors ligne par le miroir ; Java 17 et .NET 8 dans l’image (N94, #64).
- **Pages réservées à une équipe** (`equipe:` ou `.equipe`) : site, recherche, partage et chat ne montrent à chacun que ce qu’il peut lire (N95, #58).
- **Corrections** : instances OpenCode bloquées par des montages absents (B162), envois du miroir refusés par Forgejo (B163), Maven bloqué par le certificat et CI de sécurité sans base Maven ni NuGet (B164).

## 0.18.0 — 13/12/2026
Détail et preuves : `docs/journal-corrections.md` (N87 et suivants). Développement assisté.
- **Modèles de projet** Python, Node et Go : squelette avec un test qui passe et CI comprise ; `forgejo-nouveau-depot <projet> go` (N87, #64).
- **Agent sur ticket** : il pose ses questions dans le ticket quand la demande est floue, et corrige sa PR jusqu’à une CI verte avant la relecture (N88, #53).
- **Espace de travail** : une page à deux onglets, Chat et Code, sous l’adresse de l’accueil, avec la même connexion Forgejo (N89).
- **Continue** pour VS Code et JetBrains, installé par les installateurs du poste : chat et complétion en ligne par Hibou · Code (N90, #52).
- **/remote** : une conversation commencée dans le terminal du poste se reprend dans la page web de ton espace (N91, #56).
- **Corrections** : CI de sécurité rouge sur les projets Go, base de failles Go ajoutée (B161).

## 0.17.0 — 13/12/2026
Détail et preuves : `docs/journal-corrections.md` (N82 et suivants). Déploiement centralisé.
- **Modèles** : les poids ne prennent plus la place qu’une fois dans doc et dev (liens durs vers la copie du bundle) (N82).
- **forgejo-pr** sans arguments : titre et description tirés des commits et du diff, aucun push si gitleaks trouve un secret (N83, #48).
- **Relecteur** : règles propres au dépôt lues dans `REGLES-RELECTURE.md`, remarques refusées (fil résolu) plus reproposées, aucune dépendance nouvelle suggérée (N84, #49, #50).
- **CI de sécurité** : Semgrep (code à risque) et Trivy (failles, mauvaises configurations) hors ligne dans le job `securite`, règles et bases apportées par le bundle, âge suivi dans Grafana (N85, #65).
- **Fiche technique** de chaque dépôt réécrite à chaque fusion sur main dans son wiki, et tableau Grafana « Dev » : durée des CI, PR en attente, résultats d’analyse par dépôt (N86, #51).
- **Corrections** : relecteur, remarques « fichier:L2 » posées en ligne et fil résolu plus jamais reproposé (B160).

## 0.16.0 — 13/12/2026
Détail et preuves : `docs/journal-corrections.md` (N70 et suivants). Paquets et fichiers.
- **Archives .zip** jointes au chat : fichiers texte lus, le reste listé avec sa raison, garde-fous contre les archives piégées (N70, #42).
- **Chartes d’entreprise** appliquées à la demande aux exports Word, PDF et PowerPoint (N71, #44).
- **Consignes** : les modèles savent que le réseau est isolé, plus de téléchargement proposé (N72, #46).
- **Schémas Mermaid** rendus en images dans les exports Word, PDF et PowerPoint (N73, #45).
- **Comptes** : plusieurs personnes ajoutées d’un coup depuis un fichier ou un CSV (N74).
- **OpenCode sur les postes** : dépôt privé `poste-opencode` par personne dans Forgejo, installateurs Windows et Linux, clé et certificat compris (N75).
- **Pull requests de l’agent** : commit automatique et fusion programmée, approuver suffit (N76, #47).
- **Bundle partagé** : une copie de référence sur le stockage partagé du cluster, prise d’office par tous les nœuds, avec verrou (N78, #43).
- **Import en masse** : une archive .zip de documents est dépliée puis importée document par document (N79).
- **Registre de fichiers** Forgejo (tout format) documenté pour les postes (N80, #41).
- **Paquets sur HDD** : second disque de forge, sur le stockage de ton choix, pour les miroirs, le registre et les copies (N81).
- **Site web** : page d’accueil en vitrine (slogan, doc et dev, captures, installation), documentation complète en dessous, republiée à chaque version, aux couleurs et polices de la charte (N77).
- **Corrections** : commandes lancées hors du dossier du bundle, qui s’arrêtaient sans message (B159).

## 0.15.0 — 11/12/2026
Détail et preuves : `docs/journal-corrections.md` (N64 à N69, B150 à B153). Exploitation et confort.
- **Maintenance annoncée** : bannière dans le chat et notification ntfy, d’office pendant `hibou mettre-a-jour`, ou à la main
  avec `hibou maintenance annoncer` (N64).
- **Clavier des VM en AZERTY** par défaut, au choix dans les questions (N65).
- **Usage par équipe** dans Grafana : questions, temps de calcul des cartes, documents publiés, pull requests ; aucun nom,
  équipes de moins de 3 personnes regroupées (N66).
- **Consommation électrique** dans Grafana : cartes d’office, serveurs entiers par leur carte d’administration (Redfish,
  compte en lecture seule) ; mesurée seulement, jamais de bridage (N67).
- **« Pour toi »** sur la page d’accueil : tes tickets, tes PR à relire, tes derniers documents, lus avec tes droits (N68).
- **Corrections** : titre des procédures d’alerte (B150), en-tête de la traduction en bloc yaml (B151) ; « Sources : »
  sans rechargement confirmé (B152).
- **OpenCode** : tests, build, git courant et commandes Forgejo lancés sans demander ; le reste demande, les refus restent (N69).
- **Correction** : `mettre-a-jour` ne s’arrête plus à la vérification des fichiers quand la langue du système est l’anglais
  ou le français (défaut de Proxmox) (B153).

## 0.14.0 — 10/12/2026
Détail et preuves : `docs/journal-corrections.md` (N50 à N63). Hibou doc.
- **Schémas draw.io** joints au chat : relus, redessinés en Mermaid, document d’architecture rédigé (N50, #28).
- **Import en masse** : dépôt `hibou-import`, une pull request par document sur le bon gabarit (N51, #29).
- **Boutons « Relire » et « Traduire »** sous chaque réponse (N52, #30 ; N57).
- **Gabarits lus en direct** dans `hibou-docs` (N53, #31).
- **Partage réseau hors ligne** de la documentation, en lecture seule (composant « partage », N55, #32).
- **Alerte → procédure** : lien dans chaque notification, rédaction proposée si la page manque (N58).
- **Questions fréquentes** : sujets demandés par au moins trois personnes, anonymisés, en ticket (N59).
- **Sources précises** : lien vers la section utilisée sous chaque réponse (N60, N63).
- **Corrections** : minuteries au redémarrage de forge, dnsmasq sur doc et dev (N54) ; mémoire laissée à l’hôte
  (¼ au moins) pour les VM à cartes passées (N56) ; variables `HIBOU_*` de la ligne de commande prioritaires sur
  `config.env` (N61) ; symbole affiché une seule fois (N62).

## 0.13.0 — 09/12/2026
Détail et preuves : `docs/journal-corrections.md` (N44 à N49, B149). Hibou dev.
- **Confier un ticket à l’agent** : étiquette `hibou` → l’agent ouvre la pull request liée, ticket marqué fait ou en échec ;
  équipe `dev` seulement (N44).
- **Relecteur en ligne** : résumé, commentaires sur les lignes concernées avec leur gravité, push pendant une relecture relu (N45).
- **CI de sécurité hors ligne** : `gitleaks` (secrets) et `osv-scanner` (failles connues, base PyPI et npm dans le bundle) dans
  un job `securite`, alerte si la base vieillit (N46).
- **Mises à jour de dépendances depuis le miroir** : chaque lundi, une pull request par dépôt quand le miroir a mieux (N47).
- **Code et tickets dans le chat** : Hibou trouve le fichier, la ligne et les tickets, avec des liens directs (N48).
- **Tableau « Hibou · Agent de code »** dans Grafana (N49). Slogan « Tes données restent chez toi. Tes IA aussi. » partout.
- **Correction** : dépendances Python impossibles à installer dans la CI (autorité de Hibou, adresse du miroir) (B149).

## 0.12.0 — 09/12/2026
Détail et preuves : `docs/journal-corrections.md` (N32 à N43, B136 à B148). Production solide et sécurité.
- **Annuaire de l’entreprise** : comptes et équipes depuis Active Directory (`hibou annuaire`), comptes sortis désactivés (N32).
- **Restaurer, essayer, reconstruire** : `hibou restaurer forge` (N33), essai de restauration chaque mois en VM isolée (N36),
  sauvegarde hors cluster sur Proxmox Backup Server (N37), `hibou reconstruire` après la perte du cluster (N38, 41 min à l’essai).
- **Haute disponibilité de forge** quand le cluster le permet, jamais sur les hôtes de doc et dev (N35).
- **Qualité et documentation** : pouces 👍/👎 comptés dans Grafana (N40), inventaire vivant et ticket « Pages à revoir » (N39).
- **Sécurité** : journal d’audit sans contenu (N41), dossier de conformité NIS2/ANSSI/RGPD en page vivante et PDF (N42),
  signatures hybrides ed25519 + ML-DSA-87 du bundle (N34) et des versions (N43), journaux Docker limités (B147).
- **Corrections** : sauvegarde Forgejo de nuit qui échouait depuis l’installation (B140), copie tronquée (B144), composants
  perdus sur un ancien bundle (B139), relecteur après restauration (B141), clé de session du chat (B146), agent de code qui
  lie son ticket (B137, B148).

## 0.11.1 — 06/12/2026
Détail et preuves : `docs/journal-corrections.md` (B132 à B135, N31). Revue des consignes et des outils de l’assistant.
- **Gabarit fourni dans la demande appliqué tel quel** : le document est rédigé tout de suite avec ses titres, sans recherche ni
  question (B132).
- **Date du jour** dans l’en-tête des documents rédigés, au lieu d’une date inventée ou absente (B133).
- **« Hibou · Code »** reçoit une consigne (langue, ton, prudence sur les API, miroir hors ligne) (B134).
- **Tutoiement tenu** dans les réponses, et documents à l’infinitif, sans « vous » ; pas de fichier exporté sans demande (B135).
- Consigne de Hibou complétée pour la publication et la mise à jour d’un document publié (N31).

## 0.11.0 — 06/12/2026
Détail et preuves : `docs/journal-corrections.md` (N22 à N30, B126 à B131).
- **Mettre à jour sans risque** : instantané Proxmox de la VM au début de chaque `mettre-a-jour` (quelques secondes, VM en marche),
  contrôle après coup (conteneurs, service principal) et **`hibou revenir <forge|doc|dev>`** pour remettre la VM comme avant.
  Disques créés en qcow2 sur les stockages en fichiers (NFS, dossier), sinon pas d’instantané possible.
- **Composants à cocher** à la préparation : chat, documentation, supervision, notifications, page d’état, tests (CI), relecture,
  évaluation, résumé de la semaine, page d’accueil, sauvegarde ; dépendances résolues seules, composant décoché arrêté (données
  gardées), recoché remis en place par `mettre-a-jour`. Registre de conteneurs autonome retiré (celui de Forgejo sert).
- **Modèles des documents exportés** : quatre styles (Hibou, Classique, Moderne, Sobre) ou le modèle Word et PowerPoint de
  l’entreprise déposé dans `modeles/entreprise/` ; champs remplis (titre, référence, version, auteur, date…).
- **Documenter un dépôt depuis Hibou** (« documente le dépôt X », sans modèle à part) : nom d’un dépôt → fiche technique et document d’architecture rédigés par le modèle de code
  d’après le code lu dans Forgejo, proposés par une pull request. Sélecteur du chat réduit à « Hibou » et « Hibou · Code ».
- **Choix du modèle de code de dev** (paliers à deux modèles, 48 Go et plus) : modèle 1, modèle 2 ou les deux.
- **Base sécurité élargie** : CERT-FR, CNIL, textes européens (RGPD, NIS 2, IA, CRA), ENISA, NIST, OWASP, Cybermalveillance, en plus
  de l’ANSSI ; chaque source au choix ; PDF chargés par leur texte (plus de mémoire saturée, B126).
- Bouton **« Publier »** sous chaque réponse (nouvelle version si le document existe, B127) ; **commandes rapides** (`/procedure`,
  `/resume`, `/corriger`…) ; menu `hibou` ; `hibou mettre-a-jour tout` ; résumé **« Hibou cette semaine »** aux administrateurs.
- « Hibou » qui annonce une recherche sans la lancer : réponse relancée d’office avec l’outil exigé (N24).
- Corrections : relecteur silencieux quand un dépôt ou une PR disparaît pendant la relecture (B129) ; essai qui comptait un avis
  contenant « impossible » en échec (B128) ; seuil de température GPU lisible dans Grafana (B130) ; bouton « Publier » sur un titre long (B131).

## 0.10.0 — 06/12/2026
Détail et preuves : `docs/journal-corrections.md` (N8 à N21, B109 à B125).
- **Assistant unique « Hibou »** dans le chat : documentation, sécurité, rédaction et fichiers joints dans un seul modèle, gabarit
  joint d’office quand on demande un document (filtre `gabarit_auto`) ; modèles spécialisés masqués. « Hibou · Code » pour le modèle de dev.
- **Boutons d’export** sous chaque réponse : PDF, Word, PowerPoint, Excel, sans dépendre du modèle (2 exports sur 8 par l’outil, tous par le bouton).
- **Garde-fou des modèles** : ancien modèle gardé à chaque changement, alerte `ModelesEnRecul` si l’évaluation recule,
  `hibou revenir-modeles` pour revenir en arrière.
- **Tests à chaque pull request** des projets créés depuis `modele-projet` (runner `hibou-ci`), résultat dans l’avis du relecteur.
- **OCR** des PDF scannés joints au chat ; **icônes vectorielles** (outil `creer_icone`, SVG aux couleurs de la charte).
- **Bundle différentiel** (`hibou differentiel`, `hibou appliquer`) ; **vérification rapide** : seuls les fichiers changés sont relus.
- **Page d’accueil** `accueil.<domaine>` (services, certificat à installer) ; Open WebUI **au tutoiement** ; position dans la file
  affichée dans le chat ; bilans du diagnostic et de l’essai dans Grafana ; comptes créés directement dans Forgejo.
- `hibou comptes nouvelle-cle <nom>` ; versions signées (archive, empreinte, tag).
- Mise à jour plus sûre : ajouts de forge rejoués par `mettre-a-jour` (B111), services redémarrés même après une mise à jour
  interrompue (B117), secrets de l’administrateur et clé d’évaluation hors de la liste des processus (B119) ; suites proposées dans le chat
  en français, au tutoiement, sans accord donné à la place de la personne (B122) ; commandes tapées dans le chat
  transmises telles quelles, sans typographie automatique (B123).

## 0.9.14 — 05/12/2026
Détail et preuves : `docs/journal-corrections.md` (B105 à B108).
- **Génération d’images validée** sur une carte de 4 Go : Stable Diffusion 1.5 en 512 × 512, 12 s par image, 18 s depuis la conversation.
  Open WebUI reçoit sa connexion ComfyUI à chaque amorçage, et la perd quand la carte d’images est retirée (B108).
- Carte de recherche et carte d’images du même modèle acceptées (deux cartes de 4 Go dans doc), chacune sur sa carte (B105).
- ComfyUI récent : compilateur C ajouté à l’image, sinon redémarrage en boucle (B106).
- `mettre-a-jour` repère un service qui redémarre en boucle même s’il plante tard (B107).
- Place Docker demandée à la préparation : 45 Go avec la génération d’images.

## 0.9.13 — 05/12/2026
Détail et preuves : `docs/journal-corrections.md` (N7, B101 à B104).
- **Paliers de mémoire vidéo** 4, 8, 16, 24, 32, 48, 64, 96 et 128 Go pour doc et dev : Qwen3.5 (4 et 8 Go), Qwen3.8 27B (16 Go), Qwen4 35B-A3B
  (24 à 48 Go), Qwen3.8-Flash-Next (64 à 128 Go). Gemma 4 et Qwen3-Coder-Next retirés. Anciens bundles convertis d’office (N7).
- Mémoire système demandée par Qwen4 et Flash-Next (table de n-grammes) indiquée au menu et vérifiée à la création des VM.
- Cartes ajoutées au menu : RTX PRO 5000, 4500 et 4000 Blackwell, RTX A5000, L4.
- **Images à jour** : Forgejo 17, runner 13, Grafana 13, Prometheus 3.16, Alertmanager 0.35, node-exporter 1.13, ntfy 2.38, oauth2-proxy 7.15,
  gpu-exporter 1.19 (la 2.0 exige AVX2, B103) ; pilote NVIDIA 620.70.10.
- `telecharger` lancé depuis le bundle n’efface plus la charte ni les amorces (B101). Version du pilote NVIDIA enfin respectée par apt 3.2 (B102).
- Essai compatible avec la protection CSRF de Forgejo 14 et plus (B104).

## 0.9.12 — 05/12/2026
Détail et preuves : `docs/journal-corrections.md` (B97 à B100, N6).
- **Relecteur** : raisonnement coupé, il rend toujours un avis ; un avis vide est signalé comme un échec (B97). Compression : résumé vide refusé.
- **Titres des conversations** en français (B98).
- **Rédacteurs** : ils suivent le gabarit fourni par la personne, jamais de gabarit vide (B99).
- **Documentation interne** : quand la documentation ne dit rien, plus de marche à suivre inventée ; le rédacteur est proposé (B100).
- `hibou diagnostic` : modèle, mémoire et température de chaque carte (N6). Aide : `certificats`, `HIBOU_ACTUALISER`.
- Documentation revue, captures 0.9.12, **manuel PDF** (`docs/Hibou-manuel.pdf`, source `docs/manuel/`).

## 0.9.11 — 05/12/2026
Détail et preuves : `docs/journal-corrections.md` (B94 à B96, redémarrage, charge, renouvellement des secrets).
- **Tâches de fond du chat** envoyées au modèle de doc : sur un modèle de dev, un titre prenait 85 à 98 s et bloquait l’agent (B95).
- **Évaluations** doc et dev simultanées : un fichier de résultats chacune (B94).
- **Téléchargement des modèles** : passage plafonné à 1 h et repris ; arrêt seulement après 10 passages sans progrès (B96).
- Validé : redémarrage complet, charge à plusieurs, renouvellement des secrets.

## 0.9.10 — 04/12/2026
Détail et preuves : `docs/journal-corrections.md` (B87 à B93, installation neuve sur un seul serveur).
- **Installation neuve de doc ou dev** : arrêt sans message après « Heure prise sur forge » corrigé (B92).
- **doc et dev sur le même hôte** : mémoire partagée en deux (B87), cartes réparties par rôle dès la création des VM (B88).
- **Téléchargement des modèles** direct, repris après coupure, empreinte vérifiée ; plus de blocage muet de `hf download` (B90) ;
  modèle commun à doc et dev téléchargé une fois (B91) ; cache Docker vidé pendant la préparation (B89).
- **Profil 9B dès 8 Go** pour doc et dev ; complétion 0.5B sur dev sous 12 Go (B93).
- Validé : installation neuve complète, doc et dev ensemble sur un serveur (carte de 4 Go + 2 cartes de 8 Go) ; essai 20 OK, diagnostic 33 OK.

## 0.9.9 — 04/12/2026
Détail et preuves : `docs/journal-corrections.md` (B86, mise à jour depuis l’archive publiée).
- **Mise à jour et nouveau pilote NVIDIA** : quand `telecharger` apporte un nouveau pilote, `mettre-a-jour doc|dev` redémarre la VM d’elle-même ;
  avant, elle s’arrêtait sur « Le pilote NVIDIA n’est pas chargé » (B86). Message d’erreur précisé.
- Validé : mise à jour complète d’une installation depuis l’archive publiée (téléchargement, préparation, forge, doc).

## 0.9.8 — 04/12/2026
Détail et preuves : `docs/journal-corrections.md` (B83 à B85, N5, restauration de forge essayée).
- **Serveur arrêté** : message clair dans le chat (« Le serveur doc ne répond pas… ») au lieu d’une erreur de connexion (B84).
- **Alerte `FileBloquee`** : une requête attend depuis plus de 5 min, la requête en cours ne rend pas la place ; deux nouvelles mesures (B85).
- Compression du contexte des modèles de dev envoyée au bon serveur (B83) ; accord de « carte(s) passée(s) » (N5).
- **Restauration de forge essayée** : 11 min pour 22 Go, données intactes ; procédure sans conflit avec la forge en service dans `docs/mise-en-production.md`.

## 0.9.7 — 04/12/2026
Détail et preuves : `docs/journal-corrections.md` (B74 à B82, comparaison des placements de cartes).
- **Cartes** : le modèle ne s’étend que sur les cartes du modèle choisi au menu ; une carte différente reste au repos (mesuré : 29 tokens/s sur
  carte de 4 Go + 2 cartes de 8 Go, 55 sur les deux cartes de 8 Go seules) (B78). Parts au prorata de la mémoire, appliquées aux bonnes cartes (B74, B77).
- **Plafond de réponse** : un quart du contexte, 32k au plus. Une réponse en boucle (41 000 tokens mesurés) bloquait tout le serveur (B81).
- **doc et dev** : modèles de dev préfixés `dev.` dans le chat ; un même nom sur les deux serveurs n’est plus mélangé (B82).
  Profil dev changé : OpenCode et le relecteur suivent le nouveau modèle (B80).
- `hibou evaluer doc` avec carte de recherche (B75), `hibou essai` quand doc est arrêté (B79), message de `hibou comptes` (B76).

## 0.9.6 — 03/12/2026
Détail et preuves : `docs/journal-corrections.md` (B70 à B73, validation multi-cartes).
- **Validé sur matériel** : modèle réparti sur 2 cartes (56 tokens/s pour Qwen3.5 9B sur 2 cartes de 8 Go), carte de recherche de 4 Go
  (reranker 0,8 s au lieu de 44 s, embeddings 0,17 s au lieu de 8 s), recherche hybride.
- **Certificats** : forge restée éteinte plus de 7 jours ne servait plus que des certificats expirés (connexion unique en panne) : intermédiaire d’un an,
  contrôle et réparation au démarrage et à chaque mise à jour (B70).
- **doc** : raisonnement coupé sur tous les profils (des minutes de réflexion par réponse) (B71) ; Documentation interne et Sécurité cherchent dans leur
  base à chaque question, les rédacteurs gardent la publication (B72).
- hibou-docs : une seule pull request d’outils ouverte, les versions dépassées sont fermées (B73).

## 0.9.5 — 22/11/2026
Détail et preuves : `docs/journal-corrections.md` (F20).
- **`hibou en-ligne`** : sur un hôte Proxmox connecté à Internet, une VM de préparation est créée d’office, le bundle y est préparé avec le même menu,
  rapatrié, vérifié, puis forge, doc et dev sont installés ou mis à jour (ici ou sur l’hôte de leurs cartes) : plus de disque de transport.
  Les VM Hibou restent sans Internet ; relancer la commande met à jour.

## 0.9.4 — 22/11/2026
Détail et preuves : `docs/journal-corrections.md` (B67 à B69, F19).
- **doc et dev au choix** : le menu propose les deux serveurs d’IA, doc seul ou dev seul ; questions, modèles, supervision, chat, OpenCode
  et relecture suivent (F19). Sans dev, les pull requests restent notifiées ; sans doc, le chat utilise le modèle de dev.
- Relecteur réaligné à chaque mise à jour (B68) ; modèles qui ne sont plus servis retirés du chat (B69).
- Release : archive prête à l’emploi (script, miroir, charte, amorces) avec son empreinte.
- Projecteur de vision : seul le F16 est téléchargé et utilisé (le BF16 n’est pas pris en charge nativement par les cartes Turing), environ 900 Mo de moins par modèle (B67).

## 0.9.3 — 22/11/2026
Détail et preuves : `docs/journal-corrections.md` (B60 à B66, F14 à F18).
- **`hibou comptes`** : ajouter une personne, changer ses équipes ou sa priorité, la retirer (connexion bloquée), appliqué à forge, doc et dev (F14).
- Commandes multi-hôtes : forge, doc et dev peuvent être sur des hôtes différents ; une VM d’un autre hôte est mise à jour par SSH (B62).
- Pièces jointes : PowerPoint lu hors ligne (B63), images transmises à tous les modèles de doc qui ont la vision (B64) ; OpenCode limité au fournisseur Hibou
  (« OpenCode Zen » retiré), images jointes selon le modèle (F17).
- Miroir : sélection de départ (55 paquets Python, 31 npm, 11 images, 2 dépôts git), republié seulement s’il change, échecs signalés et réessayés (F16, B65).
- `hibou essai` : agent de code (ticket → PR) et documents bureautiques joints (F18) ; `forgejo-pr` lie les tickets (F15) ; l’import range le document dans son dossier (B60) ;
  les nouvelles questions du menu sont posées aux bundles existants (B61).
- Serveurs de modèles : un conteneur qui a perdu l’accès aux cartes (après un `daemon-reload`) est relancé ; `hibou diagnostic` le détecte (B66).

## 0.9.2 — 22/11/2026
Détail et preuves : `docs/journal-corrections.md` (B46 à B59, F1 à F13).
- **`hibou essai`** : essai de bout en bout avec un compte temporaire (17 contrôles en 1 min) ; **`hibou diagnostic`** : contrôle d’un hôte, rapport sans secret (F12, F4).
- **`hibou renouveler-secrets`** : nouvelles clés et jetons appliqués partout ; `configurer` révoque désormais les anciens jetons, Open WebUI reçoit la nouvelle clé des modèles (B54).
- **Carte de recherche** sur doc : une petite carte porte embeddings et reranker au lieu de recevoir sa part des couches du LLM ; modèles épinglés par UUID (F1).
  Recherche hybride et reranker Qwen3-Reranker avec cette carte (F6).
- Relecteur appuyé sur les guides de l’ANSSI (F7) ; modèle « Import d’un document » (F8) ; notifications d’équipe ntfy (F10) ; usage par personne dans Grafana (F11) ;
  contrôles automatiques sur GitHub (F13) ; guide de mise en production et de cluster à deux nœuds.
- Corrections : documents joints jamais transmis au modèle (B59) ; export PDF cassé après une mise à jour (B55) ; PR vide de l’agent (B58) ; page refusée par le runner
  quand un bloc de code coupe la liste (B52) ; mise à jour de forge pendant l’indexation (B53) ; guide de l’ANSSI au titre en double (B56) ; messages sans doc (B57).
- Documentation de sécurité (option du menu) : guides de l’ANSSI et textes de référence, base et modèle « Hibou · Sécurité » (B49).
- Bouton « Compression du contexte » dans le chat et réglage personnel « Ne jamais compresser » (B46).
- Outils doc `lire_document`, `mettre_a_jour_document` ; commande dev `forgejo-tickets` (B50).
- Prompts des rédacteurs : date du jour, dossier de publication, publication sur accord, outils jamais nommés (B48) ; chat : invite sans double cadre (B47) ;
  embeddings limités à 4 requêtes simultanées imposées à chaque passage (B51, la variable n’était lue qu’au premier démarrage).
- Mises à jour sans tout redémarrer : seuls les conteneurs dont un fichier de configuration a changé redémarrent (B45).
- `hibou-docs` : la PR d’outils est ouverte au nom de hibou-redac, approuvable par un administrateur ; `publier_forgejo` refuse un gabarit non rempli (B44).

## 0.9.1
Détail et preuves : `docs/journal-corrections.md` (B39 à B43).
- Charte appliquée au maximum (B42) : documents exportés aux polices et couleurs Hibou (Fraunces, Inter, JetBrains Mono, code en terminal nuit), lueur de l’invite, Fraunces limitée aux titres, focus du site docs ; rédacteurs au tutoiement et étapes à l’infinitif (B43).
- Supervision : **connexion à Grafana par Forgejo réparée** (autorité Hibou conservée à chaque mise à jour), accueil sur le tableau Hibou (B39).
- Charte : CSS d’Open WebUI 0.13 enfin chargé (nuit et brume, contrastes du thème clair), page « Accès réservé », recherche du site docs lisible (B40, B41).
- Charte : thèmes générés (`commun`, `forgejo`, `open-webui`, `opencode`) publiés dans `charte/`, nécessaires au script.
- `hibou-docs` : outils, gabarit Procédure et charte du site mis à jour par pull request (synchronisation du chat après fusion vérifiée).
- README : schéma d’architecture en PNG haute définition (agrandissable), source SVG conservée.

## 0.9.0 — corrections d’essai
Détail, symptômes et preuves : `docs/journal-corrections.md`.
- Profil « ≥ 4 Go » (`doc:4`, `dev:5`) : projecteur vision et complétion sur le processeur, raisonnement coupé (évaluations doc 93 %, vision 100 %, code 75 %).
- `telecharger` : plus de bruit `debconf` (B1), premier passage des images (B2), « La garder » relit `config.env` (B3), images locales non reconstruites sans changement (B4).
- Installation : apt lit le bundle local (B5), clé SSH de l’agent en 600 (B6), métapaquets noyau `virtual` retirés avant le pilote (B11),
  domaine Proxmox `forgejo` modifiable (B12), pare-feu ouvert à `lo` (B13) et réappliqué en mise à jour (B14).
- Miroir : PyPI publié fichier par fichier sans mot de passe dans les journaux (B7), dépôts git complets (B9) et acceptés par git (B10).
- Open WebUI : base Templates remplie dès que doc répond (B8), embeddings sans 429 (B15), synchronisation de la documentation par `reset` (B16).
- Évaluation : une erreur d’API compte 0 et est signalée (N4).
- Agent OpenCode : sortie réservée = contexte / 4 (B17 : il compactait à chaque tour) ; `dev:5` en contexte 32k ; `pytest` dans l’image,
  consignes « Hors ligne », commandes `forgejo-nouveau-depot` et `forgejo-pr`, refus immédiats (`apt`, `su`, `--index-url`…), consignes rejouées en mise à jour (B18).
- Open WebUI : les 8 modèles (dont « Documentation interne ») sont créés ou mis à jour, sans `|| true` (B21).
- Agent dev : `main` protégée dans chaque dépôt qu’il crée, rien à la racine de /workspace, `rm -r … .git` refusé (B22) ; le relecteur signale ses échecs dans la PR (B23).
- Relecteur : au plus 10 remarques, pénalité de répétition, doublons retirés (B24 : le 4B bouclait jusqu’à la limite).
- Documentation : base du chat resynchronisée depuis `main`, outils de `hibou-docs` mis à jour par pull request (B35).
- Proxmox : connexion par Forgejo opérationnelle (résolution de forge, émetteur exact, rejouée en mise à jour) (B36).
- Changement de profil : Open WebUI et l’évaluation suivent automatiquement doc et dev (B37) ; sauvegarde manuelle comptée (B38).
- Sauvegarde : une sauvegarde manuelle de forge met aussi la métrique à jour (B38).
- Chat : **les comptes non administrateurs peuvent enfin utiliser les modèles Hibou** (droits Open WebUI 0.13, B31) ;
  **export Word, PDF, PowerPoint, Excel** téléchargeable dans la conversation (B32) ; **compression automatique** des longues conversations (B33) ;
  publication au nom de la personne, branche `redaction/<personne>/…` (B34).
- Agent dev : `.venv` avec `--system-site-packages`, paquets sans numéro de version. Messages du script indépendants du matériel.
- OpenCode : **une instance par personne** de l’équipe dev (espace, conversations conservées aux mises à jour, clé de priorité, commits à son nom) (B30, B27).
- Agent dev : plus de création de dépôt par push, miroir pip toujours compatible avec le Python de l’agent (B25) ; secrets jamais affichés (B26) ;
  `.gitignore` de départ et consigne sur les liens `/compare/` (B29). Mise à jour : arrêt si un conteneur redémarre en boucle (B28).
- Profils : `dev:2` en Coder-Next Q3 et `doc:2` en Gemma Q4 pour tenir dans 48 et 24 Go, complétion 7B téléchargée une seule fois (A2).
- Rédaction : `publier_forgejo` 0.2.0 met le Markdown aux règles du runner avant publication (B19) ; l’outil est mis à jour à chaque `mettre-a-jour forge` (B20).

## 0.1.0
- Script `hibou` : `telecharger`, `verifier`, `installer` (pve, forge, doc, dev).
- Documentation : installation, architecture (document complet).
- Charte Hibou : `tokens.css`, composants, polices, logos, icônes.
