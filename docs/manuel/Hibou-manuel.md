---
title: "Manuel Hibou"
subtitle: "Installation, utilisation et exploitation"
version: "0.25.0"
date: "25/12/2026"
---

# 1. Vue d’ensemble

## À qui s’adresse ce manuel

Tu dois installer **Hibou**, le faire vivre ou t’en servir. Hibou installe d’un seul script, sur des serveurs
Proxmox d’un réseau **sans Internet**, deux IA locales :

- **l’IA de documentation** (`chat.<domaine>`) : rédacteurs de procédures, fiches, guides, notes d’architecture et de
  décision, réponses sourcées sur la documentation validée et sur une base de sécurité, export Word, PDF, PowerPoint
  et Excel, publication par pull request ;
- **l’IA de développement** (`code.<domaine>`) : un agent de code par développeur, qui crée le dépôt, travaille sur une
  branche, teste et ouvre la pull request ; autocomplétion pour les éditeurs.

Autour : une forge (Forgejo), la relecture automatique de chaque pull request, un site de documentation, une file de
priorité par personne, la connexion unique, la supervision, l’évaluation des modèles et la sauvegarde nocturne.

Aucune connaissance du projet n’est nécessaire. Ce manuel correspond à **Hibou 0.25.0**.

> **Rien ne sort.** Les VM Hibou n’ont pas de passerelle vers Internet. Tout entre par un *bundle* préparé sur une
> machine connectée, vérifié par empreintes, aux versions figées. Les IA proposent, une personne fusionne.

## Les noms utilisés

| Nom | Ce que c’est | Adresse |
| --- | --- | --- |
| **forge** | VM des applications : Forgejo, chat, OpenCode, supervision | `forge.<domaine>` |
| **doc** | VM du LLM de rédaction, avec ses cartes NVIDIA (facultative) | `llm-doc.<domaine>` |
| **dev** | VM du LLM de code, avec ses cartes NVIDIA (facultative) | `llm-dev.<domaine>` |
| **Bundle** | Dossier préparé sur une machine connectée : paquets, images, modèles, miroir, secrets chiffrés | disque de transport |
| **Chat** | Open WebUI aux couleurs de Hibou | `chat.<domaine>` |
| **Agent de code** | OpenCode, une instance par personne de l’équipe dev | `code.<domaine>` |
| **Site de documentation** | Pages validées de `hibou-docs` | `docs.<domaine>` |
| **Supervision** | Grafana : tableaux Hibou | `supervision.<domaine>` |
| **Alertes** | ntfy | `alertes.<domaine>` |
| **Relecteur** | Avis consultatif sur chaque pull request, par le LLM de dev | compte `hibou-relecteur` |
| **File de priorité** | Ordre de passage des requêtes sur chaque serveur d’IA | port 8080 de doc et dev |

## Architecture

![Machine connectée, bundle, puis forge, doc et dev dans le réseau isolé](../images/architecture.svg)

- **forge** tourne sur n’importe quel nœud Proxmox ; c’est le seul point d’entrée (Caddy, TLS par une autorité interne).
  Elle sert aussi le DNS du domaine et l’heure au réseau isolé.
- **doc** et **dev** tournent sur l’hôte de leurs cartes, passées entières à la VM. On peut installer les deux, une
  seule, et les mettre sur le même hôte ou sur deux hôtes.
- Les ports des serveurs d’IA ne répondent qu’à forge.

## Comment lire ce manuel

| Partie | Pour qui | Chapitres |
| --- | --- | --- |
| A. Installation | Administrateur | 2 à 6 |
| B. Utilisation | Toute l’équipe | 7 à 9 |
| C. Exploitation | Administrateur | 10 à 14 |

# Partie A — Installation {.partie}

Les chapitres 2 à 6 décrivent la préparation du bundle et l’installation de forge, doc et dev, puis les contrôles
qui prouvent que tout fonctionne.

# 2. Matériel et prérequis

## Serveurs

| Rôle | Où | Minimum |
| --- | --- | --- |
| `forge` | Un nœud Proxmox (ou un cluster) | 2 cœurs, 12 Go de RAM, 80 Go de disque ; 8 cœurs, 32 Go et 200 Go conseillés |
| `doc` (facultatif) | Hôte avec une ou plusieurs cartes NVIDIA | 4 Go de mémoire vidéo |
| `dev` (facultatif) | Idem, cartes distinctes de celles de doc | 4 Go de mémoire vidéo |

Au moins l’un des deux : `doc` seul (chat, rédaction, documentation), `dev` seul (agent de code, relecture, chat avec
le modèle de code) ou les deux. doc et dev peuvent partager un hôte : la mémoire est alors partagée en deux et chaque
VM ne reçoit que ses cartes.

## Profils de modèles

Le profil suit la mémoire vidéo de chaque serveur ; plusieurs cartes identiques s’additionnent.

| Mémoire vidéo | dev | doc | Mémoire système en plus |
| --- | --- | --- | --- |
| 4 Go | Qwen3.5 4B (32k) + complétion 1.5B sur le processeur | Qwen3.5 4B (8k), vision | — |
| 8 Go | Qwen3.5 9B (64k) + complétion 0.5B (1.5B dès 12 Go) | Qwen3.5 9B (64k) | — |
| 16 Go | Qwen3.8 27B IQ3 (48k) + complétion 0.5B | Qwen3.8 27B IQ3 (32k), vision | — |
| 24 Go | Qwen4 35B-A3B IQ4 (64k) + complétion 0.5B | Qwen4 35B-A3B IQ4 (64k, 256k dès 28 Go de cartes), vision | 12 Go |
| 32 Go | Qwen4 35B-A3B IQ4 (256k) + complétion 7B (3B en repli) | Qwen4 35B-A3B IQ4 (256k), vision | 12 à 16 Go |
| 48 Go | Qwen4 35B-A3B Q6 (256k) + complétion 7B (3B en repli) | Qwen4 35B-A3B Q6 (256k), vision | 22 Go |
| 64 Go | Qwen4 35B-A3B Q8 (256k) + complétion 7B (3B en repli) | Qwen4 35B-A3B Q8 (256k), vision | 22 Go |
| 96 Go | Qwen3.8-Flash-Next Q4 (256k) ou Qwen4 35B-A3B Q8 + complétion 7B (3B en repli) | Qwen3.8-Flash-Next Q4 (256k), vision | 30 Go |
| 128 Go | Qwen3.8-Flash-Next Q4 (512k) + complétion 7B | Qwen3.8-Flash-Next Q4 (512k), vision | 30 Go |

Sur dev, le palier 96 Go propose **deux modèles de code** (« modèle 1 ou modèle 2 »). La préparation du bundle
demande lequel télécharger : le modèle 1 seul, le modèle 2 seul, ou les deux. Avec les deux, un seul est chargé à la fois sur
la carte ; on passe de l’un à l’autre dans OpenCode ou le chat (le changement prend le temps du chargement, quelques dizaines de
secondes). Le choix se change ensuite par « Changer seulement les cartes et les modèles » au menu de `telecharger`, puis
`hibou mettre-a-jour dev`.

**Modèles candidats.** La préparation du bundle propose d’ajouter, à côté du modèle en place, celui qui pourrait le remplacer :

| Palier | En place | Candidat | Place dans le bundle | Mémoire de la VM |
| --- | --- | --- | --- | --- |
| dev 8 Go | Qwen3.5 9B (64k) | Ornith 1.5 9B Q4 (64k), code | 6 Go | — |
| 16 Go | Qwen3.8 27B IQ3 (48k, 32k) | Qwen4 35B-A3B IQ2 (64k) | 34 Go | 30 Go |
| 24 Go | Qwen4 35B-A3B IQ4 (64k) | Qwen4 35B-A3B IQ3 (256k) | 36 Go | 30 Go |
| 96 et 128 Go | Qwen3.8-Flash-Next Q4 | NemoChonk Nano 95B Q8 | 58 Go | — |
| Images, dès 8 Go | SDXL | Z-Image-Turbo | 12 Go | — |

Rien ne change à l’installation. Sur l’hôte Proxmox du serveur, le soir (une à trois heures) :

```bash
./hibou comparer-modeles dev              # ou doc, ou images
./hibou comparer-modeles-annuler dev      # remet le modèle d’avant
```

Les deux modèles font le même travail sur tes cartes. Le candidat est adopté s’il ne perd rien : contexte au moins aussi grand, 1 Go de
marge, qualité au moins égale dans chaque famille de tâches, débit d’au moins 80 % et temps total d’au plus 125 %. Sinon, ou si la
comparaison est coupée, le modèle en place revient. Pour les images, Hibou te donne huit fichiers et tu choisis. Ces
candidats n’ont pas encore été mesurés par le projet. Licences : Apache 2.0 (Qwen4, Z-Image-Turbo), MIT (Ornith) ; NemoChonk est
gratuit sous un milliard de dollars de revenus annuels, hors vente du modèle comme service.

**Vitesse.** À l’installation et à chaque changement de modèle, Hibou essaie deux options du moteur : MTP (Qwen4 écrit plusieurs tokens à
la fois, vérifiés) et `tensor` (les cartes calculent ensemble). Il ne garde que ce qui écrit au moins 5 % plus vite sans rien
faire perdre ; le contexte ne bouge pas. Le résultat est dans le compte rendu et le diagnostic.

**Complétion 7B contrôlée (32 à 96 Go).** Le bundle porte deux modèles de complétion : Qwen2.5-Coder 7B (Q8 à 48 et
64 Go, Q6_K à 32 et 96 Go) et le 3B. À chaque installation ou mise à jour de dev, Hibou contrôle le 7B sur ta vraie carte :
modèle principal chargé avec tout son contexte, puis le 7B à côté ; 1 Go de mémoire libre au moins ; une longue réponse et des
complétions en même temps sans erreur ; délai du 7B (p90 sur 20 exemples) à 1 s au plus, ou pas plus lent que le 3B mesuré
sur les mêmes exemples. Sinon, le 3B revient seul, sans faire échouer la mise à jour. Le choix et les chiffres sont dans le
compte rendu, le diagnostic, la page d’administration (onglet Serveurs) et `/srv/hibou/completion` sur dev ; ils restent jusqu’au
contrôle suivant. Un contrôle interrompu (coupure, délai dépassé) laisse le 3B. Place prise dans le bundle : 8,1 Go (Q8) ou
6,3 Go (Q6_K) pour le 7B, 3,3 Go pour le 3B. Mesuré sur 100 exemples : 7B 34 justes sur 100, 3B 26. Licences : Qwen2.5-Coder
7B sous apache-2.0 (fichiers GGUF du dépôt mradermacher/Qwen2.5-Coder-7B-GGUF, révision figée dans `versions.lock`, empreintes
vérifiées) ; 3B sous la licence Qwen Research (usage non commercial).

Le palier conseillé est le plus grand qui tient dans la mémoire vidéo totale. Qwen4 et Qwen3.8-Flash-Next gardent leur table
de n-grammes (engram) dans la mémoire système de la VM, pas sur la carte : prévois cette RAM en plus (l’installation prévient
si la VM n’en a pas assez).

Sur doc, une **petite carte en plus** (4 à 8 Go, « carte de recherche ») porte les embeddings et le reranker : les
réponses sourcées gagnent en précision sans ralentir le LLM.

## BIOS et Proxmox

- Proxmox VE 9 ; virtualisation et IOMMU actives (Intel VT-x et VT-d, ou AMD-V et AMD-Vi).
- « Memory Mapped I/O above 4 GB » (ou « Above 4G decoding ») activé : indispensable aux cartes de plus de 8 Go.
- Chaque carte de plus de 75 W a son câble d’alimentation ; alimentations du serveur dimensionnées pour la somme des cartes.
- Deux stockages Proxmox : un pour les disques des VM, un pour les sauvegardes de forge (type « VZDump backup file »).
- Un pont relié au réseau isolé (par exemple `vmbr1`) et trois adresses libres : forge, doc, dev.

Le script vérifie l’IOMMU et confie les cartes à `vfio-pci` sans redémarrer l’hôte.

## Machine connectée

Ubuntu avec Docker, `python3-venv`, `git`, `zstd`, `openssl`, `rsync`, et un **disque séparé** pour le bundle
(20 à 300 Go selon les profils). Le script refuse d’écrire le bundle sur le disque système.

# 3. Préparer le bundle

## Récupérer Hibou

**Hôte Proxmox connecté à Internet.** Une commande, en root, suffit : elle télécharge la dernière version, vérifie son empreinte
et ses signatures, puis lance l’installation en ligne décrite plus bas. Elle s’arrête sans rien exécuter au moindre écart.

```bash
curl -fsSL https://marty-mcfiy.github.io/Hibou/installer.sh | bash
```

**Réseau isolé, ou pour garder la main.** Télécharge la dernière version sur la page des versions publiées de Hibou :
`hibou-<version>.tar.gz` et son empreinte `hibou-<version>.tar.gz.sha256`.

```bash
sha256sum -c hibou-0.25.0.tar.gz.sha256
tar xzf hibou-0.25.0.tar.gz && cd hibou-0.25.0
./hibou autotest
```

## Deux façons de faire

| | Hôte Proxmox connecté à Internet | Réseau isolé |
| --- | --- | --- |
| Commande | la commande ci-dessus, ou `sudo ./hibou en-ligne /var/lib/hibou/bundle` depuis l’archive | `./hibou telecharger /mnt/hibou/bundle` |
| Où | sur l’hôte qui portera forge | sur la machine connectée, disque à part |
| Transport | aucun : une VM de préparation temporaire | disque de transport |
| Installation | enchaînée automatiquement | chapitre 4 |

`hibou en-ligne` crée une VM de préparation sur un pont qui mène à Internet, y lance le même menu, rapatrie et vérifie
le bundle, l’arrête, puis installe forge, doc et dev. Les VM Hibou restent sans Internet.

## Le menu

`telecharger` ne pose que les questions utiles, puis prépare tout sans intervention.

| Question | Exemple ou conseil |
| --- | --- |
| Serveurs d’IA | doc et dev, doc seulement ou dev seulement |
| Composants | tout coché par défaut : chat, documentation, supervision, notifications, page d’état, tests (CI), relecture, évaluation, résumé de la semaine, page d’accueil, sauvegarde ; les dépendances se règlent seules, avec leur raison |
| Domaine | `hibou.lan` |
| Réseau, passerelle | `10.99.0.0/24` ; passerelle vide si le réseau n’en a pas |
| Pont, VLAN | `vmbr1`, vide |
| Adresses forge, doc, dev | `10.99.0.10`, `10.99.0.20`, `10.99.0.30` |
| Adresses des hôtes Proxmox doc et dev | identiques si un seul hôte |
| Numéros de VM, disques | `210`, `220`, `230` ; 200, 400, 600 Go par défaut |
| forge : mémoire, cœurs | 32 Go, 8 cœurs par défaut |
| Stockages | disques des VM, sauvegardes |
| Clavier des VM | AZERTY français par défaut (console Proxmox des VM) ; AZERTY belge, QWERTZ suisse romand ou QWERTY ; `HIBOU_CLAVIER` dans `config.env` pour changer, appliqué à la mise à jour suivante |
| Cartes de doc et de dev | modèle exact et nombre ; le profil conseillé suit la mémoire vidéo |
| Carte de recherche (doc) | « Oui » si l’hôte doc a une petite carte en plus ; elle peut être du même modèle que celle des images (deux cartes de 4 Go) |
| Génération d’images | « Non » ; une carte dédiée en plus ; ou une des cartes du LLM de doc s’il en a au moins deux (à valider) |
| Miroir | versions de Python, listes pip, npm, git et images Docker |
| Documentation de sécurité | « Toutes (conseillé) » : ANSSI, CERT-FR, CNIL, textes européens, ENISA, NIST, OWASP, Cybermalveillance (environ 420 Mo), ou source par source ; plus tes propres textes de référence |
| Modèle des documents exportés | Hibou, Classique, Moderne, Sobre, ou celui de l’entreprise (`modele.docx` et `modele.pptx` déposés dans `modeles/entreprise/` du bundle) |
| Administrateur, personnes | dans l’ordre de priorité ; la liste peut rester vide (`hibou comptes` plus tard) |
| Phrase de passe | chiffre les secrets du bundle : note-la hors ligne, à deux endroits |

Puis :

```bash
./hibou verifier /mnt/hibou/bundle
du -sh /mnt/hibou/bundle
```

Les modèles sont téléchargés directement depuis Hugging Face avec reprise après coupure et contrôle d’empreinte. Un
second passage (« La garder » au menu) ne retélécharge rien qui n’a pas changé. Lance toujours `telecharger` avec le
même utilisateur.

Sur un bundle existant, le menu propose aussi « Changer les composants de forge » et « Changer le modèle des documents
exportés ». Un composant décoché est arrêté à la mise à jour suivante (ses données restent) ; recoché, il revient.

# 4. Installer

Démonte le disque, branche-le sur l’hôte Proxmox de forge, puis en root :

```bash
cd /mnt/hibou/bundle
./hibou verifier
./hibou installer forge
```

Le script crée la VM, installe Docker, Forgejo, le chat, OpenCode, Caddy, la supervision, le runner et le relecteur,
publie le miroir et configure la connexion unique, y compris celle de Proxmox par Forgejo. Il écrit sur forge
`/root/hibou-acces.txt` (clés d’API des personnes, adresses), lisible par root seulement.

Les clés se retrouvent aussi dans la page d’administration, onglet **Personnes** (administrateurs seulement) : masquées,
avec **Afficher** et **Copier** ; chaque affichage est noté au journal d’audit. Les comptes créés dans Forgejo ou venus de
l’annuaire y figurent avec la clé de leur OpenCode, ainsi que la clé commune.

![Onglet Personnes : la fiche d’une personne, sa clé d’API masquée, Afficher et Copier](../captures/charte-3/admin-personnes-nuit.png)

Sur l’hôte des cartes doc, puis sur celui des cartes dev :

```bash
./hibou installer doc
./hibou installer dev
```

Sur les autres nœuds d’un cluster : `./hibou installer noeud` (supervision de l’hôte seulement).

| Étape | Durée mesurée (une carte de 8 Go par serveur) |
| --- | --- |
| forge | 27 min |
| doc | 16 min 30 s |
| dev | 19 min |

En cas d’échec : lis le message, corrige, relance la même commande. Les étapes déjà faites sont rapides.

> Si doc est installé après forge (cas normal), relance une fois `./hibou mettre-a-jour forge` : la base
> « Hibou · Templates » du chat a besoin des embeddings de doc pour se remplir.

## Postes clients

- Noms : utilise forge comme DNS, ou ajoute dans `/etc/hosts` l’adresse de forge pour le domaine lui-même (`<domaine>`), `accueil`, `forge`, `chat`, `code`,
  `docs`, `supervision`, `alertes`, `llm-doc`, `llm-dev` (seulement les composants installés).
- Ouvre `http://<domaine>` (en HTTP, avant d’avoir le certificat ; `accueil.<domaine>` y mène aussi) : la page d’accueil,
  en tableau de bord, donne ton espace de travail, « Pour toi », les services et l’administration, l’installation du poste
  et le certificat de l’autorité de Hibou à télécharger. Installe-le dans le système ou les navigateurs, puis passe en HTTPS.
- Ouvre `https://forge.<domaine>` : chaque compte change son mot de passe à la première connexion, puis se connecte
  partout avec Forgejo.

![Page d’accueil en tableau de bord : espace de travail, « Pour toi », services, administration, installation du poste](../captures/charte-3/accueil-nuit.png)

**Installer ton poste en une commande.** Dans le cadre « Installer sur ton poste », choisis Windows ou Linux et copie la
commande (bouton « Copier ») :

- Windows, dans PowerShell : `irm http://accueil.<domaine>/postes/installer.ps1 | iex`
- Linux : `(curl -fsSL http://accueil.<domaine>/postes/installer.sh || wget -qO- http://accueil.<domaine>/postes/installer.sh) | bash`

Le script vérifie l’empreinte du certificat de Hibou, demande ton identifiant et ton mot de passe de la forge sans les afficher
ni les garder, puis propose OpenCode, l’éditeur (VSCodium + Continue) ou les deux. Sous Windows, une fenêtre demande de confirmer
le certificat : compare l’empreinte SHA-1 affichée avec celle que montrent le script et la page d’accueil, et réponds « Non » si elle
diffère. Le script garde sur le poste un accès en lecture seule à la forge (chiffré pour ton compte Windows, lisible par toi seul
sous Linux) : relancer la même commande met le poste à jour sans redemander tes identifiants, même avec OpenCode ouvert. Il marche hors ligne et sur un poste minimal.
Si un poste Linux n’a ni curl ni wget, installe l’un des deux depuis le miroir de paquets de Hibou, ou prends le ZIP de ton
dépôt `poste-opencode` (`INSTALLER-OPENCODE`, `INSTALLER-EDITEUR`). Git n’est pas fourni sous Windows : installe-le à part si tu en as besoin.

![Réinstallation sous Windows : le compte de la forge est déjà enregistré](../captures/0.25.0/poste-reinstallation.png)

**Pour toi.** En HTTPS, une fois connecté (bouton « Se connecter »), le haut de la page d’accueil montre tes tickets ouverts
(assignés ou créés), les pull requests qui attendent ta relecture et tes derniers documents publiés depuis le chat (en relecture,
publié ou refermé). C’est lu dans Forgejo au moment où tu ouvres la page, avec tes propres droits : rien n’est stocké, et la
page ne reçoit jamais ton jeton (le serveur ne laisse passer que ces trois lectures).

**Améliorer Hibou.** « Donner un avis » et « Proposer une idée », sur la page d’accueil (ou « Avis » en haut de l’espace de travail),
ouvrent un court formulaire de la forge, dans le dépôt `hibou-avis`. Ton nom et ce que tu écris sont visibles de toute l’équipe ;
rien d’autre n’est joint, ni conversation ni fichier. Si le sujet existe déjà, ouvre-le et ajoute la réaction 👍 : plus il y en a, plus il
remonte. La réponse s’écrit sous ton ticket, que « Pour toi » te montre tant qu’il est ouvert.

# 5. Contrôler

Rien n’est validé « à l’œil » : trois commandes le prouvent.

## Diagnostic

Sur chaque hôte, `./hibou diagnostic` contrôle tout ce qui tourne : VM, cartes, pilote, services, certificats,
sauvegarde, quorum du cluster. Le rapport, sans secret, est écrit dans `/root`, et son bilan part dans Grafana
(« Vue d’ensemble ») ; un contrôle en échec déclenche une alerte.

**Demander de l’aide.** `./hibou diagnostic --panne` ajoute un second fichier, `/root/hibou-panne-<date>.txt`, fait pour être envoyé :
le diagnostic, une image d’essai si la création d’images est installée, l’état des cartes et des conteneurs, les dernières tâches
Proxmox, les comptes rendus de mise à jour et les erreurs des journaux, sur l’hôte et dans chaque VM qu’il porte. Il faut 1 à 5 minutes.

- Les secrets sont retirés. Les personnes, dépôts, adresses, machines et le domaine deviennent des repères (`personne-1`, `ip-forge`,
  `depot-2`), toujours les mêmes dans un rapport. S’il reste un secret connu, le fichier n’est pas écrit.
- Les conversations ne sont jamais lues, et le texte qu’une erreur en citerait est retiré. Une forme inattendue peut toujours passer :
  relis le fichier avant de l’envoyer.
- Le diagnostic simple, lui, montre les adresses et les noms des machines : ne le publie pas.
- Une panne sur doc ou dev, portée par un autre hôte : lance la commande sur cet hôte-là.

## Essai de bout en bout

Sur l’hôte de forge, `./hibou essai` crée un compte temporaire et refait le parcours complet d’une personne : connexion
au chat, à OpenCode et à Grafana par Forgejo, réponses sourcées, rédaction d’une procédure avec son gabarit, fichiers
joints Word, Excel, PowerPoint, PDF et PDF scanné, bouton d’export, pull request de documentation, runner, relecture,
notification, attente annoncée dans la file, tests et relecture d’une pull request de code, boutons Publier et Word,
« Documenter un dépôt », agent de code, puis il efface le compte. Les contrôles d’un composant non installé sont marqués
« SAUTÉ ». Son bilan part aussi dans Grafana.

## Évaluation des modèles

`hibou evaluer tout` (sur forge) note les modèles sur des tâches de code, de rédaction et de vision ; l’évaluation
repasse chaque dimanche à 4 h. Les résultats arrivent dans Grafana (chapitre 10).

## Banc d’essai des performances

Trois commandes, trois questions différentes : `hibou essai` dit si tout marche (connexion, chat, export, documentation) ;
`hibou evaluer` dit si les réponses sont bonnes ; `hibou bench` dit à quelle vitesse et avec quelle charge. Lance-le après
une mise à jour ou un changement de cartes, sur l’hôte de forge, ou depuis la page d’administration (Serveurs →
Mesure des performances). Il mesure, pour chaque modèle de doc et de dev :

- la vitesse de lecture du prompt et de génération (tokens/s) et le temps du premier token, à 4k, 32k, 128k et près du
  contexte maximal ;
- le contexte réellement servi (s’il a été réduit au démarrage, c’est écrit) et la mémoire des cartes occupée ;
- l’aiguillage du renfort (dev libre : la demande Hibou va sur dev ; dev occupé : elle reste sur doc) ;
- la recherche dans les documents, sur un petit jeu fixe (temps et réponses justes).

Le rapport est un ticket « Banc d’essai » dans le dépôt `hibou-bench`, comparé au banc précédent ; les courbes sont dans le
tableau « Évaluation des modèles » de Grafana. Il charge les cartes 10 à 40 minutes : en heures ouvrées (du lundi au
vendredi, de 8 h à 19 h), il faut confirmer (`hibou bench --oui`, ou la case « Même en heures ouvrées » de la page d’administration).

# 6. Personnes et accès

## Comptes

```bash
./hibou comptes                                    # menu : ajouter, équipes, priorité, nouvelle clé, rôle administrateur, retirer
./hibou comptes lister
./hibou comptes ajouter carole carole@hibou.lan doc,dev 2
./hibou comptes equipes carole dev
./hibou comptes priorite carole 1
./hibou comptes nouvelle-cle carole                # clé personnelle perdue ou exposée : remplacée partout
./hibou comptes administrateur carole oui          # donner le rôle administrateur (non : le retirer)
./hibou comptes retirer carole                     # connexion bloquée ; dépôts et travail gardés
./hibou comptes effacer carole                     # après « retirer » : ses données, définitivement
```

Chaque changement s’applique à forge (compte Forgejo, équipes, instance OpenCode), à doc et à dev (clé personnelle et
rang). Une VM sur un autre hôte est mise à jour par SSH ; si elle est injoignable, la commande dit quoi lancer.

Sans accès à l’hôte, un administrateur peut aussi créer la personne **directement dans Forgejo** et l’ajouter à l’équipe `dev`
(ou `doc`). En 5 minutes au plus, forge lui crée son instance OpenCode et son dépôt `poste-opencode`, et prévient les administrateurs par ntfy. Elle passe dans
la file au rang des services ; pour lui donner un rang précis ou une clé personnelle, ajoute-la ensuite avec `hibou comptes`.
La retirer de l’équipe dans Forgejo lui coupe l’accès à OpenCode et retire son dépôt de poste.

### Rôle administrateur

Le **compte administrateur de Hibou** (`hibou-admin`, ou le nom choisi à l’installation) n’a aucune restriction : il voit tout et
peut tout faire dans chaque outil, conversations du chat et espace OpenCode compris. Il est seul dans ce cas. Personne ne peut le
retirer, lui enlever ses droits ni reprendre son identifiant ou son adresse.

Il peut donner un **rôle administrateur, avec des limites**, à d’autres comptes :

| Ouvert par le rôle | Réservé au compte administrateur de Hibou |
| --- | --- |
| page d’administration : personnes, mises à jour, secrets, composants, Hibou · Infra | donner ou retirer le rôle, afficher la clé d’une autre personne |
| supervision : modifier les tableaux | administration de Grafana et de Forgejo (mots de passe, adresses, équipes) |
| alertes des serveurs (ntfy) | conversations du chat, export de sa base, fonctions Python |
| lecture de tous les dépôts de l’organisation | Proxmox |

Donner ou retirer le rôle : `hibou comptes administrateur <identifiant> <oui|non>` sur l’hôte, ou la fiche de la personne dans la page
d’administration, connecté avec le compte administrateur de Hibou. Il faut taper l’identifiant pour confirmer ; la commande va au
journal d’audit.

- **Rôle donné** : la personne se déconnecte puis se reconnecte à la forge pour ouvrir la page d’administration (sinon, en 50 minutes
  au plus).
- **Rôle retiré** : la page d’administration et les alertes se ferment tout de suite, même si la personne est connectée, et sa session
  de la supervision est coupée. Ses équipes et son travail ne changent pas.
- Une personne qui a le rôle ne se retire de la liste qu’une fois le rôle enlevé.

Un accès `root` au serveur forge ou à son hôte permet toujours de lire la base du chat : garde-le aux personnes de confiance.
`hibou diagnostic` signale tout autre compte propriétaire de l’organisation ou administrateur de Forgejo.

### Effacer les données d’une personne

« Retirer » bloque la connexion et garde tout. Quand la personne demande l’effacement, ou au terme du délai que l’entreprise
s’est fixé, `hibou comptes effacer <identifiant>` efface définitivement ce qui lui est propre. La commande montre d’abord ce
qu’elle va faire, puis demande de taper l’identifiant ; elle refuse une personne qui peut encore se connecter.

| Où | Effacé | Gardé |
| --- | --- | --- |
| Chat | compte, conversations, fichiers, mémoires, notes, évaluations, automatisations | bases, prompts et dossiers partagés, avec les fichiers dont ils se servent : ils passent au nom de l’administrateur |
| Hibou · Code | espace de travail et conversations, **travail non poussé compris** | rien |
| Forgejo | compte et dépôt `poste-opencode` | tickets et commentaires (auteur « Ghost »), commits ; le compte reste, bloqué, tant qu’il porte des dépôts personnels : transfère-les ou supprime-les, puis relance |
| Supervision | compte Grafana | mesures par équipe, sans nom |

Restent aussi le journal d’audit (sans contenu, 12 mois) et les sauvegardes, jusqu’à leur rotation : après une restauration,
relance la commande. Si le compte Forgejo n’existe déjà plus, ajoute l’adresse : `hibou comptes effacer carole carole@hibou.lan`.

### Durée de conservation des conversations

Par défaut, Hibou n’efface aucune conversation : chaque personne supprime les siennes. L’administrateur peut fixer une durée :

```bash
./hibou conservation               # la durée en place
./hibou conservation 12            # effacer après 12 mois sans activité : montre combien, puis se confirme
./hibou conservation jamais        # tout garder, dès maintenant
```

La durée s’applique après `hibou mettre-a-jour forge`, puis chaque nuit à 3 h 30. Elle compte depuis la dernière activité de la
conversation et vaut pour toutes, épinglées et archivées comprises ; les fichiers joints partent avec, sauf s’ils servent
ailleurs. Une réponse notée garde sa note, sans la copie de la conversation. C’est définitif : préviens l’équipe avant.
Les conversations de Hibou · Code ne sont pas concernées.

### Annuaire de l’entreprise (Active Directory)

Avec un Active Directory, les personnes se connectent à Forgejo, au chat et à OpenCode avec **leur compte de l’entreprise**, et
leurs équipes suivent les groupes de l’annuaire : plus besoin de créer chaque compte.

```bash
./hibou annuaire            # relier Hibou à l’annuaire (ou changer ses réglages)
./hibou annuaire retirer    # couper la connexion par l’annuaire
```

À préparer dans l’annuaire :

- trois groupes, par exemple `Hibou-Doc` (chat et documentation), `Hibou-Dev` (OpenCode et dépôts de code) et `Hibou-Admins`
  (rôle administrateur, avec ses limites). Les groupes imbriqués comptent : un groupe d’équipe placé dans `Hibou-Dev` suffit ;
- un compte de liaison **en lecture seule**, par exemple `svc-hibou`, dont le mot de passe n’expire pas ;
- le certificat LDAPS du contrôleur de domaine, avec son nom dans le champ **SAN** (modèles « Kerberos Authentication » ou
  « Domain Controller Authentication »). Forgejo refuse un certificat qui ne porte le nom que dans le CN ; `hibou annuaire` le
  vérifie ;
- l’export de l’autorité racine (`certutil -ca.cert autorite.cer`, ou la console des certificats), copié sur l’hôte.

`hibou annuaire` demande le nom du contrôleur (celui du certificat), son adresse si forge ne le trouve pas dans son DNS, le port
(636), la base de recherche, le compte de liaison et son mot de passe, les groupes et le fichier de l’autorité. Il essaie la liaison
depuis forge et ne garde rien si elle échoue. Les réglages vont dans `config.env`, le mot de passe dans `secrets.chiffre` ;
recopie ces deux fichiers et `SHA256SUMS` sur les autres copies du bundle.

Ensuite :

- une personne d’un groupe Hibou se connecte avec son identifiant Windows (`sAMAccountName`) et son mot de passe ;
- toutes les 5 minutes, Forgejo crée les comptes des nouveaux membres et **désactive** ceux qui sortent des groupes ou dont le
  compte est désactivé dans l’annuaire ; les membres de `Hibou-Admins` ont le rôle
  administrateur, perdu en 5 minutes à la sortie du groupe, même si le groupe devient vide. Un rôle donné par
  `hibou comptes administrateur` reste, quel que soit le groupe ;
- toutes les 5 minutes, forge ajoute ou retire les personnes des équipes `doc` et `dev` selon les groupes (instance OpenCode
  créée ou arrêtée avec). Les personnes du bundle (`hibou comptes`) et l’administrateur de Hibou ne sont jamais retirés.
  Si l’annuaire ne répond pas, ou si le groupe d’une de ces deux équipes paraît vide, rien n’est retiré ;
- `hibou diagnostic` vérifie la liaison et prévient 60 jours avant l’expiration de l’autorité.

Le rang dans la file et la clé personnelle restent ceux des comptes créés dans Forgejo : pour une personne prioritaire,
ajoute-la aussi avec `hibou comptes`.

## Connexion unique

| Service | Connexion | Droits |
| --- | --- | --- |
| Forgejo | compte créé par Hibou, mot de passe à changer à la première connexion | équipes `doc`, `dev`, `relecture`, `administration` ; `Owners` pour le compte administrateur de Hibou seul |
| Chat | par Forgejo, pas de formulaire local | modèles et bases Hibou pour tous ; conversations personnelles, visibles aussi du compte administrateur de Hibou |
| OpenCode | par Forgejo, équipe `dev` et compte administrateur de Hibou | chacun arrive sur sa propre instance |
| Grafana | par Forgejo | administration pour `Owners`, modification des tableaux pour `administration`, lecture pour les autres |
| Proxmox | domaine OpenID `forgejo` | l’administrateur Hibou est administrateur Proxmox |
| API des modèles | clé personnelle | rang de priorité de la personne |

## Page d’administration

`https://accueil.<domaine>/admin/` : tout ce qui se fait d’habitude sur l’hôte Proxmox, depuis le navigateur. Réservée aux
administrateurs (équipes `Owners` et `administration` de Forgejo) ; un autre compte voit « Accès réservé ».

Sept onglets, utilisables aussi sur un téléphone :

| Onglet | Ce qu’on y voit et fait |
| --- | --- |
| Vue d’ensemble | ce qui est à traiter (changements à valider, demande en échec, sauvegarde en retard, disque plein), état des serveurs, mémoire des cartes, sauvegardes, utilisation sur 7 jours (des nombres seulement), dernières demandes, raccourcis |
| Personnes | recherche, équipes, dernière activité (date et outil seulement, jamais le contenu), fin de clé ; fiche : équipes, priorité, rôle administrateur et clé (compte administrateur de Hibou seulement, chaque affichage est noté au journal), nouvelle clé, retirer ; ajout seul ou en CSV. Une personne retirée reste affichée, marquée « retiré (connexion bloquée) » |
| Serveurs | version de chaque serveur, Mettre à jour (un serveur ou tout), diagnostic, essai, essai de restauration, mesure des performances, composants, sauvegardes de forge, secrets et leur renouvellement automatique, espace disque, **mise à jour programmée** |
| Infra | Hibou · Infra : arrêt d’urgence et reprise, changements à valider, appliqués seuls sur 7 jours (Revenir en arrière), **ce qu’il peut faire seul** |
| Maintenance | bandeau du chat avec aperçu, notification à l’équipe |
| Demandes | chaque demande et son compte rendu ; journal des accès, sans aucun contenu d’échange |
| Avis | avis et idées de l’équipe : ce qui bloque d’abord, puis ce que le plus de personnes demandent ; pouces du chat sur 30 jours et leurs commentaires, sans nom. Pour classer : ouvrir le ticket et poser une étiquette `tri/d’abord`, `tri/ensuite` ou `tri/plus tard` |

Une valeur que Hibou ne mesure pas s’affiche « inconnu », jamais une valeur inventée. Toute action sensible demande une
confirmation dans la page.

**Mise à jour programmée.** Choisis l’heure (7 jours au plus), avec ou sans prévenir l’équipe dans le chat (bandeau posé tout
de suite). La demande signée attend dans la file de forge ; « Annuler » la retire tant qu’elle n’est pas partie, et retire le
bandeau. L’hôte ne la lance qu’à son heure, et la refuse si elle a plus de 15 minutes de retard (hôte éteint à l’heure dite) :
elle ne part jamais en retard sans toi. Une demande déjà exécutée n’est jamais rejouée (l’hôte garde la liste des demandes faites).

**Sauvegarder et remettre forge.** Onglet Serveurs, « Sauvegardes de forge » : « Sauvegarder maintenant », et la liste de celles
qui existent. Remettre une sauvegarde demande de taper « restaurer » ; Hibou garde d’abord l’état actuel, puis fait la même
chose que `hibou restaurer` (chapitre 11). La page est coupée pendant l’opération, et son compte rendu y revient ensuite.

**Secrets renouvelés seuls.** Même onglet, « Renouvellement automatique » : jamais (au départ), 30, 90 ou 180 jours. Le
passage se fait la nuit, vers 5 h 30 ; les clés personnelles ne changent pas, les postes continuent de marcher. Si un
serveur est injoignable ou si une sauvegarde tourne, c’est reporté d’une nuit. Le résultat arrive dans ntfy.

**Ce qu’il peut faire seul.** Pour chaque action de Hibou · Infra, « Seul » ou « Attendre mon accord ». « Enregistrer les
règles » envoie une demande signée qui réécrit les règles générales de `autonomie.json` (dépôt `hibou-nuit`, commit au nom
de la personne, journal d’audit) ; les règles par équipement restent. Un risque élevé n’est jamais appliqué seul par une règle
générale, même réglé sur « Seul ». Même chose en ligne de commande : `hibou nuit autonomie port-activer=seul,vlan-ajouter=attendre`.

![Page d’administration, vue d’ensemble : ce qui demande ton attention, puis l’état des serveurs](../captures/0.25.0/admin-accueil.png)

![Onglet Serveurs : mise à jour, contrôles, composants, mise à jour programmée](../captures/0.25.0/admin-serveurs.png)

![Confirmation avant une action sensible](../captures/0.25.0/admin-confirmation.png)

La page ne touche jamais l’hôte. Elle signe chaque demande avec une clé gardée sur forge et la pose dans une file ; l’hôte
vient la chercher toutes les 5 secondes, vérifie la signature, l’âge (15 minutes au plus, 6 h pour une mise à jour) et la liste fermée des actions, lance
la commande et renvoie son compte rendu, affiché dans l’historique de la page. Mots de passe et CSV ne s’affichent nulle part ;
chaque demande et son résultat vont au journal d’audit.

À activer une fois, sur l’hôte de forge (la phrase du bundle y est alors gardée, lisible par root seul) :

```bash
./hibou admin-web activer       # « ./hibou admin-web desactiver » détache la page et efface la phrase
```

Tant que ce n’est pas fait, les demandes restent « en attente » : la page le dit dans l’onglet Demandes, avec la commande à
lancer. Elle le dit aussi quand l’hôte n’est pas passé depuis plus de 3 minutes (hôte éteint, service `hibou-admin` arrêté).

**Plusieurs hôtes.** Quand forge, doc et dev sont sur des hôtes Proxmox différents, chaque hôte ne prend que ce qui le
concerne : la mise à jour de la VM qu’il porte, et, pour l’hôte de forge, toutes les autres actions. « Mettre à jour tout »
devient une demande par serveur (forge en dernier) : chaque hôte met à jour sa VM en même temps que les autres. À faire
sur **chaque** hôte qui porte une VM de Hibou :

1. y copier le même bundle (même version, mêmes `config.env` et `secrets.chiffre`) ;
2. y lancer `./hibou admin-web activer`.

Une mise à jour dont l’hôte n’a pas la page activée reste « en attente » dans l’historique.

![Page d’administration sur un téléphone](../captures/0.25.0/admin-tel-accueil.png)

## File de priorité

Chaque serveur d’IA traite une génération à la fois par modèle. Quand la place se libère, la personne au meilleur
rang passe ; à rang égal, la première arrivée. Rien n’est interrompu. Mesuré : alice (rang 0) servie avant bob
(rang 1) même en arrivant après lui ; la complétion de code n’attend jamais derrière les longues réponses du LLM.

# Partie B — Utilisation {.partie}

Les chapitres 7 à 9 montrent le travail quotidien : le chat, la publication de la documentation et l’agent de code.

# 7. Le chat

Ouvre `https://chat.<domaine>` et connecte-toi avec Forgejo. Le modèle proposé d’office est **Hibou** : c’est lui qu’il
te faut presque toujours.

![Accueil du chat : l’assistant « Hibou », choisi d’office](../captures/0.23.0/chat-accueil.png)

## Les modèles Hibou

| Modèle | Pour quoi faire |
| --- | --- |
| **Hibou** | tout le travail de documentation : questions sur la documentation validée et sur la base sécurité, rédaction d’un document selon son gabarit, lecture des fichiers joints, publication, documentation d’un dépôt de code (« documente le dépôt X », chapitre 8) |
| **Hibou · Code** | le modèle de dev, pour une question de code dans le chat (l’agent de code a son propre site, chapitre 9) |

![Le sélecteur du chat : Hibou et Hibou · Code](../captures/0.23.0/chat-modeles.png)

Trois modèles spécialisés (« Documentation interne », « Sécurité », « Import d’un document ») restent installés mais masqués : un administrateur peut les rendre visibles dans l’espace de travail d’Open WebUI.

Titres, étiquettes et suggestions de suite sont produits par le modèle de doc, rapide, même dans une conversation
avec un modèle de dev. L’interface tutoie, comme le reste de Hibou.

## Réponses sourcées

Pose ta question : Hibou cherche dans les pages validées de `hibou-docs` et, si la base sécurité est installée, dans les guides
de l’ANSSI, du CERT-FR, de la CNIL, du NIST, de l’OWASP, les textes européens et tes textes de référence. Chaque réponse indique ses sources. Si la documentation ne couvre pas la question,
il le dit et propose d’écrire la page manquante.

![Réponse sourcée sur une procédure validée, boutons d’export et suites proposées](../captures/0.23.0/chat-sources.png)

![Réponse appuyée sur les guides de l’ANSSI](../captures/0.23.0/chat-securite.png)

Quand la réponse s’appuie sur la documentation, une ligne **« Sources : »** termine la réponse avec un lien vers chaque
section utilisée (« Mettre à jour Hibou › Retour arrière ») : un clic ouvre la page du site à cette section.

## Code et tickets

Demande où se trouve quelque chose dans le code, quel projet fait quoi, ou s’il existe déjà un ticket sur un problème
(« dans quel dépôt est le test de la fonction slug ? », « y a-t-il un ticket sur les accents mal retirés ? »). Hibou cherche
dans la branche principale de tous les dépôts et dans les tickets de Forgejo, et répond avec des liens directs vers le fichier
(à la bonne ligne) et vers les tickets. La recherche ne fait que lire ; la documentation reste dans sa propre base.

![Question sur le code : Hibou donne le dépôt, le fichier et le lien](../captures/0.23.0/chat-recherche-code.png)

## Tes propres fichiers

Dans **Espace de travail → Connaissances**, le bouton **Créer** ouvre une base à toi : dépose-y tes fichiers (PDF, Word,
notes). Elle n’est visible que de toi. Dans le chat, tape `#` puis son nom pour que Hibou réponde à partir de ces fichiers.

![Les connaissances d’une personne : ses notes, à côté des bases communes en lecture seule](../captures/0.23.0/chat-connaissances.png)

## Rédiger et exporter

Demande le document en commençant par ce que tu veux : « Rédige une procédure pour… », « Écris une fiche technique sur… ».
Hibou reconnaît le type (procédure ou mode opératoire, fiche technique, guide utilisateur, document d’architecture, note de
décision) et joint d’office le bon gabarit à ta demande ; le chat l’indique (« Gabarit « Procédure » joint. »). Une simple
question (« Quelle est la procédure de… ? ») n’en reçoit pas : elle est cherchée dans la documentation.

Tape `/` dans le champ de saisie pour les commandes rapides : `/procedure`, `/fiche-technique`, `/guide`, `/architecture`,
`/decision`, `/compte-rendu`, `/schema`, `/resume`, `/corriger`, `/traduire`. Chacune ouvre un petit formulaire (sujet, public,
faits connus).

Les procédures de l’équipe s’y trouvent aussi : tape `/` puis quelques lettres de leur titre et choisis dans la liste. Hibou
reçoit la page entière et en suit les étapes ([Procédures réutilisables](#procédures-réutilisables)).

Sous chaque réponse, des boutons font du texte un fichier attaché à la réponse :

| Bouton | Ce que tu obtiens |
| --- | --- |
| **PDF** | le document mis en page |
| **Word** | un `.docx` modifiable, au modèle choisi à la préparation |
| **PowerPoint** | une diapositive par titre, au modèle choisi |
| **Excel** | un onglet par tableau (sinon une ligne par paragraphe) |

Le titre du fichier vient de l’en-tête du document ou de son premier titre. Les boutons ne dépendent pas du modèle : ils
marchent à chaque fois. Word et PowerPoint suivent le modèle choisi à la préparation (Hibou, Classique, Moderne, Sobre ou celui
de l’entreprise) : styles de titres, listes, tableaux, et champs remplis d’après l’en-tête du document (titre, type, référence,
version, auteur, date, valideur). Le PDF garde la charte Hibou. Le bouton **Publier** met le document dans la documentation
partagée (chapitre 8) ; tu peux aussi le demander à Hibou.

Ta charte d’entreprise n’est pas encore dans `hibou-chartes` ? Joins-la à la conversation (guide de charte en PDF, Word ou
PowerPoint, logo, polices) : l’export en reprend les couleurs, les polices et le logo. Le bouton **Garder la charte** la
propose ensuite dans `hibou-chartes` (une pull request à relire et fusionner) ; ajoute `defaut: true` pour qu’elle
s’applique d’office à tous les exports.

![Procédure rédigée sur son gabarit : boutons PDF, Word, PowerPoint et Excel sous la réponse](../captures/0.23.0/chat-procedure.png)

### Les Créations

Demande une page web, une maquette, un schéma ou un tableau : Hibou l’écrit dans sa réponse, et le bouton **Créations**, en haut à
droite, ouvre un panneau qui rassemble tout ce que la conversation a produit, un onglet par création. Une page ou une image s’y
ouvre toute seule dès qu’elle est écrite.

| Création | Ce que tu peux en faire |
| --- | --- |
| **Page** | l’essayer sur place, l’ouvrir en plein écran, la télécharger en HTML |
| **Schéma**, **Image** | la télécharger en PNG ou en SVG, l’ouvrir en plein écran |
| **Tableau** | le télécharger pour un tableur (CSV), ou le copier puis le coller dans Excel |

![Une page écrite par Hibou, ouverte dans le panneau Créations](../captures/0.27.0/creations-page-nuit.png)

Pour changer une création, demande-le dans la conversation : la nouvelle version arrive dans un nouvel onglet, l’ancienne reste. Une
page tourne isolée : elle ne voit ni tes conversations, ni ton compte, et ne charge rien d’extérieur. Une conversation temporaire
n’est pas enregistrée : elle n’a pas de Créations, seulement le bouton « Aperçu » d’un bloc de code.

Tu as ton propre gabarit (compte rendu, fiche maison) ? Colle-le dans la demande avec les faits : Hibou suit tes titres,
dans l’ordre, et remplit tes tableaux. Ce qui manque est marqué « À compléter : ».

![Compte rendu d’incident rédigé sur un gabarit fourni dans la demande](../captures/0.23.0/chat-gabarit.png)

Tu peux aussi joindre des fichiers de toute extension (200 Mo au plus) : Word, Excel, PowerPoint, PDF, archives `.zip`, et tout
fichier texte (journaux `.log`, configurations `.conf`, `.yaml`, `.ini`, scripts `.ps1`, `.sh`, `.sql`, fichiers sans
extension…), lus comme du texte. Un fichier binaire que Hibou ne sait pas lire (exécutable, base de données…) n’est pas
transmis : il te le dit et propose une autre forme. Un PDF scanné (pages en image) est passé à la reconnaissance de caractères. Les anciens formats
`.doc` et `.ppt` ne sont pas lus : enregistre-les d’abord en `.docx` ou `.pptx`. Dans un tableur, une référence qui ressemble à un nombre en notation scientifique (« 12E345 »)
est lue comme un nombre : écris-la entre guillemets ou précède-la d’une lettre. Les images ne sont lues que si le modèle de doc a la vision (paliers 4 Go, et 16 Go
et plus ; pas le palier 8 Go).

Par défaut, Hibou ne lit d’un fichier joint que les passages les plus proches de ta question (dix extraits d’environ
2 000 caractères). Pour qu’il lise **tout le fichier** (relire un contrat entier, résumer un rapport), clique sur le fichier
dans ta demande et active l’option de contenu complet. Le document entier compte alors dans le contexte du modèle : 64k
tokens sur le palier doc 24 Go avec moins de 28 Go de cartes (une soixantaine de pages), 256k au-delà (environ 250 pages).

**Renfort du serveur dev.** Quand doc et dev servent le même modèle (palier doc 24 Go et palier dev 48 Go : Qwen4 35B-A3B),
une demande « Hibou » part sur la carte de dev si elle est libre : rien en cours, rien en file. Sinon elle reste sur doc,
sans rechargement de modèle. Hibou · Code garde toujours la priorité sur dev : une demande Hibou y passe en dernier, et une
réponse déjà commencée va à son terme ; la demande suivante revient sur doc. Restent toujours sur doc : les demandes avec
une image (la vision est sur doc), et une conversation trop longue pour le contexte de dev (prompt entier, plafond de
réponse et 10 % de marge), qui y reste ensuite. Le graphique « Demandes Hibou par serveur » de Grafana montre la
répartition. `HIBOU_RENFORT=0` dans `config.env` le coupe, appliqué à la mise à jour suivante.

Il arrive que le modèle annonce « Je cherche dans la base… » au lieu de lancer la recherche : Hibou renvoie alors la demande
d’office, en exigeant la recherche. Si la réponse s’arrête quand même là, renvoie la même demande (ou écris « vas-y »).

## Relire et traduire

Deux boutons de plus sous chaque réponse :

| Bouton | Ce qu’il fait |
| --- | --- |
| **Relire** | contrôle le document rédigé : sections du gabarit, consignes restées, « À compléter », en-tête ; puis avis du modèle (résumé, points bloquants, importants, mineurs). L’avis s’ajoute sous la réponse dans un bloc replié « Relecture : prêt à publier », « quelques points à revoir » ou « à corriger avant publication ». Il est consultatif et n’est pas publié. |
| **Traduire** | traduit la réponse en anglais (ou en français si elle est en anglais) dans un bloc replié sous la réponse. Les commandes, le code, les adresses et l’en-tête du document restent tels quels. Un nouveau clic remplace la traduction. |

![Traduction anglaise ajoutée sous une procédure : commandes et en-tête gardés](../captures/0.23.0/chat-traduire.png)

## Schémas et images

Demande un **schéma** en décrivant les éléments et leurs liens : le modèle l’écrit en Mermaid et le chat le dessine
aussitôt, avec un bouton pour le télécharger. Dans un document publié, le runner vérifie chaque schéma et le site de
documentation l’affiche en image. Donne les noms exacts voulus : sinon le modèle les abrège (« VM_Forge »).

Tu as déjà un **schéma draw.io** (`.drawio`, `.drawio.xml`, `.dio`) ? Joins-le au chat : Hibou lit chaque page (éléments,
conteneurs, liens et leurs libellés), la redessine en Mermaid et rédige le document d’architecture sur son gabarit, sans
rien inventer (« À compléter : » pour le reste). Attends que le fichier soit chargé avant d’envoyer ta demande.

![Schéma d’architecture dessiné dans le chat à partir d’une description](../captures/0.23.0/chat-schema.png)

La **génération d’images** (illustrations, photos) n’est pas installée par défaut. C’est une option du menu de
préparation (ComfyUI), qui demande une carte graphique à elle seule : une carte de 8 Go ou plus pour SDXL (ou Z-Image-Turbo) en
1024 × 1024, Stable Diffusion 1.5 en 512 × 512 en dessous. Une fois installée, le bouton **Image** apparaît sous le
champ de saisie : décris l’image en français, le modèle de doc traduit la demande avant de la confier à ComfyUI.
Sur une carte de 4 Go, compte une douzaine de secondes par image : de quoi faire des icônes et des pictogrammes
simples. Pour un schéma, demande plutôt du Mermaid : Stable Diffusion ne sait pas écrire de texte lisible.

Avec la génération d’images, l’outil **Créer une icône** fait une icône prête à l’emploi : l’image est détourée, ramenée aux
couleurs de la charte et rendue en SVG, à télécharger depuis la réponse.

## Dossiers et partage avec ton équipe

Trois dossiers t’attendent dans la barre latérale : **Procédures**, **Dépannage** et **Comptes rendus**. Chacun a sa consigne,
que Hibou suit dans les conversations que tu y ranges. Renomme-les, réécris la consigne ou supprime-les : ils ne reviennent pas.

Un dossier se partage avec une de tes équipes, jamais plus large. **Tout ce qu’il contient devient lisible par l’équipe**, y
compris ce que tu y ajoutes ensuite : la fenêtre de partage le rappelle. Les documents joints au dossier restent soumis aux
droits de chacun. Quand tu quittes une équipe, le partage avec elle est retiré.

Tes souvenirs restent à toi : personne d’autre ne lit ceux que tu as rangés dans le dossier, et une fois le dossier partagé, le chat n’y
utilise plus ni tes souvenirs, ni tes autres conversations. Ce qu’une réponse disait déjà en clair reste lisible : relis avant de partager.

Pour changer les dossiers proposés à tous, un administrateur ajoute `dossiers.json` à la racine de `hibou-docs`.

## Quand il faut attendre

Une carte ne traite qu’une demande à la fois par modèle. Quand d’autres demandes passent avant la tienne, le chat l’annonce ;
le message disparaît dès que la réponse commence. Si le serveur du modèle est arrêté (maintenance), le chat le dit aussi.

## Longues conversations

Une longue conversation n’est jamais coupée : quand elle dépasse 70 % du contexte du modèle, les anciens échanges sont résumés
et les quatre derniers messages restent tels quels. Le bouton « Compression du contexte » de la barre de saisie arrête ce
résumé pour la conversation en cours ; le réglage personnel « Ne jamais compresser mes conversations » l’arrête toujours.

## Souvenirs

Hibou ne retient rien de lui-même. Pour qu’il garde une information d’une conversation à l’autre, commence ton message par
**« Souviens-toi que … »** ; pour l’effacer, **« Oublie que … »** suivi de quelques mots du souvenir. Il ne se sert ensuite que des souvenirs
qui concernent ta question. Tu les vois, les effaces ou coupes la fonction dans **Réglages, Personnalisation, Mémoire**.

Tes souvenirs sont à toi seul. Dans une conversation partagée et dans une tâche planifiée, Hibou ne s’en sert pas.

## Recherche approfondie

Sous une réponse, le bouton **Recherche approfondie** (la loupe) reprend ta question en plusieurs recherches : documentation, matériel, code et
tickets de la forge. Le rapport s’ajoute sous la réponse, avec ses sources numérotées ; il ne cite que ce que tu as le droit de lire et
dit ce qui n’a pas répondu. Clique de nouveau pour le refaire. Les boutons d’export le prennent avec la réponse.

## Tâches planifiées

Le chat sait poser une demande à Hibou à heure fixe : clique ton nom en bas à gauche, **Automatisations**, puis donne une
demande, un modèle (« Hibou ») et un horaire. La réponse arrive dans une conversation. Pour la recevoir ailleurs, termine le **nom** de
l’automatisation par l’un de ces mots entre crochets :

| Nom | La réponse arrive |
| --- | --- |
| `Bilan du lundi` | dans le chat |
| `Bilan du lundi [notification]` | aussi en notification, sujet des administrateurs |
| `Bilan du lundi [ticket hibou/suivi]` | aussi en ticket dans ce dépôt, au nom de `hibou-redac` |

Une tâche ainsi nommée qui échoue, ou dont le ticket est refusé, le dit par notification. Une tâche travaille avec les droits de
la personne qui l’a créée. Seul l’administrateur du chat peut en créer ; pour ouvrir la fonction à d’autres, coche « Automatisations » dans les
permissions d’un groupe (Administration, Utilisateurs, Groupes). Ces personnes pourront alors envoyer une notification aux
administrateurs et écrire un ticket dans tous les dépôts de l’équipe Hibou.

## Sur téléphone

Le chat s’adapte aux petits écrans : la barre latérale se replie et la zone de saisie reste en bas.

# 8. Publier la documentation

La documentation suit le même chemin qu’un code : brouillon, pull request, contrôle, relecture, fusion par une personne.

1. Dans le chat, Hibou rédige le document. Quand tu le valides, le bouton **Publier** sous la réponse (ou ta demande) crée une
   branche `redaction/<personne>/…` et une pull request dans `hibou-docs`, à ton nom. Si le document existe déjà, c’est une
   nouvelle version qui est proposée.
2. Le **runner** contrôle le style Markdown, les sections du gabarit et les schémas.
3. Le **relecteur** donne un avis consultatif, ligne par ligne, avec la gravité de chaque point.
4. Une autre personne corrige si besoin, **approuve et fusionne**.
5. Le site `docs.<domaine>` est reconstruit et la base du chat resynchronisée : Hibou répond
   désormais avec cette page comme source.

![Pull request ouverte depuis le chat, avec l’avis du relecteur](../captures/0.23.0/forge-pull-request.png)

![Le document proposé, dans l’onglet « Fichiers modifiés »](../captures/0.23.0/forge-pull-request-fichiers.png)

> Le relecteur est **consultatif** : avec un petit modèle, certains points sont discutables. La décision reste humaine.

## Documenter un dépôt

Demande à **Hibou** : « Documente le dépôt `modele-projet` » (n’importe quel dépôt de l’organisation). Pas de modèle à
choisir : Hibou passe le nom du dépôt à un enchaînement fixe, toujours le même. Il lit son code dans Forgejo (README, manifestes, Dockerfile, workflows, puis les sources, 40 000 caractères au plus),
rédige la **fiche technique** et le **document d’architecture** avec les gabarits de `hibou-docs` (modèle de code de dev, sinon
celui de doc), marque « À compléter » ce que le code ne dit pas, et ouvre une seule pull request pour les deux, à ton nom.
Il te donne le lien de la pull request. Compte une minute environ. Relis avant de fusionner : le modèle décrit ce qu’il a lu, pas ce qu’il n’a pas vu.

### Inventaire vivant et pages à revoir

Chaque fiche rédigée par Hibou note dans son en-tête le dépôt et le commit lus (`source: hibou/<dépôt>@<commit>`). Chaque
nuit à 1 h 30, forge compare ce commit au code actuel : si le dépôt a changé, Hibou refait la fiche et le document
d’architecture en pull request « mise à jour par l’inventaire vivant » (trois dépôts par nuit au plus, jamais deux pull
requests ouvertes pour un même dépôt). Le responsable et la date de revue posés à la main sont gardés.

Deux champs facultatifs dans l’en-tête de n’importe quelle page de `hibou-docs` :

```yaml
responsable: emma        # compte Forgejo chargé de la page
revue: 2027-06-30        # date de la prochaine relecture
```

Un ticket unique **« Pages à revoir »** dans `hibou-docs` liste chaque nuit les pages dont la date de revue est passée,
celles qui n’ont pas bougé depuis douze mois (sans date de revue ; voir l’âge maximal ci-dessous), celles dont le code source a changé, celles dont le dépôt
a été supprimé et celles citées dans des réponses mal notées du chat ; les responsables y sont assignés. Il se ferme seul quand la liste est vide. Le nombre de pages à revoir
est aussi dans Grafana (`hibou_pages_a_revoir`). Pour voir la liste sans rien changer :
`sudo hibou-inventaire --essai` sur forge.

**Âge maximal.** Un fichier `.revue-mois` (un nombre de mois) posé dans un dossier de `docs/` vaut pour ce dossier et ses
sous-dossiers ; l’en-tête `revue-mois: 6` d’une page l’emporte. Sans rien, c’est douze mois. Dès qu’une page est dans le
ticket, l’alerte **PagesARevoir** prévient les administrateurs.

### Pages réservées à une équipe

Une page dont l’en-tête porte `equipe: rh`, ou tout un dossier qui contient un fichier `.equipe` (une équipe Forgejo par
ligne), n’est lisible que par les membres de ces équipes et par les administrateurs. Le site renvoie « accès refusé » aux
autres, la recherche du site ne leur propose pas la page, elle n’est pas copiée sur le partage hors ligne, et le chat ne
s’en sert que pour les membres (une base de connaissances par équipe, « Hibou · Documentation · rh »).

![Page réservée à l’équipe rh, vue par un de ses membres](../captures/0.23.0/docs-page-reservee.png)

### Procédures réutilisables

Une procédure relue peut se lancer d’un mot. Ajoute `reutilisable: oui` à l’en-tête d’une page au gabarit « procédure » de
`hibou-docs`, et si tu veux `description:` (une phrase, affichée dans la liste), puis fais-la relire comme d’habitude. Après la fusion :

- **dans le chat**, `/` puis quelques lettres du titre : choisis-la dans la liste, ajoute ta demande (« fais-le pour srv-1 ») et envoie.
  Le nom écrit en entier sans le choisir ne joint rien ;
- **dans Hibou · Code**, `/procedure-<nom de la page>`. L’agent peut aussi la choisir seul quand elle correspond à ta demande. La
  page web la connaît en 5 minutes environ, après la réponse en cours ; un poste, au lancement suivant de `hibou-code`.

Hibou suit les étapes dans l’ordre et demande ton accord avant de supprimer, d’arrêter ou de remplacer quelque chose. Dans le chat, il
te guide et n’exécute rien. Une page réservée à une équipe n’est proposée qu’à ses membres, dans le chat seulement. Retirer la ligne
de l’en-tête, ou la page, retire la procédure.

L’agent ne se voit proposer que ces procédures. Relis un dépôt inconnu avant d’y lancer l’agent.

### Gabarits

Les gabarits sont les fichiers `templates/<type>.md` de `hibou-docs`. Hibou les lit à chaque demande : une section ajoutée
ou renommée par pull request sert dès la fusion, dans le chat, dans le bouton Relire et dans le contrôle du runner.

### Ranger la documentation du matériel

Le dépôt `hibou/materiel` de la forge garde les manuels, fiches techniques, guides d’installation et photos de plaque
signalétique de ton matériel. Glisse tes fichiers dans son dossier `a-ranger/` (**Ajouter un fichier → Téléverser un
fichier**) : toutes les 5 minutes, Hibou lit chaque document, en tire le constructeur, le modèle, le type de document et sa
version, et le range dans `<constructeur>/<modèle>/` sous un nom normalisé (`fiche-technique-2.1.pdf`). Un fichier déjà
rangé (même contenu) est écarté. En cas de doute, le document va dans `a-verifier/` avec une question à côté. Une photo de
plaque est lue par le même modèle que les images du chat ; si elle reste illisible, elle va dans `a-verifier/`, avec ce
que son nom suggère. Le README de la racine et celui de chaque
constructeur listent ce qui est rangé, et le chat répond sur ces documents (base « Hibou · Matériel »).

![Le dépôt materiel : documents rangés par constructeur, à vérifier, et l’index](../captures/0.24.0/materiel-depot.png)

### Importer des documents existants

Dépose tes anciens documents (Word, PowerPoint, PDF, scannés compris, draw.io, Markdown, texte) dans le dépôt **`hibou-import`**, par
l’interface de Forgejo ou par git. Toutes les 5 minutes, Hibou en prend trois : il devine le type de document, le réécrit
fidèlement sur le bon gabarit et ouvre une pull request par document dans `hibou-docs`. L’original passe dans `traites/`
(avec le lien de la pull request) ou dans `en-echec/` avec la raison. Un PDF scanné est lu par reconnaissance de
caractères (60 pages au plus par document) : la pull request le signale, relis-y surtout les chiffres, les adresses et les
numéros de série.

### Questions fréquentes

Chaque lundi, Hibou regroupe les premières questions posées au chat les 30 derniers jours. Un sujet demandé par **au moins
trois personnes** apparaît dans le ticket « Questions fréquentes » de `hibou-docs`, avec un titre neutre, la page la plus
proche si elle existe et un lien « Rédiger avec Hibou ». Le ticket ne contient ni question telle quelle, ni nom, ni date.

Le même ticket, trié par ce qui est à écrire d’abord, dit aussi quels sujets n’ont **aucune page** et lesquels sont restés
**sans réponse** (Hibou ne savait pas, ou la réponse a été mal notée). Grafana en montre l’évolution. Même règle des trois
personnes : en dessous, rien n’apparaît.

### Partage réseau hors ligne

Avec le composant **partage** (décoché par défaut), la documentation est aussi copiée sur un partage Windows en lecture
seule : `\\forge.<domaine>\documentation`, compte `lecture` (mot de passe dans `/root/hibou-acces.txt` sur forge).
Le dossier `site` s’ouvre sans serveur (`site/index.html`, recherche comprise) : à copier sur un poste ou une clé pour
consulter les procédures même quand forge est arrêté. Le dossier `markdown` contient les sources. La copie est refaite à
chaque publication. SMB3 chiffré seulement, réseaux privés seulement (`HIBOU_PARTAGE_RESEAUX` pour restreindre).

![La recherche dans le site de documentation](../captures/0.23.0/docs-recherche.png)

![Les dépôts de l’organisation Hibou dans Forgejo](../captures/0.23.0/forge-organisation.png)

![Une page publiée sur le site de documentation](../captures/0.23.0/docs-page.png)

# 9. Développer avec l’agent

Ouvre `https://<domaine>/espace/` (ou `https://accueil.<domaine>/espace/` si ton domaine est celui de l’Active Directory) :
une seule page, deux onglets **Chat** et **Code**, une seule connexion Forgejo.
L’onglet Code (équipe `dev`) est **ta** instance OpenCode, aussi joignable par `https://code.<domaine>`.

![L’espace de travail : onglets Chat et Code dans la même page](../captures/0.23.0/espace-chat.png)

![L’onglet Code : ton instance OpenCode](../captures/0.23.0/espace-code.png)

Ouvre le dossier `/workspace`, crée une session et décris ce que tu veux.

L’agent lit ses consignes (hors ligne, miroir, règles de Forgejo), puis :

1. crée le dépôt s’il n’existe pas (branche `main` protégée, `.gitignore`) ;
2. travaille sur une branche `agent/<numéro>-<sujet>` (le numéro du ticket, s’il y en a un), installe ce qu’il faut **par le miroir** et lance les tests ;
3. pousse et ouvre la pull request « Demandé par @<toi> » ; le relecteur commente, une personne fusionne.

**Mode auto (sans questions).** Par défaut, l’agent te demande ton accord avant les commandes qui ne sont pas courantes.
Pour qu’il ne demande plus, passe en mode **auto** avec la touche `Tab` (dans le terminal comme dans la page web ; `Tab`
encore pour revenir à « build » ou « plan ») : il modifie et lance ses commandes seul. Les refus restent : pas de push direct
sur `main`, pas de `sudo` ni d’`apt`, pas de lecture des secrets, pas de suppression de `.git`, et gitleaks bloque toujours un secret au push.

![Une session de l’agent de code : dépôt créé, tests écrits, pull request ouverte](../captures/0.23.0/opencode.png)

Garde-fous : pas de push direct sur `main`, conteneur sans droits root, refus d’office de `sudo`, `apt` ou de
l’affichage des secrets ; les autres commandes te sont soumises avant de s’exécuter.

**Nouveau projet.** `forgejo-nouveau-depot <projet> <langage>` crée le dépôt depuis un modèle prêt à l’emploi, avec un
test qui passe et la CI : `python`, `node`, `go`, `java` (Maven, JUnit 5), `java-gradle` (Gradle, JUnit 5),
`rust` (Cargo) ou `dotnet` (solution .NET 10, xUnit). Toutes les dépendances viennent du miroir de forge : Maven et
Gradle par le registre Maven, Cargo par le registre Cargo (crates listées dans `miroir.d/cargo-crates.txt` à la
préparation du bundle). Gradle s’utilise sans wrapper : la commande `gradle` de l’image est déjà réglée sur le miroir.

**Dans ton éditeur.** L’installateur d’éditeur de ton dépôt `poste-opencode` (`INSTALLER-EDITEUR.cmd` ou
`INSTALLER-EDITEUR.sh`, à part de celui d’OpenCode) te laisse un éditeur prêt à l’emploi, sans Internet : si VS Code est
absent, il installe **VSCodium** (VS Code libre, sans télémétrie ni mise à jour par Internet ; ses menus sont en anglais, faute de paquet français pour sa version), les thèmes **Hibou Nuit** et **Hibou Brume** (choisis selon le réglage clair ou sombre du poste), puis l’extension **Continue** branchée sur Hibou · Code : chat, modifications proposées à accepter ou refuser, et complétion
en ligne. Continue est aussi ajouté aux IDE JetBrains installés. Au premier lancement, il peut proposer des clés de services externes :
ferme cette carte, Hibou n’en a pas besoin.

**Piloter ton poste depuis la page web (`/remote`).** Dans OpenCode lancé par `hibou-code`, tape `/remote` : la session
devient pilotable depuis `https://code.<domaine>/hibou-poste/`, au bureau comme au téléphone. **Ouvrir** reprend la même
conversation en direct, synchronisée dans les deux sens ; les commandes tournent sur le poste, avec ses fichiers et ses outils,
et les demandes d’autorisation s’affichent des deux côtés. Un bandeau rappelle le poste piloté et ramène à ton espace du
serveur. `/remote` de nouveau coupe, fermer le terminal aussi ; `hibou-remote par-defaut oui` l’ouvre à chaque `hibou-code`.

- Le poste ouvre une seule connexion sortante, SSH vers forge, avec sa propre clé, inscrite par ta clé personnelle ; elle se
  rétablit seule après une coupure ou une veille. Le compte côté forge ne permet que ce tunnel, vers tes ports seulement.
- OpenCode reste sur le poste, en écoute sur `127.0.0.1` avec un mot de passe tiré à chaque lancement, que le navigateur ne
  voit jamais. Seule la personne connectée voit et ouvre ses postes ; chaque ouverture est journalisée.
- Client SSH nécessaire (présent sous Linux et Windows 10 ou 11, « Client OpenSSH »), et le port TCP 22 de forge ouvert
  depuis le poste. Sinon, `/remote` le dit et réessaie seul. Compte retiré ou nouvelle clé : clés de poste retirées, tunnels coupés.
- **Poste éteint ensuite :** `/remote copier` copie la conversation dans ton espace du serveur, sur le même dépôt s’il y est
  cloné ; c’est aussi ce que fait `/remote` hors de `hibou-code`.

![VSCodium et Continue sous Windows : question à Hibou · Code et complétion en gris, en Brume](../captures/0.25.0/poste-completion.png)

![Le même éditeur en Nuit](../captures/0.25.0/poste-vscodium-sombre.png)

**Hibou · Code dans le terminal.** Même thème que la page web, consignes en français : lance `hibou-code` dans ton projet,
le hibou et le slogan s’affichent, puis OpenCode (`opencode` marche aussi). Ses menus restent ceux d’OpenCode, en anglais.

![Le terminal du poste : hibou-code, puis OpenCode aux couleurs de Hibou](../captures/0.20.0/terminal-hibou-code.png)

## Confier un ticket à l’agent

Sans ouvrir OpenCode : pose l’étiquette **`hibou`** sur un ticket. Dans les 2 minutes, l’agent le prend
(étiquette `hibou-en-cours`), travaille dans une instance à part. Si la demande est floue, il pose ses questions dans le
ticket (étiquette `hibou-questions`) et attend : réponds, puis remets l’étiquette `hibou`. Il corrige sa pull request jusqu’à
une CI verte avant de la soumettre à la relecture. Il ouvre la pull request liée au ticket ; le ticket passe
en `hibou-fait`, avec un commentaire qui donne le lien et la durée, ou en `hibou-echec` avec la raison. Seule l’équipe `dev`
(ou un administrateur) peut confier un ticket : une étiquette posée par quelqu’un d’autre est retirée, avec un commentaire.

## Tests à chaque pull request

Un projet créé par l’agent (ou dans Forgejo depuis le dépôt modèle `modele-projet`) lance ses tests à chaque pull request,
sur le runner `hibou-ci` : `make test` s’il y a une cible `test`, sinon pytest (dossier `tests/`, fichiers `test_*.py` ou
`*_test.py`), `npm test`, `go test`, `mvn test` et `dotnet test`. Les dépendances viennent du miroir. Le relecteur commence son avis par le résultat
(« **Tests** : tests réussis » ou « tests en échec ») et, en cas d’échec, par la cause probable tirée du journal des tests.

Le relecteur donne ensuite un **résumé** de la pull request, puis ses remarques **en commentaires sur les lignes concernées**,
chacune avec sa gravité (bloquant, important, mineur). Un push pendant une relecture est relu juste après.

Un second job, **`securite`**, tourne sans Internet : `gitleaks` cherche les secrets oubliés (jetons, mots de passe, clés,
masqués dans le journal) et `osv-scanner` les dépendances qui ont des failles connues, d’après la base de failles PyPI, npm, Go, Maven, NuGet et crates.io
apportée par le bundle (alerte si elle a plus de 60 jours : refais `telecharger` puis `mettre-a-jour forge`). L’agent lance
aussi `gitleaks` avant d’ouvrir sa pull request.

Le même job lance aussi **Trivy** (failles connues des dépendances et mauvaises configurations : Dockerfile, fichiers
compose, Terraform…) et **Semgrep** (code à risque : `shell=True`, requêtes SQL construites à la main, conteneur lancé en
root…). Leurs règles et bases viennent elles aussi du bundle, sans compte ni accès réseau ; un dépôt sans rien à analyser
passe sans erreur.

**Fiche technique.** À chaque fusion sur `main`, un troisième job réécrit la page « Fiche technique » du wiki du dépôt :
langages, fichiers de dépendances, commandes de test et de build, arborescence courte et résultats des trois analyses.
Rien n’est commité dans le dépôt.

![Fiche technique d’un dépôt d’essai, dans son wiki](../captures/0.23.0/forge-fiche-technique.png)

## Mises à jour de dépendances

Chaque lundi, Hibou relit les `requirements*.txt` de chaque dépôt. Quand le miroir a une version stable plus récente d’un
paquet figé (`paquet==version`), il ouvre la pull request « Mise à jour des dépendances », avec un tableau avant/après ; la
CI dit si les tests et la sécurité passent, une personne décide. Tant qu’elle reste ouverte, cette pull request est tenue à
jour au lieu d’en ouvrir une autre. Les versions viennent du miroir : pour en avoir de plus récentes, refais `telecharger`.

## Autocomplétion

Un petit modèle de complétion (« FIM ») tourne en permanence sur dev, à côté du LLM ; il répond en moins d’une seconde le plus souvent.
Les éditeurs s’y branchent avec ta clé personnelle, à l’adresse `https://llm-dev.<domaine>`.

## Miroir

Les dépôts pip, npm, Maven, NuGet, Cargo, Go, Debian, RPM, git et les images Docker du miroir sont publiés dans Forgejo ;
l’agent et la CI sont déjà réglés pour s’en servir. Un paquet absent : ajoute-le aux listes de `miroir.d/`
(`maven-packages.txt`, `nuget-packages.txt`…), puis `telecharger` et `mettre-a-jour forge`. Quand quelqu’un demande un
paquet que le miroir n’a pas, l’alerte **DependanceManquante** le nomme dans Grafana.

![Les paquets du miroir dans Forgejo](../captures/0.23.0/forge-paquets.png)

![Pull request d’un projet Java : tests et sécurité passés hors ligne par le miroir](../captures/0.23.0/forge-pr-java.png)

# Partie C — Exploitation {.partie}

Les chapitres 10 à 14 couvrent la supervision, les sauvegardes, les mises à jour, la sécurité et le dépannage ; le chapitre 15 liste les commandes.

# 10. Supervision et alertes

Grafana (`supervision.<domaine>`) propose huit tableaux Hibou.

![« LLM en direct » : modèles chargés, file d’attente, contexte, débit, usage par personne](../captures/0.23.0/supervision-llm.png)

![« Évaluation des modèles » : taux de réussite et débit par serveur](../captures/0.23.0/supervision-eval.png)

![« Agent de code » : tickets confiés à l’agent, dépendances, base de failles](../captures/0.23.0/supervision-agent.png)

![« Dev » : durée des CI, pull requests en attente, résultats d’analyse par dépôt](../captures/0.23.0/supervision-dev.png)

| Tableau | À regarder |
| --- | --- |
| Vue d’ensemble | machines joignables, âge de la dernière sauvegarde, température et mémoire des cartes, disques, processeurs ; derniers diagnostics et essais (échecs, âge en jours), contrôles à regarder (vide quand tout est passé) |
| LLM en direct | file d’attente, contexte utilisé, tokens par seconde, attente et usage par personne |
| Évaluation | notes et débit de chaque modèle, évolution |
| Agent de code | tickets confiés à l’agent (faits, en échec, refusés), durée moyenne, part de réussite ; mises à jour de dépendances en attente ; âge de la base de failles |
| Qualité des réponses | part d’avis positifs par modèle, avis donnés, raisons des avis négatifs, part des réponses notées, évolution sur 7 jours |
| Consommation électrique | puissance des cartes et des serveurs maintenant et dans le temps, énergie sur 24 h et 30 jours |
| Dev | durée médiane des CI et échecs, pull requests ouvertes et la plus ancienne, failles, code à risque et secrets par dépôt (lus dans la fiche technique), âge des règles Semgrep et des bases Trivy |
| Usage par équipe | questions posées, temps de calcul des cartes, documents publiés et pull requests par équipe sur 30 jours ; questions sur 7 jours ; personnes derrière chaque barre |

**Qualité des réponses.** Sous chaque réponse du chat, pouce levé ou baissé (avec une raison au choix) : Hibou relève ces avis toutes
les 15 minutes, par modèle, sans le texte, le commentaire ni le nom de la personne. Le détail reste dans Open WebUI
(Administration → Évaluations), pour les administrateurs ; les commentaires sont aussi dans l’onglet « Avis » de la page d’administration,
sans nom. Hibou ne garde pas la copie de la conversation qu’Open WebUI joint à chaque pouce ; les copies d’avant sont effacées à la mise
à jour, sans retour possible. Les conversations, les notes, les raisons et les commentaires restent. Plus de 30 % d’avis négatifs sur une semaine (10 avis au moins) déclenche
une alerte, et une page de `hibou-docs` citée dans deux réponses mal notées en 30 jours rejoint le ticket « Pages à revoir ». Le tableau montre aussi la part d’avis positifs par base de connaissances citée et les pages citées
dans des réponses mal notées sur 30 jours : ce qu’il faut compléter en premier.

**Usage par équipe.** Toutes les heures, Hibou compte par équipe Forgejo (doc, dev…) les questions posées au chat, le temps
de calcul des cartes pour leurs réponses, les documents publiés (bouton « Publier », une fois fusionnés) et les pull requests
ouvertes. Aucun nom : une équipe de moins de 3 personnes est regroupée dans « autres équipes », et ce groupe n’est pas affiché
s’il reste sous 3 personnes. Une personne de deux équipes compte dans les deux. Les comptes de service (relecture, paquets,
lecture) sont ignorés.

![« Usage par équipe » : questions, temps de calcul, documents publiés et pull requests par équipe](../captures/0.23.0/supervision-usage.png)

**Consommation électrique.** Hibou mesure, il ne bride jamais : aucune limite de puissance n’est posée sur les cartes ni sur
les serveurs. La puissance des cartes est relevée d’office. Pour le serveur entier, Hibou lit chaque minute sa carte
d’administration (Redfish), avec un compte **en lecture seule** que tu crées sur cette carte. Sur chaque hôte
Proxmox concerné, en root :

```
install -d -m 700 /etc/hibou
printf 'URL=https://<adresse de la carte d’administration>\nCOMPTE=<compte lecture seule>\n' > /etc/hibou/bmc.conf
read -rs -p "Mot de passe : " m && printf '%s\n' "$m" > /etc/hibou/bmc.secret && chmod 600 /etc/hibou/bmc.secret
```

Ajoute `CA=/chemin/ca.pem` dans `bmc.conf` si la carte a un certificat signé par ton autorité ; sinon son certificat d’usine
est accepté tel quel. La prochaine `hibou mettre-a-jour` de l’hôte (ou `preparer`) active le relevé. Sans ce fichier, seules
les cartes sont mesurées et le tableau l’indique. L’énergie est la somme des mesures minute par minute : les heures où une
machine est éteinte ne comptent pas.

Le seuil d’alerte de température des cartes (85 °C) est tracé en pointillés rouges dans « Température GPU ».
Chaque lundi à 8 h, **« Hibou cette semaine »** résume pour les administrateurs l’usage par personne, les évaluations, les
sauvegardes et les alertes (ntfy) ; `hibou semaine --afficher` sur forge le montre à l’écran.

Les alertes (service arrêté, machine injoignable, sauvegarde en retard, file bloquée, attente longue, contexte saturé, carte trop chaude, disque presque plein, erreur SMART, évaluation en recul, modèles en recul, réponses mal notées, contrôle en échec, base de failles ancienne…) arrivent aux
administrateurs dans **ntfy** (`alertes.<domaine>`) ; l’équipe reçoit les avis « PR à relire ».

**Service arrêté.** Chaque minute, forge appelle le chat, la forge, l’agent de chaque personne et la documentation, par la même
adresse que toi. Sans réponse pendant 5 minutes, l’alerte `ServiceArrete` dit lequel ; « Services de forge », dans la vue
d’ensemble de Grafana, montre les arrêts passés. Les notifications passent elles aussi par forge : si Caddy ou ntfy s’arrête,
elles n’arrivent qu’à son retour.

**De l’alerte à la procédure.** Chaque notification d’alerte se termine par « Procédure : https://docs.<domaine>/alertes/<Nom>/ ».
Si une page de la documentation déclare cette alerte dans son en-tête (`alertes: [SauvegardeEnRetard]`), le lien y mène.
Sinon, la page propose **« Rédiger la procédure avec Hibou »** : le chat s’ouvre avec la demande prête (nom et message de
l’alerte) ; Hibou rédige la procédure avec la ligne `alertes:` dans l’en-tête. Une fois publiée, les prochaines
notifications y mènent directement.

![Alerte sans procédure : Hibou propose de la rédiger](../captures/charte-3/alerte-nuit.png)

## Hibou · Infra

Chaque nuit, dans une plage horaire (01:00-05:00 par défaut), forge **lit** l’infrastructure sans rien changer et publie au
matin un rapport dans le dépôt `hibou/hibou-nuit` (ticket « Rapport du matin du … ») avec une notification ntfy.

| Lu | Comment |
| --- | --- |
| Cluster Proxmox | nœuds, quorum, VM et conteneurs, stockages ; jeton en lecture seule (rôle PVEAuditor) |
| Supervision | alertes actives de Prometheus |
| Annuaire | joignable, date de fin du certificat |
| Équipements déclarés | SSH (compte en lecture seule), SNMP v2c ou API en lecture |

Le rapport commence par ce que Hibou a relevé lui-même (anomalies, changements depuis la nuit précédente, lectures en
échec), puis l’analyse du modèle de dev : anomalies par gravité, écarts en clair, **actions proposées**, qu’une personne
valide ; aucune n’est faite. Les lectures sont gardées dans le dépôt : l’historique des configurations de chaque équipement.

Sur l’hôte de forge :

```bash
./hibou nuit activer                 # jeton Proxmox en lecture seule, plage 01:00-05:00
./hibou nuit ajouter                 # nom, ssh/snmp/api, adresse, compte, commandes (secret au clavier)
./hibou nuit plage 22:00-05:00       # autre plage horaire
./hibou nuit essai                   # une passe tout de suite, rapport publié
./hibou nuit arreter                 # arrêt d’urgence (aussi « hibou-nuit arreter » sur forge) ; « reprendre » relance
```

Pour un équipement SSH : crée un compte sans droits d’écriture et pose dessus la clé publique que l’installation affiche.
Toute commande d’écriture est refusée avant l’envoi ; chaque lecture va au journal d’audit.

![Rapport du matin : relevé de Hibou, puis analyse et actions proposées](../captures/0.21.0/nuit-rapport.png)

### Parc matériel et vulnérabilités

Chaque nuit, Hibou tire des mêmes lectures le constructeur, le modèle, le numéro de série et la version de chaque équipement
déclaré, et les écrit dans `PARC.md` du dépôt `hibou-nuit`. Pour un équipement en SSH, `show version` doit être dans ses
commandes. Dans le chat, cite un numéro de série, un nom, un modèle ou une version : Hibou répond avec la ligne du parc,
aux seules personnes dont l’équipe lit ce dépôt.

Chaque version est comparée à la base des vulnérabilités du NIST, prise par `hibou telecharger` et embarquée dans le bundle. Le
rapport du matin annonce une vulnérabilité grave une seule fois, celles déjà exploitées d’abord ; `PARC.md` garde le total.

- « possible » : la version est concernée, pas forcément ta configuration. L’avis du constructeur tranche ;
- « non vérifié » : modèle ou version absent de la base. Ce n’est pas « aucune vulnérabilité » ;
- la base a l’âge du bundle (date en tête de `PARC.md`) : pour la rafraîchir, `telecharger` puis `mettre-a-jour forge`.

### Actions faites seul (palier 2)

Tu peux permettre à Hibou · Infra quelques actions sûres, une par une ; sans permission, il reste en lecture seule.

| Action | Ce que fait Hibou |
| --- | --- |
| `relancer-conteneur` | relance un conteneur de Hibou arrêté sur une erreur (un conteneur arrêté exprès reste arrêté) |
| `relancer-tache` | relance une tâche ou une minuterie de Hibou en échec ; la sauvegarde hors cluster gagne une relance 20 min après un échec |
| `nettoyer-disque` | au-delà de 85 % sur forge : images Docker sans étiquette, cache de construction, journaux de plus de 14 jours |
| `relancer-sauvegarde` | relance la sauvegarde Proxmox ratée d’un invité dans les dernières 24 h, vers le stockage de sa sauvegarde planifiée (jeton à part, rôle `HibouNuitSauvegarde`) |

```bash
./hibou nuit actions relancer-conteneur,relancer-tache,nettoyer-disque,relancer-sauvegarde
./hibou nuit actions aucune          # retour à la lecture seule
```

Chaque action ne se fait que dans la plage horaire, une fois par cible et par nuit ; l’arrêt d’urgence coupe aussi les
actions. Tout va au journal d’audit, et le rapport du matin les liste dans « Fait seul cette nuit », réussies ou non.

### Changements préparés la nuit, validés le matin (palier 3)

Pour un changement sur un commutateur, ouvre un ticket dans `hibou/hibou-nuit` et étiquette-le **à préparer** : « Mets
le port Gi1/0/5 de sw1 sur le VLAN 30 (téléphones) ». La nuit, Hibou le prépare ; le matin, tu appliques en un clic.

1. **Lire et préparer.** Le modèle de dev écrit un court script Python contre une API de lecture (configuration en
   cours, commandes `show`). Le script tourne dans un **bac à sable** : conteneur sans réseau, sans identifiant, en
   lecture seule, 3 minutes et 40 appels au plus. Ses appels passent par un courtier qui détient le compte de lecture,
   refuse toute commande d’écriture et journalise tout. Seul le résultat revient au modèle.
2. **Proposer.** Le script ne change rien : il choisit une **action typée** du catalogue et ses paramètres. Hibou
   calcule lui-même la différence avec la configuration lue, les lignes à envoyer et le **retour arrière**, puis
   commente le ticket (étiquette « à valider ») et l’annonce dans le rapport du matin, section « À valider ce matin ».
3. **Valider.** Page d’administration, onglet **Infra** : la différence, le risque, le retour arrière, et deux boutons,
   **Appliquer** et **Refuser**. L’hôte Proxmox vérifie la demande signée, puis forge relit la configuration (si elle a
   changé depuis la nuit, la proposition est périmée), envoie les lignes par le compte d’écriture, relit et contrôle.
   Contrôle raté : le retour arrière part seul. Le résultat et le nom de la personne vont au ticket et au journal d’audit.

![Onglet Infra : un changement préparé, la différence, le retour arrière, Appliquer ou Refuser](../captures/charte-3/admin-infra-nuit.png)

**Palier 4 : appliquer seul.** Le fichier `autonomie.json` du dépôt `hibou-nuit` dit, par action typée et par équipement
(`*` pour tous), si Hibou applique seul la nuit (`"mode": "seul"`) ou attend ta validation (`"attendre"`). La règle la
plus précise gagne ; à égalité, « attendre ». Une action à risque élevé n’est appliquée seule que par une règle qui la nomme.
Change ce fichier par pull request : il est relu comme le catalogue. Avant chaque changement, Hibou garde la configuration
de l’équipement ; si le contrôle échoue, il revient en arrière seul. Le matin, l’onglet Infra montre chaque changement
appliqué seul avec **Revenir en arrière**, et le bouton **Arrêter** coupe tout de suite Hibou · Infra.

| Action typée | Effet (syntaxe IOS : Cisco, Aruba-CX, ProCurve, Dell…) | Risque |
| --- | --- | --- |
| `vlan-ajouter` | crée un VLAN nommé (2 à 4094) | faible |
| `port-description` | change la description d’un port | faible |
| `port-acces-vlan` | met un port en accès sur un VLAN (retour : l’ancien VLAN) | moyen |
| `port-activer` / `port-desactiver` | `no shutdown` / `shutdown` | moyen / élevé |

**Il suit ta documentation.** Avant de préparer, Hibou cherche dans `hibou-docs` et `materiel` comment ce matériel se règle et
quelles sont les règles de la maison, puis cite les pages dans le ticket. Pour suivre d’autres dépôts :
`hibou nuit docs hibou/hibou-docs,hibou/materiel,equipe/reseau` (`aucun` pour ne rien lire). Une page dit comment faire, jamais
quoi faire : elle n’ajoute aucun droit. Si une page consultée n’a pas été relue (dépôt sans approbation obligatoire, comme
`materiel`), le changement attend ton accord, même avec une règle « seul ». Les pages réservées à une équipe ne sont pas lues.

**D’autres équipements que Cisco et proches.** Quand Hibou rencontre une sorte d’équipement qu’il ne connaît pas (autre syntaxe
en SSH, ou API comme ClearPass ou OpenManage Enterprise), il la décrit d’après sa documentation et ouvre une pull request dans
`hibou-nuit` : une **famille** (`familles/<nom>.json`) et l’action demandée. Relis, fusionne : la nuit suivante, le changement
est préparé comme les autres. Exemple pour un contrôle d’accès lu par API :

```json
{"libelle": "ClearPass", "type": "api", "lecture": "/api/endpoint?limit=25", "equipements": ["nac1"]}
```

```json
{"libelle": "Changer le statut d’un poste", "famille": "clearpass", "risque": "moyen",
 "parametres": {"mac": "[0-9a-f]{12}", "statut": "Known|Unknown|Disabled"},
 "etat": "/api/endpoint/mac-address/{mac}", "avant": {"ancien": "status"}, "attendu": {"status": "{statut}"},
 "lignes": ["PATCH /api/endpoint/mac-address/{mac} {\"status\": \"{statut}\"}"],
 "retour": ["PATCH /api/endpoint/mac-address/{mac} {\"status\": \"{ancien}\"}"]}
```

Essaie toujours une nouvelle famille sur un équipement ou un poste de test. L’accès de lecture se donne à `hibou nuit ajouter`,
l’accès d’écriture à part avec `hibou nuit ecriture nac1` : un en-tête (`Bearer …`, `Basic …`) ou
`oauth2:/api/oauth:identifiant:secret` si l’équipement délivre des jetons. Sans accès d’écriture, Hibou prépare et n’applique pas.

**Action manquante.** Si aucune ne convient, Hibou la décrit (paramètres et leurs expressions, lignes, retour arrière,
lignes attendues, risque) et ouvre une **pull request** dans `hibou-nuit` (`actions/<nom>.json`). Une personne la relit
une fois ; à la fusion, elle rejoint le catalogue. Une action ne contient jamais de code, et les lignes qui effacent,
redémarrent ou touchent aux comptes et aux accès (`reload`, `erase`, `username`, `aaa`, `line vty`…) sont refusées.

```bash
./hibou nuit preparer oui                    # active la préparation (tickets « à préparer »)
./hibou nuit ecriture sw1 hibou-ecriture     # compte d’écriture de sw1, servi seulement après validation
./hibou nuit appliquer 20261215-1            # même chose que le bouton, depuis l’hôte (« refuser » aussi)
```

Le compte d’écriture a sa **propre clé** (`/srv/hibou/nuit/cle_ssh_ecriture.pub` sur forge, à poser sur l’équipement) :
la passe de nuit ne s’en sert jamais. L’arrêt d’urgence bloque aussi l’application.

**Tout révoquer d’un geste.** `./hibou nuit revoquer` arrête Hibou · Infra, supprime ses jetons Proxmox et détruit ses
clés SSH de lecture et d’écriture sur forge : plus aucun accès ne fonctionne, même si un équipement garde la clé publique.
Il reste à retirer ces clés et comptes des équipements. Pour repartir : `./hibou nuit activer`, puis poser les nouvelles clés.

## Journal d’audit

Forge tient un journal d’audit **sans contenu** : on y lit qui a fait quoi et quand, jamais ce qui a été écrit. Toutes les
5 minutes, il note :

- les connexions à Forgejo et les accès aux applications par la connexion unique (chat, OpenCode, Grafana), avec l’adresse ;
- les échecs de connexion à la forge (site, API, git), au chat et à la supervision, comptés par adresse (au-delà de 20 en 5 minutes, alerte) ;
- l’activité de Forgejo : push, pull requests ouvertes, approuvées, fusionnées (numéro seul, jamais le titre), dépôts créés ;
- les droits : compte créé, supprimé ou désactivé, administrateur donné ou retiré, ajout ou retrait d’une équipe ;
- l’usage du chat : nombre de réponses par personne et par modèle ;
- les commandes `hibou` d’administration lancées sur les hôtes (mise à jour, restauration, reconstruction…).

```bash
hibou audit              # 7 derniers jours
hibou audit 30 emma      # 30 jours, une personne
```

Le journal est dans `/srv/hibou/audit` sur forge, un fichier par mois, en **ajout seul** (`chattr +a` : rien ne s’efface ni
ne se réécrit sans le retirer d’abord), gardé 12 mois (`HIBOU_AUDIT_MOIS` dans `config.env`). Il part avec la sauvegarde
hors cluster et revient avec `hibou reconstruire`. Le diagnostic vérifie qu’il est tenu.

## Dossier de conformité (NIS2, ANSSI, RGPD)

Hibou tient un dossier de conformité qui reprend, mesure par mesure :

- les dix mesures de gestion des risques de **NIS2** (article 21, a à j) ;
- les **42 mesures du guide d’hygiène informatique de l’ANSSI** ;
- la **fiche de traitement RGPD** du chat et de la forge.

Pour chaque mesure : ce que fait Hibou, la **preuve relevée à l’instant** sur ton installation (dernière sauvegarde,
copie hors cluster, essai de restauration, journal d’audit, diagnostic, certificats, comptes, double authentification,
branches protégées…) avec son état (Vérifié, À regarder, Non tenu, Non relevé), et ce qui reste à la charge de
l’entreprise, marqué « À compléter » (analyse de risques, PSSI, procédure d’incident, référent, postes, réseau, locaux).

Le 1er de chaque mois à 6 h, forge refait la page `docs/conformite/dossier-de-conformite.md` et l’ouvre en pull request
dans `hibou-docs` si quelque chose a changé : relis, complète les « À compléter », fusionne. Pour l’avoir tout de suite,
avec un PDF daté à remettre à un auditeur :

```bash
hibou conformite --pdf     # pull request dans hibou-docs, et /root/hibou-conformite-AAAAMMJJ.pdf
```

Le dossier aide à préparer un audit ; il ne vaut pas certification.

# 11. Sauvegarde et restauration

- **forge** est sauvegardée chaque nuit à 3 h (vzdump, mode snapshot, 7 jours et 4 semaines gardés) ; Forgejo est
  exporté à 2 h. doc et dev se reconstruisent depuis le bundle.
- Au-delà de 26 h sans sauvegarde réussie : alerte `SauvegardeEnRetard` et point d’attention dans `hibou diagnostic`.
- Range le stockage de sauvegarde **hors** du disque des VM.

Essaie une restauration une fois, sans gêner la forge en service : `./hibou essai-restauration` (plus bas). Mesuré : 11 min pour
22 Go, puis 4 min de démarrage.

## Restaurer forge

Disque perdu, données effacées par erreur, instantané déjà remplacé : la sauvegarde nocturne de la VM forge (stockage des
sauvegardes, 7 jours et 4 semaines) la remet en état. Sur l’hôte Proxmox qui porte forge :

```bash
./hibou restaurer                          # choisit parmi les sauvegardes, la plus récente par défaut
HIBOU_SAUVEGARDE=<volid> ./hibou restaurer # une sauvegarde précise (pvesm list <stockage>)
```

Hibou affiche la date de la sauvegarde et ce qui sera perdu, puis demande de taper « restaurer ». Dans l’ordre :

1. l’état actuel de forge est sauvegardé sur le même stockage, sans élagage : une restauration se défait en restaurant cette
   sauvegarde-là. Si la VM n’a plus de disque, `HIBOU_SANS_SECURITE=1` passe cette étape ;
2. la VM est remplacée par la sauvegarde et redémarre ;
3. forge est réalignée sur le bundle : version, secrets, comptes du bundle, annuaire. Une sauvegarde faite avant une mise à jour
   ou avant `renouveler-secrets` redevient donc cohérente avec doc et dev.

Tout ce qui a été fait dans forge depuis la sauvegarde est perdu (dépôts, tickets, comptes créés dans Forgejo, conversations).
Les comptes de l’annuaire reviennent seuls en 5 minutes. doc et dev n’ont pas de sauvegarde : rien en eux qu’un `installer` ne
refasse depuis le bundle. Forge en haute disponibilité : Hibou met le gestionnaire en attente le temps de la restauration
(état « ignored »), puis le remet comme avant, même si la commande s’arrête en route ; `hibou revenir forge` fait de même.

**Essai de restauration chaque mois** : le premier dimanche du mois à 5 h, l’hôte de forge restaure la dernière sauvegarde
dans une VM temporaire, **réseau débranché** (elle a la même adresse que forge : jamais branchée), vérifie de l’intérieur par
l’agent QEMU que Forgejo et Open WebUI répondent et que chaque dépôt est intègre (`git fsck`), puis la détruit.

Une forge vide répondrait aussi : l’essai vérifie donc les deux bases et compte les comptes, dépôts, tickets, conversations et
fichiers retrouvés. Il compare ces nombres à ceux de la forge en service ; s’il en manque plus de la moitié, l’essai échoue.

La forge en service n’est que lue. Il faut sur l’hôte :

- la mémoire d’une petite forge (8 Go au plus, `HIBOU_RAM_ESSAI` en Mo pour moins) ;
- de la place sur le stockage des VM : l’essai s’arrête de lui-même s’il ne doit plus rester un dixième du stockage libre.

Résultat : `hibou diagnostic`, historique dans `/var/lib/hibou/essais-restauration.tsv`, alertes « essai en échec », « aucun essai
réussi depuis 40 jours » et « jamais fait ». À la demande, ou depuis la page d’administration (Serveurs, Contrôles) :

```bash
./hibou essai-restauration    # 10 à 30 min ; journal de la minuterie : journalctl -u hibou-essai-restauration
```

**Un seul dépôt** à récupérer : forge garde aussi, chaque nuit à 2 h, une copie de Forgejo dans
`/srv/forgejo/data/sauvegardes/forgejo-<date>.zip` (14 jours). Elle contient chaque dépôt sous `repos/<organisation>/<dépôt>.git` :

```bash
# sur forge (Python est présent, unzip non)
sudo python3 - /srv/forgejo/data/sauvegardes/forgejo-<date>.zip <dépôt> <<'P'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1]); d = f"repos/hibou/{sys.argv[2]}.git/"
z.extractall("/tmp/recup", [n for n in z.namelist() if n.startswith(d)])
P
git clone /tmp/recup/repos/hibou/<dépôt>.git /tmp/recup/clone
# puis pousser vers un nouveau dépôt créé dans Forgejo, et effacer /tmp/recup
```

## Sauvegarde hors cluster (Proxmox Backup Server)

La sauvegarde nocturne de la VM forge reste dans le cluster. Pour survivre à la perte du cluster ou du stockage partagé (incendie,
rançongiciel), l’hôte de forge envoie aussi chaque nuit à 4 h 30, à un **Proxmox Backup Server hors cluster** :
la dernière copie de Forgejo (dépôts, tickets, comptes), le chat (base copiée à chaud, fichiers déposés, index) et la
configuration du bundle (`config.env`, `secrets.chiffre`). Quelques Go, dédupliqués d’une nuit à l’autre.

- **Chiffré sur l’hôte** avant l’envoi : le PBS ne voit rien. La clé est gardée dans `secrets.chiffre` (donc sur le disque du
  bundle, hors du cluster) ; garde-la aussi sur papier, au coffre :
  `proxmox-backup-client key paperkey /etc/hibou/hors-cluster.cle`. **Sans elle, les sauvegardes sont illisibles.**
- **Relu** après chaque envoi : l’instantané est rapatrié et chaque fichier comparé à son empreinte.
- Suivi : `hibou diagnostic`, alerte « sauvegarde hors-cluster de plus de 26 h » et « jamais réussie ».

Sur le PBS (une fois, par son administrateur) :

```bash
proxmox-backup-manager datastore create hibou /chemin/du/datastore
proxmox-backup-manager user create hibou@pbs
proxmox-backup-manager user generate-token hibou@pbs sauvegarde          # note le secret affiché
proxmox-backup-manager acl update /datastore/hibou DatastoreBackup --auth-id hibou@pbs
proxmox-backup-manager acl update /datastore/hibou DatastoreBackup --auth-id 'hibou@pbs!sauvegarde'
proxmox-backup-manager prune-job create hibou-elagage --store hibou --schedule daily --keep-daily 14 --keep-weekly 8 --keep-monthly 12
proxmox-backup-manager verify-job create hibou-verif --store hibou --schedule 'sat 06:00' --ignore-verified true --outdated-after 30
```

Le rôle **DatastoreBackup** seul suffit et protège : Hibou peut envoyer, pas effacer. Élagage et vérification se font sur le PBS.
Puis, sur l’hôte de forge :

```bash
./hibou hors-cluster            # adresse, datastore, jeton, secret (au clavier ou HIBOU_PBS_SECRET_FICHIER=…), empreinte à confirmer
./hibou hors-cluster retirer    # arrête les envois (la clé reste dans secrets.chiffre)
```

**Cluster ou stockage partagé perdus** : sur un hôte Proxmox (neuf ou réparé), avec un bundle de la **même version** (le disque du
bundle porte la clé dans `secrets.chiffre`) :

```bash
./hibou reconstruire     # instantané au menu (le plus récent par défaut), puis taper « reconstruire »
```

Hibou rapatrie l’instantané et contrôle ses empreintes, remet la configuration du bundle à l’état sauvegardé (si elle s’ouvre
avec la même phrase ; l’ancienne est gardée en `*.avant-reconstruction`), installe forge (30 à 45 min), y reprend Forgejo
(base remise depuis le SQL du dump, dépôts, pièces jointes, paquets) et le chat (conversations, fichiers, index), puis réaligne
forge sur le bundle. Ensuite, si elles sont perdues aussi : `hibou installer doc` et `hibou installer dev` sur leurs hôtes.

**Essai mensuel de reprise.** Le troisième dimanche du mois à 5 h, l’hôte de forge rapatrie la dernière sauvegarde hors
cluster comme le ferait `reconstruire`, sans rien installer : empreintes, copie de Forgejo (base rejouée, dépôts), base du chat,
configuration, puis les mêmes nombres comparés à la forge en service. Il demande dans `/var/lib` trois fois la taille de la
sauvegarde, plus 2 Go ; sinon il s’arrête avant de commencer. Résultat dans `hibou diagnostic`, la supervision (alerte si échec,
trop ancien ou jamais fait) et au dossier de conformité ; `./hibou essai-reprise` le lance tout de suite.

Bundle sans réglage PBS (disque jamais mis à jour) : `HIBOU_PBS_CLE_FICHIER=<clé sauvegardée> ./hibou hors-cluster` d’abord.

**Récupérer à la main** depuis le PBS (sur n’importe quelle machine qui a `proxmox-backup-client` et la clé) :

```bash
export PBS_REPOSITORY='hibou@pbs!sauvegarde@<pbs>:hibou'
proxmox-backup-client snapshot list
proxmox-backup-client restore host/hibou-forge/<date> hibou.pxar /tmp/recup --keyfile <clé>
# /tmp/recup/bundle : config.env et secrets.chiffre → avec un bundle de la même version, « installer forge » refait forge ;
# /tmp/recup/forgejo/forgejo-<date>.zip : dépôts (voir « Un seul dépôt » plus haut) ; /tmp/recup/chat : base et fichiers du chat.
```

## Haute disponibilité de forge

Sur un cluster Proxmox, forge peut redémarrer seule sur un autre nœud si le sien tombe (2 à 3 minutes d’interruption, rien de
perdu sur disque). `installer forge` et `mettre-a-jour forge` l’activent dès que c’est possible ; sinon ils disent pourquoi.

| Condition | Pourquoi |
| --- | --- |
| Cluster d’au moins 3 votes (3 nœuds, ou 2 et un QDevice), avec quorum | un nœud seul ne doit jamais se croire majoritaire |
| Disques de forge (cloud-init compris) sur un stockage partagé : NFS, Ceph… | l’autre nœud doit voir le même disque |
| Aucune carte ni clé USB passée à forge | forge n’en a pas : doc et dev, elles, restent hors HA |

Ce que fait Hibou :

- forge devient une ressource HA (`vm:<vmid>`, état « started », 2 redémarrages puis 2 déplacements au plus) ;
- règle stricte `hibou-forge` : forge ne va **jamais** sur les hôtes de doc et dev (leurs VM prennent presque toute la mémoire) ;
- le crochet de la sauvegarde nocturne est copié sur chaque nœud où forge peut aller (SSH root du cluster ; sinon
  `hibou installer noeud` sur ce nœud) : la sauvegarde de 3 h suit forge ;
- processeur de forge au modèle commun `x86-64-v2-AES` (au lieu de `host`), pour migrer entre nœuds de générations
  différentes ; pris en compte au prochain redémarrage de forge (une VM créée en 0.12.0 l’a dès le départ).
  `HIBOU_CPU_TYPE_FORGE` dans `config.env` pour un autre modèle commun à tous les nœuds.

```bash
./hibou haute-disponibilite           # sur le nœud qui porte forge : active (ou dit ce qui manque)
./hibou haute-disponibilite retirer   # retire forge du gestionnaire ; choix gardé (HIBOU_HA_FORGE=non dans config.env)
```

`hibou diagnostic` montre l’état (« Haute disponibilité de forge active ») ou ce qui manque. Pour arrêter un nœud proprement,
le mode maintenance de Proxmox (`ha-manager crm-command node-maintenance enable <nœud>`) déplace forge à chaud avant.

# 12. Mettre à jour

```bash
./hibou telecharger /mnt/hibou/bundle     # machine connectée, même disque, « La garder »
./hibou verifier                          # sur l’hôte
./hibou mettre-a-jour forge               # puis doc, puis dev
```

Seul ce qui a changé est copié et rechargé ; comptes, dépôts, conversations et sessions de l’agent sont gardés. La VM
ne redémarre que si le noyau ou le pilote NVIDIA changent (redémarrage automatique). Ensuite : `diagnostic` sur
chaque hôte et `essai` sur l’hôte de forge. Sur un hôte qui porte plusieurs VM, `./hibou mettre-a-jour tout` enchaîne
forge, doc et dev avec une seule phrase de passe.

**Les postes aussi.** Après la mise à jour de forge, chacun relance l’installateur sur son poste (chapitre 4). Dans `hibou-docs`, relis
et fusionne la pull request « mise à jour des outils » s’il y en a une.

La vérification des empreintes ne relit que les fichiers changés depuis la dernière fois ; elle relit tout une fois par
semaine, ou à la demande avec `hibou verifier`.

**Ne transporter que la différence.** Sur la machine connectée, garde le `SHA256SUMS` du bundle déjà installé, puis :

```bash
./hibou differentiel /mnt/hibou/bundle ancien-SHA256SUMS /mnt/transport/diff   # machine connectée
./hibou appliquer /mnt/transport/diff /chemin/du/bundle                         # côté isolé, puis vérification complète
```

Changer de cartes ou de profil : « Changer seulement les cartes et les modèles » au menu de `telecharger`, puis
`mettre-a-jour` du serveur concerné.

**Revenir aux modèles d’avant.** À chaque changement de modèle, `mettre-a-jour` garde l’ancien dans `/srv/models.precedent`
(s’il reste 10 Go libres). L’évaluation qui suit le compare à la précédente : s’il recule nettement, l’alerte « Modèles en
recul » arrive dans ntfy. Sur l’hôte Proxmox du serveur concerné :

```bash
./hibou revenir-modeles doc               # ou dev : anciens modèles remis, évaluation relancée
```

Un seul jeu précédent est gardé ; la mise à jour suivante remettrait les modèles du bundle : écarte-les d’abord.

## Mettre à jour sans risque

Chaque `mettre-a-jour` commence par un **instantané** Proxmox de la VM, nommé `hibou-avant-maj` : disque seul (une VM à cartes
passées n’accepte pas l’état mémoire), système de fichiers figé par l’agent invité, VM en marche, quelques secondes. À la fin,
un **contrôle** vérifie que tous les conteneurs tournent et que Forgejo (forge) ou l’API des modèles (doc, dev) répondent.
Sur doc et dev, il vérifie aussi que les cartes sont vues ; si la création d’images est installée, il crée une petite image de
contrôle (quelques secondes, une minute au plus avec le chargement du modèle).

**VM avec cartes : arrêt puis démarrage, jamais de redémarrage à chaud.** Pour redémarrer doc ou dev, fais `qm shutdown <id>`
puis `qm start <id>` (ou Arrêter puis Démarrer dans Proxmox), jamais « Redémarrer » ni `reboot` dans la VM : une carte passée
à la VM peut repartir dans un mauvais état, voire faire planter l’hôte. La mise à jour suit toujours cette règle.

**Retour automatique.** Si la mise à jour s’arrête sur une erreur ou si le contrôle échoue, la VM revient seule à
l’instantané et redémarre ; le compte rendu est écrit dans `/var/log/hibou/maj-<rôle>-<date>.txt` et une notification part
sur ntfy. `HIBOU_RETOUR_AUTO=non` garde la VM en l’état pour chercher la cause.

Si la mise à jour a mal tourné, sur l’hôte Proxmox de la VM :

```bash
./hibou revenir forge                     # ou doc, dev
```

Hibou affiche la date de l’instantané et ce qui sera perdu, puis demande de taper « revenir ». La VM est remise dans son état
d’avant la mise à jour et redémarre. Tout ce qui a été fait dedans depuis est perdu : pour forge, les dépôts, tickets, comptes et
conversations ; reviens donc vite, ou exporte d’abord ce qui compte. Si doc ou dev reviennent seuls alors que forge a été mise à
jour avec le même bundle, le chat peut citer des modèles qu’ils n’ont plus : reviens aussi sur forge, ou remets-la à jour.

| À savoir | |
| --- | --- |
| Un seul instantané par VM | remplacé à chaque mise à jour ; il reste en place jusque-là (`qm listsnapshot <vmid>`) |
| Place disque | l’instantané garde les blocs modifiés depuis : un changement de modèle peut doubler la place des modèles jusqu’à la mise à jour suivante ; `qm delsnapshot <vmid> hibou-avant-maj` le libère |
| Stockage | LVM-thin, ZFS, Ceph : natif ; NFS ou dossier : disques en qcow2 (créés ainsi depuis la 0.11.0) ; disque en raw sur NFS : pas d’instantané |
| Pas d’instantané possible | la mise à jour s’arrête ; `HIBOU_INSTANTANE=non ./hibou mettre-a-jour <rôle>` passe outre, sans filet |
| Sauvegarde | l’instantané ne remplace pas la sauvegarde nocturne de forge (chapitre 11) : il vit sur le même stockage que la VM |

### Pilote NVIDIA ou noyau changé

Quand une mise à jour change le noyau ou le pilote NVIDIA de doc ou dev, Hibou **arrête proprement** la VM puis la
redémarre (jamais de redémarrage à chaud ni de reset), pour que les cartes repartent d’un état propre. Le contrôle de fin
vérifie que la VM voit ses cartes (`nvidia-smi`) et, si la génération d’images est installée, qu’elle voit une carte CUDA ;
sinon, retour automatique.

**L’hôte Proxmox s’arrête sur « GHES: Fatal hardware error ».** C’est une erreur matérielle remontée par le serveur
lui-même (souvent le bus PCIe d’une carte), pas un défaut de Hibou :

1. Redémarre l’hôte, puis la VM si elle ne repart pas seule (`qm start <vmid>`).
2. Vérifie dans la VM : `nvidia-smi`, puis une génération d’image dans le chat.
3. Consulte le journal matériel du serveur (contrôleur de gestion, journal des événements système) et, sur l’hôte,
   `journalctl -k -b -1 | grep -iE 'GHES|AER|vfio'`. Une erreur qui revient désigne une carte, une carte réhausse ou
   un emplacement à faire contrôler par le support matériel.

### Annoncer une maintenance

Chaque `mettre-a-jour` prévient l’équipe tout seul : une **bannière** s’affiche en haut du chat (« Mise à jour de Hibou en
cours… ») et une **notification** part sur ntfy (sujet `hibou-pr`, celui que la page d’accueil fait suivre). Les deux sont
retirées à la fin ; si la mise à jour s’arrête en route, la bannière reste et le script le dit. `HIBOU_MAINTENANCE=non` met à
jour sans rien annoncer.

Pour prévenir à l’avance, ou pour une intervention à la main, sur l’hôte Proxmox (ou sur forge) :

```bash
./hibou maintenance annoncer "Ce soir de 20 h à 21 h : mise à jour de Hibou, le chat sera coupé quelques minutes."
./hibou maintenance                      # annonce en cours
./hibou maintenance retirer              # fin : bannière retirée, « Hibou est de nouveau disponible » sur ntfy
```

Sans message, un texte par défaut est utilisé. Chaque personne peut refermer la bannière ; une nouvelle annonce la fait
revenir. Une annonce posée à la main n’est pas retirée par `mettre-a-jour` : retire-la toi-même une fois l’intervention finie.
Les autres bannières posées dans l’administration du chat ne sont jamais touchées.

### Un seul bundle pour tous les hôtes

Plutôt que de déplacer le disque du bundle d’un hôte à l’autre, un hôte le partage aux autres en NFS, **en lecture seule**
et sur le seul réseau d’administration (`HIBOU_RESEAU` de `config.env`). Le partage devient un stockage du cluster,
`hibou-bundle` : chaque nœud le monte tout seul sous `/mnt/pve/hibou-bundle`. Choisis de préférence l’hôte de forge.

```bash
./hibou partage exporter /chemin/du/bundle   # une fois : NFS, première version, stockage du cluster
./hibou partage publier /chemin/du/nouveau   # à chaque nouvelle version (disque apporté, téléchargement)
./hibou partage etat
```

Chaque version est copiée à côté de la précédente, vérifiée (empreintes et signature), puis `actuel` bascule d’un coup :
aucun hôte ne voit une copie à moitié faite. Les modèles inchangés ne sont pas recopiés (liens durs). Les deux dernières
versions sont gardées ; pour revenir à la précédente : `ln -sfn versions/<précédente> actuel` dans le dossier partagé.
À la publication, `config.env` et `secrets.chiffre` sont repris de la version en service : les comptes et réglages faits
depuis ne se perdent pas.

**Mettre à jour depuis le disque, en une fois.** Sur l’hôte qui exporte, `./hibou mettre-a-jour tout /media/disque/hibou-bundle`
(ou `forge`, `doc`, `dev`) copie d’abord le bundle du disque sur le partage (comme `partage publier`), puis met la prod à
jour depuis le partage. Le disque peut être débranché ensuite : les commandes suivantes lisent le partage. Si le partage a
déjà ce bundle, rien n’est recopié.

| Où | Bundle à utiliser |
| --- | --- |
| Hôte qui exporte | `/srv/hibou-partage/actuel` (en écriture : comptes, secrets et réglages s’y enregistrent) |
| Autres hôtes | `/mnt/pve/hibou-bundle/actuel` (lecture seule : mises à jour de leurs VM) |

Les commandes de Hibou prennent ce bundle d’office sur tous les nœuds, sans chemin à donner (comme avec
`hibou partager-bundle`, qui copie le bundle sur un stockage partagé déjà existant). Par exemple, sur l’hôte de doc :
`/mnt/pve/hibou-bundle/actuel/hibou mettre-a-jour doc`, ou `… admin-web activer` pour que la page d’administration le
mette à jour. La signature du
bundle est contrôlée avant chaque mise à jour et avant chaque demande de la page.

# 13. Sécurité

- **Réseau** : aucune VM ne sort sur Internet ; les ports des serveurs d’IA ne répondent qu’à forge ; tout passe par
  Caddy en TLS.
- **Secrets** : chiffrés dans le bundle (`secrets.chiffre`, phrase de passe) ; jamais affichés par le script ; clés
  personnelles dans `/root/hibou-acces.txt` sur forge, à remettre puis effacer.
- **Renouvellement automatique** : `./hibou renouveler-secrets auto 90` (jours, ou `non`), ou la page d’administration. Clés
  personnelles gardées.
- **Un secret a pu être vu** (essai, capture, journal) : `./hibou renouveler-secrets` sur l’hôte de forge. Nouvelles
  clés d’API, nouveaux jetons des comptes de service (anciens révoqués), nouvelles applications de connexion, nouveau
  secret de webhook, partout (forge, doc, dev, copies du bundle des autres nœuds, sauvegarde hors cluster) ; compte rendu
  dans `/var/log/hibou/secrets-<date>.txt`. Restent à changer à la main : mots de passe des personnes et de l’administrateur, phrase du bundle.
- **Comptes** : double authentification de l’administrateur Forgejo ; branche `main` protégée partout, y compris pour
  les administrateurs.
- **Droits réduits** : conteneurs et services de Hibou sans privilège inutile ; dans les VM, SSH par clé seulement. Les fichiers des
  modèles sont relus chaque mois et comparés au bundle signé (alerte si un fichier a changé).
- **Bonnes pratiques** : ce que demandent les éditeurs et les agences, et ce que Hibou en fait, dans `docs/bonnes-pratiques.md`.
- **Versions figées** : `versions.lock` fixe chaque image, modèle et paquet ; `verifier` contrôle toutes les empreintes.

# 14. Dépannage

| Symptôme | Que faire |
| --- | --- |
| Quelque chose ne va pas, sans savoir quoi | `./hibou diagnostic` sur l’hôte ; pour demander de l’aide, `./hibou diagnostic --panne` et le fichier qu’il écrit dans `/root` |
| La création d’images ne marche plus | `./hibou diagnostic` sur l’hôte de doc ; carte retirée au conteneur : `sudo docker restart hibou-doc-comfyui-1` dans doc ; sinon `./hibou diagnostic --panne`, qui essaie une image et en donne l’erreur |
| Une étape d’installation échoue | lis le message, corrige, relance la même commande ; `HIBOU_SAUTER=vm,copie` pour sauter des étapes |
| « Service(s) qui redémarrent en boucle » | `docker compose -f /srv/forgejo/compose.yaml logs --tail 50 <service>` sur forge |
| « Le serveur doc ne répond pas » dans le chat | la VM doc est arrêtée ou redémarre : `qm status`, puis `diagnostic` sur son hôte |
| Le chat est lent sur un modèle de dev | une longue réponse de l’agent est en cours : la file la sert d’abord (tableau « LLM en direct ») |
| Relecture « impossible » sur une pull request | le serveur dev est arrêté, ou le modèle n’a pas pu rendre d’avis : relecture humaine |
| L’agent ne trouve pas un paquet | ajoute-le aux listes du miroir, puis `telecharger` et `mettre-a-jour forge` |
| Un secret a pu être vu | `./hibou renouveler-secrets` sur l’hôte de forge |
| Une mise à jour a tout cassé | `./hibou revenir <rôle>` sur l’hôte de la VM (état d’avant la mise à jour) |
| Forge perdue ou données effacées | `./hibou restaurer` sur l’hôte de forge (sauvegarde nocturne, puis réalignement sur le bundle) |
| « Je ne peux pas prendre d’instantané » | disque en raw sur NFS ou dossier : déplace le disque au format qcow2 (interface Proxmox, « Déplacer le disque »), ou `HIBOU_INSTANTANE=non` |

# 15. Commandes

| Commande | Où | Effet |
| --- | --- | --- |
| `hibou telecharger [dossier]` | machine connectée | questions, puis préparation du bundle |
| `hibou verifier [dossier]` | partout | relit toutes les empreintes SHA-256 (la mise à jour ne relit que les fichiers changés) |
| `hibou differentiel <nouveau> <SHA256SUMS> <sortie>` | machine connectée | seulement ce qui a changé depuis un bundle installé |
| `hibou appliquer <différentiel> <bundle>` | côté isolé | applique un différentiel, puis vérifie tout le bundle |
| `hibou en-ligne [dossier]` | hôte connecté | bundle dans une VM temporaire, puis installation |
| `hibou installer <rôle>` | hôte Proxmox | crée la VM et installe tout, sans question |
| `hibou` | partout (terminal) | menu des actions possibles sur cette machine |
| `hibou mettre-a-jour <rôle> [bundle]` | hôte Proxmox | instantané, puis n’apporte que ce qui a changé, puis contrôle ; avec le bundle d’un disque, sur l’hôte qui partage : copié d’abord sur le partage |
| `hibou mettre-a-jour tout` | hôte Proxmox | forge, doc et dev de cet hôte, phrase demandée une fois |
| `hibou revenir <forge\|doc\|dev>` | hôte Proxmox | remet la VM comme avant sa dernière mise à jour |
| `hibou restaurer [forge]` | hôte de forge | remet forge dans l’état d’une sauvegarde nocturne, puis la réaligne sur le bundle |
| `hibou annuaire [retirer]` | hôte de forge | relie Hibou à l’Active Directory (ou coupe la liaison) |
| `hibou haute-disponibilite [retirer]` | hôte de forge | forge redémarre sur un autre nœud du cluster si le sien tombe |
| `hibou essai-restauration` | hôte de forge | restaure la dernière sauvegarde dans une VM isolée, la contrôle, la détruit |
| `hibou essai-reprise` | hôte de forge | rouvre et contrôle la dernière sauvegarde hors cluster |
| `hibou hors-cluster [retirer]` | hôte de forge | sauvegarde chiffrée vers un Proxmox Backup Server hors cluster |
| `hibou reconstruire` | hôte Proxmox | cluster perdu : refait forge depuis le PBS hors cluster |
| `hibou audit [jours] [personne]` | hôte Proxmox ou forge | journal d’audit sans contenu (7 jours par défaut) |
| `hibou conformite [--pdf]` | hôte Proxmox | dossier NIS2, ANSSI, RGPD avec les preuves relevées ; PDF daté |
| `hibou comptes [action]` | hôte Proxmox | personnes : lister, ajouter, équipes, priorité, nouvelle clé, rôle administrateur, retirer, effacer |
| `hibou conservation [<mois>\|jamais]` | hôte Proxmox | conversations du chat effacées après tant de mois sans activité (jamais par défaut) |
| `hibou diagnostic [--panne]` | hôte Proxmox | contrôle tout, rapport sans secret ; `--panne` : rapport complet à envoyer, sans secret ni nom |
| `hibou essai` | hôte de forge | essai de bout en bout avec un compte temporaire |
| `hibou evaluer <doc\|dev\|tout>` | forge | note les modèles, met à jour Grafana |
| `hibou bench [--oui]` | hôte de forge | banc d’essai des performances (vitesse, contexte, mémoire, renfort, recherche) |
| `hibou comparer-modeles <doc\|dev\|images> [--oui]` | hôte Proxmox | mesure le modèle candidat face à celui en place, l’adopte s’il ne perd rien |
| `hibou comparer-modeles-annuler <doc\|dev\|images>` | hôte Proxmox | remet le modèle d’avant l’adoption |
| `hibou revenir-modeles <doc\|dev>` | hôte Proxmox | remet les modèles d’avant le dernier changement |
| `hibou renouveler-secrets` | hôte de forge | nouvelles clés, jetons et secrets de connexion |
| `hibou renouveler-secrets auto <jours\|non>` | hôte de forge | renouvellement seul, la nuit, sans toucher aux clés personnelles |
| `hibou sauvegarder` | hôte de forge | sauvegarde de forge tout de suite |
| `hibou admin-web activer` | hôte de forge | relie la page d’administration à l’hôte |
| `hibou composants [liste]` | hôte de forge | composants installés, forge mise à jour |
| `hibou certificats` | forge | contrôle et répare les certificats internes (lancé seul à chaque démarrage) |
| `hibou miroir` | forge | republie le miroir dans Forgejo |
| `hibou maintenance [annoncer [message] \| retirer]` | hôte Proxmox ou forge | bannière dans le chat et notification ntfy (annonce d’office pendant `mettre-a-jour`) |
| `hibou semaine [--afficher]` | forge | résumé de la semaine aux administrateurs (seul le lundi à 8 h) |
| `hibou nuit [action]` | hôte de forge | Hibou · Infra : activer, ajouter, plage, docs, essai, autonomie, arreter, revoquer… |
| `hibou partage exporter\|publier\|etat` | hôte qui partage | bundle partagé aux autres hôtes en NFS |
| `hibou partager-bundle <dossier>` | hôte Proxmox | bundle copié sur un stockage partagé existant |
| `hibou disque-paquets <stockage> [Go]` | hôte de forge | paquets et copies de forge sur un second disque |
| `hibou configurer` | forge | rejoue comptes, dépôts et connexion unique |
| `hibou autotest` | partout | cohérence des réglages |

Rôles : `forge`, `doc`, `dev`, `noeud`. Ordre : forge, puis doc et dev.
