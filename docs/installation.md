# Installation pas à pas

Trois temps : préparer le bundle sur une machine connectée, l’apporter sur un disque, installer chaque rôle depuis
son hôte Proxmox. Les commandes d’installation se lancent en root sur l’hôte ; le script crée lui-même les VM.

## 0. Avant de commencer

- **Hôtes GPU** (doc, dev) : Proxmox VE 9 (version essayée), cartes NVIDIA, BIOS avec la virtualisation (VT-x/VT-d ou AMD-V/IOMMU)
  et « Above 4G decoding » activés. Le script vérifie l’IOMMU et confie les cartes à `vfio-pci` sans redémarrer l’hôte.
- **forge** : un nœud Proxmox quelconque (ou un cluster). 2 cœurs, 12 Go de RAM et 80 Go de disque au minimum (validé) ;
  le menu propose 8 cœurs, 32 Go et 200 Go.
- **Stockages Proxmox** : un pour les disques des VM, un pour les sauvegardes de forge (type « VZDump backup file »).
- **Réseau** : un pont Proxmox (par exemple `vmbr1`) relié au réseau isolé, et une adresse libre par VM
  (forge, doc, dev), en plus de celles des hôtes. Aucune passerelle vers Internet n’est nécessaire.
- **Machine connectée** : Ubuntu avec Docker, python3-venv, git, zstd, openssl, rsync, et un **disque séparé** pour le
  bundle (20 à 300 Go selon les profils). Le script refuse d’écrire le bundle sur le disque système. Mémoire : 12 Go conseillés
  (la construction des images sature une machine de 6 Go).

## Installation en ligne (sans disque de transport)

Si l’hôte Proxmox qui portera forge a accès à Internet, une seule commande fait tout, sur place, sans télécharger
l’archive à la main (en root) :

```bash
curl -fsSL https://marty-mcfiy.github.io/Hibou/installer.sh | bash
```

Elle récupère la dernière version publiée (`HIBOU_VERSION=0.25.0` devant `bash` pour une autre), vérifie son empreinte et
ses signatures (ed25519, et ML-DSA-87 si OpenSSL la connaît) avec les clés publiques écrites dans le script, et s’arrête
sans rien exécuter au moindre écart. Elle refuse une machine qui n’est pas un hôte Proxmox, sans Internet ou sans 5 Go
libres dans `/var/lib/hibou`. Puis elle lance, depuis l’archive vérifiée :

```bash
sudo ./hibou en-ligne /var/lib/hibou/bundle
```

ce que tu peux aussi faire toi-même après avoir téléchargé et vérifié l’archive.

1. Elle crée une **VM de préparation** (Ubuntu et Docker) sur un pont qui mène à Internet : numéro, pont, adresse et
   passerelle sont demandés une fois (compter 60 Go de disque pour 4 Go de cartes, 300 Go pour 48 Go et plus : le cache de Docker double la place du bundle).
2. Elle y lance le **même menu** que `telecharger` et prépare le bundle (versions figées, empreintes).
3. Elle le **rapatrie** sur l’hôte, le vérifie, arrête la VM de préparation (gardée pour les mises à jour).
4. Elle **installe** forge sur cet hôte, puis doc et dev : sur cet hôte, ou sur l’hôte de leurs cartes par SSH
   (root, comme entre les nœuds d’un cluster Proxmox). Une VM déjà installée est mise à jour.

Les VM Hibou restent sans Internet. Pour mettre à jour : relancer `hibou en-ligne`, qui ne retélécharge que ce qui a
changé. Sans Internet sur l’hôte : bundle sur disque, ci-dessous.

## 1. Préparer le bundle

```bash
./hibou autotest
./hibou telecharger /mnt/hibou/bundle
```

Le menu demande :

| Question | Exemple |
| --- | --- |
| Serveurs d’IA | doc et dev, doc seulement ou dev seulement : seules les questions et les modèles utiles suivent |
| Domaine | `hibou.lan` |
| Réseau, passerelle | `10.99.0.0/24`, vide |
| Pont, VLAN | `vmbr1`, vide |
| Adresses forge, doc, dev | `10.99.0.10`, `10.99.0.20`, `10.99.0.30` |
| Adresses des hôtes Proxmox doc et dev | celles de leurs hôtes (identiques si un seul hôte) |
| Nœuds du cluster à superviser | adresses séparées par des espaces, ou vide |
| Numéros de VM, disques | `210`, `220`, `230` ; 200, 400, 600 Go proposés (80 Go suffisent pour forge à l’essai) |
| forge : mémoire, cœurs | 32 Go, 8 proposés ; 12 Go et 2 cœurs au minimum |
| Stockages | disques des VM, sauvegardes |
| Cartes de dev et de doc | modèle et nombre ; le profil conseillé suit la mémoire vidéo |
| Génération d’images | « Non », une carte dédiée en plus, ou une des cartes du LLM de doc s’il en a au moins deux (à valider) |
| Carte de recherche (doc) | « Oui » si l’hôte doc a une petite carte en plus (4 à 8 Go) : elle porte les embeddings et le reranker au lieu de ralentir le LLM |
| Miroir | « Oui » : versions de Python à couvrir ; listes pip, npm, git et images dans `miroir.d/` |
| Documentation de sécurité | « Toutes (conseillé) » ou source par source : ANSSI, CERT-FR, CNIL, textes européens, ENISA, NIST, OWASP, Cybermalveillance (environ 420 Mo), et tes textes de référence (`securite.d/autres.txt`, `securite.d/ajouts/`, PDF ou Markdown) pour la base « Hibou · Sécurité » |
| Composants | tout coché par défaut ; décoche ce dont tu n’as pas l’usage (page d’état, évaluation, résumé de la semaine…) : les dépendances se règlent seules |
| Modèle des documents exportés | Hibou, Classique, Moderne, Sobre, ou celui de l’entreprise (`modele.docx`, `modele.pptx` dans `modeles/entreprise/`) |
| Administrateur, utilisateurs | identifiant et adresse ; utilisateurs dans l’ordre de priorité, serveurs doc, dev ou les deux. La liste peut rester vide : `hibou comptes` après l’installation |
| Phrase de passe | chiffre les secrets du bundle |

Puis contrôle et taille :

```bash
./hibou verifier /mnt/hibou/bundle
du -sh /mnt/hibou/bundle
```

Un second passage (« La garder », versions gardées) ne retélécharge rien qui n’a pas changé. `HIBOU_PARTIES=apt,extra` ne refait que
certaines parties ; `HIBOU_ACTUALISER=tout` (ou des noms séparés par des virgules) reprend les versions les plus récentes.
Lance toujours `telecharger` avec le même utilisateur.

La partie `extra` prend aussi la base des vulnérabilités du matériel (`nvd.nist.gov`, environ 200 Mo lus, 2 Mo gardés). Si ce
site est injoignable, la préparation continue avec la base du bundle précédent.

## 2. Apporter le bundle

Démonte le disque et branche-le sur l’hôte Proxmox de forge (ou copie le dossier). Puis, sur cet hôte :

```bash
cd /mnt/hibou/bundle
./hibou verifier
```

## 3. forge

```bash
./hibou installer forge
```

Le script crée la VM, installe Docker, Forgejo, Open WebUI, OpenCode, Caddy, la supervision, le runner, le relecteur,
publie le miroir et configure la connexion unique (y compris celle de Proxmox par Forgejo). Il écrit sur forge
`/root/hibou-acces.txt` : clés d’API des utilisateurs, adresses, commande Proxmox.

## 4. doc et dev

Sur l’hôte des cartes doc, puis sur celui des cartes dev :

```bash
./hibou installer doc
./hibou installer dev
```

Un hôte partagé avec d’autres VM : limite la VM GPU avec `HIBOU_RAM_GPU=<Go> HIBOU_CPU_GPU=<fils>`.
doc et dev sur le même hôte Proxmox : la mémoire restante (forge déduite si elle y tourne) est partagée en deux, et chaque VM ne reçoit
que ses cartes : doc prend sa carte de recherche, sa carte d’images et ses cartes de LLM (modèle et nombre du menu), dev les suivantes.
À la fin, le script vérifie `nvidia-smi`, l’API du serveur, et lance une première évaluation des modèles.

Si doc est installé après forge (cas normal), relance une fois `./hibou mettre-a-jour forge` : la base
« Hibou · Templates » du chat a besoin des embeddings de doc pour se remplir.

## 5. Postes clients

- Résolution des noms : utilise forge comme DNS (il sert tout le domaine), ou ajoute dans `/etc/hosts` l’adresse de
  forge pour `forge`, `chat`, `code`, `docs`, `supervision`, `alertes`, `accueil`, `llm-doc`, `llm-dev` (seulement les composants installés).
- Certificat : installe l’autorité de Hibou, `/srv/hibou/hibou-ca.crt` sur forge.
- Ouvre `https://forge.<domaine>` : chaque compte change son mot de passe à la première connexion, puis se connecte
  partout avec Forgejo.

**Ports à ouvrir des postes vers forge** : TCP 443 (pages, chat, code, API des modèles) ; TCP 2222 (git en SSH) ; TCP 22
pour « piloter le poste » (`/remote` dans `hibou-code` : tunnel sortant vers un compte qui ne permet que lui). Port 22 fermé :
`/remote` le dit et réessaie seul ; `/remote copier` reste possible par le 443.

## 6. Mettre à jour

```bash
./hibou telecharger /mnt/hibou/bundle      # sur la machine connectée, même disque
./hibou mettre-a-jour forge                # puis doc, dev selon ce qui a changé
```

Seul ce qui a changé est copié et rechargé ; comptes, dépôts, conversations et sessions de l’agent sont conservés.
Ensuite : `./hibou diagnostic` sur chaque hôte et `./hibou essai` sur l’hôte de forge.
Sur un hôte qui porte plusieurs VM : `./hibou mettre-a-jour tout` (forge, puis doc, puis dev). Dans un cluster, depuis l’hôte de forge :
`./hibou mettre-a-jour cluster` (tous les hôtes de Hibou, puis les nœuds supervisés).
Durée : quelques minutes par rôle quand peu de choses ont changé ; un saut de plusieurs versions peut prendre plus d’une heure
pour forge, surtout pour recharger le miroir de dépendances. Prévois une fenêtre de maintenance en conséquence.

**Filet de sécurité.** Chaque mise à jour commence par un instantané Proxmox de la VM (`hibou-avant-maj`, disque seul, VM en
marche, quelques secondes) et finit par un contrôle (conteneurs en marche, service principal joignable). Si quelque chose ne va
pas après coup :

```bash
./hibou revenir forge                      # ou doc, dev : sur l’hôte de la VM ; tape « revenir » pour confirmer
```

La VM revient à son état d’avant la mise à jour et redémarre ; ce qui a été fait dedans depuis est perdu (pour forge : dépôts,
tickets, comptes, conversations). Un seul instantané par VM, remplacé à chaque mise à jour. Si le stockage refuse l’instantané
(disque en raw sur NFS ou dossier), la mise à jour s’arrête ; `HIBOU_INSTANTANE=non ./hibou mettre-a-jour <rôle>` passe outre.

Paquets sur un stockage moins cher : `./hibou disque-paquets <stockage Proxmox> [Go]`, puis `./hibou mettre-a-jour forge`.
Les miroirs (pip, npm, conteneurs), le registre et les copies de Forgejo passent sur un second disque de la VM, toujours
sauvegardé avec elle.

Bundle partagé (cluster) : `./hibou partager-bundle /mnt/pve/<stockage partagé>/hibou-bundle` copie le bundle sur le
stockage partagé ; ensuite, sur n’importe quel nœud, `hibou comptes`, `hibou diagnostic`… le prennent d’office, sans
recopier `secrets.chiffre`. `hibou partager-bundle retirer` revient aux copies locales.

## 7. Comptes des personnes

```bash
./hibou comptes                                   # menu : ajouter, équipes, priorité, retirer
./hibou comptes lister
./hibou comptes ajouter carole carole@hibou.lan doc,dev 2   # rang 2 dans la file ; mot de passe initial demandé
./hibou comptes importer personnes.csv            # plusieurs d’un coup, voir ci-dessous
./hibou comptes equipes carole dev
./hibou comptes priorite carole 1
./hibou comptes retirer carole                    # connexion bloquée ; dépôts et espace de travail gardés
```

Chaque changement met à jour `secrets.chiffre` du bundle puis s’applique à forge (compte Forgejo, équipes, instance
OpenCode), doc et dev (clé personnelle et rang dans la file). Une VM sur un autre hôte est mise à jour par SSH
(configuration seulement) ; si elle est injoignable, la commande dit quoi lancer sur son hôte. Les clés personnelles
sont dans `/root/hibou-acces.txt` sur forge.

Retirer quelqu’un : `hibou comptes retirer`, ou le sortir de ses groupes (ou le désactiver) dans l’annuaire. Tous les
sites se ferment pour lui en quelques minutes, chat et supervision compris ; ses dépôts restent. Le dernier
administrateur ne peut pas être retiré. Bloquer un compte à la main dans Forgejo ferme la forge et les sites de la
connexion unique, pas sa session du chat ni de la supervision : passe par `hibou comptes retirer` ou par l’annuaire.

Plusieurs personnes d’un coup : un fichier (texte ou CSV d’un tableur, séparateur `;`), une ligne par personne. Le mot de
passe initial est facultatif : absent, il est tiré au sort et noté dans `/root/hibou-comptes-nouveaux.txt` (lisible par root).
Tout le fichier est vérifié avant d’ajouter qui que ce soit ; les personnes arrivent en fin de file.

```text
identifiant;courriel;equipes;mot de passe
alice;alice@hibou.lan;doc
bruno;bruno@hibou.lan;doc,dev;MotDePasse-initial-1
```

OpenCode sur les postes : chaque personne de l’équipe dev trouve dans Forgejo son dépôt privé `poste-opencode` (sa
configuration et sa clé, le certificat, les installateurs). En une commande : `irm http://accueil.<domaine>/postes/installer.ps1 | iex`
(Windows) ou `(curl -fsSL http://accueil.<domaine>/postes/installer.sh || wget -qO- http://accueil.<domaine>/postes/installer.sh) | bash` (Linux, avec curl ou wget ; si le poste n’a ni l’un ni l’autre, installe-en un depuis le miroir de paquets de Hibou ou prends le ZIP du dépôt `poste-opencode`), avec l’identifiant et le mot de passe de
la forge, demandés la première fois seulement ; ou « Code », « Télécharger ZIP », puis `INSTALLER-OPENCODE.cmd` et `INSTALLER-EDITEUR.cmd` (`.sh` sous Linux). Le logiciel vient de la
page d’accueil de Hibou (`/postes/`), sans Internet. Le dépôt suit les changements (nouvelle clé, modèles).
Pour changer de cartes ou de profil : « Changer seulement les cartes et les modèles » au menu de `telecharger`.

## 8. Autres commandes

| Commande | Où | Rôle |
| --- | --- | --- |
| `./hibou evaluer doc\|dev\|tout` | forge | Note les modèles (code, rédaction, vision) ; scores dans Grafana. Lancé seul chaque dimanche |
| `./hibou miroir` | forge | Republie le miroir pip, npm, git et images dans Forgejo |
| `./hibou configurer` | forge | Rejoue comptes, dépôts et connexion unique |
| `./hibou certificats` | forge | Renouvelle l’autorité intermédiaire si elle expire bientôt |
| `./hibou renouveler-secrets` | hôte de forge | Nouvelles clés, jetons et secrets de connexion, appliqués partout ; chaque poste relance son installation (clé personnelle changée) |
| `./hibou installer noeud` | autres nœuds | Supervision de l’hôte seulement |

## 9. Dépannage

| Symptôme | Que faire |
| --- | --- |
| Quelque chose ne va pas, sans savoir quoi | `./hibou diagnostic` sur l’hôte : un rapport sans secret dans `/root`. Pour demander de l’aide : `./hibou diagnostic --panne` |
| Un secret a pu être vu | `./hibou renouveler-secrets` sur l’hôte de forge : nouvelles clés, anciens jetons révoqués |
| Une étape échoue | Lis le message, corrige, relance la même commande : les étapes faites sont rapides. `HIBOU_SAUTER=vm,copie` pour en sauter. |
| « Service(s) qui redémarrent en boucle » | `docker compose -f /srv/forgejo/compose.yaml logs --tail 50 <service>` sur forge |
| Le chat ne répond pas | `curl http://<ip-doc>:8080/health` depuis forge ; depuis ailleurs, c’est refusé (pare-feu) |
| L’agent ne trouve pas un paquet | Ajoute-le aux listes du miroir, puis `telecharger` et `mettre-a-jour forge` (ou `hibou miroir` sur forge) |
| Certificats refusés après un long arrêt de forge | `./hibou certificats` sur forge (aussi lancé seul à chaque démarrage) |
| OpenCode affiche « Permission requise » | L’agent demande l’accord avant certaines commandes (création de dépôt) : « Autoriser une fois » ou « Toujours autoriser » |
