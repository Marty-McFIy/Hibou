# Fonctionnalités de Hibou

Hibou installe, dans un réseau sans Internet, deux IA locales (rédaction et code) et tout ce qu’il faut autour :
dépôts, connexion unique, documentation, supervision, sauvegardes. Un seul script, `hibou`, fait tout.

Cette page suit la version en cours ; la version d’arrivée des points récents est donnée entre parenthèses.

État à l’essai : **Validé** (testé de bout en bout sur la machine d’essai : processeur sans AVX2, une carte de 4 Go
et deux cartes de 8 Go), **À valider** (pas testable sur cette machine : plus de 8 Go sur une carte, génération
d’images), **Prévu** (pas encore fait). Les preuves de chaque point sont dans le [journal des corrections](journal-corrections.md).

## 1. Préparer le bundle (machine connectée)

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Menu unique | Réseau, VM, cartes de chaque serveur, profil de modèles, miroir, administrateur, utilisateurs par ordre de priorité, phrase de passe | Validé |
| Paliers selon la mémoire vidéo | dev et doc : 4, 8, 16, 24, 32, 48, 64, 96 et 128 Go (Qwen3.5, Qwen3.8 27B, Qwen4 35B-A3B, Qwen3.8-Flash-Next). Le palier conseillé suit la mémoire totale (plusieurs cartes s’additionnent) ; anciens bundles convertis d’office | Validé à 4 et 8 Go (une ou deux cartes) ; paliers 16 Go et plus dimensionnés d’après la taille des poids, à valider sur le matériel |
| Choix du modèle de code de dev | Palier à deux modèles (96 Go) : modèle 1, modèle 2 ou les deux (un seul chargé à la fois) ; l’autre n’est ni téléchargé ni servi | Validé par l’autotest (1, 2, les deux) |
| Tout ce qui sert à l’installation | Paquets Ubuntu et Proxmox, image cloud Ubuntu, 13 images Docker figées par empreinte, images construites localement, modèles Hugging Face, pilote NVIDIA figé | Validé |
| Miroir de dépendances | Paquets pip (plusieurs versions de Python, dont toujours celle de l’agent), npm, Maven, NuGet, Cargo, Go, Debian et RPM (0.19.0), dépôts git, images Docker, publiés dans la forge (paquets et images : HibouFactory) ; un paquet manquant lève l’alerte `DependanceManquante` qui le nomme | Validé |
| Versions figées | `versions.lock` : empreinte de chaque image, version d’OpenCode, révision de chaque modèle, modules d’export | Validé |
| Reprise sans tout retélécharger | Second passage : seules les parties changées sont refaites (`HIBOU_PARTIES`, `HIBOU_ACTUALISER`) | Validé (5 min au lieu de plusieurs heures) |
| Modèles téléchargés avec reprise | Téléchargement direct, repris après coupure, empreinte vérifiée ; passage plafonné à 1 h, arrêt seulement après 10 passages sans progrès ; un modèle commun à doc et dev n’est téléchargé qu’une fois | Validé |
| Contrôle d’intégrité | `SHA256SUMS`, `MANIFEST.md`, `hibou verifier` ; vérification rapide : seuls les fichiers dont l’empreinte attendue, la taille ou la date changent sont relus, relecture complète tous les 7 jours | Validé (1 fichier relu sur 1 601 après un déploiement) |
| Bundle différentiel | `hibou differentiel` : seulement ce qui a changé depuis un bundle de référence (son `SHA256SUMS`) ; `hibou appliquer` côté isolé, puis vérification complète | Validé (0.9.14 → 0.10.0 sur un disque de transport réel : 571 Mo au lieu de 143 Go ; 0.10.0 → 0.11.0 répété à l’essai : 4 fichiers, 90 Mo, bundle identique après application) |
| Versions signées | Archive, empreinte et tag signés par la clé de publication ([vérifier une version](signature.md)) | Validé |
| Composants à cocher | Chat, documentation, supervision, notifications, page d’état, tests (CI), relecture, évaluation, résumé de la semaine, page d’accueil, sauvegarde, partage réseau (décoché par défaut) ; socle toujours installé (Forgejo, Caddy, connexion unique, DNS, heure) ; dépendances résolues avec leur raison ; décoché : conteneur, site, nom DNS et minuterie retirés, données gardées ; recoché : remis en place par `mettre-a-jour` | Validé (tout coché, cinq décochés, tout recoché) |
| Modèle des documents exportés | Hibou, Classique, Moderne, Sobre, ou modèle Word et PowerPoint de l’entreprise déposé dans `modeles/entreprise/` ; modifiable sur un bundle existant | Validé (avec un modèle d’entreprise fictif) |
| Secrets chiffrés | `secrets.chiffre` (AES-256, PBKDF2), phrase de passe demandée une fois par installation | Validé |
| Bundle partagé | Une copie de référence sur le stockage du cluster ou un partage NFS (`hibou partage`), prise d’office par tous les hôtes, avec verrou, bascule atomique et version précédente gardée ; `mettre-a-jour <rôle\|tout> <disque>` le met d’abord à jour (0.16.0, 0.22.0, 0.25.0) | Validé |

## 2. Installer (hôtes Proxmox)

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Installation sans question | `hibou installer forge\|doc\|dev\|noeud` : VM créée par cloud-init, bundle copié, tout installé et vérifié | Validé |
| Passthrough des cartes | Cartes confiées à `vfio-pci` sans redémarrer l’hôte, ajoutées à la VM, vérifiées par `nvidia-smi` | Validé (3 cartes) |
| Plusieurs cartes | Le modèle se répartit au prorata de la mémoire sur les cartes du modèle choisi au menu ; une carte différente reste au repos ou sert de carte de recherche ; chaque serveur épinglé à ses cartes par UUID | Validé (2 cartes de 8 Go : 56 tokens/s pour le 9B) |
| Hôte partagé | `HIBOU_RAM_GPU`, `HIBOU_CPU_GPU` : mémoire et fils de la VM GPU | Validé |
| doc et dev sur un même hôte | Mémoire partagée en deux, cartes réparties par rôle (recherche, images, LLM) ; les deux VM tournent ensemble | Validé (carte de 4 Go + 1 carte de 8 Go pour doc, 1 carte de 8 Go pour dev) |
| Mise à jour | `hibou mettre-a-jour <rôle>` : n’apporte que ce qui a changé, garde comptes, secrets, conversations et dépôts ; ne redémarre que les services dont la configuration change ; s’arrête si un service redémarre en boucle ; redémarre seule la VM quand le pilote NVIDIA change ; `mettre-a-jour tout` enchaîne forge, doc et dev d’un même hôte | Validé |
| Filet des mises à jour | Instantané Proxmox `hibou-avant-maj` de la VM au début de chaque mise à jour (disque seul, VM en marche, quelques secondes ; un seul par VM) ; contrôle après coup (conteneurs, service principal) ; `hibou revenir <forge\|doc\|dev>` remet la VM comme avant, après confirmation ; disques en qcow2 sur les stockages en fichiers (NFS, dossier) | Validé (instantané à chaud d’une VM à carte passée en 2 s) |
| Changement de profil | « Changer seulement les cartes et les modèles » : ancien modèle retiré du bundle et de la VM ; chat, OpenCode, relecteur et évaluation rebranchés automatiquement | Validé (4B → 9B → 4B) |
| Pare-feu | Les ports des serveurs GPU ne s’ouvrent qu’à forge (nftables) | Validé |
| Réseau isolé | DNS et heure servis par forge, autorité de certification interne, TLS partout | Validé |
| Supervision des autres nœuds | `hibou installer noeud` | À valider |
| Installation en une commande | `curl -fsSL https://marty-mcfiy.github.io/Hibou/installer.sh \| bash` sur l’hôte Proxmox : dernière version téléchargée, empreinte et signatures vérifiées, puis installation en ligne (0.25.0) | Validé |
| Installation en ligne | `hibou en-ligne` sur un hôte Proxmox connecté : VM de préparation créée d’office, même menu, bundle rapatrié et vérifié, installation ou mise à jour de forge, doc et dev sans disque de transport | Validé |
| doc et dev au choix | Menu « Serveurs d’IA » : les deux, doc seul ou dev seul ; forge s’adapte (chat, OpenCode, relecture, supervision) | Validé (les trois cas) |
| Menu | `hibou` sans argument : actions possibles sur cette machine (mettre à jour, comptes, diagnostic, essai, revenir…) | Validé |
| Diagnostic | `hibou diagnostic` : stockages, quorum, cartes (modèle, mémoire, température), sauvegarde, VM, conteneurs, sites, certificats ; rapport sans secret | Validé (32 contrôles) |
| Rapport de panne | `hibou diagnostic --panne` : diagnostic, image d’essai, cartes, conteneurs et journaux de l’hôte et des VM dans un seul fichier ; secrets, personnes, adresses et noms du site remplacés par des repères | À essayer sur un serveur (essayé avec un Proxmox simulé) |
| Certificats après un long arrêt | Autorité intermédiaire renouvelée au démarrage de forge et à chaque mise à jour (`hibou certificats`) ; la racine installée sur les postes ne change pas | Validé |
| Essai de bout en bout | `hibou essai` : compte temporaire, connexion par Forgejo au chat, à OpenCode et à Grafana, réponses sourcées, fichier joint, export, PR, runner, relecture, notifications, documents bureautiques joints, tests et relecture d’une PR de code, attente annoncée, boutons Publier et Word, « Documenter un dépôt » (depuis Hibou et en direct), agent de code (ticket → PR) ; 26 contrôles en 6 à 8 min ; contrôles des composants absents « SAUTÉ » | Validé |
| Banc automatique | `hibou banc` : mise à jour, diagnostic, essai, essais de chaque version, captures (Brume, Nuit, téléphone) et retour arrière sur un banc déclaré ; un seul compte rendu, nettoyé des noms et adresses ; refus partout ailleurs (0.28.0) | Essayé sur un serveur, retour arrière compris |
| Comptes des personnes | `hibou comptes` : ajouter une personne ou plusieurs d’un coup (fichier ou CSV), changer d’équipes ou de priorité, nouvelle clé personnelle, retirer (connexion bloquée), appliqué à forge, doc et dev, même sur d’autres hôtes, en une minute environ et sans couper le chat | Validé ; application courte à valider (vrais Forgejo et Caddy hors serveur, N825) |
| Tâches planifiées | Automatisations du chat (demande à Hibou à heure fixe) ; un nom qui finit par `[notification]` ou `[ticket équipe/dépôt]` envoie aussi la réponse là ; un échec est signalé | À essayer au banc |
| Départ d’une personne | `hibou comptes depart` et sa fiche : tickets, pages, pull requests, relectures, travail non poussé, dépôts, tâches ; « Confier » à une autre personne | À valider (vrai Forgejo hors serveur, N833) |
| Données d’une personne | `hibou comptes effacer` : après « retirer », efface définitivement ses conversations, fichiers, espace de travail et comptes ; ce qu’elle a partagé reste à l’équipe. `hibou conservation <mois>` : conversations effacées après une durée sans activité, désactivé par défaut | À essayer au banc |
| Comptes créés dans Forgejo | Personne créée dans Forgejo et ajoutée à l’équipe dev : instance OpenCode en 5 min au plus, administrateurs prévenus ; retirée de l’équipe, elle perd son instance ; `hibou comptes` reste la référence (rang, clé, retrait) | Validé (instance en 4 min, retrait en 31 s) |
| Garde-fou des modèles | Ancien modèle gardé à chaque changement (`/srv/models.precedent`) ; recul à l’évaluation (plus de 10 % et plus d’une tâche et demie) : alerte `ModelesEnRecul` ; `hibou revenir-modeles doc\|dev` | Validé (recul provoqué, alerte, retour) |
| Page d’accueil | `accueil.<domaine>` en HTTP et HTTPS : services, certificat de l’autorité interne à installer, notifications | Validé |
| Nouveautés sur l’accueil | Deux ou trois par version, avec une demande prête à essayer dans le chat | À valider (vrai Open WebUI hors serveur, N835) |
| Accueil d’un nouvel arrivant | Page « Pour commencer » tirée de la documentation, proposée les 30 premiers jours | À valider (vrais mkdocs et Caddy hors serveur, N836) |
| Aide aux pannes | Cause probable de chaque alerte, avec la ligne de journal qui l’indique, pour les administrateurs | À valider (vraie panne du chat hors serveur, N837) |
| Copie des données d’une personne | `hibou comptes donnees` : archive lisible, téléchargée par elle seule depuis l’accueil pendant 7 jours | À valider (vrais Open WebUI, Forgejo et Caddy hors serveur, N838) |
| Bilan du mois | Une page en PDF le 1er, dans la page d’administration : usage, disponibilité, électricité, à prévoir ; `hibou bilan --afficher` | À valider (vrai Prometheus et export du chat hors serveur, N839) |
| Avis et idées | Formulaires « Donner un avis » et « Proposer une idée » (dépôt `hibou-avis`), réaction 👍 pour « moi aussi », onglet « Avis » de la page d’administration ; pouces du chat sans copie de la conversation | Validé (deux comptes, 👍, pouce commenté, tri, aucune copie stockée) |
| « Pour toi » | Sur la page d’accueil : tes tickets, tes PR à relire, tes derniers documents ; lu avec tes droits Forgejo, rien de stocké | Validé (essai) |
| Rotation des secrets | `hibou renouveler-secrets` : nouvelles clés d’API, jetons des comptes de service (anciens révoqués), applications de connexion, secret du webhook | Validé (diagnostic et essai complets après coup) |
| Retour automatique | Mise à jour qui échoue au contrôle final : la VM revient seule à l’instantané, compte rendu et notification (0.20.0) | Validé (échec provoqué) |
| Second disque de forge | `hibou disque-paquets <stockage> <Go>` : paquets et copies de forge sur un stockage plus vaste (0.16.0) | Validé |
| Modèles candidats | Livrés à côté des modèles en place (8, 16, 24, 96, 128 Go, images) ; `hibou comparer-modeles` les mesure et ne les adopte que sans perte (0.27.0) | Simulé, à valider sur le matériel |
| Options de vitesse | MTP et mode `tensor` essayés à l’installation, gardés s’ils font gagner 5 % sans rien perdre (0.27.0) | Simulé, à valider sur le matériel |
| Mesure des performances | `hibou bench` : lecture, génération, contexte, mémoire, renfort, recherche ; ticket et courbes Grafana (0.22.0) | Validé |
| Redémarrage complet | Hôte redémarré : VM, certificats, serveurs de modèles et cartes reviennent seuls dans le bon ordre | Validé |

## 3. Serveurs de modèles (doc et dev)

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| llama.cpp + llama-swap | Modèles chargés à la demande, contexte réel déclaré, cache KV en q8_0, une requête à la fois par modèle ; réponse plafonnée à un quart du contexte (32k au plus) pour qu’une boucle ne bloque pas le serveur | Validé |
| File de priorité | Chaque utilisateur a sa clé ; quand une place se libère, le mieux classé passe. Rien n’est interrompu. Le chat annonce l’attente quand d’autres demandes passent avant | Validé (un compte prioritaire passe avant l’autre ; annonce vue par l’essai) |
| API compatible OpenAI | `https://llm-doc.<domaine>/v1`, `https://llm-dev.<domaine>/v1`, clé par utilisateur | Validé |
| Vision | Lecture de captures et de schémas (projecteur multimodal) | Validé (4/4 à l’évaluation) |
| Renfort de doc par dev | Les demandes « Hibou » vont sur les cartes de dev quand personne ne code ; Hibou · Code reste prioritaire, une réponse en cours se termine, une image reste sur doc ; `HIBOU_RENFORT=0` le coupe (0.22.0) | Validé (dev libre puis occupé) |
| Repli du contexte | Contexte prévu trop grand pour la carte : ramené seul au palier inférieur au lieu de ne pas démarrer (0.22.0) | Validé (1 024k forcé sur 8 Go, ramené à 64k) |
| Embeddings | Qwen3-Embedding, pour la recherche dans la documentation : sur la carte de recherche s’il y en a une, sinon sur le processeur | Validé |
| Autocomplétion de code | Modèle FIM dédié (0.5B à 7B selon le profil), pour les éditeurs ; sur la carte dès 8 Go, sur le processeur au profil 4 Go. De 32 à 96 Go : 7B, contrôlé en mémoire et en vitesse sur la vraie carte à chaque installation, retour seul au 3B sinon (0.25.0) | Validé à 4 et 8 Go ; paliers de 32 à 96 Go à valider sur le matériel |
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
| Cinq gabarits Hibou | Procédure, fiche technique, guide utilisateur, architecture, décision : joints d’office à la demande de rédaction, ou par l’outil `gabarits` | Validé |
| Gabarit fourni dans la demande | Un gabarit collé dans la demande (titres Markdown) est appliqué tel quel : document rédigé tout de suite, mêmes titres, « À compléter : » pour ce qui manque (filtre `gabarit_auto`, 0.11.1) | Validé (3 sur 3) |
| Publication dans Forgejo | Bouton « Publier » sous chaque réponse, ou outil `publier_forgejo` : le document validé part dans `hibou-docs`, sur une branche au nom de la personne, par une pull request ; document déjà publié : nouvelle version | Validé |
| Boutons d’export | Sous chaque réponse : PDF, Word, PowerPoint (une diapositive par titre), Excel (un onglet par tableau), attachés à la réponse ; Word et PowerPoint au modèle choisi (styles et champs titre, référence, version, auteur, date), PDF à la charte ; l’outil `exporter_document` reste proposé au modèle | Validé (PDF et Word à chaque essai ; 4 styles et un modèle d’entreprise rendus) |
| Créations | Panneau à côté de la conversation : pages web, images SVG, schémas et tableaux écrits par Hibou, un onglet chacun ; exports PNG, SVG, HTML et tableur (CSV), plein écran ; pages isolées, sans ressource extérieure (0.28.0) | Essayé sur un serveur avec les vrais modèles |
| Souvenirs utiles | « Souviens-toi que … », « Oublie que … » ; seuls les souvenirs qui concernent la question sont joints (500 jetons au plus), rien dans une conversation partagée ; liste et interrupteur : Réglages, Personnalisation, Mémoire | Essayé sur un serveur avec les vrais modèles |
| Recherche approfondie | Bouton sous la réponse : 2 à 4 sous-questions cherchées dans la documentation, le matériel et la forge, avec les droits de la personne ; rapport et sources ajoutés sous la réponse | Essayé sur un serveur avec les vrais modèles |
| Charte de l’entreprise | Couleurs, polices et logo appliqués aux exports : charte par défaut d’office, charte jointe au chat lue, bouton « Garder la charte » (dépôt `hibou-chartes`) (0.16.0, 0.22.0) | Validé (charte d’essai en PDF et en Word) |
| Schémas dans les exports | Schémas Mermaid rendus en images dans Word, PDF et PowerPoint (0.16.0) | Validé |
| Commandes rapides | `/procedure`, `/fiche-technique`, `/guide`, `/architecture`, `/decision`, `/compte-rendu`, `/schema`, `/resume`, `/corriger`, `/traduire` ; `/ticket`, `/en-procedure`, `/anonymiser`, `/remplir`, `/presentation`, `/fiche-revision`, `/quiz`, `/resume-audio` (0.35.0) | Validé, sauf les huit dernières |
| Conversation en ticket | « Fais-en un ticket dans <dépôt> » ou `/ticket` : ticket écrit par Hibou, lien vers le formulaire de la forge déjà rempli ; la personne le crée avec son compte (0.35.0) | À valider |
| Conversation en procédure | `/en-procedure` : étapes qui ont marché, au gabarit, `reutilisable: oui`, puis bouton « Publier » (0.35.0) | À valider |
| Calculs sur un tableau | Tableur ou CSV joint : totaux, comptages et graphiques faits en Python sur toutes les lignes, dans le navigateur ; colonnes et premières lignes données au modèle (filtre `calculs`, 0.35.0) | À valider |
| Anonymiser un document | « Anonymise ce document » : noms, courriels, téléphones, adresses, numéros et secrets remplacés dans Word, Excel, PowerPoint ou un texte, mise en page gardée ; table de correspondance dans la conversation, « Remets les vrais noms : … » au retour (filtre `documents`, 0.35.0) | À valider |
| Remplir un modèle | « Remplis ce modèle » : champs, pointillés, cases et cellules vides d’un Word ou d’un Excel joint, mise en page et formules gardées ; ce qui manque est listé (filtre `documents`, 0.35.0) | À valider |
| Dictée | Micro de la barre de saisie : voix transcrite en français sur le processeur de forge, par Whisper « small » livré dans le bundle (0.35.0) | À valider |
| Présentation, fiche de révision, quiz | Tirés des documents joints ou de la documentation : PowerPoint au modèle avec notes du présentateur ; fiche d’une page ; questions à cocher, corrigées et expliquées dans le panneau Créations (0.35.0) | À valider |
| Résumé audio | « Fais un résumé audio » : texte de deux minutes, lu par une voix française livrée dans le bundle, sur le processeur de forge ; lecteur et fichier dans la réponse (0.35.0) | À valider |
| Procédures réutilisables | `/` puis le titre : la procédure relue de `hibou-docs` (`reutilisable: oui`) est jointe entière à la question ; pages réservées pour leur équipe seulement (0.28.0) | Essayé sur un serveur avec les vrais modèles |
| Recherche relancée | Réponse qui annonce une recherche sans la lancer : demande renvoyée d’office avec l’outil exigé | À valider (essayé avec un modèle simulé) |
| Documentation interne | Hibou répond à partir de la documentation fusionnée (base « Hibou · Documentation »), avec ses sources | Validé |
| Compression du contexte | Une conversation trop longue est résumée automatiquement au lieu d’échouer ; les derniers messages restent intacts. Bouton « Compression du contexte » dans le menu « + » (actif par défaut) et réglage personnel « Ne jamais compresser » | Validé |
| Serveur arrêté | doc ou dev arrêté (maintenance) : le chat l’indique clairement au lieu d’une erreur de connexion | Validé |
| Tâches de fond sur doc | Titres, étiquettes et questions de suivi générés par le modèle de doc, titres en français : l’agent de dev n’attend plus derrière eux | Validé |
| doc et dev séparés | Modèles de dev préfixés `dev.` dans le chat ; un même nom sur les deux serveurs n’est plus mélangé | Validé |
| Base « Hibou · Sécurité » (option) | Sources au choix récupérées à la préparation : ANSSI, CERT-FR, CNIL, textes européens (RGPD, NIS 2, IA, CRA), ENISA, NIST, OWASP, Cybermalveillance (environ 450 documents), plus tes textes de référence (PDF ou Markdown) ; réponses qui citent le guide utilisé | Validé (indexation en tâche de fond, PDF chargés par leur texte) |
| Import d’un document | Un Word ou un PDF joint à Hibou, repris fidèlement dans le gabarit le plus proche, puis proposé par PR | Validé |
| Documents joints | Texte, Markdown, CSV, JSON, code, HTML, Word, Excel, PowerPoint, PDF, PDF scannés (OCR), archives .zip : texte extrait et donné au modèle ; toute extension acceptée, binaire inconnu écarté et signalé ; images par la vision | Validé |
| Icônes vectorielles | Outil « Créer une icône » : image de la carte d’images détourée, ramenée aux couleurs de la charte, rendue en SVG ; la meilleure de plusieurs propositions | Validé (carte de 4 Go, ~45 s par icône ; un sujet composé peut sortir en plusieurs exemplaires) |
| Documenter un dépôt | « Documente le dépôt X » à l’assistant Hibou (pas de modèle à part) : nom d’un dépôt → code lu dans Forgejo, fiche technique et architecture rédigées avec les gabarits de `hibou-docs`, une pull request | Validé (2 documents en 52 s) |
| Mise à jour d’un document publié | Lire un document de la documentation et en proposer une nouvelle version par pull request | Validé (outil installé) |
| Espace personnel | Conversations et fichiers propres à chaque compte : personne ne voit ceux des autres ; une base de connaissances à soi, interrogée avec « # » (0.19.0) | Validé |
| Dossiers préparés et partagés | Procédures, Dépannage et Comptes rendus, avec leur consigne ; partage avec une de ses équipes seulement, documents soumis aux droits de chacun (0.27.0) | Essayé avec le vrai chat, hors serveur |
| Chat et code dans une page | `accueil.<domaine>/espace/` : deux onglets, une seule connexion (0.18.0) | Validé |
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
| OpenCode 2 | `@opencode/cli` 2.6.7 sur le serveur et les postes, conversations de l’ancien reprises, un mot de passe par instance (N620 à N624, 0.35.0) | À valider (essayé hors banc, scripts Windows compris) |
| Hors ligne | pip et npm passent par HibouFactory, pytest fourni, consignes adaptées | Validé |
| Procédures de l’équipe | `/procedure-…` dans la page web et sur les postes, reprises de `hibou-docs` (0.28.0) | Essayé sur un serveur avec les vrais modèles |
| Nouveau projet en une commande | `forgejo-nouveau-depot` crée le dépôt, protège `main`, le clone, pose un `.gitignore` | Validé |
| Pull request en une commande | `forgejo-pr` pousse la branche `agent/<sujet>` et ouvre la PR, « Demandé par @<personne> » | Validé |
| Tickets | `forgejo-tickets` liste les tickets ouverts du projet ; « Closes #n » dans la PR les ferme à la fusion | Validé |
| Tickets liés d’office | Branche `agent/<numéro>-<sujet>` ou « #numéro » dans un commit : `forgejo-pr` ajoute « Closes #numéro » si le ticket est ouvert | Validé |
| Pièces jointes dans OpenCode | Texte et code joints au message ; images si le modèle a la vision ; PDF non lus (passer par le chat) | Validé |
| Fournisseur unique | OpenCode ne propose que les modèles de Hibou (« OpenCode Zen », hébergé sur Internet, retiré) ; recherche sur le web refusée | Validé |
| Jamais de PR vide | `forgejo-pr` refuse s’il reste des modifications non commitées ou si la branche n’a aucun commit | Validé |
| Garde-fous | `main` protégée partout, pas de création de dépôt par push, refus d’office : `sudo`, `apt`, `rm -rf .git`, affichage des secrets… | Validé |
| Ticket confié par étiquette | Étiquette `hibou` sur un ticket : l’agent ouvre la PR liée, ticket `hibou-fait` (lien, durée) ou `hibou-echec` (raison) ; équipe `dev` seulement | Validé (PR en 53 s) |
| Plan avant le code | Étiquette `hibou-plan` : plan écrit dans le ticket, sans toucher au code ; corrigé en commentaire, puis suivi avec l’étiquette `hibou` (N801) | À valider (essayé sur une vraie forge, hors banc) |
| Réponse aux relectures | Remarques de l’équipe dev corrigées sur la même branche, réponse dans chaque fil ; d’office pour les PR nées d’un ticket, sinon avec l’étiquette `hibou` sur la PR (N803) | À valider (essayé sur une vraie forge, hors banc) |
| Recherche dans tous les dépôts | `forgejo-chercher <mots>` : code, documentation et tickets de tous les projets ; `--lire <projet>/<chemin>` montre un fichier sans cloner (N802) ; les fonctions proches sont jointes au ticket confié à l’agent (N968) | À valider (essayé sur une vraie forge, hors banc) |
| Pages web regardées | `hibou-capture` : page ouverte à 1280 et 390 pixels, messages de la console, ressources d’Internet signalées ; images jointes à la PR (N805) | À valider (essayé sur une vraie forge, hors banc) |
| Failles corrigées la nuit | Trivy et Semgrep sur la branche principale ; un ticket et une PR par projet et par semaine au plus, dépendances selon le miroir, secrets exclus (à changer par une personne) (N806) | À valider (essayé avec les vrais outils d’analyse, hors banc) |
| Tests manquants, la nuit | Tests du fichier le plus modifié qu’aucun test ne cite ; la PR signale tout fichier changé hors des tests (N807) | À valider (essayé sur une vraie forge, hors banc) |
| Lenteurs et ménage, la nuit | Page qui dépasse une seconde ; bloc répété, fonction trop longue ou jamais citée ; un ticket et une PR de chaque sorte par projet et par semaine au plus, rien à ranger sans tests. Note de A à E dans Grafana (N821, N822) | À valider (essayé sur une vraie forge avec un modèle simulé, hors banc) |
| Bug reproduit d’abord | Ticket qui décrit un défaut : test qui échoue sur `main` et passe avec la correction, rejoué par `hibou-reproduire` et non cru sur parole (N810) | À valider (essayé sur une vraie forge avec un modèle simulé, hors banc) |
| Gros ticket découpé | Étiquette `hibou-decoupe` : deux à huit petits tickets ; `hibou` les traite dans l’ordre, un par fusion (N813) | À valider (essayé sur une vraie forge avec un modèle simulé, hors banc) |
| Solutions comparées | Étiquette `hibou-solutions` : trois solutions l’une après l’autre, départagées par leurs tests et ceux des autres, une seule PR (N817) | À valider (essayé sur une vraie forge avec un modèle simulé, hors banc) |
| Application lancée et filmée | `hibou-app` (lancement, journal, durées, mémoire), `hibou-parcours` (film joint à la PR), `hibou-mesurer` (durée des pages) (N819 à N821) | À valider (essayé sur une vraie forge avec un modèle simulé, hors banc) |
| Vraie base pour les tests | `.hibou/base` : PostgreSQL ou MariaDB neuve à chaque passage de `hibou-tests`, dans le même conteneur, sans port ouvert au réseau (N815) | À valider (essayé hors banc) |
| Agents spécialisés | Agent seul, sous-agents d’OpenCode ou vérificateur en plus : `hibou evaluer agents` les compare (réussite, durée, jetons), `HIBOU_AGENTS` choisit ; celui d’OpenCode par défaut (N808) | À mesurer au banc |
| Règles retenues | Une remarque valable pour tout le dépôt est proposée dans `AGENTS.md`, par une PR unique à relire (N804) | À valider (essayé sur une vraie forge, hors banc) |
| Agent qui demande et se corrige | Ticket flou : questions posées dans le ticket (`hibou-questions`), reprise avec les réponses ; CI rouge : correction sur la même branche avant la relecture ; PR approuvée : fusionnée seule (0.16.0, 0.18.0) | Validé |
| Modèles de projet | `modele-python`, `modele-node`, `modele-go`, `modele-java`, `modele-java-gradle`, `modele-dotnet`, `modele-rust` : squelette, test qui passe et CI hors ligne (0.18.0 à 0.22.0) | Validé |
| Mode « auto » | `Maj + Tab` dans le terminal, menu sous le champ dans la page web : plus de questions, refus de sécurité gardés (0.25.0, touche changée en 0.35.0) | Validé |
| Poste de travail | Dépôt `poste-opencode` ou une commande (Windows, Linux) : OpenCode, ouvert par `hibou` (N824, 0.35.0, à valider), et à part VSCodium avec Continue (chat et complétion) ; clé et certificat vérifiés, sans Internet (0.16.0 à 0.24.0) | Validé (Linux, et OpenCode sous Windows) |
| `/remote` | Piloter depuis le navigateur la session ouverte sur le poste, en direct, connexion sortante seule ; `/remote copier` reprend la conversation sur le serveur quand le poste est éteint (0.18.0, 0.25.0) | Validé |
| Compaction automatique | OpenCode résume la session quand elle approche de la limite du modèle | Validé |

## 6. Forgejo, relecture et documentation

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Organisation prête | Équipes `dev`, `doc`, `relecture` ; comptes des utilisateurs et des agents ; dépôts `hibou-infra`, `hibou-docs`, `hibou-eval` amorcés et protégés | Validé |
| Logos de la forge | Un logo devant le nom de chaque équipe et un par organisation ; un logo choisi à la main reste (N795, N796, à valider) | À valider |
| Relecteur automatique | Chaque pull request reçoit un avis consultatif du LLM de dev, raisonnement coupé pour qu’il rende toujours un avis ; s’il est indisponible ou muet, la PR le dit | Validé |
| Relecture appuyée sur l’ANSSI | Avec la base sécurité, le relecteur joint les recommandations proches du code et cite le guide | Validé |
| Contrôle des documents | Runner Forgejo Actions : style Markdown, sections du modèle, schémas Mermaid | Validé |
| Tests des projets de code | Dépôt `modele-projet` : pytest, npm ou `make test` à chaque pull request sur le runner `hibou-ci` ; le relecteur commence son avis par le résultat et la cause probable d’un échec | Validé (test en échec signalé par le relecteur, 19 s) |
| Relecture en ligne | Résumé, puis commentaires sur les lignes concernées avec leur gravité ; un push pendant une relecture est relu ensuite | Validé |
| Sécurité dans la CI | Job `securite` hors ligne : `gitleaks` (secrets, masqués), `osv-scanner` (dépendances), Trivy (failles, Dockerfile, compose, IaC) et Semgrep (code à risque) ; bases apportées par le bundle, alerte au-delà de 60 jours | Validé (dépôt piégé) |
| Fiche technique du dépôt | Dans le wiki, réécrite à chaque fusion : langages, dépendances, commandes, arborescence, analyses (0.17.0) | Validé |
| Remarques contrôlées | Chaque remarque est vérifiée sur le fichier entier avant publication ; démentie par le code, elle est écartée et notée au journal | À valider (essayé avec un petit modèle, N800) |
| Niveau de risque et relecteurs spécialisés | « Risque faible, moyen ou élevé » d’après les fichiers touchés, sans modèle ; sécurité, données, infrastructure, performances ou interface, deux au plus (N818) | À valider (essayé sur une vraie forge avec un modèle simulé, hors banc) |
| Aperçu avant la fusion | `https://<projet>-<numéro>.apercu.<domaine>` : l’application de la branche, équipe dev seulement, réseau sans sortie, refaite à chaque envoi ; pages plus lentes que sur `main` signalées (N816, N821) | À valider (essayé avec la vraie connexion unique, hors banc) |
| Retour arrière d’une fusion | `main` cassée : tests rejoués avant et après la fusion, PR d’annulation avec la cause probable ; jamais d’écriture directe (N811) | À valider (essayé sur une vraie forge avec un modèle simulé, hors banc) |
| Notes de version | Étiquette `v…` sur un projet : page de version rédigée d’après les PR fusionnées, numéros contrôlés, texte déjà écrit jamais remplacé (N812) | À valider (essayé sur une vraie forge avec un modèle simulé, hors banc) |
| Règles de relecture | `REGLES-RELECTURE.md` du dépôt appliqué par le relecteur ; une remarque refusée n’est pas reproposée (0.17.0) | Validé |
| Mises à jour de dépendances | Chaque lundi, PR « Mise à jour des dépendances » quand le miroir a une version stable plus récente (`requirements*.txt`, `==` ; `package.json` et son verrou, N814) | Validé pour Python (requests 2.31.0 → 2.34.2, CI réussie) ; npm à valider (essayé sur une vraie forge, hors banc) |
| Fusion humaine | Une approbation requise, push direct sur `main` refusé | Validé |
| Site de documentation | `docs.<domaine>` (MkDocs, charte Hibou), reconstruit à chaque fusion ; tout ce qui est fusionné y apparaît | Validé |
| Base de connaissances à jour | Chaque fusion, et chaque mise à jour de forge, remet « Hibou · Documentation » à l’image de `main` ; les nouveaux outils arrivent par pull request | Validé |
| HibouFactory | Dépôt de paquets de la forge (pip, npm, conteneurs…), nommé ainsi dans la forge et sur l’accueil (N793, à valider), rempli par le miroir : sélection de départ de 64 paquets Python, 38 paquets npm (avec leurs dépendances), 11 images Docker, à adapter dans `miroir.d/` ; republié seulement s’il change | Validé |
| Gabarits lus en direct | `templates/<type>.md` de `hibou-docs` lu à chaque demande (chat, Relire, import), gabarit embarqué en repli | Validé |
| Import en masse | Dépôt `hibou-import` : archive .zip dépliée, Word, PowerPoint, PDF (scannés compris, 0.34.0), draw.io, Markdown → une pull request par document sur le bon gabarit ; original rangé dans `traites/` ou `en-echec/` avec la raison | Validé |
| Questions fréquentes | Chaque lundi, sujets posés au chat par au moins 3 personnes → ticket « Questions fréquentes », sans question brute, nom ni date | Validé (seuil respecté à l’essai ; regroupement à voir avec de vrais utilisateurs) |
| Qualité des réponses | Sujets sans page, questions sans réponse et leur évolution, dans Grafana et dans le même ticket ; seuil de 3 personnes (0.27.0) | Essayé avec le vrai chat, hors serveur |
| Pages réservées à une équipe | Un dépôt par équipe, `hibou-equipes/<équipe>` : écrites, relues et lues par elle ; même site, même chat, pour elle seulement (0.19.0, dépôts en 0.35.0) | À valider (dépôts essayés avec une vraie Forgejo) |
| Âge des pages | Douze mois par défaut, `.revue-mois` par dossier ou `revue-mois:` par page, alerte `PagesARevoir` (0.19.0) | Validé |
| Documentation du matériel | Dépôt `materiel` : documents rangés par constructeur et modèle, doublons écartés, doutes dans `a-verifier/`, base « Hibou · Matériel » dans le chat (0.24.0) | Validé (photos de plaque non essayées) |
| Fiches des grands équipementiers | 4 716 modèles de 35 marques livrés d’avance (bibliothèque publique de NetBox, CC0) : fiche jointe quand la question cite un modèle, pages dans `fiches-livrees/` du dépôt `materiel` (0.35.0) | Essayé avec le vrai chat et la vraie Forgejo, hors serveur |
| Partage réseau hors ligne | `\\forge.<domaine>\documentation` en lecture seule (compte `lecture`, SMB3 chiffré) : site consultable sans serveur, recherche comprise, et sources Markdown | Validé (écriture, invité, SMB1 refusés ; site ouvert réseau coupé) |

## 7. Administration et Hibou · Infra

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Page d’administration | `accueil.<domaine>/admin/` (administrateurs) : personnes et clés, serveurs, Infra, maintenance, mises à jour programmées, diagnostic, essai, secrets. L’hôte vient chercher des demandes signées, dans une liste fermée ; `hibou admin-web activer` (0.20.0, 0.25.0) | Validé |
| Rapport du matin | Hibou · Infra lit la nuit le cluster, les alertes, l’annuaire et les équipements déclarés (SSH, SNMP, API), garde leurs configurations et signale les écarts ; `hibou nuit activer` (0.21.0) | Validé |
| Actions sûres | Faites seul, une par une sur autorisation, au journal d’audit (0.22.0) | Validé |
| Changements réseau préparés | Un ticket « à préparer » devient des actions typées (VLAN, description, port, activation), avec différence et retour arrière, validées le matin en un clic (0.24.0) | Validé (syntaxe IOS, en SSH) |
| Guidé par ta documentation | Avant de préparer, Hibou · Infra lit `hibou-docs`, `materiel` et les dépôts choisis (`hibou nuit docs`), et cite les pages ; une page n’ajoute aucun droit (0.27.0) | Essayé en simulation |
| Autres familles d’équipements | SSH autre que IOS, ou API : famille et action écrites d’après la documentation, relues une fois en pull request (0.27.0) | Essayé en simulation |
| Parc matériel | Modèle, série et version relevés la nuit, cherchables dans le chat ; vulnérabilités connues d’après la base du NIST embarquée (0.27.0) | Essayé en simulation, avec la vraie base |
| Carte du réseau | Équipements, câbles et appareils branchés, relevés la nuit en lecture seule (LLDP, CDP, ARP, table MAC) ; schéma dans `RESEAU.md` ; appareils muets cherchés sur les seules plages permises par `hibou nuit balayage` (0.35.0) | Essayé en simulation, avec de vrais `lldpd` et `snmpd` |
| Réseau dans le chat | Où est branché un appareil, ce qu’une coupure toucherait, adresses libres ; pour les seuls administrateurs (0.35.0) | Essayé en simulation |
| Appareil inconnu | Signalé le matin avec son port, ou dans l’heure avec `hibou nuit surveiller oui` (0.35.0) | Essayé en simulation |
| À corriger et à prévoir | Réglages dangereux avec leur correction, ports oubliés, saturation à venir, configuration prête pour un switch de remplacement (0.35.0) | Essayé en simulation |
| Changement en plusieurs étapes | De 2 à 12 actions de la liste fermée, une seule validation, tout annulé si une étape échoue (0.35.0) | Essayé en simulation |
| Sauvegarde et restauration | Un bouton dans la page d’administration, état actuel gardé d’abord (0.27.0) | Essayé en simulation |
| Secrets renouvelés seuls | Tous les 30, 90 ou 180 jours, la nuit, clés personnelles gardées ; coupé au départ (0.27.0) | Essayé en simulation |
| Autonomie par action | Par action et par équipement : « seul » ou « attendre » ; au départ tout attend ; contrôle après coup, retour arrière automatique, arrêt d’urgence, `hibou nuit revoquer` (0.25.0) | Validé |

## 8. Supervision, évaluation, sauvegardes

| Fonctionnalité | Détail | État |
| --- | --- | --- |
| Grafana | « Vue d’ensemble » (avec les derniers diagnostics et essais, contrôles à regarder), « LLM en direct » (file, contexte utilisé, tokens/s ; doc en ambre, dev en bleu), « Évaluation des modèles », « Dev » (durée des CI, PR en attente, failles par dépôt), et ceux décrits plus bas ; connexion par Forgejo | Validé |
| Résumé de la semaine | « Hibou cette semaine » chaque lundi à 8 h dans ntfy (usage, évaluations, sauvegardes, alertes) ; `hibou semaine --afficher` | Validé |
| Alertes | Prometheus, Alertmanager, notifications ntfy (`alertes.<domaine>`, sujet `hibou`, administrateurs) ; machine injoignable, disque, température, SMART, sauvegarde en retard, attente longue, file bloquée, contexte saturé, évaluation | Validé |
| Alerte de service arrêté | Le chat, la forge, l’agent de chaque personne et la documentation appelés chaque minute depuis forge ; alerte après 5 minutes sans réponse, frise « Services de forge » dans Grafana | À valider (essayé hors banc, N590) |
| Alerte de secours | doc et dev surveillent forge et préviennent eux-mêmes (ntfy, port 8880) si elle tombe ou si ses alertes ne partent plus | À valider (essayé avec le vrai ntfy, hors serveur, N830) |
| Notifications d’équipe | Sujet ntfy `hibou-pr` : PR à relire, relecture prête ou impossible ; ouvert aux équipes doc et dev | Validé |
| Usage par personne | Tokens lus et générés par personne sur 7 jours, dans « LLM en direct » : pour dimensionner les cartes | Validé |
| Évaluation des modèles | `hibou-eval` chaque dimanche, ou `hibou evaluer doc\|dev\|tout` : code, rédaction, vision ; doc et dev évalués en parallèle ; scores dans Grafana ; une erreur d’API compte 0 | Validé |
| Sauvegardes | vzdump de forge chaque nuit (7 jours, 4 semaines) et export Forgejo ; une sauvegarde manuelle compte aussi | Validé (restauration essayée : 11 min pour 22 Go, données intactes) |
| Connexion à Proxmox par Forgejo | Domaine OpenID `forgejo`, administrateur Hibou administrateur de Proxmox | Validé (connexion complète) |
| Restaurer forge | `hibou restaurer [forge]` : choix de la sauvegarde, état actuel gardé d’abord, réalignement sur le bundle | Validé (21 min) |
| Essai mensuel de restauration | Premier dimanche du mois : dernière sauvegarde restaurée en VM temporaire réseau coupé, Forgejo, chat et `git fsck` contrôlés, VM détruite ; alertes | Validé (14 min) |
| Contenu des sauvegardes prouvé | Essais mensuels (VM et hors cluster) : bases vérifiées, comptes, dépôts, tickets, conversations et fichiers comptés et comparés à la forge en service ; arrêt avant de remplir le stockage ; alerte si aucun essai n’a eu lieu ; bouton dans la page d’administration | À essayer sur un serveur (essayé avec un Proxmox simulé et une vraie base Forgejo) |
| Sauvegarde hors cluster | `hibou hors-cluster` : Proxmox Backup Server, chiffrée côté client, relue après envoi ; jeton qui n’efface rien | Validé |
| Essai de reprise hors cluster | Chaque mois, ou `hibou essai-reprise` : la sauvegarde hors cluster est rouverte et contrôlée, résultat au dossier de conformité (0.20.0) | Validé (38 s) |
| « À activer » | Vue d’ensemble de la page d’administration : protections encore coupées, risque, commande ou onglet | À valider (données simulées, N832) |
| Fiche de secours | `hibou fiche-secours` : deux pages à imprimer (serveurs, ordre de redémarrage, commande selon la panne, cases à remplir à la main), sans secret | À valider (PDF réel fait hors serveur, N831) |
| Reconstruire après la perte du cluster | `hibou reconstruire` : nouvelle forge depuis l’instantané hors cluster, données identiques | Validé (41 min) |
| Haute disponibilité de forge | Activée seule si le cluster le permet (quorum, 3 votes, stockage partagé) ; jamais sur les hôtes de doc et dev | À valider (bascule réelle) |
| Qualité des réponses | Avis du chat (pouce levé ou baissé) comptés par modèle et raison, sans contenu ; tableau Grafana, alerte | Validé |
| Consommation électrique | « Hibou · Consommation électrique » : cartes d’office, serveurs entiers par Redfish (compte en lecture seule), énergie 24 h et 30 jours ; jamais de bridage | Validé (cartes) ; serveurs : autotest, à valider sur une vraie carte |
| Usage par équipe | « Hibou · Usage par équipe » : questions, temps de calcul des cartes, documents publiés, pull requests par équipe ; aucun nom, seuil de 3 personnes | Validé (essai) |
| Tableau de l’agent | « Hibou · Agent de code » : tickets confiés (faits, échecs, refus), durée, réussite, dépendances en attente, âge de la base de failles | Validé |
| Journal d’audit | Accès, échecs de connexion, actions d’administration, droits, usage du chat, commandes `hibou` : métadonnées seules, ajout seul, 12 mois ; `hibou audit` | Validé |
| Dossier de conformité | NIS2, 42 mesures ANSSI, RGPD, règlement européen sur l’IA (N834) : page vivante mensuelle et PDF daté (`hibou conformite --pdf`) | Validé |
| Charte d’usage de l’IA | Une page à compléter, proposée avec le dossier de conformité ; articles 4 et 50 du règlement européen | À valider (vrai Forgejo hors serveur, N834) |
| Annuaire de l’entreprise | `hibou annuaire` : comptes et équipes depuis Active Directory (LDAPS, groupes imbriqués), comptes sortis désactivés | Validé (Samba AD d’essai) |
| Signatures | Bundle et versions signés en ed25519 + ML-DSA-87 (post-quantique) ; `verifier` retient les clés | Validé |
| Inventaire vivant | Fiches de dépôts refaites quand le code change ; ticket « Pages à revoir » avec responsables | Validé |
| Alerte → procédure | Chaque notification porte un lien « Procédure » : page qui déclare l’alerte (`alertes:` dans l’en-tête), sinon rédaction proposée avec Hibou | Validé |

## 9. Ce qui reste à faire

- Valider les paliers de 16 Go et plus sur des cartes de cette taille. Génération d’images sur une carte de 8 Go ou plus (SDXL) non essayée.
- Valider la supervision d’un nœud supplémentaire (`hibou installer noeud`) sur un vrai cluster.
- Rotation automatique des jetons.
- Relecteur : avec les petits modèles (9B), l’avis reste à vérifier ; un conseil peut être faux. Il est consultatif.
