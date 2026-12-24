# Fonctionnalités de Hibou 0.14.0

Hibou installe, dans un réseau sans Internet, deux IA locales (rédaction et code) et tout ce qu’il faut autour :
dépôts, connexion unique, documentation, supervision, sauvegardes. Un seul script, `hibou`, fait tout.

État à l’essai : **Validé** (testé de bout en bout sur la machine d’essai : processeur sans AVX2, une carte de 4 Go
et deux cartes de 8 Go), **À valider** (pas testable sur cette machine : plus de 8 Go sur une carte, génération
d’images), **Prévu** (pas encore fait). Les preuves de chaque point sont dans le [journal des corrections](journal-corrections.md).

## 1. Préparer le bundle (machine connectée)

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Menu unique | Réseau, VM, cartes de chaque serveur, profil de modèles, miroir, administrateur, utilisateurs par ordre de priorité, phrase de passe | Validé |
| Paliers selon la mémoire vidéo | dev et doc : 4, 8, 16, 24, 32, 48, 64, 96 et 128 Go (Qwen3.5, Qwen3.8 27B, Qwen4 35B-A3B, Qwen3.8-Flash-Next). Le palier conseillé suit la mémoire totale (plusieurs cartes s’additionnent) ; anciens bundles convertis d’office | Validé à 4 et 8 Go (une ou deux cartes) ; paliers 16 Go et plus dimensionnés d’après la taille des poids, à valider sur le matériel |
| Choix du modèle de code de dev | Paliers à deux modèles (48 Go et plus) : modèle 1, modèle 2 ou les deux (un seul chargé à la fois) ; l’autre n’est ni téléchargé ni servi | Validé par l’autotest (1, 2, les deux) ; les deux en production |
| Tout ce qui sert à l’installation | Paquets Ubuntu et Proxmox, image cloud Ubuntu, 13 images Docker figées par empreinte, images construites localement, modèles Hugging Face, pilote NVIDIA figé | Validé |
| Miroir de dépendances | Paquets pip (plusieurs versions de Python, dont toujours celle de l’agent), npm, dépôts git, images Docker, publiés dans Forgejo | Validé |
| Versions figées | `versions.lock` : empreinte de chaque image, version d’OpenCode, révision de chaque modèle, modules d’export | Validé |
| Reprise sans tout retélécharger | Second passage : seules les parties changées sont refaites (`HIBOU_PARTIES`, `HIBOU_ACTUALISER`) | Validé (5 min au lieu de plusieurs heures) |
| Modèles téléchargés avec reprise | Téléchargement direct, repris après coupure, empreinte vérifiée ; passage plafonné à 1 h, arrêt seulement après 10 passages sans progrès ; un modèle commun à doc et dev n’est téléchargé qu’une fois | Validé |
| Contrôle d’intégrité | `SHA256SUMS`, `MANIFEST.md`, `hibou verifier` ; vérification rapide : seuls les fichiers dont l’empreinte attendue, la taille ou la date changent sont relus, relecture complète tous les 7 jours | Validé (1 fichier relu sur 1 601 après un déploiement) |
| Bundle différentiel | `hibou differentiel` : seulement ce qui a changé depuis un bundle de référence (son `SHA256SUMS`) ; `hibou appliquer` côté isolé, puis vérification complète | Validé (0.9.14 → 0.10.0 sur un disque de transport réel : 571 Mo au lieu de 143 Go ; 0.10.0 → 0.11.0 répété à l’essai : 4 fichiers, 90 Mo, bundle identique après application) |
| Versions signées | Archive, empreinte et tag signés par la clé de publication ([vérifier une version](signature.md)) | Validé |
| Composants à cocher | Chat, documentation, supervision, notifications, page d’état, tests (CI), relecture, évaluation, résumé de la semaine, page d’accueil, sauvegarde, partage réseau (décoché par défaut) ; socle toujours installé (Forgejo, Caddy, connexion unique, DNS, heure) ; dépendances résolues avec leur raison ; décoché : conteneur, site, nom DNS et minuterie retirés, données gardées ; recoché : remis en place par `mettre-a-jour` | Validé (tout coché, cinq décochés, tout recoché) |
| Modèle des documents exportés | Hibou, Classique, Moderne, Sobre, ou modèle Word et PowerPoint de l’entreprise déposé dans `modeles/entreprise/` ; modifiable sur un bundle existant | Validé (avec un modèle d’entreprise fictif) |
| Secrets chiffrés | `secrets.chiffre` (AES-256, PBKDF2), phrase de passe demandée une fois par installation | Validé |

## 2. Installer (hôtes Proxmox)

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Installation sans question | `hibou installer forge|doc|dev|noeud` : VM créée par cloud-init, bundle copié, tout installé et vérifié | Validé |
| Passthrough des cartes | Cartes confiées à `vfio-pci` sans redémarrer l’hôte, ajoutées à la VM, vérifiées par `nvidia-smi` | Validé (3 cartes) |
| Plusieurs cartes | Le modèle se répartit au prorata de la mémoire sur les cartes du modèle choisi au menu ; une carte différente reste au repos ou sert de carte de recherche ; chaque serveur épinglé à ses cartes par UUID | Validé (2 × cartes de 8 Go : 56 tokens/s pour le 9B) |
| Hôte partagé | `HIBOU_RAM_GPU`, `HIBOU_CPU_GPU` : mémoire et fils de la VM GPU | Validé |
| doc et dev sur un même hôte | Mémoire partagée en deux, cartes réparties par rôle (recherche, images, LLM) ; les deux VM tournent ensemble | Validé (carte de 4 Go + 1 carte de 8 Go pour doc, 1 carte de 8 Go pour dev) |
| Mise à jour | `hibou mettre-a-jour <rôle>` : n’apporte que ce qui a changé, garde comptes, secrets, conversations et dépôts ; ne redémarre que les services dont la configuration change ; s’arrête si un service redémarre en boucle ; redémarre seule la VM quand le pilote NVIDIA change ; `mettre-a-jour tout` enchaîne forge, doc et dev d’un même hôte | Validé |
| Filet des mises à jour | Instantané Proxmox `hibou-avant-maj` de la VM au début de chaque mise à jour (disque seul, VM en marche, quelques secondes ; un seul par VM) ; contrôle après coup (conteneurs, service principal) ; `hibou revenir <forge\|doc\|dev>` remet la VM comme avant, après confirmation ; disques en qcow2 sur les stockages en fichiers (NFS, dossier) | Validé (instantané à chaud d’une VM à carte passée en 2 s) |
| Changement de profil | « Changer seulement les cartes et les modèles » : ancien modèle retiré du bundle et de la VM ; chat, OpenCode, relecteur et évaluation rebranchés automatiquement | Validé (4B → 9B → 4B) |
| Pare-feu | Les ports des serveurs GPU ne s’ouvrent qu’à forge (nftables) | Validé |
| Réseau isolé | DNS et heure servis par forge, autorité de certification interne, TLS partout | Validé |
| Supervision des autres nœuds | `hibou installer noeud` | À valider |
| Installation en ligne | `hibou en-ligne` sur un hôte Proxmox connecté : VM de préparation créée d’office, même menu, bundle rapatrié et vérifié, installation ou mise à jour de forge, doc et dev sans disque de transport | Validé |
| Une seule machine, sans Proxmox | `hibou seul` sur Ubuntu 26.04 ou Debian 13 : installation en ligne en une commande, modèle choisi d’après la mémoire libre de la carte, un serveur de modèles pour doc et dev, rien d’ouvert au réseau ; diagnostic, arrêt, sauvegarde, restauration, mise à jour, retour et désinstallation ([guide](machine-seule.md)) | À valider sur une vraie carte |
| Essai sur un PC Windows | `installer.ps1` et `desinstaller.ps1` : tout Hibou en réduction dans une distribution WSL à part, sur une seule carte graphique, en ligne ; arrêt depuis le menu Démarrer, retrait complet ([guide](essai-windows.md)) | À valider sur un poste |
| doc et dev au choix | Menu « Serveurs d’IA » : les deux, doc seul ou dev seul ; forge s’adapte (chat, OpenCode, relecture, supervision) | Validé (les trois cas) |
| Menu | `hibou` sans argument : actions possibles sur cette machine (mettre à jour, comptes, diagnostic, essai, revenir…) | Validé |
| Diagnostic | `hibou diagnostic` : stockages, quorum, cartes (modèle, mémoire, température), sauvegarde, VM, conteneurs, sites, certificats ; rapport sans secret | Validé (32 contrôles) |
| Certificats après un long arrêt | Autorité intermédiaire renouvelée au démarrage de forge et à chaque mise à jour (`hibou certificats`) ; la racine installée sur les postes ne change pas | Validé |
| Essai de bout en bout | `hibou essai` : compte temporaire, connexion par Forgejo au chat, à OpenCode et à Grafana, réponses sourcées, fichier joint, export, PR, runner, relecture, notifications, documents bureautiques joints, tests et relecture d’une PR de code, attente annoncée, boutons Publier et Word, « Documenter un dépôt » (depuis Hibou et en direct), agent de code (ticket → PR) ; 26 contrôles en 6 à 8 min ; contrôles des composants absents « SAUTÉ » | Validé |
| Comptes des personnes | `hibou comptes` : ajouter, changer d’équipes ou de priorité, nouvelle clé personnelle, retirer (connexion bloquée), appliqué à forge, doc et dev, même sur d’autres hôtes | Validé |
| Comptes créés dans Forgejo | Personne créée dans Forgejo et ajoutée à l’équipe dev : instance OpenCode en 5 min au plus, administrateurs prévenus ; retirée de l’équipe, elle perd son instance ; `hibou comptes` reste la référence (rang, clé, retrait) | Validé (instance en 4 min, retrait en 31 s) |
| Garde-fou des modèles | Ancien modèle gardé à chaque changement (`/srv/models.precedent`) ; recul à l’évaluation (plus de 10 % et plus d’une tâche et demie) : alerte `ModelesEnRecul` ; `hibou revenir-modeles doc|dev` | Validé (recul provoqué, alerte, retour) |
| Page d’accueil | `accueil.<domaine>` en HTTP et HTTPS : services, certificat de l’autorité interne à installer, notifications | Validé |
| « Pour toi » | Sur la page d’accueil : tes tickets, tes PR à relire, tes derniers documents ; lu avec tes droits Forgejo, rien de stocké | Validé (essai) |
| Rotation des secrets | `hibou renouveler-secrets` : nouvelles clés d’API, jetons des comptes de service (anciens révoqués), applications de connexion, secret du webhook | Validé (diagnostic et essai complets après coup) |
| Redémarrage complet | Hôte redémarré : VM, certificats, serveurs de modèles et cartes reviennent seuls dans le bon ordre | Validé |

## 3. Serveurs de modèles (doc et dev)

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| llama.cpp + llama-swap | Modèles chargés à la demande, contexte réel déclaré, cache KV en q8_0, une requête à la fois par modèle ; réponse plafonnée à un quart du contexte (32k au plus) pour qu’une boucle ne bloque pas le serveur | Validé |
| File de priorité | Chaque utilisateur a sa clé ; quand une place se libère, le mieux classé passe. Rien n’est interrompu. Le chat annonce l’attente quand d’autres demandes passent avant | Validé (un compte prioritaire passe avant l’autre ; annonce vue par l’essai) |
| API compatible OpenAI | `https://llm-doc.<domaine>/v1`, `https://llm-dev.<domaine>/v1`, clé par utilisateur | Validé |
| Vision | Lecture de captures et de schémas (projecteur multimodal) | Validé (4/4 à l’évaluation) |
| Embeddings | Qwen3-Embedding, pour la recherche dans la documentation : sur la carte de recherche s’il y en a une, sinon sur le processeur | Validé |
| Autocomplétion de code | Modèle FIM dédié (0.5B à 7B selon le profil), pour les éditeurs ; sur la carte dès 8 Go, sur le processeur au profil 4 Go | Validé |
| Décodage spéculatif | Retiré du palier dev 48 Go en 0.22.0 avec le 27B (un seul modèle, 35B Q6 à 256k) | Retiré |
| Génération d’images | ComfyUI sur une carte dédiée (option du menu), bouton « Image » dans la conversation ; deux cartes du même modèle possibles pour la recherche et les images | Validé (carte de 4 Go, Stable Diffusion 1.5 en 512 × 512 : 12 s par image, 18 s depuis la conversation ; bon pour des icônes, pas pour des schémas) |
| Fonctionnement sans AVX2 | Serveur, embeddings et complétion sur processeur ancien | Validé |
| Carte de recherche | Une petite carte à part porte les embeddings et le reranker, hors du partage des couches du LLM ; chaque modèle épinglé à ses cartes | Validé (carte de 4 Go : reranker 0,8 s, embeddings 0,17 s) |
| Recherche hybride et reranker | Mots-clés et sens, puis tri des extraits par un reranker (Qwen3-Reranker 0.6B) ; actif avec la carte de recherche | Validé (carte de 4 Go) |

## 4. Chat et rédaction (Open WebUI, `chat.<domaine>`)

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Connexion par Forgejo | Pas de mot de passe propre au chat ; équipes `doc` et `dev` | Validé |
| Assistant unique « Hibou » | Un seul modèle cherche dans la documentation et la base sécurité, lit les fichiers joints, rédige, publie ; modèles spécialisés masqués ; « Hibou · Code » pour le modèle de dev | Validé (essai de bout en bout : 26 contrôles) |
| Gabarit joint d’office | Demande de rédaction d’une procédure, fiche technique, guide, architecture ou décision : le gabarit est ajouté à la demande (filtre `gabarit_auto`) ; une question n’en reçoit pas | Validé (3/3) |
| Cinq gabarits Hibou | Procédure, fiche technique, guide utilisateur, architecture, décision : outil `gabarits`, et modèles spécialisés encore installés (masqués) | Validé |
| Gabarit fourni dans la demande | Un gabarit collé dans la demande (titres Markdown) est appliqué tel quel : document rédigé tout de suite, mêmes titres, « À compléter : » pour ce qui manque (filtre `gabarit_auto`, 0.11.1) | Validé (3 sur 3) |
| Publication dans Forgejo | Bouton « Publier » sous chaque réponse, ou outil `publier_forgejo` : le document validé part dans `hibou-docs`, sur une branche au nom de la personne, par une pull request ; document déjà publié : nouvelle version | Validé |
| Boutons d’export | Sous chaque réponse : PDF, Word, PowerPoint (une diapositive par titre), Excel (un onglet par tableau), attachés à la réponse ; Word et PowerPoint au modèle choisi (styles et champs titre, référence, version, auteur, date), PDF à la charte ; l’outil `exporter_document` reste proposé au modèle | Validé (PDF et Word à chaque essai ; 4 styles et un modèle d’entreprise rendus) |
| Commandes rapides | `/procedure`, `/fiche-technique`, `/guide`, `/architecture`, `/decision`, `/compte-rendu`, `/schema`, `/resume`, `/corriger`, `/traduire` | Validé |
| Recherche relancée | Réponse qui annonce une recherche sans la lancer : demande renvoyée d’office avec l’outil exigé | À valider (essayé avec un modèle simulé) |
| Documentation interne | Hibou répond à partir de la documentation fusionnée (base « Hibou · Documentation »), avec ses sources | Validé |
| Compression du contexte | Une conversation trop longue est résumée automatiquement au lieu d’échouer ; les derniers messages restent intacts. Bouton « Compression du contexte » dans le menu « + » (actif par défaut) et réglage personnel « Ne jamais compresser » | Validé |
| Serveur arrêté | doc ou dev arrêté (maintenance) : le chat l’indique clairement au lieu d’une erreur de connexion | Validé |
| Tâches de fond sur doc | Titres, étiquettes et questions de suivi générés par le modèle de doc, titres en français : l’agent de dev n’attend plus derrière eux | Validé |
| doc et dev séparés | Modèles de dev préfixés `dev.` dans le chat ; un même nom sur les deux serveurs n’est plus mélangé | Validé |
| Base « Hibou · Sécurité » (option) | Sources au choix récupérées à la préparation : ANSSI, CERT-FR, CNIL, textes européens (RGPD, NIS 2, IA, CRA), ENISA, NIST, OWASP, Cybermalveillance (environ 450 documents), plus tes textes de référence (PDF ou Markdown) ; réponses qui citent le guide utilisé | Validé (indexation en tâche de fond, PDF chargés par leur texte) |
| Import d’un document | Un Word ou un PDF joint à Hibou, repris fidèlement dans le gabarit le plus proche, puis proposé par PR | Validé |
| Documents joints | Texte, Markdown, CSV, JSON, code, HTML, Word, Excel, PowerPoint, PDF, PDF scannés (OCR) : texte extrait et donné au modèle ; images par la vision | Validé |
| Icônes vectorielles | Outil « Créer une icône » : image de la carte d’images détourée, ramenée aux couleurs de la charte, rendue en SVG ; la meilleure de plusieurs propositions | Validé (carte de 4 Go, ~45 s par icône ; un sujet composé peut sortir en plusieurs exemplaires) |
| Documenter un dépôt | « Documente le dépôt X » à l’assistant Hibou (pas de modèle à part) : nom d’un dépôt → code lu dans Forgejo, fiche technique et architecture rédigées avec les gabarits de `hibou-docs`, une pull request | Validé (2 documents en 52 s) |
| Mise à jour d’un document publié | Lire un document de la documentation et en proposer une nouvelle version par pull request | Validé (outil installé) |
| Espace personnel | Conversations et fichiers propres à chaque compte : personne ne voit ceux des autres | Validé |
| Code et tickets | « Où est… », « y a-t-il un ticket… » : recherche en lecture seule dans la branche principale de tous les dépôts et dans les tickets, liens directs vers le fichier (ligne) et le ticket | Validé (6 réponses justes sur 6) |
| Charte Hibou | Thème nuit et brume, polices, logo, écran de démarrage, suggestions, modèle par défaut ; contrastes AA dans les deux thèmes ; interface au tutoiement (366 textes) | Validé |
| Sources précises | Réponse tirée de la documentation : ligne « Sources : » avec un lien vers chaque section utilisée (page et ancre du site) | Validé |
| Bouton « Relire » | Sections du gabarit, consignes, « À compléter », en-tête, puis avis du modèle (bloquant, important, mineur) dans un bloc replié | Validé |
| Bouton « Traduire » | Français ↔ anglais dans un bloc replié ; code, commandes, adresses et en-tête gardés | Validé |
| Schémas draw.io joints | Pages (compressées ou non), conteneurs imbriqués, libellés de liens → Mermaid et document d’architecture | Validé |

## 5. Agent de code (OpenCode, `code.<domaine>`)

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Une instance par développeur | Son espace `/workspace`, ses conversations (conservées aux mises à jour), sa clé de priorité ; commits à son nom | Validé |
| Hors ligne | pip et npm passent par le miroir de Forgejo, pytest fourni, consignes adaptées | Validé |
| Nouveau projet en une commande | `forgejo-nouveau-depot` crée le dépôt, protège `main`, le clone, pose un `.gitignore` | Validé |
| Pull request en une commande | `forgejo-pr` pousse la branche `agent/<sujet>` et ouvre la PR, « Demandé par @<personne> » | Validé |
| Tickets | `forgejo-tickets` liste les tickets ouverts du projet ; « Closes #n » dans la PR les ferme à la fusion | Validé |
| Tickets liés d’office | Branche `agent/<numéro>-<sujet>` ou « #numéro » dans un commit : `forgejo-pr` ajoute « Closes #numéro » si le ticket est ouvert | Validé |
| Pièces jointes dans OpenCode | Texte et code joints au message ; images si le modèle a la vision ; PDF non lus (passer par le chat) | Validé |
| Fournisseur unique | OpenCode ne propose que les modèles de Hibou (« OpenCode Zen », hébergé sur Internet, retiré) | Validé |
| Jamais de PR vide | `forgejo-pr` refuse s’il reste des modifications non commitées ou si la branche n’a aucun commit | Validé |
| Garde-fous | `main` protégée partout, pas de création de dépôt par push, refus d’office : `sudo`, `apt`, `rm -rf .git`, affichage des secrets… | Validé |
| Ticket confié par étiquette | Étiquette `hibou` sur un ticket : l’agent ouvre la PR liée, ticket `hibou-fait` (lien, durée) ou `hibou-echec` (raison) ; équipe `dev` seulement | Validé (PR en 53 s) |
| Compaction automatique | OpenCode résume la session quand elle approche de la limite du modèle | Validé |

## 6. Forgejo, relecture et documentation

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Organisation prête | Équipes `dev`, `doc`, `relecture` ; comptes des utilisateurs et des agents ; dépôts `hibou-infra`, `hibou-docs`, `hibou-eval` amorcés et protégés | Validé |
| Relecteur automatique | Chaque pull request reçoit un avis consultatif du LLM de dev, raisonnement coupé pour qu’il rende toujours un avis ; s’il est indisponible ou muet, la PR le dit | Validé |
| Relecture appuyée sur l’ANSSI | Avec la base sécurité, le relecteur joint les recommandations proches du code et cite le guide | Validé |
| Contrôle des documents | Runner Forgejo Actions : style Markdown, sections du modèle, schémas Mermaid | Validé |
| Tests des projets de code | Dépôt `modele-projet` : pytest, npm ou `make test` à chaque pull request sur le runner `hibou-ci` ; le relecteur commence son avis par le résultat et la cause probable d’un échec | Validé (test en échec signalé par le relecteur, 19 s) |
| Relecture en ligne | Résumé, puis commentaires sur les lignes concernées avec leur gravité ; un push pendant une relecture est relu ensuite | Validé |
| Sécurité dans la CI | Job `securite` hors ligne : `gitleaks` (secrets, masqués) et `osv-scanner` (failles connues PyPI et npm, base apportée par le bundle, alerte au-delà de 60 jours) | Validé (faux jeton, Jinja2 2.10 : 6 failles) |
| Mises à jour de dépendances | Chaque lundi, PR « Mise à jour des dépendances » quand le miroir a une version stable plus récente (`requirements*.txt`, `==`) ; npm pas encore | Validé (requests 2.31.0 → 2.34.2, CI réussie) |
| Fusion humaine | Une approbation requise, push direct sur `main` refusé | Validé |
| Site de documentation | `docs.<domaine>` (MkDocs, charte Hibou), reconstruit à chaque fusion ; tout ce qui est fusionné y apparaît | Validé |
| Base de connaissances à jour | Chaque fusion, et chaque mise à jour de forge, remet « Hibou · Documentation » à l’image de `main` ; les nouveaux outils arrivent par pull request | Validé |
| Paquets | Registres pip, npm et conteneurs de Forgejo, remplis par le miroir : sélection de départ de 55 paquets Python, 31 paquets npm (avec leurs dépendances), 11 images Docker, à adapter dans `miroir.d/` ; republié seulement s’il change | Validé |
| Gabarits lus en direct | `templates/<type>.md` de `hibou-docs` lu à chaque demande (chat, Relire, import), gabarit embarqué en repli | Validé |
| Import en masse | Dépôt `hibou-import` : Word, PowerPoint, PDF texte, draw.io, Markdown → une pull request par document sur le bon gabarit ; original rangé dans `traites/` ou `en-echec/` avec la raison | Validé |
| Questions fréquentes | Chaque lundi, sujets posés au chat par au moins 3 personnes → ticket « Questions fréquentes », sans question brute, nom ni date | Validé (seuil respecté à l’essai ; regroupement à voir avec de vrais utilisateurs) |
| Partage réseau hors ligne | `\\forge.<domaine>\documentation` en lecture seule (compte `lecture`, SMB3) : site consultable sans serveur, recherche comprise, et sources Markdown | Validé (écriture, invité, SMB1 refusés ; site ouvert réseau coupé) |

## 7. Supervision, évaluation, sauvegardes

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Grafana | « Vue d’ensemble » (avec les derniers diagnostics et essais, contrôles à regarder), « LLM en direct » (file, contexte utilisé, tokens/s ; doc en ambre, dev en bleu), « Évaluation » ; connexion par Forgejo | Validé |
| Résumé de la semaine | « Hibou cette semaine » chaque lundi à 8 h dans ntfy (usage, évaluations, sauvegardes, alertes) ; `hibou semaine --afficher` | Validé |
| Alertes | Prometheus, Alertmanager, notifications ntfy (`alertes.<domaine>`, sujet `hibou`, administrateurs), page d’état Uptime Kuma (`etat.<domaine>`) ; machine injoignable, disque, température, SMART, sauvegarde en retard, attente longue, file bloquée, contexte saturé, évaluation | Validé |
| Notifications d’équipe | Sujet ntfy `hibou-pr` : PR à relire, relecture prête ou impossible ; ouvert aux équipes doc et dev | Validé |
| Usage par personne | Tokens lus et générés par personne sur 7 jours, dans « LLM en direct » : pour dimensionner les cartes | Validé |
| Évaluation des modèles | `hibou-eval` chaque dimanche, ou `hibou evaluer doc|dev|tout` : code, rédaction, vision ; doc et dev évalués en parallèle ; scores dans Grafana ; une erreur d’API compte 0 | Validé |
| Sauvegardes | vzdump de forge chaque nuit (7 jours, 4 semaines) et export Forgejo ; une sauvegarde manuelle compte aussi | Validé (restauration essayée : 11 min pour 22 Go, données intactes) |
| Connexion à Proxmox par Forgejo | Domaine OpenID `forgejo`, administrateur Hibou administrateur de Proxmox | Validé (connexion complète) |
| Restaurer forge | `hibou restaurer [forge]` : choix de la sauvegarde, état actuel gardé d’abord, réalignement sur le bundle | Validé (21 min) |
| Essai mensuel de restauration | Premier dimanche du mois : dernière sauvegarde restaurée en VM temporaire réseau coupé, Forgejo, chat et `git fsck` contrôlés, VM détruite ; alertes | Validé (14 min) |
| Sauvegarde hors cluster | `hibou hors-cluster` : Proxmox Backup Server, chiffrée côté client, relue après envoi ; jeton qui n’efface rien | Validé |
| Reconstruire après la perte du cluster | `hibou reconstruire` : nouvelle forge depuis l’instantané hors cluster, données identiques | Validé (41 min) |
| Haute disponibilité de forge | Activée seule si le cluster le permet (quorum, 3 votes, stockage partagé) ; jamais sur les hôtes de doc et dev | À valider (bascule réelle) |
| Qualité des réponses | Avis du chat (pouce levé ou baissé) comptés par modèle et raison, sans contenu ; tableau Grafana, alerte | Validé |
| Consommation électrique | « Hibou · Consommation électrique » : cartes d’office, serveurs entiers par Redfish (compte en lecture seule), énergie 24 h et 30 jours ; jamais de bridage | Validé (cartes) ; serveurs : autotest, à valider sur une vraie carte |
| Usage par équipe | « Hibou · Usage par équipe » : questions, temps de calcul des cartes, documents publiés, pull requests par équipe ; aucun nom, seuil de 3 personnes | Validé (essai) |
| Tableau de l’agent | « Hibou · Agent de code » : tickets confiés (faits, échecs, refus), durée, réussite, dépendances en attente, âge de la base de failles | Validé |
| Journal d’audit | Accès, échecs de connexion, actions d’administration, droits, usage du chat, commandes `hibou` : métadonnées seules, ajout seul, 12 mois ; `hibou audit` | Validé |
| Dossier de conformité | NIS2, 42 mesures ANSSI, RGPD : page vivante mensuelle et PDF daté (`hibou conformite --pdf`) | Validé |
| Annuaire de l’entreprise | `hibou annuaire` : comptes et équipes depuis Active Directory (LDAPS, groupes imbriqués), comptes sortis désactivés | Validé (Samba AD d’essai) |
| Signatures | Bundle et versions signés en ed25519 + ML-DSA-87 (post-quantique) ; `verifier` retient les clés | Validé |
| Inventaire vivant | Fiches de dépôts refaites quand le code change ; ticket « Pages à revoir » avec responsables | Validé |
| Alerte → procédure | Chaque notification porte un lien « Procédure » : page qui déclare l’alerte (`alertes:` dans l’en-tête), sinon rédaction proposée avec Hibou | Validé |

## 8. Ce qui reste à faire

- Valider les paliers de 16 Go et plus sur des cartes de cette taille (prévu sur les serveurs de production : dev 48 Go, doc 24 Go), et le décodage spéculatif. Génération d’images sur une carte de 8 Go ou plus (SDXL) non essayée.
- Valider la supervision d’un nœud supplémentaire (`hibou installer noeud`) sur un vrai cluster.
- Authentification à deux facteurs imposée et rotation automatique des jetons.
- Relecteur : avec les petits modèles (9B), l’avis reste à vérifier ; un conseil peut être faux. Il est consultatif.
