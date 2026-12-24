# Hibou sur une seule machine, sans Proxmox

Pour une personne ou une petite équipe : une machine Ubuntu ou Debian, avec ou sans bureau, une carte NVIDIA, et Hibou
au complet (chat, documentation, forge, agent de code). Rien n’est ouvert au réseau tant que tu ne le demandes pas.

Pour un réseau isolé, plusieurs serveurs ou deux modèles à la fois : [installation sur Proxmox](installation.md).

## Ce qu’il faut

| | Au minimum | Conseillé |
| --- | --- | --- |
| Système | Ubuntu 26.04 ou Debian 13, processeur x86-64 | |
| Carte NVIDIA | 4 Go de mémoire, dont 3,5 Go libres | 12 Go et plus |
| Pilote NVIDIA | déjà installé : `nvidia-smi` répond | |
| Mémoire | 16 Go | 32 Go |
| Disque | 100 Go libres | 200 Go |
| Internet | pour installer et mettre à jour | |

Hibou n’installe ni ne remplace jamais ton pilote. S’il manque : `sudo ubuntu-drivers install` sur Ubuntu,
[la page NVIDIA du wiki Debian](https://wiki.debian.org/NvidiaGraphicsDrivers) sur Debian, puis redémarre.

## Installer

```bash
curl -fsSL https://marty-mcfiy.github.io/Hibou/installer.sh | sudo bash
```

La commande télécharge la dernière version, vérifie son empreinte et ses signatures, contrôle la machine, puis pose
quatre questions : ce que tu veux installer, ton identifiant, ton mot de passe, et une confirmation. Avant cette
confirmation, rien n’est modifié. Coupée en route (réseau, veille, redémarrage), relance-la : elle reprend sans rien redemander.

À la fin, ferme puis rouvre ton navigateur et ouvre `https://hibou.lan`.

Le modèle est choisi d’après la mémoire **libre** de la carte, bureau ouvert :

| Mémoire libre | Modèle | Contexte |
| --- | --- | --- |
| 3,5 Go | Qwen3.5 4B | 32k |
| 6,5 Go | Qwen3.5 9B | 32k |
| 8 Go | Qwen3.5 9B | 64k |
| 15 Go | Qwen3.8 27B | 32k |
| 22 Go | Qwen4 35B-A3B (28 Go de mémoire) | 64k |
| 26 Go et plus | mêmes modèles que sur un serveur | 256k et plus |

« Hibou » et « Hibou · Code » utilisent ce même modèle : sans réflexion pour le premier, avec pour le second (le 4B n’en fait jamais). Deux
demandes en même temps passent l’une après l’autre.

## Tous les jours

| Commande | Effet |
| --- | --- |
| `sudo hibou seul diagnostic` | Contrôle tout, sans rien changer |
| `sudo hibou seul arreter` | Rend la carte et la mémoire, pour un jeu ou un rendu 3D ; reste arrêté au redémarrage |
| `sudo hibou seul demarrer` | Relance Hibou |
| `sudo hibou seul sauvegarder /media/disque` | Conversations, dépôts et réglages dans un fichier |
| `sudo hibou seul restaurer <fichier>` | Remet une sauvegarde, même sur une autre machine où Hibou est installé |
| `sudo hibou seul mettre-a-jour` | Installe la dernière version ; l’actuelle est gardée |
| `sudo hibou seul revenir` | Revient à la version d’avant, avec ses données d’avant |
| `sudo hibou comptes ajouter …` | Ajoute une personne, comme sur un serveur |

Une sauvegarde contient tes conversations et les clés de Hibou en clair : garde-la sur un disque à toi. Les modèles n’y
sont pas, ils se retéléchargent.

## L’ouvrir à d’autres machines

```bash
sudo hibou seul reseau ouvrir     # ports 80, 443 et 2222
sudo hibou seul reseau fermer     # de nouveau cette machine seule
```

Chacun passe par la même connexion. La commande affiche la ligne à ajouter au fichier `hosts` des autres machines.

## Ce que Hibou ajoute à la machine

- `/opt/hibou` (programme, réglages, modèles), `/srv` (données), `/etc/hibou` et `/var/lib/hibou` ;
- Docker (paquet de ta distribution) et les outils NVIDIA pour conteneurs, s’ils manquent. Un Docker déjà là garde ses réglages ;
- des services et minuteries `hibou-…`, qui démarrent avec la machine ;
- un bloc marqué « Hibou » dans `/etc/hosts` ;
- son certificat, reconnu par le système, Firefox et Chrome ;
- une règle `ufw`, seulement si ce pare-feu est actif, pour ses propres conteneurs.

Il ne touche ni au pilote, ni au noyau, ni au DNS, ni aux partages, ni à tes autres conteneurs.

## Désinstaller

```bash
sudo hibou seul desinstaller
```

Tout ce qui précède est retiré, après une confirmation et une sauvegarde si tu en veux une. Les paquets que Hibou a
ajoutés partent aussi, sauf ceux dont autre chose a besoin ; Docker reste si tu t’en sers ailleurs.

## Limites

- Internet est nécessaire pour installer et mettre à jour. Sans Internet : [bundle sur Proxmox](installation.md).
- Pas de création d’images, de miroir de paquets, ni de partage réseau de la documentation.
- Docker installé par `snap`, ou rangé ailleurs que dans `/var/lib/docker`, est refusé.
- Les tests des dépôts (CI) tournent dans des conteneurs de cette machine : n’y donne accès qu’à des personnes de confiance.
