# Essayer Hibou sur un PC Windows

Une version d’essai, pour voir Hibou sans serveur : le chat, la documentation, la forge et l’agent de code sur ton PC, avec sa
carte graphique. Une commande installe tout, une autre retire tout. Pour un usage de tous les jours :
[une machine Ubuntu ou Debian](machine-seule.md) ou [Proxmox](installation.md).

## Ce qu’il faut

| | |
| --- | --- |
| Windows | Windows 11, ou Windows 10 22H2, processeur Intel ou AMD 64 bits, virtualisation active dans le BIOS |
| Carte graphique | une carte NVIDIA avec 3,5 Go de mémoire libre, 8 Go conseillés, et son pilote Windows |
| Mémoire | 16 Go, 32 Go conseillés |
| Disque | 60 Go libres sur le disque de ta session |
| Internet | pour installer (20 à 40 Go) ; ensuite, Hibou tourne sur ton PC |

## Installer

Dans PowerShell, sans droits particuliers :

```powershell
irm https://marty-mcfiy.github.io/Hibou/installer.ps1 | iex
```

La commande contrôle d’abord le PC et s’arrête sans rien changer s’il manque quelque chose. Elle demande ensuite ton accord,
un identifiant et un mot de passe. Windows affiche une fenêtre d’accord pour WSL s’il n’est pas là (avec un redémarrage, après
lequel l’installation reprend seule), puis une pour les adresses et le certificat.

À la fin, `https://hibou.lan` s’ouvre dans ton navigateur. Coupée en route, relance la même commande : elle reprend.

## Tous les jours

Dans le menu Démarrer, dossier « Hibou » :

- **Hibou** le démarre et ouvre la page. Après un redémarrage du PC, il ne démarre pas tout seul : ta carte reste libre ;
- **Arrêter Hibou** rend la carte graphique et la mémoire, pour un jeu par exemple ;
- **Désinstaller Hibou** retire tout.

Ta carte sert aussi à l’affichage : le modèle est choisi d’après la mémoire **libre** au moment de l’installation. Ferme tes
jeux avant d’installer et avant de démarrer Hibou.

## Mettre à jour

Relance la commande d’installation : elle garde tes conversations.

## Désinstaller

```powershell
irm https://marty-mcfiy.github.io/Hibou/desinstaller.ps1 | iex
```

Après une confirmation, tout part : conversations, documents, modèles, adresses, certificat, raccourcis. WSL part aussi si
c’est Hibou qui l’avait ajouté et que rien d’autre ne s’en sert. Ton pilote NVIDIA et tes fichiers ne sont pas touchés.

## Ce que Hibou ajoute au PC

- une distribution WSL nommée « Hibou » (Ubuntu 26.04, empreinte vérifiée), rangée dans `%LOCALAPPDATA%\Hibou`. Elle n’a pas
  accès à tes disques et ne peut pas lancer de programme Windows ;
- un bloc marqué « Hibou » dans le fichier `hosts` et son certificat dans le magasin de Windows (Edge, Chrome, Firefox) ;
- un dossier au menu Démarrer et une ligne dans les applications installées.

Rien n’est ouvert au réseau : seul ce PC atteint Hibou.

## Limites

- Une seule personne, une seule carte graphique ; pas de supervision, de sauvegarde automatique ni de création d’images.
- Pas d’installation hors ligne.
- Si les ports 80 ou 443 sont pris par un autre serveur web, l’installation s’arrête et dit lequel.
