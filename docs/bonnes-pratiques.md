# Bonnes pratiques suivies par Hibou

Ce que recommandent l’éditeur de chaque brique, le constructeur et les agences de sécurité, ce que Hibou en fait, et ce qu’il ne suit
pas avec la raison. Relevé du 25/12/2026, pour les versions figées dans `versions.lock`.

**Hibou s’appuie sur ces guides ; il n’est ni certifié, ni qualifié, ni déclaré conforme par ces organismes.** Une vraie conformité dépend aussi de
ton réseau, de tes serveurs et de ton organisation. `hibou conformite` relève les preuves utiles pour ton propre dossier.

Les lignes marquées N670 à N679 sont nouvelles : le détail et les essais sont dans le [journal des corrections](journal-corrections.md).

## Agences

| Guide | Ce que Hibou applique |
| --- | --- |
| [ANSSI, système d’IA générative (PA-102)](https://messervices.cyber.gouv.fr/documents-guides/Recommandations_de_s%C3%A9curit%C3%A9_pour_un_syst%C3%A8me_d_IA_g%C3%A9n%C3%A9rative.pdf) | Modèles au format GGUF ou safetensors, jamais un format qui exécute du code (R6). Accès aux documents selon l’équipe (R8). Aucune action critique automatique hors d’une liste fermée relue par une personne (R9, R27). Hors Internet, dans des VM dédiées (R11, R28). Cartes réservées aux modèles (R16). Fichiers des modèles relus chaque mois et comparés au bundle signé (R20, N676). Aucun réentraînement en production (R21). Bundle signé (R22). Modèles notés avant usage par `hibou evaluer` (R24). Journal d’audit (R29). Code généré relu par une personne et par la CI avant la fusion (R30) |
| [ANSSI, Docker (FT-082)](https://messervices.cyber.gouv.fr/documents-guides/docker_fiche_technique.pdf) | Capacités retirées, pas de privilège repris, racine en lecture seule quand l’outil le permet (N670). Taille des journaux bornée |
| [ANSSI, GNU/Linux (BP-028)](https://messervices.cyber.gouv.fr/documents-guides/fr_np_linux_configuration-v2.0.pdf) | Réglages du noyau de la mémoire, du réseau et des fichiers (R9, R12, R14), dans chaque VM (N672) |
| [ANSSI, OpenSSH](https://messervices.cyber.gouv.fr/documents-guides/NT_OpenSSH.pdf) | Clé seule, pas de root, pas de redirection sauf le tunnel du poste, limité à son compte (N672) |
| [ANSSI, TLS](https://messervices.cyber.gouv.fr/documents-guides/anssi-guide-recommandations_de_securite_relatives_a_tls-v1.2.pdf) | TLS 1.2 et 1.3 seulement (réglage d’origine de Caddy), HTTPS retenu par le navigateur (N671) |
| [ANSSI, mots de passe et plusieurs facteurs (PG-078)](https://messervices.cyber.gouv.fr/documents-guides/anssi-guide-authentification_multifacteur_et_mots_de_passe.pdf), [CNIL](https://www.cnil.fr/fr/mots-de-passe-une-nouvelle-recommandation-pour-maitriser-sa-securite) | Quatorze caractères au moins pour un nouveau mot de passe (N678), échecs de connexion comptés avec une alerte (N679), pas de changement imposé à date fixe aux personnes |
| [CNIL, journalisation](https://www.cnil.fr/fr/la-cnil-publie-une-recommandation-relative-aux-mesures-de-journalisation) | Journaux d’accès gardés douze mois, dans la fourchette de six mois à un an ; jamais le contenu des conversations |
| [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final), [BSI SYS.1.6](https://www.bsi.bund.de/SharedDocs/Downloads/DE/BSI/Grundschutz/IT-GS-Kompendium_Einzel_PDFs_2023/07_SYS_IT_Systeme/SYS_1_6_Containerisierung_Edition_2023.pdf?__blob=publicationFile&v=4) | Images figées par empreinte, versions et correctifs suivis chaque semaine ; droits des conteneurs réduits (N670) |
| [CISA, NSA et partenaires, déployer une IA](https://www.ic3.gov/CSA/2024/240415.pdf) | Empreintes des modèles contrôlées (N676), interfaces des modèles ouvertes à forge seule, droits réduits, surveillance |
| [ENISA, bonnes pratiques pour l’IA](https://www.enisa.europa.eu/publications/multilayer-framework-for-good-cybersecurity-practices-for-ai) | Lu : rien de plus précis que les guides ci-dessus pour une installation comme Hibou |

## Éditeurs et constructeurs

| Brique | Recommandation suivie |
| --- | --- |
| [Proxmox](https://pve.proxmox.com/pve-docs/chapter-qm.html) | q35 et OVMF, disques et réseau VirtIO, agent invité ; ordre de démarrage (forge avant doc et dev) et périphérique de mémoire laissé pour des mesures justes (N675). La mémoire donnée à la VM ne change pas |
| [NVIDIA](https://docs.nvidia.com/deploy/driver-persistence/persistence-daemon.html) | Pilote ouvert, cartes déclarées aux conteneurs (N566), `nvidia-persistenced` actif (N673). Aucune limite de puissance ni de fréquence |
| [Docker](https://docs.docker.com/engine/security/) | `no-new-privileges`, capacités retirées, nombre de processus borné (N670) ; AppArmor et seccomp d’origine gardés |
| [systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) | Services de Hibou sur l’hôte et sur forge privés des droits inutiles (N674) |
| [Forgejo](https://forgejo.org/docs/latest/admin/recommendations/) et [Actions](https://forgejo.org/docs/latest/admin/actions/security/) | Inscriptions fermées, jetons refusés dans une adresse, cache adapté à une petite instance ; jobs sans la socket Docker, mémoire et processus bornés (N671) |
| [Open WebUI](https://docs.openwebui.com/getting-started/advanced-topics/hardening/) | Témoin de session en HTTPS seulement, une seule origine acceptée, aucun paquet installé par un outil, partage vers le site de l’éditeur coupé (N671) |
| [Caddy](https://caddyserver.com/docs/caddyfile/directives/header) | En-têtes de sécurité sur tous les sites, pages d’erreur comprises (N671) |
| [oauth2-proxy](https://oauth2-proxy.github.io/oauth2-proxy/configuration/overview/) | Témoin `__Secure-`, `SameSite=lax` (N671) |
| [Grafana](https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/) | Témoins en HTTPS, politique de contenu, pas d’appel à Gravatar (N671) |
| [Prometheus](https://prometheus.io/docs/practices/alerting/) | La supervision se surveille elle-même (N671), silences gardés, interface d’administration coupée ; mesures des hôtes servies à forge (N674) |
| [ntfy](https://docs.ntfy.sh/config/) | Réglage « derrière un relais » : limites comptées par personne (N671) |
| [Microsoft (SMB)](https://learn.microsoft.com/en-us/windows-server/storage/file-server/smb-security) et [Samba](https://www.samba.org/samba/docs/current/man-html/smb.conf.5.html) | Partage chiffré et signé, SMB3 seulement (N671) |
| [VS Code](https://code.visualstudio.com/docs/configure/telemetry) et [Continue](https://docs.continue.dev/guides/running-continue-without-internet) | Télémétrie coupée sur un poste neuf (N677) |
| [Qwen](https://huggingface.co/Qwen/Qwen4-35B-A3B) et llama.cpp | Réglages de génération du fabricant, portés par le fichier du modèle et repris d’office ; modèles isolés dans un conteneur, sur un réseau fermé |

## Ce que Hibou ne suit pas, et pourquoi

| Recommandation | Choix de Hibou |
| --- | --- |
| Double authentification pour tous (ANSSI, CNIL) | Demandée à l’administrateur, et contrôlée par `hibou conformite` ; les autres l’activent s’ils veulent. Choix du propriétaire |
| Majuscules, minuscules et chiffres imposés dans un mot de passe (CNIL) | Conseillés, pas imposés : la longueur l’est |
| Mises à jour automatiques (ANSSI, Ubuntu) | Impossible hors Internet : elles arrivent par un bundle signé, et la veille du lundi signale les correctifs prioritaires |
| Limite de mémoire et de processeur sur chaque conteneur (Docker, NIST) | Pas sur les modèles : Hibou ne bride ni les cartes ni le contexte. Les jobs de CI, eux, ont une limite |
| Décharger un modèle inactif pour économiser l’énergie | Les modèles restent chargés, pour répondre tout de suite |
| Secure Boot dans les VM (ANSSI) | Le module du pilote NVIDIA est construit dans la VM et n’est pas signé : la carte ne marcherait plus |
| Chiffrement des disques (ANSSI, CNIL) | À faire sur le stockage de l’hôte, qui seul peut redémarrer sans qu’on tape une phrase. Les sauvegardes hors cluster sont chiffrées |
| Température 0,7 pour les réponses (Qwen) | 0,3 sur doc : réponses plus stables sur la documentation. Choix du propriétaire |
| Marque « protégée » sur les VM (Proxmox) | Elle bloquerait la restauration et l’essai de restauration automatiques |
| Partage vers un poste qui ne chiffre pas (SMB 2) | Refusé : Windows 10 et 11 et Linux savent chiffrer |

## À faire chez toi

- Poste déjà installé : tes réglages de VSCodium ne sont jamais écrasés. Coupe la télémétrie toi-même : `telemetry.telemetryLevel` sur `off`,
  `continue.telemetryEnabled` sur `false`. Hors Internet, rien ne part de toute façon.
- Hôte Proxmox : double authentification des administrateurs, réseau de gestion séparé et mises à jour ne dépendent pas de Hibou.
- Une fois par an, et à chaque nouvelle brique : relis cette page avec les guides en lien.
