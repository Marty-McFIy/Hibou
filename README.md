<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="charte/assets/Logos/hibou-symbole-sur-nuit.svg">
    <img src="charte/assets/Logos/hibou-symbole-sur-brume.svg" width="112" alt="">
  </picture>
  <h1>HIBOU</h1>
  <p><strong>Tes données restent chez toi. Tes IA aussi.</strong></p>
  <p>Deux IA locales, l’une pour la documentation, l’autre pour le code, installées d’un seul script dans un réseau sans Internet.</p>
  <p>
    <a href="https://github.com/Marty-McFIy/Hibou/releases/latest"><img src="https://img.shields.io/github/v/release/Marty-McFIy/Hibou?label=version&color=F2B544" alt="Dernière version"></a>
    <a href="https://github.com/Marty-McFIy/Hibou/actions/workflows/controles.yml"><img src="https://github.com/Marty-McFIy/Hibou/actions/workflows/controles.yml/badge.svg" alt="Contrôles"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-2F3B52" alt="Licence MIT"></a>
    <img src="https://img.shields.io/badge/Proxmox%20VE-9-0F1420" alt="Proxmox VE 9">
    <img src="https://img.shields.io/badge/GPU-4%20%C3%A0%20128%20Go-5CC8B8" alt="De 4 à 128 Go de mémoire vidéo">
    <img src="https://img.shields.io/badge/r%C3%A9seau-hors%20ligne-8A93A6" alt="Hors ligne">
  </p>
  <p>
    <a href="#démarrage-rapide"><b>Démarrage rapide</b></a> ·
    <a href="https://marty-mcfiy.github.io/Hibou/"><b>Documentation en ligne</b></a> ·
    <a href="docs/Hibou-manuel.pdf"><b>Manuel (PDF)</b></a> ·
    <a href="docs/FONCTIONNALITES.md">Fonctionnalités</a> ·
    <a href="docs/architecture.md">Architecture</a> ·
    <a href="CHANGELOG.md">Changelog</a> ·
    <a href="https://github.com/Marty-McFIy/Hibou/milestones">Feuille de route</a>
  </p>
</div>

<details>
<summary><b>In English</b></summary>

**Your data stays home. So does your AI.**

Hibou installs two local AI assistants, one for documentation and one for software development, on Proxmox VE, from a
single script, in a network with **no Internet access**. A connected machine prepares a signed, checksummed bundle
(containers, models, Python and npm mirrors); the isolated site installs from it. Hibou then provides a Forgejo forge, a chat
(Open WebUI) that writes documents from templates, answers with sources and exports Word, PDF, PowerPoint and Excel files,
one OpenCode coding agent per developer, an automatic reviewer on every pull request, and Grafana monitoring. Every change
made by an AI goes through a pull request that a person approves. GPUs from 4 to 128 GB are supported.
The interface and the documentation are in French; the [features list](docs/FONCTIONNALITES.md) and the
[architecture](docs/architecture.md) are the best starting points.

</details>

<p align="center">
  <img src="docs/captures/0.11.0/demo-chat.webp" width="80%" alt="Démonstration : une question dans le chat, la réponse s’écrit en citant la procédure de la documentation, puis les boutons d’export et les suites proposées">
</p>

<p align="center">
  <img src="docs/captures/0.11.0/chat-securite.png" width="49%" alt="Le chat répond à partir des guides de l’ANSSI, en citant ses sources">
  <img src="docs/captures/0.9.14/forge-pull-request.png" width="49%" alt="Pull request de documentation avec l’avis ligne par ligne du relecteur Hibou">
</p>
<p align="center">
  <img src="docs/captures/0.9.12/opencode.png" width="49%" alt="L’agent de code crée le dépôt, écrit le module et ses tests, puis ouvre la pull request">
  <img src="docs/captures/0.9.14/supervision-llm.png" width="49%" alt="Supervision : file d’attente, contexte et vitesse des modèles en direct">
</p>

## Pourquoi Hibou

Une équipe qui documente et qui code mérite une IA utile, sans confier ses procédures, son code ni ses incidents à un service
extérieur. Hibou l’installe chez toi, sur tes serveurs, et la laisse là.

- **Rien ne sort.** Les VM Hibou n’ont aucune passerelle vers Internet. Tout entre par un bundle préparé sur une machine
  connectée, vérifié par empreintes, aux versions figées : tu sais exactement ce qui tourne.
- **Un seul script, du premier jour aux mises à jour.** `hibou` prépare le bundle, crée les VM sur Proxmox, installe, met à
  jour, vérifie et évalue. Pas de chaîne d’outils à assembler.
- **Tes cartes, de 4 à 128 Go de mémoire vidéo.** Le menu choisit les modèles qui tiennent sur ce que tu as : une carte ou
  plusieurs, une IA ou les deux.
- **Les IA proposent, une personne décide.** Chaque document et chaque ligne de code passent par une pull request relue ;
  `main` est protégée partout.

## Fonctionnalités

Ce que l’équipe gagne au quotidien : des documents rédigés au bon format en quelques minutes, des réponses qui citent leurs
sources, un agent de code qui livre par pull request, et une plateforme qui se surveille elle-même.

| | |
| --- | --- |
| **IA de documentation**<br>`chat.<domaine>`<br>Écrire moins, documenter plus | Rédaction guidée (procédure, fiche technique, guide, architecture, décision) ou ton propre gabarit, schémas Mermaid rendus en images, export Word, PDF, PowerPoint et Excel (styles au choix, modèle ou charte graphique de ton entreprise déposée en .zip), archives .zip lues dans la conversation, publication dans Forgejo par pull request, réponses sourcées sur la documentation validée, base de sécurité en option (ANSSI, CERT-FR, CNIL, NIST, OWASP, textes européens et tes textes de référence) |
| **IA de développement**<br>`code.<domaine>`<br>Du ticket à la pull request | « Hibou · Code » dans le chat, et une instance OpenCode par développeur, hors ligne (pip et npm par le miroir) : elle crée le dépôt, commite et ouvre la pull request, qui fusionne seule dès qu’une personne l’approuve ; OpenCode s’installe sur Windows et Linux depuis un paquet personnel dans Forgejo (clé et certificat compris) ; autocomplétion pour les éditeurs ; dans le chat, « Documente le dépôt X » rédige la fiche technique et l’architecture d’un projet d’après son code |
| **Forge**<br>Tout le travail au même endroit | Forgejo (dépôts, paquets, Actions), relecture automatique de chaque pull request, site de documentation, connexion unique (Active Directory possible), comptes créés un par un ou par fichier, file de priorité par personne |
| **Exploitation**<br>Une plateforme qui se surveille | Supervision Grafana et alertes, évaluation hebdomadaire des modèles, sauvegarde nocturne, diagnostic et essai de bout en bout en une commande, rotation des secrets, composants à cocher, instantané avant chaque mise à jour et retour en une commande (`hibou revenir`) |

Liste complète, avec l’état de validation de chaque point : [docs/FONCTIONNALITES.md](docs/FONCTIONNALITES.md).

<p align="center">
  <a href="docs/images/architecture.png"><img src="docs/images/architecture.png" width="100%" alt="Architecture : machine connectée, bundle, VM forge, VM doc et VM dev"></a>
  <br><sub>Clique sur le schéma pour l’ouvrir en grand. Source vectorielle : <a href="docs/images/architecture.svg">architecture.svg</a>.</sub>
</p>

## En bref

| | Hibou | Assembler soi-même |
| --- | --- | --- |
| Installation | Un script, un bundle signé | Une dizaine de projets à intégrer |
| Réseau | Sans Internet, de bout en bout | Souvent des appels sortants à neutraliser |
| Pour l’utilisateur | Deux choix : « Hibou » et « Hibou · Code » | Un modèle par usage, à choisir |
| Mises à jour | Bundle différentiel, instantané et retour arrière | À la main |
| Contrôle | Chaque changement d’une IA passe par une pull request | À organiser |

## Démarrage rapide

Une archive signée, une commande, et la plateforme est en place.

Télécharge la [dernière version](https://github.com/Marty-McFIy/Hibou/releases/latest) : l’archive `hibou-<version>.tar.gz`
contient tout (script, miroir, charte, amorces), avec son empreinte et sa signature ([vérifier une version](docs/signature.md)).

```shell
sha256sum -c hibou-<version>.tar.gz.sha256
tar xzf hibou-<version>.tar.gz && cd hibou-<version>
```

**Hôte Proxmox connecté à Internet** : une commande prépare le bundle dans une VM temporaire et installe tout
(les VM Hibou, elles, restent sans Internet).

```shell
sudo ./hibou en-ligne /var/lib/hibou/bundle
```

<details>
<summary><b>Réseau isolé</b> : bundle préparé ailleurs, apporté sur un disque</summary>

Sur la machine connectée (Ubuntu avec Docker) :

```shell
./hibou autotest                          # cohérence des réglages
./hibou telecharger /mnt/hibou/bundle     # questions, puis paquets, images, modèles, miroir
./hibou verifier /mnt/hibou/bundle        # empreintes SHA-256
```

Sur chaque hôte Proxmox, en root, disque branché :

```shell
./hibou installer forge                   # en premier
./hibou installer doc                     # hôte des cartes doc
./hibou installer dev                     # hôte des cartes dev
```

</details>

Pas à pas, réponses du menu et dépannage : [docs/installation.md](docs/installation.md). Avant la production :
[docs/mise-en-production.md](docs/mise-en-production.md).

## Matériel

Pas besoin d’un centre de calcul : une carte de 4 Go suffit pour commencer, et Hibou tire parti de tout ce que tu ajoutes ensuite.

| Rôle | Où | Minimum (validé) | Proposé par le menu |
| --- | --- | --- | --- |
| `forge` | Un nœud Proxmox (ou un cluster) | 2 cœurs, 12 Go de RAM, 80 Go de disque | 8 cœurs, 32 Go, 200 Go |
| `doc` (facultatif) | Hôte avec une ou plusieurs cartes NVIDIA en passthrough | 4 Go de mémoire vidéo | disque de 400 Go ; mémoire et cœurs de l’hôte, moins 16 Go et 4 fils |
| `dev` (facultatif) | Idem, cartes distinctes de celles de doc | 4 Go de mémoire vidéo | disque de 600 Go ; idem |

Au moins l’un des deux : `doc` seul, `dev` seul, ou les deux (sur un même hôte, les cartes sont réparties par rôle).
Une petite carte à part (4 Go) peut servir de **carte de recherche** : la recherche dans la documentation devient environ
50 fois plus rapide.

<details>
<summary><b>Modèles choisis selon la mémoire vidéo</b> (plusieurs cartes s’additionnent)</summary>

| Mémoire vidéo | dev | doc | Mémoire système en plus |
| --- | --- | --- | --- |
| 4 Go | Qwen3.5 4B (32k) + complétion 1.5B sur le processeur | Qwen3.5 4B (8k), vision | — |
| 8 Go | Qwen3.5 9B (64k) + complétion 0.5B (1.5B dès 12 Go) | Qwen3.5 9B (32k) | — |
| 16 Go | Qwen3.8 27B IQ3 (48k) + complétion 0.5B | Qwen3.8 27B IQ3 (32k), vision | — |
| 24 Go | Qwen4 35B-A3B IQ4 (64k) + complétion 0.5B | Qwen4 35B-A3B IQ4 (64k, 256k dès 28 Go de cartes), vision | 12 Go |
| 32 Go | Qwen4 35B-A3B Q4 (128k) + complétion 3B | Qwen4 35B-A3B Q5 (128k), vision | 12 à 16 Go |
| 48 Go | Qwen4 35B-A3B Q6 (256k) + complétion 3B | Qwen4 35B-A3B Q8 (256k), vision | 22 Go |
| 64 Go | Qwen3.8-Flash-Next Q3 (128k) ou Qwen4 35B-A3B Q8 + complétion 3B | Qwen3.8-Flash-Next Q3 (128k), vision | 30 Go |
| 96 Go | Qwen3.8-Flash-Next Q4 (256k) ou Qwen4 35B-A3B Q8 + complétion 3B | Qwen3.8-Flash-Next Q4 (256k), vision | 30 Go |
| 128 Go | Qwen3.8-Flash-Next Q4 (512k) ou Qwen4 35B-A3B Q8 + complétion 7B | Qwen3.8-Flash-Next Q4 (512k), vision | 30 Go |

Le palier conseillé est le plus grand qui tient dans la mémoire vidéo totale. Qwen4 et Qwen3.8-Flash-Next gardent leur table
de n-grammes dans la mémoire système de la VM : prévois cette RAM en plus (l’installation prévient s’il en manque).

</details>

## Commandes

Au quotidien, une poignée de commandes suffit ; chacune dit ce qu’elle fait et ce qu’il reste à faire.

| Commande | Où | Rôle |
| --- | --- | --- |
| `hibou mettre-a-jour <rôle>` | hôte Proxmox | N’apporte que ce qui a changé depuis le bundle |
| `hibou diagnostic` | hôte Proxmox | Contrôle tout ce qui tourne sur l’hôte, rapport sans secret |
| `hibou essai` | hôte de forge | Essai de bout en bout avec un compte temporaire |
| `hibou comptes` | hôte de forge | Personnes : ajouter, équipes, priorité, retirer |
| `hibou renouveler-secrets` | hôte de forge | Nouvelles clés et jetons, appliqués partout, anciens révoqués |
| `hibou evaluer tout` | forge | Note les modèles ; scores dans Grafana |
| `hibou miroir` | forge | Republie le miroir pip, npm, git et images |
| `hibou configurer` | forge | Rejoue comptes, dépôts et connexion unique |

`./hibou aide` liste toutes les commandes.

## Documentation

Tout est écrit pour qu’une personne qui découvre Hibou puisse l’installer et l’exploiter seule.

| | |
| --- | --- |
| **Utiliser** | [Manuel (PDF)](docs/Hibou-manuel.pdf) · [source Markdown](docs/manuel/Hibou-manuel.md) |
| **Découvrir** | [Fonctionnalités](docs/FONCTIONNALITES.md) · [Architecture](docs/architecture.md) · [Captures](docs/captures/README.md) |
| **Installer** | [Installation pas à pas](docs/installation.md) · [Mise en production et cluster](docs/mise-en-production.md) · [Vérifier une version](docs/signature.md) |
| **Suivre** | [Changelog](CHANGELOG.md) · [Notes de version](docs/notes-de-version) · [Journal des corrections](docs/journal-corrections.md) |

Index complet : [docs/README.md](docs/README.md).

## Versions

Une version publiée est une version essayée. Une version mineure par lot de fonctions, essayée de bout en bout en essai avant d’être publiée ; un correctif
seulement pour un défaut bloquant. La [dernière version](https://github.com/Marty-McFIy/Hibou/releases/latest) a sa page ;
les précédentes restent disponibles par leur tag signé, et leur détail est au [CHANGELOG](CHANGELOG.md).

## Sécurité

Le plus sûr pour tes données reste de ne jamais les envoyer ailleurs. Aucune connexion sortante, secrets chiffrés dans le bundle, TLS par une autorité interne, connexion unique par Forgejo, agents
sans droits root, fusion humaine. Détail et signalement d’une faille (avis privé, pas d’issue publique) : [SECURITY.md](SECURITY.md).

## Contribuer

Les contributions sont bienvenues, avec la même exigence que le reste : une fonction, son test, sa preuve.

```shell
bash -n hibou && ./hibou autotest         # syntaxe, puis cohérence des réglages
```

Règles, rythme des versions et tests : [CONTRIBUTING.md](CONTRIBUTING.md). Chaque correction est notée au
[journal des corrections](docs/journal-corrections.md) : symptôme, cause, diff, test qui la prouve.

<details>
<summary><b>Organisation du dépôt</b></summary>

| Chemin | Contenu |
| --- | --- |
| `hibou` | Le script : préparation, installation, mise à jour, évaluation |
| `hibou-miroir.py` | Miroir pip, npm, git et images Docker publié dans Forgejo |
| `amorces/` | Dépôts amorcés (`hibou-docs`, `hibou-eval`), outils, filtre et modèles d’Open WebUI, essai de bout en bout |
| `charte/` | Charte graphique : jetons, logos, icônes, polices, thèmes |
| `docs/` | Manuel et sa source, installation, architecture, fonctionnalités, notes de version, captures |

</details>

## Licence

[MIT](LICENSE), © 2026 Marty-McFIy.
