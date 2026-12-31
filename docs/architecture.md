# Architecture de Hibou

## Principes

- **Hors ligne.** Aucune VM Hibou ne sort sur Internet. Tout ce qui sert entre par un bundle préparé sur une machine
  connectée, vérifié par empreintes, aux versions figées (`versions.lock`).
- **Un script.** `hibou` prépare, installe, met à jour, configure, évalue. Pas d’étape manuelle dans les VM.
- **Indépendant du matériel.** Le profil de modèles suit la mémoire vidéo de chaque serveur, de 4 Go à 128 Go,
  une ou plusieurs cartes. Les réglages propres à un site passent par le menu ou des variables, jamais par le script.
- **Humain dans la boucle.** Les IA proposent (pull request), une personne relit et fusionne.

## Vue d’ensemble

```mermaid
flowchart LR
  subgraph connecte["Machine connectée"]
    t["hibou telecharger"] --> b[("Bundle<br>paquets, images, modèles,<br>miroir, secrets chiffrés")]
  end
  b -. disque .-> pve
  subgraph pve["Proxmox, réseau isolé"]
    subgraph forge["VM forge"]
      caddy["Caddy :443<br>TLS interne"] --> fj["Forgejo"]
      caddy --> acc["Page d’accueil"]
      caddy --> owui["Open WebUI<br>Hibou, Hibou · Code"]
      caddy --> oc["OpenCode<br>1 par développeur"]
      caddy --> docs["Site docs"]
      caddy --> sup["Grafana, ntfy"]
      fj --> run["Runner Actions<br>(docs)"]
      fj --> ci["Runner de tests<br>(CI des PR de code)"]
      fj --> rel["Relecteur"]
    end
    subgraph doc["VM doc (cartes en passthrough)"]
      pd["File de priorité :8080"] --> lsd["llama-swap<br>rédaction, vision, embeddings,<br>reranker (carte de recherche)"]
    end
    subgraph dev["VM dev (cartes en passthrough)"]
      pv["File de priorité :8080"] --> lsv["llama-swap<br>code, complétion"]
    end
    owui --> pd
    owui -.->|modèles de dev| pv
    oc --> pv
    rel --> pv
  end
```

## Rôles

| Rôle | VM | Contenu |
| --- | --- | --- |
| `forge` | Sur un nœud Proxmox ; 2 cœurs, 12 Go, 80 Go au minimum (menu : 8 cœurs, 32 Go, 200 Go) | Forgejo, Open WebUI, OpenCode, Caddy, oauth2-proxy, runner de docs, runner de tests (CI), relecteur, page d’accueil, Prometheus, Alertmanager, Grafana, ntfy |
| `doc` | Sur l’hôte de ses cartes ; la mémoire de l’hôte moins un quart, 16 Go au minimum (ou `HIBOU_RAM_GPU`), partagée en deux si dev est sur le même hôte | Pilote NVIDIA figé, llama-swap (llama.cpp CUDA), file de priorité, exporteurs ; ComfyUI si une carte d’images est prévue |
| `dev` | Idem | Pilote, llama-swap, file de priorité, exporteurs |
| `noeud` | Aucune VM | Exporteurs de supervision sur les autres hôtes |

Les VM sont créées par cloud-init depuis l’image Ubuntu du bundle, processeur `host`, agent QEMU, disque agrandi à
toute la taille demandée. Les cartes passent entières à la VM (`vfio-pci`, sans redémarrage de l’hôte).

## Serveurs de modèles

- **llama-swap** charge les modèles du profil à la demande (`ttl: 0`, groupes exclusifs si la mémoire est juste).
  Chaque modèle : contexte réel déclaré, `-np 1` (tout le contexte pour la requête en cours), cache KV en `q8_0`,
  `-fa on`, réponse plafonnée par `-n` à un quart du contexte (32k au plus) pour qu’une boucle ne bloque pas le serveur.
- **Plusieurs cartes** : le LLM ne s’étend que sur les cartes du modèle choisi au menu, `--split-mode layer` et
  `--tensor-split` au prorata de leur mémoire. Chaque serveur est épinglé à ses cartes par UUID (`CUDA_VISIBLE_DEVICES`,
  dans l’ordre de `nvidia-smi`) : CUDA ne peut pas les renuméroter.
- **File de priorité** (service `priorite`, port 8080) : vérifie la clé, une génération à la fois par modèle ; quand une
  place se libère, l’utilisateur le mieux classé passe, à rang égal le premier arrivé ; rien n’est interrompu.
  Métriques : requêtes, attente, tokens, contexte utilisé et maximal, par modèle et par utilisateur.
- **Carte de recherche** (doc, option) : une petite carte à part porte les embeddings (Qwen3-Embedding) et le reranker
  (Qwen3-Reranker 0.6B) ; Open WebUI passe alors en recherche hybride (mots-clés et sens, 30 candidats, 10 gardés).
  Sans elle, les embeddings tournent sur le processeur et il n’y a pas de reranker.
- **Complétion FIM** (dev) sur la carte dès 8 Go, sur le processeur au profil 4 Go ; **vision** par projecteur
  multimodal (F16). De 32 à 96 Go, le modèle 7B est contrôlé sur la vraie carte à l’installation, retour au 3B s’il ne passe pas.
- **Renfort** : les demandes « Hibou » passent sur les cartes de dev quand personne ne code (même modèle des deux côtés) ;
  Hibou · Code reste prioritaire, une réponse en cours se termine (`HIBOU_RENFORT=0` le coupe).
- **Raisonnement coupé** pour les modèles qui en ont un (Qwen3.5, Qwen3.8) dans le chat de doc, le relecteur et la
  compression : sinon ils peuvent épuiser leur budget de réponse avant d’écrire quoi que ce soit.
- **Pare-feu** : les ports 8080, 8188, 9100 et 9835 ne répondent qu’à forge. Le port 8880 de doc et dev (alerte de secours) se lit depuis tout le réseau, sans compte ;
  il ne dit que l’état de forge, et n’accepte aucun envoi venu d’ailleurs que de sa VM.

## forge

| Service | Rôle | Accès |
| --- | --- | --- |
| Caddy | Seul point d’entrée, TLS par l’autorité interne, pages d’erreur à la charte | 443 |
| Forgejo | Dépôts, équipes, paquets (pip, npm, Maven, NuGet, Cargo, Go, Debian, RPM, conteneurs), Actions, fournisseur OIDC | `forge.`, SSH 2222 |
| Open WebUI | Chat, rédacteurs Hibou, outils, bases de connaissances, filtre de compression ; titres, étiquettes et suivis générés par le modèle de doc | `chat.` |
| OpenCode | Un conteneur par personne de l’équipe dev (`opencode-<utilisateur>`), avec son mot de passe, ajouté par Caddy | `code.`, routé par compte |
| oauth2-proxy | Connexion par Forgejo devant OpenCode, le site docs, l’état et les alertes | — |
| Runner | Contrôle et publication de la documentation (image `docs-builder`) | — |
| Relecteur | Avis consultatif sur chaque pull request, par le LLM de dev | webhook d’organisation |
| Page d’accueil | Services, « Pour toi », espace Chat et Code (`/espace/`), page d’administration (`/admin/`, administrateurs) | `accueil.` |
| Pages réservées | Un dépôt par équipe, réuni à `hibou-docs` à la publication ; membres tenus à jour chaque minute (`hibou-publication`, `amorces/reserve/reserve.py`) | organisation `hibou-equipes`, l’équipe et les administrateurs |
| Hibou · Infra | Lectures de la nuit, rapport du matin, changements typés (option, voir plus bas) | dépôt `hibou-nuit`, organisation `hibou-administration`, administrateurs seulement |
| Supervision | Prometheus, Alertmanager, Grafana, ntfy | `supervision.`, `alertes.` |

forge sert aussi le DNS du domaine (dnsmasq) et l’heure (chrony) au réseau isolé.

## Identité et accès

| Service | Connexion | Droits |
| --- | --- | --- |
| Forgejo | Comptes créés par le script, mot de passe à changer à la première connexion | Équipes `dev`, `doc`, `relecture`, `administration` (rôle administrateur limité) ; `Owners` : compte administrateur de Hibou seul |
| Open WebUI | OIDC Forgejo, pas de formulaire local | Modèles, outils et bases Hibou ouverts à tous les comptes ; conversations et fichiers personnels ; administrateur : `owners` seulement |
| OpenCode | oauth2-proxy, groupes `dev` et `owners` | Chaque personne arrive sur sa propre instance ; sans instance : refus clair |
| Grafana | OAuth Forgejo | Administrateur pour `owners`, éditeur pour `administration`, lecture pour les autres |
| Proxmox | Domaine OpenID `forgejo` | L’administrateur Hibou est Administrator |
| API des modèles | Clé par utilisateur | Rang de priorité de l’utilisateur |

## Chaîne documentaire

1. Une personne demande un document à l’assistant Hibou (procédure, fiche technique, guide, architecture, décision) ;
   il suit le gabarit du type, joint d’office à la demande, et s’appuie sur la base « Hibou · Templates ». Si la personne fournit son propre
   gabarit, il suit le sien (sans champ `modele` : le runner ne lui impose pas de sections).
2. Elle valide le brouillon ; l’outil `publier_forgejo` crée `redaction/<personne>/<chemin>-<date>`, commite au nom de
   la personne et ouvre la pull request dans `hibou-docs`.
3. Le runner contrôle le style Markdown, les sections du gabarit et les schémas Mermaid ; le relecteur donne son avis.
4. Une autre personne approuve et fusionne. Dans les minutes qui suivent, `hibou-publication` (sur forge) reconstruit le site `docs.`
   et resynchronise la base « Hibou · Documentation » : Hibou répond alors avec cette page comme source.
5. À tout moment, l’outil `exporter_document` produit un `.docx`, `.pdf`, `.pptx` ou `.xlsx` téléchargeable.

Longues conversations : le filtre `compression_contexte` résume les anciens échanges au-delà de 70 % du contexte
du modèle (le reste sert aux extraits de la base et à la réponse) et garde les derniers messages tels quels.

## Chaîne de code

1. La personne parle à son instance OpenCode ; l’agent lit `AGENTS.md` (hors ligne, miroir, règles Forgejo).
2. Nouveau projet : `forgejo-nouveau-depot` crée le dépôt, protège `main`, clone, pose un `.gitignore`.
3. L’agent travaille sur `agent/<sujet>`, teste (pytest fourni), puis `forgejo-pr` pousse et ouvre la pull request
   « Demandé par @<personne> ». Commits au nom de la personne, committer `hibou-dev`.
4. Le relecteur commente ; une personne fusionne.

Garde-fous : `main` protégée dans tous les dépôts (push direct refusé, une approbation, règle appliquée aux
administrateurs), pas de création de dépôt par push, conteneur non root sans socket Docker, refus d’office de
`sudo`, `apt`, `--index-url`, `rm -rf .git`, de l’affichage des secrets ; le reste des commandes est soumis à
l’accord de la personne dans l’interface.

## Bundle, versions et mises à jour

| Dossier | Contenu |
| --- | --- |
| `apt/` | Paquets Ubuntu (VM) et Proxmox (hôtes), pilote NVIDIA figé, NVIDIA Container Toolkit |
| `images/` | Images Docker en `.tar.zst`, tirées par empreinte, plus les images construites localement |
| `models/<rôle>/` | GGUF du profil choisi, révision Hugging Face figée |
| `mirror/` | Paquets (pip, npm, Maven, NuGet, Cargo, Go…), dépôts git et images à publier dans Forgejo |
| `owui-py/` | Modules Python des exports PDF, Word, PowerPoint et Excel d’Open WebUI |
| `extra/` | Image cloud Ubuntu, exportateur SMART |
| `amorces/`, `charte/` | Dépôts amorcés, outils Open WebUI, modèles Hibou, thèmes |

`mettre-a-jour` commence par un instantané Proxmox de la VM (`hibou-avant-maj`, disque seul, remplacé à chaque mise à jour),
ne recopie que les fichiers changés, ne recharge que les images changées, rejoue configuration,
consignes et outils, puis vérifie qu’aucun service ne redémarre en boucle. La VM ne redémarre que si le noyau ou le
pilote changent ; quand le pilote NVIDIA change, elle redémarre d’elle-même. Un contrôle final (conteneurs, service
principal, petite image si la création d’images est installée) ramène seul la VM à l’instantané en cas d’échec
(`HIBOU_RETOUR_AUTO=non` pour l’éviter) ; `hibou revenir <rôle>` le fait à la main.

Composants : sur forge, seul le socle (Forgejo, Caddy, oauth2-proxy, DNS et heure) est imposé ; chat, documentation,
supervision, notifications, état, tests (CI), relecteur, évaluation, résumé, accueil et sauvegarde se cochent à la
préparation et se changent ensuite (`hibou mettre-a-jour forge` retire ou ajoute les conteneurs, données gardées).

Certificats : l’autorité racine (dix ans) est installée sur les postes ; l’intermédiaire est contrôlé au démarrage de
forge et à chaque mise à jour, et renouvelé s’il lui reste moins de 30 jours (`hibou certificats`).

## Administration et Hibou · Infra

- **Page d’administration** (`accueil.<domaine>/admin/`) : elle ne commande rien directement. Elle dépose des demandes signées,
  prises dans une liste fermée d’actions ; chaque hôte vient les chercher, les vérifie, les exécute et publie le compte rendu.
  Une demande déjà faite n’est jamais rejouée.
- **Hibou · Infra** (`hibou nuit`, option) : la nuit, lecture du cluster, des alertes et des équipements déclarés, rapport au
  matin. Les changements réseau passent uniquement par des actions typées déjà relues : Hibou calcule la différence et le
  retour arrière, applique après validation (ou seul, si la règle de l’équipement le permet), puis contrôle. Le script écrit
  par le modèle tourne dans un bac à sable sans réseau ni identifiant.
- **Carte du réseau** (`amorces/nuit/carte.py`) : elle réunit ce que les équipements déclarés savent de leurs voisins et, sur les
  plages permises, ce qui répond. Une seule source, `/srv/hibou/nuit/reseau.json` ; en découlent `RESEAU.md` et `ADRESSES.md`
  (dépôt `hibou-nuit`) et le fichier que le chat lit. `suivi.py` en tire les contrôles,
  les dossiers de remplacement et les prévisions. Rien de tout cela n’écrit sur un équipement.

## Supervision, évaluation, sauvegardes

- Grafana : « Vue d’ensemble », « LLM en direct » (file d’attente, contexte, tokens/s), « Évaluation des modèles », « Qualité »,
  « Dev », « Agent de code », « Usage par équipe », « Consommation électrique ».
- `hibou-eval` chaque dimanche à 4 h, ou `hibou evaluer` : tâches de code, de rédaction et de vision ; doc et dev
  évalués en parallèle ; une erreur d’API compte 0.
- Alertes : Alertmanager vers ntfy ; état des services de forge dans Grafana.
- Sauvegarde de forge chaque nuit à 3 h (vzdump, 7 jours et 4 semaines) et export Forgejo à 2 h. doc et dev se
  reconstruisent depuis le bundle.

## Charte

Thèmes Forgejo (`hibou-nuit`, `hibou-brume`, `hibou-auto`), Open WebUI (CSS, logos, écran de démarrage), OpenCode (terminal et
page web), VSCodium, schémas Mermaid, tableaux Grafana, site docs, pages maison et pages d’erreur de Caddy, couleurs du terminal :
toutes issues des jetons de `charte/`. Ce qui change dans chaque outil, et ce qu’on laisse : [charte/OUTILS.md](../charte/OUTILS.md).
