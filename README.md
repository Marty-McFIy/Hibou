<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="charte/assets/Logos/hibou-symbole-sur-nuit.svg">
    <img src="charte/assets/Logos/hibou-symbole-sur-brume.svg" width="112" alt="">
  </picture>
  <h1>HIBOU</h1>
  <p><strong>Deux IA locales, documentation et développement, installées d’un seul script dans un réseau sans Internet.</strong></p>
  <p>
    <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/version-0.9.14-F2B544" alt="Version 0.9.14"></a>
    <a href="https://github.com/Marty-McFIy/Hibou/actions/workflows/controles.yml"><img src="https://github.com/Marty-McFIy/Hibou/actions/workflows/controles.yml/badge.svg" alt="Contrôles"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-2F3B52" alt="Licence MIT"></a>
    <img src="https://img.shields.io/badge/Proxmox%20VE-9-0F1420" alt="Proxmox VE 9">
    <img src="https://img.shields.io/badge/Ubuntu-26.04-0F1420" alt="Ubuntu 26.04">
    <img src="https://img.shields.io/badge/GPU-4%20%C3%A0%20128%20Go-5CC8B8" alt="De 4 à 128 Go de mémoire vidéo">
    <img src="https://img.shields.io/badge/r%C3%A9seau-hors%20ligne-8A93A6" alt="Hors ligne">
  </p>
</div>

<p align="center">
  <img src="docs/captures/0.9.12/chat-securite.png" width="49%" alt="Le chat répond à partir des guides de l’ANSSI, en citant ses sources">
  <img src="docs/captures/0.9.14/forge-pull-request.png" width="49%" alt="Pull request de documentation avec l’avis ligne par ligne du relecteur Hibou">
</p>
<p align="center">
  <img src="docs/captures/0.9.12/opencode.png" width="49%" alt="L’agent de code crée le dépôt, écrit le module et ses tests, puis ouvre la pull request">
  <img src="docs/captures/0.9.14/supervision-llm.png" width="49%" alt="Supervision : file d’attente, contexte et vitesse des modèles en direct">
</p>

<p align="center"><b><a href="docs/Hibou-manuel.pdf">Manuel Hibou (PDF)</a></b> · installation, utilisation, exploitation, dépannage ·
<a href="docs/manuel/Hibou-manuel.md">source Markdown</a></p>

## Ce que c’est

- **Une IA de documentation** (`chat.<domaine>`) : cinq rédacteurs (procédure, fiche technique, guide, architecture,
  décision) ou ton propre gabarit, schémas Mermaid, export Word, PDF, PowerPoint et Excel dans la conversation, publication dans Forgejo par pull request,
  réponses sourcées sur la documentation validée, compression des longues conversations (désactivable par chacun),
  et en option une base de sécurité : les guides de l’ANSSI et tes textes de référence (IGI 1300…), avec un modèle qui les cite.
- **Une IA de développement** (`code.<domaine>`) : une instance OpenCode par développeur, hors ligne (pip et npm par
  le miroir), qui crée le dépôt, travaille sur une branche et ouvre la pull request ; autocomplétion pour les éditeurs.
- **À la carte** : les deux IA, ou une seule (doc ou dev) selon le besoin et les cartes disponibles ; le menu ne pose
  que les questions utiles et ne télécharge que les modèles nécessaires.
- **Tout autour** : Forgejo (dépôts, paquets, Actions), relecture automatique de chaque pull request, site de
  documentation, file de priorité par personne, connexion unique, supervision, évaluation hebdomadaire des modèles,
  sauvegarde nocturne.

> **Rien ne sort.** Les VM Hibou n’ont pas de passerelle vers Internet. Tout entre par un bundle préparé sur une
> machine connectée, vérifié par empreintes, aux versions figées. Les IA proposent, une personne fusionne.

<p align="center">
  <a href="docs/images/architecture.png"><img src="docs/images/architecture.png" width="100%" alt="Architecture : machine connectée, bundle, VM forge, VM doc et VM dev"></a>
  <br><sub>Clique sur le schéma pour l’ouvrir en grand. Source vectorielle : <a href="docs/images/architecture.svg">architecture.svg</a>.</sub>
</p>

## Versions publiées

| Version | Date | Contenu | Notes |
| --- | --- | --- | --- |
| `v0.9.14` | 05/12/2026 | génération d’images validée sur une carte de 4 Go ; deux cartes de 4 Go dans doc (recherche et images) ; service qui plante tard détecté par `mettre-a-jour` | [notes](docs/notes-de-version/v0.9.14.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.13` | 05/12/2026 | paliers de 4 à 128 Go (Qwen4 35B-A3B, Qwen3.8-Flash-Next) ; Forgejo 17, Grafana 13 et autres images à jour ; pilote NVIDIA réellement figé | [notes](docs/notes-de-version/v0.9.13.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.12` | 05/12/2026 | relecteur qui rend toujours un avis ; titres en français ; rédacteurs qui suivent ton gabarit ; cartes détaillées au diagnostic ; manuel PDF | [notes](docs/notes-de-version/v0.9.12.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.11` | 05/12/2026 | tâches de fond du chat sur doc (agent de dev plus réactif) ; évaluations parallèles ; téléchargement plafonné par passage | [notes](docs/notes-de-version/v0.9.11.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.10` | 04/12/2026 | doc et dev sur un même serveur ; installation neuve corrigée ; modèles téléchargés avec reprise ; 9B dès 8 Go | [notes](docs/notes-de-version/v0.9.10.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.9` | 04/12/2026 | Mise à jour : redémarrage automatique quand le pilote NVIDIA change ; mise à jour depuis l’archive validée | [notes](docs/notes-de-version/v0.9.9.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.8` | 04/12/2026 | Message clair quand un serveur est arrêté ; alerte « file bloquée » ; restauration de forge essayée | [notes](docs/notes-de-version/v0.9.8.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.7` | 04/12/2026 | Validé de bout en bout sur trois cartes ; cartes identiques pour le modèle ; plafond de réponse ; doc et dev séparés dans le chat | [notes](docs/notes-de-version/v0.9.7.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.6` | 03/12/2026 | Validé sur plusieurs cartes et carte de recherche ; certificats robustes après un long arrêt ; réponses sourcées plus fiables | [notes](docs/notes-de-version/v0.9.6.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.5` | 22/11/2026 | Installation en ligne sans disque de transport (`hibou en-ligne`) | [notes](docs/notes-de-version/v0.9.5.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.4` | 22/11/2026 | doc et dev au choix (l’un, l’autre ou les deux), archive de release prête à l’emploi | [notes](docs/notes-de-version/v0.9.4.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.3` | 22/11/2026 | Gestion des comptes, VM sur plusieurs hôtes, pièces jointes (PowerPoint, images), miroir élargi, OpenCode sans fournisseur externe | [notes](docs/notes-de-version/v0.9.3.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.2` | 22/11/2026 | Essai de bout en bout et diagnostic en une commande, rotation des secrets, carte de recherche (embeddings, reranker), relecteur appuyé sur l’ANSSI, import de documents, base sécurité, notifications d’équipe | [notes](docs/notes-de-version/v0.9.2.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.1` | 21/11/2026 | Charte appliquée au maximum (exports, chat, site docs), connexion Grafana réparée, thèmes générés publiés | [changelog](CHANGELOG.md) · [preuves](docs/journal-corrections.md) |
| `v0.9.0` | 21/11/2026 | Installation complète validée sur une machine réelle ; profil 4 Go, export de documents, compression du contexte, OpenCode par personne | [notes](docs/notes-de-version/v0.9.0.md) · [preuves](docs/journal-corrections.md) |
| `v0.1.0` | 16/11/2026 | Script, charte, architecture | [changelog](CHANGELOG.md) |

Suite prévue : [feuille de route](https://github.com/Marty-McFIy/Hibou/milestones) (0.10.0, puis 1.0.0 pour la mise en production). Chaque archive est signée : [vérifier une version](docs/signature.md).

## Matériel

| Rôle | Où | Minimum (validé) | Proposé par le menu |
| --- | --- | --- | --- |
| `forge` | Un nœud Proxmox (ou un cluster) | 2 cœurs, 12 Go de RAM, 80 Go de disque | 8 cœurs, 32 Go, 200 Go |
| `doc` (facultatif) | Hôte avec une ou plusieurs cartes NVIDIA en passthrough | 4 Go de mémoire vidéo | disque de 400 Go ; mémoire et cœurs de l’hôte, moins 16 Go et 4 fils |
| `dev` (facultatif) | Idem, cartes distinctes de celles de doc | 4 Go de mémoire vidéo | disque de 600 Go ; idem |

doc et dev peuvent partager un même hôte (cartes réparties par rôle). Une petite carte à part (4 Go) peut servir de
**carte de recherche** : embeddings et reranker y passent, la recherche dans la documentation devient environ 50 fois plus rapide.

Au moins l’un des deux : `doc` seul (chat, rédaction, documentation), `dev` seul (agent de code, relecture, chat avec le
modèle de code) ou les deux.

Le profil de modèles suit la mémoire vidéo du serveur (plusieurs cartes s’additionnent) :

| Mémoire vidéo | dev | doc | Mémoire système en plus |
| --- | --- | --- | --- |
| 4 Go | Qwen3.5 4B (32k) + complétion 1.5B sur le processeur | Qwen3.5 4B (8k), vision | — |
| 8 Go | Qwen3.5 9B (64k) + complétion 0.5B (1.5B dès 12 Go) | Qwen3.5 9B (32k) | — |
| 16 Go | Qwen3.8 27B IQ3 (48k) + complétion 0.5B | Qwen3.8 27B IQ3 (32k), vision | — |
| 24 Go | Qwen4 35B-A3B IQ4 (64k) + complétion 0.5B | Qwen4 35B-A3B IQ4 (64k), vision | 12 Go |
| 32 Go | Qwen4 35B-A3B Q4 (128k) + complétion 3B | Qwen4 35B-A3B Q5 (128k), vision | 12 à 16 Go |
| 48 Go | Qwen4 35B-A3B Q8 (128k) ou Qwen3.8 27B Q8 + complétion 3B | Qwen4 35B-A3B Q8 (256k), vision | 22 Go |
| 64 Go | Qwen3.8-Flash-Next Q3 (128k) ou Qwen4 35B-A3B Q8 + complétion 3B | Qwen3.8-Flash-Next Q3 (128k), vision | 30 Go |
| 96 Go | Qwen3.8-Flash-Next Q4 (256k) ou Qwen4 35B-A3B Q8 + complétion 3B | Qwen3.8-Flash-Next Q4 (256k), vision | 30 Go |
| 128 Go | Qwen3.8-Flash-Next Q4 (512k) ou Qwen4 35B-A3B Q8 + complétion 7B | Qwen3.8-Flash-Next Q4 (512k), vision | 30 Go |

Le palier conseillé est le plus grand qui tient dans la mémoire vidéo totale. Qwen4 et Qwen3.8-Flash-Next gardent leur table
de n-grammes (engram) dans la mémoire système de la VM, pas sur la carte : prévois cette RAM en plus (l’installation prévient
si la VM n’en a pas assez).

## Installer

Télécharge la dernière [release](https://github.com/Marty-McFIy/Hibou/releases/latest) : l’archive
`hibou-<version>.tar.gz` contient le script, le miroir, la charte et les amorces (tout ce qu’il faut), avec son empreinte.

```shell
sha256sum -c hibou-<version>.tar.gz.sha256
tar xzf hibou-<version>.tar.gz && cd hibou-<version>
```

**Hôte Proxmox connecté à Internet** : une seule commande prépare le bundle dans une VM temporaire et installe tout, sans
disque de transport (les VM Hibou restent sans Internet) :

```shell
sudo ./hibou en-ligne /var/lib/hibou/bundle
```

**Réseau isolé** : sur la machine connectée (Ubuntu avec Docker), bundle sur un disque à part :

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
./hibou mettre-a-jour <rôle>              # plus tard : n’apporte que ce qui a changé
./hibou diagnostic                        # contrôle tout ce qui tourne sur cet hôte
./hibou essai                             # essai de bout en bout (hôte de forge)
./hibou renouveler-secrets                # nouvelles clés et jetons, appliqués partout
./hibou comptes                           # personnes : ajouter, équipes, priorité, retirer
./hibou evaluer tout                      # sur forge : note les modèles, scores dans Grafana
./hibou miroir                            # sur forge : republie le miroir pip, npm, git, images
./hibou configurer                        # sur forge : rejoue comptes, dépôts et connexion unique
```

Pas à pas, réponses du menu et dépannage : [docs/installation.md](docs/installation.md) ou le [manuel PDF](docs/Hibou-manuel.pdf). Avant la production : [docs/mise-en-production.md](docs/mise-en-production.md).

## Organisation du dépôt

| Dossier | Contenu |
| --- | --- |
| `hibou` | Le script : préparation, installation, mise à jour, évaluation |
| `hibou-miroir.py` | Miroir pip, npm, git et images Docker publié dans Forgejo |
| `amorces/` | Dépôts amorcés (`hibou-docs`, `hibou-eval`), outils, filtre et modèles d’Open WebUI |
| `charte/` | Charte graphique : jetons, logos, icônes, polices, thèmes |
| `docs/` | Manuel PDF et sa source, installation, architecture, fonctionnalités, notes de version, captures |

## Documentation

| | |
| --- | --- |
| **Manuel** | [Manuel Hibou (PDF)](docs/Hibou-manuel.pdf) · [source Markdown](docs/manuel/Hibou-manuel.md) |
| **Découvrir** | [Fonctionnalités](docs/FONCTIONNALITES.md) · [Architecture](docs/architecture.md) · [Captures](docs/captures/0.9.12) |
| **Installer** | [Installation pas à pas](docs/installation.md) · [Mise en production et cluster](docs/mise-en-production.md) |
| **Versions** | [Notes 0.9.14](docs/notes-de-version/v0.9.14.md) · [Notes 0.9.13](docs/notes-de-version/v0.9.13.md) · [Notes 0.9.12](docs/notes-de-version/v0.9.12.md) · [Notes 0.9.11](docs/notes-de-version/v0.9.11.md) · [Notes 0.9.10](docs/notes-de-version/v0.9.10.md) · [Notes 0.9.9](docs/notes-de-version/v0.9.9.md) · [Notes 0.9.8](docs/notes-de-version/v0.9.8.md) · [Notes 0.9.7](docs/notes-de-version/v0.9.7.md) · [Notes 0.9.6](docs/notes-de-version/v0.9.6.md) · [Notes 0.9.5](docs/notes-de-version/v0.9.5.md) · [Notes 0.9.4](docs/notes-de-version/v0.9.4.md) · [Notes 0.9.3](docs/notes-de-version/v0.9.3.md) · [Notes 0.9.2](docs/notes-de-version/v0.9.2.md) · [Notes 0.9.0](docs/notes-de-version/v0.9.0.md) · [Changelog](CHANGELOG.md) · [Journal des corrections](docs/journal-corrections.md) |
| **Charte** | [Charte graphique](charte/LISEZMOI.md) |
| **Contribuer** | [Contribuer](CONTRIBUTING.md) · [Sécurité](SECURITY.md) |

## Sécurité

- **Hors ligne** : aucune connexion sortante, bundle vérifié par SHA-256, versions figées dans `versions.lock`.
- **Secrets** : chiffrés dans le bundle (AES-256, PBKDF2), jamais écrits dans les journaux ni affichés par les agents.
- **Accès** : TLS par une autorité interne, connexion unique par Forgejo, ports des serveurs GPU ouverts à forge seulement.
- **Agents** : sans droits root, `main` protégée dans tous les dépôts, fusion humaine, commandes dangereuses refusées.
- **Rotation** : `hibou renouveler-secrets` remplace clés, jetons et secrets de connexion partout, anciens révoqués.
- **Pas encore fait** : authentification à deux facteurs imposée, rotation automatique des jetons.

## Développement

```shell
bash -n hibou                             # syntaxe
./hibou autotest                          # profils, images, file de priorité
```

Une correction se note dans [docs/journal-corrections.md](docs/journal-corrections.md) : symptôme, cause, diff, test qui la
prouve. Règles complètes : [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

[MIT](LICENSE), © 2026 Marty-McFIy.
