---
title: "Manuel Hibou"
subtitle: "Installation, utilisation et exploitation"
version: "0.9.13"
date: "05/12/2026"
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

Aucune connaissance du projet n’est nécessaire. Ce manuel correspond à **Hibou 0.9.13**.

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
| **État, alertes** | Uptime Kuma et ntfy | `etat.<domaine>`, `alertes.<domaine>` |
| **Relecteur** | Avis consultatif sur chaque pull request, par le LLM de dev | compte `hibou-relecteur` |
| **File de priorité** | Ordre de passage des requêtes sur chaque serveur d’IA | port 8080 de doc et dev |

## Architecture

![Machine connectée, bundle, puis forge, doc et dev dans le réseau isolé](../images/architecture.png)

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

Télécharge la dernière version sur la page des versions publiées de Hibou :
`hibou-<version>.tar.gz` et son empreinte `hibou-<version>.tar.gz.sha256`.

```bash
sha256sum -c hibou-0.9.12.tar.gz.sha256
tar xzf hibou-0.9.12.tar.gz && cd hibou-0.9.12
./hibou autotest
```

## Deux façons de faire

| | Hôte Proxmox connecté à Internet | Réseau isolé |
| --- | --- | --- |
| Commande | `sudo ./hibou en-ligne /var/lib/hibou/bundle` | `./hibou telecharger /mnt/hibou/bundle` |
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
| Domaine | `hibou.lan` |
| Réseau, passerelle | `10.99.0.0/24` ; passerelle vide si le réseau n’en a pas |
| Pont, VLAN | `vmbr1`, vide |
| Adresses forge, doc, dev | `10.99.0.10`, `10.99.0.20`, `10.99.0.30` |
| Adresses des hôtes Proxmox doc et dev | identiques si un seul hôte |
| Numéros de VM, disques | `210`, `220`, `230` ; 200, 400, 600 Go par défaut |
| forge : mémoire, cœurs | 32 Go, 8 cœurs par défaut |
| Stockages | disques des VM, sauvegardes |
| Cartes de doc et de dev | modèle exact et nombre ; le profil conseillé suit la mémoire vidéo |
| Carte de recherche (doc) | « Oui » si l’hôte doc a une petite carte en plus ; elle peut être du même modèle que celle des images (deux cartes de 4 Go) |
| Décodage spéculatif | proposé pour Qwen3.8 27B sur dev : plus rapide, un peu plus de mémoire |
| Génération d’images | « Non » ; une carte dédiée en plus ; ou une des cartes du LLM de doc s’il en a au moins deux (à valider) |
| Miroir | versions de Python, listes pip, npm, git et images Docker |
| Documentation de sécurité | « Oui » : guides de l’ANSSI (environ 170 Mo) et tes propres textes de référence |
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

- Noms : utilise forge comme DNS, ou ajoute dans `/etc/hosts` l’adresse de forge pour `forge`, `chat`, `code`, `docs`,
  `supervision`, `etat`, `alertes`, `registry`, `llm-doc`, `llm-dev`.
- Certificat : installe l’autorité de Hibou (`/srv/hibou/hibou-ca.crt` sur forge) dans les navigateurs.
- Ouvre `https://forge.<domaine>` : chaque compte change son mot de passe à la première connexion, puis se connecte
  partout avec Forgejo.

# 5. Contrôler

Rien n’est validé « à l’œil » : trois commandes le prouvent.

## Diagnostic

Sur chaque hôte, `./hibou diagnostic` contrôle tout ce qui tourne : VM, cartes, pilote, services, certificats,
sauvegarde, quorum du cluster. Le rapport, sans secret, est écrit dans `/root`.

![hibou diagnostic sur l’hôte d’essai : 32 contrôles OK](../captures/0.9.12/terminal-diagnostic.png)

## Essai de bout en bout

Sur l’hôte de forge, `./hibou essai` crée un compte temporaire et refait le parcours complet d’une personne : connexion
au chat, à OpenCode et à Grafana par Forgejo, réponses sourcées, fichiers joints Word, Excel, PowerPoint et PDF,
export, pull request de documentation, runner, relecture, notification, agent de code, puis il efface le compte.

![hibou essai : 20 contrôles OK en 3 minutes](../captures/0.9.12/terminal-essai.png)

## Évaluation des modèles

`hibou evaluer tout` (sur forge) note les modèles sur des tâches de code, de rédaction et de vision ; l’évaluation
repasse chaque dimanche à 4 h. Les résultats arrivent dans Grafana (chapitre 10).

# 6. Personnes et accès

## Comptes

```bash
./hibou comptes                                    # menu : ajouter, équipes, priorité, retirer
./hibou comptes lister
./hibou comptes ajouter carole carole@hibou.lan doc,dev 2
./hibou comptes equipes carole dev
./hibou comptes priorite carole 1
./hibou comptes retirer carole                     # connexion bloquée ; dépôts et travail gardés
```

Chaque changement s’applique à forge (compte Forgejo, équipes, instance OpenCode), à doc et à dev (clé personnelle et
rang). Une VM sur un autre hôte est mise à jour par SSH ; si elle est injoignable, la commande dit quoi lancer.

## Connexion unique

| Service | Connexion | Droits |
| --- | --- | --- |
| Forgejo | compte créé par Hibou, mot de passe à changer à la première connexion | équipes `doc`, `dev`, `relecture`, `Owners` |
| Chat | par Forgejo, pas de formulaire local | modèles et bases Hibou pour tous ; conversations personnelles |
| OpenCode | par Forgejo, équipe `dev` | chacun arrive sur sa propre instance |
| Grafana | par Forgejo | administration pour `Owners`, lecture pour les autres |
| Proxmox | domaine OpenID `forgejo` | l’administrateur Hibou est administrateur Proxmox |
| API des modèles | clé personnelle | rang de priorité de la personne |

## File de priorité

Chaque serveur d’IA traite une génération à la fois par modèle. Quand la place se libère, la personne au meilleur
rang passe ; à rang égal, la première arrivée. Rien n’est interrompu. Mesuré : alice (rang 0) servie avant bob
(rang 1) même en arrivant après lui ; la complétion de code n’attend jamais derrière les longues réponses du LLM.

# Partie B — Utilisation {.partie}

Les chapitres 7 à 9 montrent le travail quotidien : le chat, la publication de la documentation et l’agent de code.

# 7. Le chat

Ouvre `https://chat.<domaine>` et connecte-toi avec Forgejo. Choisis un **modèle Hibou** selon ce que tu veux faire.

![Accueil du chat avec le rédacteur « Procédure »](../captures/0.9.12/chat-accueil.png)

## Les modèles Hibou

![Les modèles Hibou proposés dans le chat](../captures/0.9.12/chat-modeles.png)

| Modèle | Pour quoi faire |
| --- | --- |
| Procédure, Fiche technique, Guide utilisateur, Document d’architecture, Note de décision | rédiger un document selon le gabarit de son type, puis le publier |
| Documentation interne | répondre à partir de la documentation validée de `hibou-docs`, avec ses sources |
| Sécurité | répondre à partir des guides de l’ANSSI et de tes textes de référence, en les citant |
| Import d’un document | reprendre un document existant (Word, PDF…) dans le format Hibou |
| `qwen3.5-9b`, `dev.qwen3.5-9b` | les modèles bruts de doc et de dev (préfixe `dev.` pour ceux de dev) |

Titres, étiquettes et suggestions de suite sont produits par le modèle de doc, rapide, même dans une conversation
avec un modèle de dev.

## Réponses sourcées

Le modèle « Documentation interne » ne répond qu’à partir des pages validées ; chaque réponse indique ses sources.
Si la documentation ne couvre pas la question, il le dit et propose d’écrire la page manquante.

![Réponse sourcée sur une procédure validée](../captures/0.9.12/chat-documentation.png)

Le modèle « Sécurité » fait de même avec les guides de l’ANSSI et tes textes de référence.

![Réponse appuyée sur les guides de l’ANSSI](../captures/0.9.12/chat-securite.png)

## Rédiger et exporter

Décris le document voulu à un rédacteur : il suit le gabarit (sections imposées), puis, à ta demande, l’exporte en
Word, PDF, PowerPoint ou Excel aux couleurs de Hibou, ou le **publie** dans la documentation (chapitre 8).

![Procédure rédigée puis exportée en Word dans la conversation](../captures/0.9.12/chat-procedure-export.png)

Tu as ton propre gabarit (compte rendu, fiche maison) ? Colle-le dans la demande avec les faits : le rédacteur suit
tes titres, dans l’ordre, et remplit tes tableaux. Ce qui manque est marqué « À compléter : ».

![Compte rendu d’incident rédigé sur un gabarit fourni dans la demande](../captures/0.9.12/chat-gabarit.png)

Tu peux aussi joindre des fichiers (Word, Excel, PowerPoint, PDF) : le modèle les lit. Les images ne sont lues que
si le modèle de doc a la vision (paliers 4 Go, et 16 Go et plus ; pas le palier 8 Go).

## Schémas et images

Demande un **schéma** en décrivant les éléments et leurs liens : le modèle l’écrit en Mermaid et le chat le dessine
aussitôt, avec un bouton pour le télécharger. Dans un document publié, le runner vérifie chaque schéma et le site de
documentation l’affiche en image. Donne les noms exacts voulus : sinon le modèle les abrège (« VM_Forge »).

![Schéma d’architecture dessiné dans le chat à partir d’une description](../captures/0.9.12/chat-schema.png)

La **génération d’images** (illustrations, photos) n’est pas installée par défaut. C’est une option du menu de
préparation (ComfyUI), qui demande une carte graphique à elle seule : une carte de 8 Go ou plus pour SDXL en
1024 × 1024, Stable Diffusion 1.5 en 512 × 512 en dessous. Une fois installée, le bouton **Image** apparaît sous le
champ de saisie : décris l’image en français, le modèle de doc traduit la demande avant de la confier à ComfyUI.
Sur une carte de 4 Go, compte une douzaine de secondes par image : de quoi faire des icônes et des pictogrammes
simples. Pour un schéma, demande plutôt du Mermaid : Stable Diffusion ne sait pas écrire de texte lisible.

## Longues conversations

Au-delà de la moitié du contexte du modèle, les anciens échanges sont résumés automatiquement ; les derniers messages
restent tels quels. Chacun peut couper ce résumé dans ses réglages.

## Sur téléphone

Le chat s’adapte aux petits écrans.

![Le chat sur un téléphone](../captures/0.9.12/chat-telephone.png){.etroite}

# 8. Publier la documentation

La documentation suit le même chemin qu’un code : brouillon, pull request, contrôle, relecture, fusion par une personne.

1. Dans le chat, un rédacteur écrit le document. Quand tu le valides, il le **publie** : une branche
   `redaction/<personne>/…` et une pull request dans `hibou-docs`, à ton nom.
2. Le **runner** contrôle le style Markdown, les sections du gabarit et les schémas.
3. Le **relecteur** donne un avis consultatif, ligne par ligne, avec la gravité de chaque point.
4. Une autre personne corrige si besoin, **approuve et fusionne**.
5. Le site `docs.<domaine>` est reconstruit et la base du chat resynchronisée : « Documentation interne » répond
   désormais avec cette page comme source.

![Pull request ouverte depuis le chat, avec l’avis du relecteur](../captures/0.9.12/forge-pull-request.png)

![Le document proposé, dans l’onglet « Fichiers modifiés »](../captures/0.9.12/forge-pull-request-fichiers.png)

> Le relecteur est **consultatif** : avec un petit modèle, certains points sont discutables. La décision reste humaine.

![Les dépôts de l’organisation Hibou dans Forgejo](../captures/0.9.12/forge-organisation.png)

![Une page publiée sur le site de documentation](../captures/0.9.12/docs-page.png)

# 9. Développer avec l’agent

Ouvre `https://code.<domaine>` (équipe `dev`) : tu arrives sur **ta** instance OpenCode. Ouvre le dossier
`/workspace`, crée une session et décris ce que tu veux.

L’agent lit ses consignes (hors ligne, miroir, règles de Forgejo), puis :

1. crée le dépôt s’il n’existe pas (branche `main` protégée, `.gitignore`) ;
2. travaille sur une branche `agent/<sujet>`, installe ce qu’il faut **par le miroir** et lance les tests ;
3. pousse et ouvre la pull request « Demandé par @<toi> » ; le relecteur commente, une personne fusionne.

![Une session de l’agent de code : dépôt créé, tests écrits, pull request ouverte](../captures/0.9.12/opencode.png)

Garde-fous : pas de push direct sur `main`, conteneur sans droits root, refus d’office de `sudo`, `apt` ou de
l’affichage des secrets ; les autres commandes te sont soumises avant de s’exécuter.

## Autocomplétion

Un petit modèle de complétion (« FIM ») tourne en permanence sur dev, à côté du LLM ; il répond en 100 à 400 ms.
Les éditeurs s’y branchent avec ta clé personnelle, à l’adresse `https://llm-dev.<domaine>`.

## Miroir

Les dépôts pip, npm, git et les images Docker du miroir sont publiés dans Forgejo. Un paquet absent : ajoute-le aux
listes du miroir, puis `telecharger` et `mettre-a-jour forge`.

# Partie C — Exploitation {.partie}

Les chapitres 10 à 14 couvrent la supervision, les sauvegardes, les mises à jour, la sécurité et le dépannage.

# 10. Supervision et alertes

Grafana (`supervision.<domaine>`) propose trois tableaux Hibou.

![« LLM en direct » : modèles chargés, file d’attente, contexte, débit, usage par personne](../captures/0.9.12/supervision-llm.png)

![« Évaluation des modèles » : taux de réussite et débit par serveur](../captures/0.9.12/supervision-evaluation.png)

| Tableau | À regarder |
| --- | --- |
| Vue d’ensemble | machines joignables, âge de la dernière sauvegarde, température et mémoire des cartes, disques, processeurs |
| LLM en direct | file d’attente, contexte utilisé, tokens par seconde, attente et usage par personne |
| Évaluation | notes et débit de chaque modèle, évolution |

Les alertes (machine injoignable, sauvegarde en retard, file bloquée, attente longue, contexte saturé, carte trop chaude, disque presque plein, erreur SMART, évaluation en recul…) arrivent aux
administrateurs dans **ntfy** (`alertes.<domaine>`) ; l’équipe reçoit les avis « PR à relire ». L’état des
services est sur `etat.<domaine>`.

# 11. Sauvegarde et restauration

- **forge** est sauvegardée chaque nuit à 3 h (vzdump, mode snapshot, 7 jours et 4 semaines gardés) ; Forgejo est
  exporté à 2 h. doc et dev se reconstruisent depuis le bundle.
- Au-delà de 26 h sans sauvegarde réussie : alerte `SauvegardeEnRetard` et point d’attention dans `hibou diagnostic`.
- Range le stockage de sauvegarde **hors** du disque des VM.

Essaie une restauration une fois, sur une VM jetable, sans gêner la forge en service :

```bash
qmrestore <sauvegarde> <nouvel id> --storage <stockage> --unique 1
qm set <nouvel id> --net0 <même carte>,link_down=1      # même adresse que forge : réseau coupé
qm start <nouvel id>                                    # contrôler par « qm guest exec », puis :
qm destroy <nouvel id> --purge 1
```

Mesuré : 11 min pour 22 Go, puis 4 min de démarrage.

# 12. Mettre à jour

```bash
./hibou telecharger /mnt/hibou/bundle     # machine connectée, même disque, « La garder »
./hibou verifier                          # sur l’hôte
./hibou mettre-a-jour forge               # puis doc, puis dev
```

Seul ce qui a changé est copié et rechargé ; comptes, dépôts, conversations et sessions de l’agent sont gardés. La VM
ne redémarre que si le noyau ou le pilote NVIDIA changent (redémarrage automatique). Ensuite : `diagnostic` sur
chaque hôte et `essai` sur l’hôte de forge.

Changer de cartes ou de profil : « Changer seulement les cartes et les modèles » au menu de `telecharger`, puis
`mettre-a-jour` du serveur concerné.

# 13. Sécurité

- **Réseau** : aucune VM ne sort sur Internet ; les ports des serveurs d’IA ne répondent qu’à forge ; tout passe par
  Caddy en TLS.
- **Secrets** : chiffrés dans le bundle (`secrets.chiffre`, phrase de passe) ; jamais affichés par le script ; clés
  personnelles dans `/root/hibou-acces.txt` sur forge, à remettre puis effacer.
- **Un secret a pu être vu** (essai, capture, journal) : `./hibou renouveler-secrets` sur l’hôte de forge. Nouvelles
  clés d’API, nouveaux jetons des comptes de service (anciens révoqués), nouvelles applications de connexion, nouveau
  secret de webhook. Restent à changer à la main : mots de passe des personnes et de l’administrateur, phrase du bundle.
- **Comptes** : double authentification de l’administrateur Forgejo ; branche `main` protégée partout, y compris pour
  les administrateurs.
- **Versions figées** : `versions.lock` fixe chaque image, modèle et paquet ; `verifier` contrôle toutes les empreintes.

# 14. Dépannage

| Symptôme | Que faire |
| --- | --- |
| Quelque chose ne va pas, sans savoir quoi | `./hibou diagnostic` sur l’hôte : rapport sans secret dans `/root`, à joindre à un ticket |
| Une étape d’installation échoue | lis le message, corrige, relance la même commande ; `HIBOU_SAUTER=vm,copie` pour sauter des étapes |
| « Service(s) qui redémarrent en boucle » | `docker compose -f /srv/forgejo/compose.yaml logs --tail 50 <service>` sur forge |
| « Le serveur doc ne répond pas » dans le chat | la VM doc est arrêtée ou redémarre : `qm status`, puis `diagnostic` sur son hôte |
| Le chat est lent sur un modèle de dev | une longue réponse de l’agent est en cours : la file la sert d’abord (tableau « LLM en direct ») |
| Relecture « impossible » sur une pull request | le serveur dev est arrêté, ou le modèle n’a pas pu rendre d’avis : relecture humaine |
| L’agent ne trouve pas un paquet | ajoute-le aux listes du miroir, puis `telecharger` et `mettre-a-jour forge` |
| Un secret a pu être vu | `./hibou renouveler-secrets` sur l’hôte de forge |

## Commandes

| Commande | Où | Effet |
| --- | --- | --- |
| `hibou telecharger [dossier]` | machine connectée | questions, puis préparation du bundle |
| `hibou verifier [dossier]` | partout | contrôle des empreintes SHA-256 |
| `hibou en-ligne [dossier]` | hôte connecté | bundle dans une VM temporaire, puis installation |
| `hibou installer <rôle>` | hôte Proxmox | crée la VM et installe tout, sans question |
| `hibou mettre-a-jour <rôle>` | hôte Proxmox | n’apporte que ce qui a changé |
| `hibou comptes [action]` | hôte Proxmox | personnes : lister, ajouter, équipes, priorité, retirer |
| `hibou diagnostic` | hôte Proxmox | contrôle tout, rapport sans secret |
| `hibou essai` | hôte de forge | essai de bout en bout avec un compte temporaire |
| `hibou evaluer <doc\|dev\|tout>` | forge | note les modèles, met à jour Grafana |
| `hibou renouveler-secrets` | hôte de forge | nouvelles clés, jetons et secrets de connexion |
| `hibou certificats` | forge | contrôle et répare les certificats internes (lancé seul à chaque démarrage) |
| `hibou miroir` | forge | republie le miroir dans Forgejo |
| `hibou configurer` | forge | rejoue comptes, dépôts et connexion unique |
| `hibou autotest` | partout | cohérence des réglages |

Rôles : `forge`, `doc`, `dev`, `noeud`. Ordre : forge, puis doc et dev.
