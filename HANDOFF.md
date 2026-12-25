# Relais de Hibou

_À lire avant de travailler sur une branche ; à tenir à jour en fin d’étape._

## Sauvegardes et dépannage : état au 25/12/2026 (N700 à N705)

Part de la branche « Socle à jour ». Rien n’est essayé sur un vrai Proxmox. À faire au banc, `mettre-a-jour forge` d’abord :

1. `hibou essai-restauration` : phrase avec les comptes, dépôts et conversations ; VM temporaire détruite, aucun disque resté (`pvesm list <stockage>`).
   À surveiller : script de contrôle plus long passé à `qm guest exec`, et `qmrestore --force` sur la VM vide.
2. Même essai interrompu (Ctrl+C pendant la restauration), puis relancé : rien ne reste. Pour l’arrêt « stockage plein », remplacer `total / 10` par
   une valeur juste sous la place libre dans `/usr/local/bin/hibou-essai-restauration`, puis remettre le script (`mettre-a-jour forge`).
3. Bouton « Essai de restauration » de la page d’administration : compte rendu reçu.
4. `hibou essai-reprise` si le PBS d’essai est allumé.
5. `hibou diagnostic --panne` sur chaque hôte : durée, taille, lecture complète du fichier (aucun nom, aucune adresse), journaux utiles présents.
6. `docker stop` de llama-swap ou de ComfyUI, puis `--panne` : la cause se lit dans le rapport.

Fusion avec la 0.34.0 (N533) : listes `ACTIONS`, `ACTIONS_PAGE` et `LIB` de `amorces/admin/`, et `restaurer`. Avec la 1.0.0 : rien de connu.

## Bonnes pratiques des éditeurs et des agences : état au 25/12/2026 (N670 à N679, N682, N683)

Part du socle à jour. Référence : `docs/bonnes-pratiques.md`. Essayé avec les vraies images de forge hors d’un serveur ; rien au banc. Notes de version, PDF du
manuel et numéro de version à la publication.

À essayer au banc, avec le retour arrière de chaque point (`hibou revenir <rôle>` annule tout ce qui est dans la VM) :

1. `mettre-a-jour forge`, puis `diagnostic` et `essai` complets. Se reconnecter ; chat dans le portail, « Hibou · Code », schémas, recherche, exports, relecture.
   Aucun conteneur en boucle. Retour pour un seul service : retirer `$DURCI` de son bloc, puis `mettre-a-jour forge` (N670, N671).
2. `mettre-a-jour doc` puis `dev` : modèles sur la carte (`nvidia-smi` dans le conteneur), création d’image, mesures des cartes, vitesse égale à avant (`hibou bench`).
   En cas d’échec : retirer `cap_drop` du service en cause (N670).
3. Dans chaque VM : `sudo sshd -T | grep passwordauthentication`, nouvelle connexion par clé avant de fermer l’ancienne, `/remote` depuis un poste. Retour : effacer
   `/etc/sysctl.d/60-hibou.conf` et `/etc/ssh/sshd_config.d/10-hibou.conf`, puis `sysctl --system` et `systemctl reload ssh` (N672).
4. `systemctl is-active nvidia-persistenced` ; arrêt puis démarrage de la VM. Retour : `systemctl disable --now nvidia-persistenced` (N673).
5. Page d’administration, documentation, mesures des disques et des hôtes dans Grafana, sur chaque nœud. Retour : effacer `durci.conf` et `hibou.conf` dans
   `/etc/systemd/system/<service>.service.d/`, puis `daemon-reload` et redémarrage du service (N674).
6. `qm config` : `startup` posé, plus de `balloon: 0` ; après arrêt puis démarrage, `free -g` dans la VM donne la même mémoire. Retour : `qm set <id> --balloon 0`,
   `--delete startup` (N675).
7. `systemctl start hibou-integrite-modeles` sur doc et dev : durée, vitesse du chat pendant ce temps, zéro différence. Retour : `systemctl disable --now hibou-integrite-modeles.timer` (N676).
8. Partage de la documentation ouvert depuis Windows 11 (N671) ; poste neuf : télémétrie coupée dans l’éditeur (N677).
9. Mots de passe (N678) : installation neuve de forge avec un bundle préparé avant (12 caractères) ; personne ajoutée depuis la page d’administration avec 13 (refusée)
   puis 14 caractères ; connexion d’un compte de l’annuaire. Retour : `MDP_MIN=12`.
10. Échecs de connexion (N679) : 21 mauvais mots de passe sur le chat en 5 minutes, alerte reçue dans ntfy ; une semaine d’usage normal sans fausse alerte
    (jeton retiré sur un poste, `npm install`). Retour : vider `REFUS` et retirer `refus` du journal d’accès.
11. Mesure, sans rien changer d’office : `hibou evaluer tout` avec le réglage actuel (`min_p` à 0,05, valeur de llama.cpp), puis avec `--min-p 0` (valeur de Qwen)
    ajouté à la commande du modèle dans la configuration de llama-swap, trois passages chacun. Garder 0 seulement si la note monte.
12. Pare-feu (N682) : pendant une longue réponse du chat, `mettre-a-jour doc` jusqu’à la ligne « Ports 8080… » ; la réponse continue tant que les services ne
    sont pas relancés. Retour : `systemctl enable --now` à la place de `restart` dans `pare_feu`.
13. `HIBOU_RENFORT=0` dans `config.env`, puis `telecharger` : la ligne y est encore (N683).

N680 et N681 sont réservés à la 1.0.0.

Avec la 1.0.0 : clé de chiffrement propre à Grafana (relire d’abord les réglages déjà chiffrés) et échanges entre les VM en TLS.

À la fusion avec les autres branches : un service ajouté à un compose doit porter `$DURCI` (l’autotest le refuse sinon) ; le complément Office et l’extension du
navigateur ont besoin de leur origine dans `CORS_ALLOW_ORIGIN` et, s’ils affichent Hibou dans un cadre, dans `frame-ancestors`.

## Avis et idées des personnes : état au 25/12/2026 (N730 à N732)

Part du socle à jour (PR 108). Dépôt `hibou-avis` et ses formulaires, liens sur l’accueil et l’espace de travail, onglet « Avis » de la page
d’administration, pouces du chat sans copie de la conversation. À publier avant l’essai par de vraies personnes. Essayé avec les vrais
Forgejo 17.0.5 et Open WebUI 0.14.3, hors d’un serveur.

À essayer au banc :

1. `mettre-a-jour forge` depuis la version précédente : dépôt `hibou-avis` créé, compte rendu « Avis du chat : sans copie de la conversation (n effacée(s)) ».
2. Avec un compte de l’équipe doc et un de l’équipe dev : un avis, une idée, un 👍 sur celui de l’autre ; suivi dans « Pour toi ».
3. Page d’administration, onglet « Avis » : nombres justes, puis une étiquette `tri/` posée et le ticket passé dans « Classés ».
4. Un pouce avec commentaire, puis `SELECT count(*) FROM feedback WHERE snapshot IS NOT NULL` : 0. Refaire après `hibou revenir forge` et remise à jour.
5. Écrans en Nuit et en Brume, formulaire compris ; téléphone. Captures à refaire : accueil, espace de travail, administration.

Notes de version : reprendre l’avertissement du CHANGELOG (copies de conversations effacées sans retour, ce qui part et ce qui reste).

À la fusion, essayé le 25/12 avec chacune des PR 115 et 107 : seuls CHANGELOG, HANDOFF et journal sont en conflit, autotest réussi. `hibou` est en conflit
entre la 115 et la 107 elles-mêmes.

- PR 115 : retire le lien « avis public » d’Open WebUI, à publier avant l’essai par de vraies personnes.
- PR 107 (N593) : `hibou comptes effacer` retire les pouces et commentaires de la personne. Ses avis et idées restent, au nom de « Ghost », et ses 👍 partent,
  comme pour ses autres tickets (essayé sur Forgejo 17.0.5) ; un texte à effacer aussi se supprime à la main dans `hibou-avis`. Le dire dans son résumé :
  « Ses commentaires, avis et idées restent, sans son nom ».
- PR 105 (N651) : les autres administrateurs liront les commentaires des pouces dans l’onglet « Avis ».

## Socle à jour : état au 24/12/2026 (N560 à N566)

Part de `developpement-0.25.0`, sans rien y ajouter. Open WebUI 0.14.3, .NET 10, Forgejo 18 préparé, veille, paliers non mesurés. Essayé avec les
vraies images hors d’un serveur (détail au journal). Numéro de version donné à la publication ; notes de version, PDF et captures à faire alors.

À essayer au banc, dans l’ordre :

1. `telecharger` (« La garder »), puis `mettre-a-jour forge` depuis la 0.25.0 ; compte rendu : « 682 textes sur 682 ».
2. Se reconnecter ; anciennes conversations, fichiers, bases et modèles présents ; `diagnostic` et `essai` complets.
3. Avec les vrais modèles : exports, Publier, Relire, Traduire, gabarits, recherche dans la documentation, « Hibou · Code ».
4. Laisser le chat ouvert plus de 15 minutes, puis envoyer un message : la session se renouvelle seule.
5. Bandeau de maintenance, questions fréquentes, usage par équipe, inventaire, import en masse.
6. `hibou revenir forge` : retour en 0.13.5, puis nouvelle mise à jour.
7. CI : `modele-dotnet` (.NET 10) et un projet resté en .NET 8.
8. Cartes (N566), sur doc puis dev : `mettre-a-jour`, `docker exec hibou-<rôle>-llama-swap-1 nvidia-smi -L`, `systemctl daemon-reload`, même commande : mêmes
   cartes, sans redémarrage. Pareil pour l’exportateur, et ComfyUI sur doc. Puis arrêt et démarrage de la VM : tous les conteneurs repartent.
   En cas d’échec : `ls -l /dev/nvidia* /dev/char/195:*` et la version de runc.
9. Poste Windows et Linux neufs (N565) : l’éditeur s’ouvre en français la première fois ; un poste déjà installé garde ses réglages.

Passer à Forgejo 18, une fois publiée (prévue le 14/01/2027, avant l’arrêt de la 17 le 28/01/2027) :

- lire ses notes de version ; `IMAGES[forgejo]` en version exacte (`:18.0.x`, jamais `:18` : la veille ne verrait pas ses correctifs) ; migration sur une copie remplie en 17, puis au banc ; pas de retour sans instantané ;
- revérifier les lectures directes de `gitea.db` (usage, audit, conformité), `ACCESS_LOG_TEMPLATE`, les thèmes de la charte (`charte/OUTILS.md`), la
  connexion unique, l’annuaire et les tâches du runner ; clés SSH DSA refusées : prévenir les personnes concernées ;
- la 18 est suivie jusqu’au 29/04/2027 ; la 19, prévue le 15/04/2027, est la prochaine version longue (jusqu’en juillet 2028).

À prévoir : Node 22 (image de l’agent) n’est plus suivi après avril 2027.

## Après la 0.25.0 : alerte, effacement des données et retraits (N590 à N596), état au 24/12/2026

Un commit par sujet, pour en reprendre un sans l’autre. Rien n’est encore passé au banc : tout a été essayé hors banc, sur les vraies images
(Open WebUI 0.13.5 et 0.14.3, Forgejo 17, ntfy, Prometheus) avec un modèle simulé.

| Sujet | Passage | À essayer au banc |
| --- | --- | --- |
| Alerte de service arrêté (N590) | exploitation | arrêter tour à tour le chat, Forgejo, un agent et la documentation : alerte après 5 minutes, puis fin d’alerte |
| Uptime Kuma retiré (N591) | exploitation | `mettre-a-jour forge` sur une forge qui l’a : données gardées, liste des sondes écrite, plus de page `etat.` |
| Cinq modèles de rédaction retirés (N592) | exploitation | plus que « Hibou » et « Hibou · Code » dans l’espace de travail de l’administrateur |
| `comptes effacer`, `conservation` (N593) | exploitation | depuis l’hôte, de bout en bout : personne avec Grafana, personne de l’annuaire, passage de la minuterie de 3 h 30 |
| Tâches planifiées (N594) | chat | une automatisation `[notification]` et une `[ticket …]` avec le vrai modèle, à l’heure prévue |
| Artéfacts d’Open WebUI 0.14 coupés (N595) | chat | rien en 0.13.5 ; en 0.14, « Créations » reste le seul panneau |

À la fusion avec les branches déjà écrites :

- **0.26.0** : retirer `amorces/taches/taches.py`, `taches()` et `taches_installer` dans `hibou` (avec ses deux appels, la ligne `taches)` du
  choix des commandes, l’aide et l’autotest), `tache-ajouter` et `tache-retirer` dans `amorces/admin/actions.py` et `page.py`, la partie #76 de sa
  documentation. Version jamais publiée : aucune tâche à reprendre. Sur une forge d’essai, arrêter aussi la minuterie `hibou-taches`.
- **0.27.0** : garder tout. Elle coupe déjà l’ouverture automatique de l’aperçu d’origine, `ENABLE_ARTIFACTS=false` la complète.
- **0.34.0** : garder `dossiers_partage.py`. Les droits de la 0.14 sont moins stricts que « au sein des équipes seulement » (N596) ; les trois
  retouches s’appliquent telles quelles à la 0.14.3.
- **Notifications des tâches planifiées** : au banc, vérifier que la cloison laisse `hibou-recherche` publier dans ntfy, et que le chat n’y accède toujours pas.
- **Rôle administrateur** (N650 et suivants) : `comptes effacer` refuse déjà une personne de `HIBOU_ADMINISTRATEURS`. L’accès aux conversations du
  chat se règle dans cette branche-là, pas ici.
- **Open WebUI 0.14** : `effacer.py` passe par le code d’Open WebUI et marche dans les deux versions ; refaire ses essais à chaque montée de version,
  une table nouvelle n’y est pas connue.

## Rôle administrateur : branche `claude/project-thread-qiljr6`, lot 3, 0.25.0 publiée fusionnée (25/12/2026)

Fait (N650 à N652) : compte administrateur de Hibou sans restriction, rôle limité pour d’autres comptes (équipe `administration`), page, commande, annuaire.
Essayé hors banc avec les vrais Forgejo, Caddy, oauth2-proxy, Grafana et ntfy ; annuaire imité.

À essayer au banc : `mettre-a-jour forge` depuis la version publiée (réglages d’Open WebUI et de Grafana complétés par `roles_connexion`), puis doc et dev ;
`hibou comptes administrateur` en vrai, puis par la page (demande signée) ; compte administrateur : espace OpenCode, conversations d’une autre personne ; administrateur
limité : simple utilisateur du chat ; retrait session ouverte ; `renouveler-secrets` (la clé du compte administrateur change) ; annuaire réel.

À la fusion :

- avec la 0.34.0 : réserver l’action « restaurer » au compte administrateur de Hibou (`RESERVEES` dans `amorces/admin/actions.py`), car une sauvegarde
  peut ramener un rôle retiré ; `confirmer(…, motcle)` est écrit à l’identique dans les deux branches ;
- au retrait du rôle, seule la session de Grafana reste à fermer : `hibou-acces deconnecter` (commande et annuaire). `hibou-acces couper` n’est pas
  appelé : la personne reste dans Hibou, et il supprimerait ses jetons et relancerait le chat pour tous.

## 0.34.0 : état au 24/12/2026, branche `developpement-0.34.0`

Partie de `developpement-charte-3`, avec `developpement-0.25.0` fusionnée jusqu’à c00c24b. Les idées restées sans suite, N530 à N540
(N541 à N559 libres). Code et documentation finis ; **rien n’est encore essayé sur un serveur**. `VERSION_HIBOU` à changer à la publication.

Essayé hors serveur : vraie image Open WebUI 0.13.5 (dossiers, qualité, parc), vrai bac à sable de Hibou · Infra avec Forgejo, modèle et
équipements simulés, vraie base du NIST, commandes Proxmox simulées, page d’administration dans Chromium.

À faire au banc, dans cet ordre (bundle de cette branche, puis `mettre-a-jour forge`, `diagnostic`, `essai`) :

1. Accueil laissé ouvert plus d’une heure : « Pour toi » toujours rempli (N530).
2. `telecharger` : ligne « Matériel : … vulnérabilités », base copiée dans `/srv/hibou/vulnerabilites` sur forge (N540).
3. `mettre-a-jour forge` : retouche du chat posée, trois dossiers créés à la connexion, fenêtre de partage en Nuit et en Brume, équipes
   venues de Forgejo, partage avec une autre équipe refusé (N536).
4. PDF réellement scanné dans `hibou-import`, puis dans `materiel/a-ranger/` (N534).
5. Tableau de qualité dans Grafana et ticket du lundi (N535).
6. `sauvegarder` depuis la page, un document ajouté, puis restauration depuis la page : document disparu, sauvegarde de sécurité faite (N533).
7. `renouveler-secrets auto 30` avec une date avancée : doc, dev, forge, connexion unique, agent et postes marchent ; notification reçue (N532).
8. Hibou · Infra avec le vrai modèle : une vraie documentation dans `materiel`, un équipement hors IOS ; juger la famille et l’action proposées (N537, N538).
9. Parc sur un équipement réel (SSH et SNMP), puis question dans le chat avec un compte de l’équipe et un autre (N539).

Fusion avec les autres versions, points de contact à relire : `compose` d’Open WebUI (montages, image retouchée), `filterIds` du modèle
« Hibou », liste des variables de `ecrire_config`, `amorces/admin/` (page et actions), `nuit.py` et `preparer.py`. Les retouches de
`dossiers_partage.py` visent Open WebUI 0.13.5 : à une autre version, texte introuvable, le partage reste fermé et l’installation le dit.
Le contrôle anti-fuite lit les valeurs du site dans le secret GitHub `HIBOU_VALEURS_SITE`, à créer par le propriétaire ; sans lui, les règles
générales s’appliquent seules.

## 0.33.0 : état au 24/12/2026, branche `developpement-0.33.0`

Base : `developpement-0.25.0` (charte 3 comprise). Règle du propriétaire : un modèle ne change que s’il ne fait rien perdre une fois mesuré.
Écrit et simulé (N370 à N373) ; **rien n’est mesuré sur de vraies cartes**. Passage au banc après la 0.32.0 :

1. `telecharger` avec les candidats ; `mettre-a-jour dev` puis `doc` : lignes « Vitesse de … » du compte rendu, `diagnostic`.
2. dev 8 Go : `hibou comparer-modeles dev` (Ornith contre Qwen3.5 9B), puis `comparer-modeles-annuler dev`.
3. Images : `hibou comparer-modeles images` sur une carte de 8 Go ; le ComfyUI figé connaît-il Z-Image (sinon `HIBOU_ACTUALISER=comfyui`) ?
   Bouton **Image** du chat et `creer_icone` avec le modèle choisi.
4. Deux cartes identiques de 8 Go dans une seule VM (dev arrêté, configuration notée avant, remise après) : palier 16 Go, MTP,
   `tensor`, candidat Qwen4 IQ2. Il lui faut 30 Go de mémoire pour la VM ; vision sur ces cartes à vérifier (projecteur en BF16).
5. Coupure de la VM pendant un essai : le modèle en place revient au démarrage.

Non mesurable au banc : 24, 96 et 128 Go. `comparer-modeles` le fait sur les cartes de chacun ; sans lui, le modèle en place reste.
Licences : Qwen4 GSQ-RCO et Z-Image-Turbo Apache 2.0, Ornith MIT ; NemoChonk gratuit sous 1 milliard de dollars de revenus et hors
vente du modèle comme service.

## Charte 3 : état au 23/12/2026, branche `developpement-charte-3`

Charte posée sur la 0.24.0, puis `developpement-0.25.0` (54181a0) fusionnée dedans. Décision du propriétaire (23/12) : fonctions
de la page d’administration 0.25.0, habillage de la charte 3. Corrections de la charte renumérotées N147 à N154.
Le 23/12, la charte couvre aussi ntfy, Uptime Kuma, oauth2-proxy, les pages réservées, les installateurs, le schéma d’architecture et le
manuel PDF (N300 à N303) : essayé avec les vraies images derrière Caddy, pas encore sur la forge.
Le 24/12, demande du propriétaire « absolument partout, au maximum » : interface de Grafana, icônes de tous les outils, courbes et nom
d’Uptime Kuma, page de l’agent, chat, documentation, VSCodium (N304 à N307). Nouveau : `image_charte` (copies `hibou/grafana:actuel` et
`hibou/uptime-kuma:actuel`), `charte/retouches.py`. Ce qui reste d’origine et pourquoi : `charte/OUTILS.md`. Au banc, vérifier d’abord le
compte rendu de `mettre-a-jour forge` (« aux couleurs de Hibou » pour les deux) et la connexion unique devant Grafana.
Rien n’est encore essayé sur un serveur. Reste, une fois le banc libre : fusionner la fin de la 0.25.0 ; bundle (`telecharger`,
« La garder ») ; `mettre-a-jour forge`, `diagnostic`, `essai` ; pull request « mise à jour des outils » de `hibou-docs`, puis bloc
palette de `amorces/hibou-docs/mkdocs.yml` ; écrans en Nuit et en Brume ; éditeur sous Windows ; captures (celles de
l’administration dans `docs/captures/charte-3/` montrent la page d’avant la fusion), note de version, PDF du manuel.

## 0.25.0 : point de reprise au 23/12/2026

Fait depuis : #87 installation en une commande ; #71 `hibou nuit revoquer` ; /remote « piloter le poste » (N145 : tunnel SSH
sortant vers un compte bridé, relais dans hibou-remote, verrou, clés retirées avec le compte, port 22 documenté ; essayé sur un
poste Linux, Windows à essayer par le propriétaire) ; #91 « Hibou de nuit » devient « Hibou · Infra » (textes lus seulement).
#90 mesures sur 100 exemples à trou tirés de vrais fichiers (20 par langage, une ligne masquée, réponse exacte), carte de 8 Go,
contexte 8192 : 3B Q8 26/100 (PowerShell 0/20), similarité 0,62, délai médian 0,56-0,78 s, p90 0,95 s, 3,8 Go ;
7B Q4_K_M 32-34/100, similarité 0,67-0,68, médian 0,69-0,76 s, p90 1,5 s, 5,1 Go ; 7B Q6_K 34/100, similarité 0,68-0,69,
médian 0,74-0,91 s, p90 1,7-1,8 s, 6,5 Go. Format FIM du 7B validé avec /infill et /v1/completions (celui de Continue).
Les paliers dev de 32 à 96 Go ne sont pas mesurables au banc (pic mémoire avec le contexte principal plein).
#83 fait (23/12 soir, N146) : nouvelle page d’administration à six onglets, déployée à chaud sur la forge d’essai (anciens
page.py et actions.py gardés dans /root/avant-83 sur la VM), captures bureau et téléphone dans docs/captures/0.25.0.
Nouvelles actions nuit-autonomie et mettre-a-jour-programmee ; l’hôte refuse un rejeu (liste /var/lib/hibou/admin-faites)
et décide de l’heure par actions.horaire. Le bundle de l’hôte d’essai n’a pas encore ces changements : à signer et déployer
avant d’essayer ces deux actions de bout en bout (même geste que « Mettre à jour tout »).
Décision du propriétaire (#90, 23/12) : complétion 7B avec contrôle sur la vraie carte et retour automatique au 3B ;
paliers dev 48 et 64 Go en 7B Q8, 32 et 96 Go en 7B Q6_K ; contexte 8192 ; bundle avec les deux modèles.
#90 fait (23/12, N156) : 7B Q8 (48/64 Go) ou Q6_K (32/96 Go) + 3B en repli, controle_completion sur dev, garde au démarrage,
diagnostic et page d’administration. Essais réels au banc avec le palier d’essai HIBOU_COMPLETION_ESSAI=1|2 (0.5B carte/processeur) :
retour au 3B (64k : ne se charge pas ; 16k : marge 891 Mio), 7B gardé (8k : marge 1 059 Mio), coupure simulée. dev remis en palier
8 Go normal ensuite. Vraies cartes 32 à 96 Go : premier contrôle chez le propriétaire. N155 : essai de reprise, PBS injoignable.
Numéros N147 à N154 réservés à la charte 3 (autre branche).
Essai complet du 23/12 soir (banc, bundle signé avec les fichiers de la branche, publié sur le partage de l’hôte) :
« Mettre à jour tout » depuis la page (doc, dev, forge réussis) ; règles d’autonomie par la page (commit dans hibou-nuit) ;
mise à jour programmée : annulée (bandeau retiré) puis une autre partie à l’heure et réussie (N157 : heure du bandeau) ;
rejeu d’une demande signée refusé ; sauvegarde hors cluster et essai de reprise réussis (PBS d’essai rallumé, N155) ;
`hibou nuit revoquer` : jeton Proxmox et ACL supprimés, clés SSH détruites sur forge, arrêt d’urgence ; réactivation ensuite.
Reprise : essai complet de la 0.25.0 (Mettre à jour tout, révocation, captures), essais Windows du propriétaire.

Encore ouvert après la 0.25.0 :

- #86 : cause de la panne de création d’images non prouvée (journaux attendus en janvier, ne pas attendre). Règle : VM à carte
  redémarrée par `qm shutdown` puis `qm start`, jamais `reboot`.
- Vitesse (MTP, mode `tensor`) : traitée par la 0.33.0.

L’état des versions précédentes est au [CHANGELOG](CHANGELOG.md), dans les [notes de version](docs/notes-de-version) et au
[journal des corrections](docs/journal-corrections.md) ; il n’est plus répété ici.

## Décisions à connaître avant de toucher au code

- **Partage** : un compte unique `lecture`, composant décoché par défaut, SMB3 au minimum, réseaux privés seulement.
- **Copie hors ligne du site** : mkdocs avec le plugin `offline` ; `hors_ligne.py` échoue s’il reste une ressource externe.
- **Questions fréquentes et usage par équipe** : seuil de 3 personnes, ni question brute, ni auteur, ni date (RGPD).
- **Sources** : le lien est ajouté par le filtre de sortie (`ajouter_sources`), jamais laissé au modèle.
- **Open WebUI affiche le champ `output` du message, pas `content`** : un filtre de sortie modifie les deux.
- **Alertes** : pas d’`urlquery` dans le modèle ntfy (refus 400, compté comme réussi par Alertmanager : toutes les alertes perdues).
- **Mémoire laissée à l’hôte** : un quart, 16 Go au minimum. Une VM existante n’est jamais redimensionnée sans le dire.
- **`HIBOU_*` de la ligne de commande avant `config.env`** : relues après le `source` en tête du script.
- **Hibou · Infra** : liste fermée d’actions typées. Une action manquante est proposée par pull request, relue une fois, puis
  réutilisable. Les noms techniques restent `hibou nuit` et `hibou-nuit`.
- **Page d’administration** : l’hôte vient chercher des demandes signées ; jamais de contenu des conversations affiché.
- **Modèles jamais déchargés la nuit** : Hibou · Infra s’en sert. **Jamais de bridage des cartes** : la consommation est mesurée.
- **Pas de fork** d’un autre projet « local-ai ».

## Conventions

`CONTRIBUTING.md` fait foi. En plus :

- **Structure du script** `hibou`, de haut en bas : version et `config.env` ; réglages figés (images, versions, empreintes) ;
  affichage ; menu et configuration ; `telecharger` ; installation par rôle ; composants ; `autotest` ; `aide` ; aiguillage final.
- **Noms** de fonctions et variables en français, sans accents ; réglages en `HIBOU_*` ; Python embarqué en heredocs nommés.
- **Minuterie** : `minuterie <composant> <service> <fonction d’installation>` (attend Forgejo d’office).
- **Composant** : dans `COMPOSANTS`, et `COMPOSANTS_DEFAUT` s’il est coché par défaut ; libellé, dépendances, retrait propre.
- **Amorces** : en-tête `version:` à incrémenter dans chaque fichier Open WebUI. Les fichiers générés se changent dans
  `amorces/generer-amorces.py`, puis `--ecrire`.
- **Couleurs** : aucune en dur, `charte/tokens.json` fait foi (`python3 charte/generer-themes.py`).
- **Rien de propre à un site** dans le dépôt, qui est public : ni adresse, ni nom de machine, de domaine ou de compte réel, ni
  numéro de VM, de VLAN ou de stockage. Secrets : `***`.
- **Numéros du journal** par branche : 0.25.0 et 0.26.0 N158 à N199, 0.27.0 N200 à N229, 0.28.0 N230 à N259, 0.29.0 et 0.30.0
  N260 à N299, charte 3 N300 à N349, 0.33.0 N370 à N399, relecture générale N400 à N449.

## Tester depuis le dépôt seul

Prérequis (Ubuntu ou Debian) : `jq`, `rsync`, `openssl`, `ssh-keygen`, `zstd`, `shellcheck`, `python3-venv`.

```bash
bash -n hibou && shellcheck -S error hibou
python3 -m venv /tmp/v && /tmp/v/bin/pip install -q numpy pillow 'vtracer>=1,<2' requests pyyaml
PATH="/tmp/v/bin:$PATH" NO_COLOR=1 ./hibou autotest      # finit par « Configuration cohérente : … »
python3 -B amorces/generer-amorces.py                    # « 0 différent(s) »
python3 .github/scripts/liens.py                         # liens et images de la documentation
```

- Sans `rsync` ou `zstd`, l’autotest s’arrête à « Bundle différentiel » ; sans `requests`, à « Import en masse ».
- `essai`, `diagnostic`, `mettre-a-jour` et `installer` demandent un hôte Proxmox, le bundle et sa phrase de passe.
- Site : `python3 .github/scripts/site.py && mkdocs build` (`mkdocs-material>=9,<10`). PDF : `docs/manuel/construire-pdf.py`.

## Point au 25/12, 0 h 30

- Essais Windows e à h faits (N179 à N183 prouvés) ; tickets 109 (désinstaller le poste) et 110 (Git sur le poste Windows).
- N184 prouvé (témoin intact, contrôle de comportement dans l'autotest).
- Bundle téléchargé de zéro : 29 Go, signé, N179-N184 reportés. Reste : mettre-a-jour forge avec lui, hibou essai complet, captures finales dans docs/captures/0.25.0.
- Toutes les preuves du journal sont remplies.

## Limites connues

- Poste Windows : Git n'est pas fourni par Hibou ; sans lui, l'éditeur ne peut ni valider ni pousser. À installer depuis le miroir de logiciels du site, en attendant qu'il soit livré avec le poste.
- Éditeur : à la première ouverture, Continue montre une carte qui propose des clés OpenAI, Anthropic ou Gemini. Il suffit de la fermer : Hibou · Code est déjà configuré et répond sans clé.
- Une VM doc ou dev déjà créée garde sa mémoire : à réduire à la main si elle dépasse les trois quarts de l’hôte
  (`qm set <vmid> --memory <Mo>`).
- Questions fréquentes : regroupement jamais observé avec plusieurs vraies personnes.
- Copie hors ligne : `bundle.js` de mkdocs-material garde des références unpkg inutilisées ; le site marche réseau coupé.
- L’avis du modèle (Relire, relecteur) est consultatif ; le 9B peut se tromper.
- Paliers de 16 Go et plus : dimensionnés d’après la taille des poids, à valider sur le matériel (#17).

## Feuille de route (validée par le propriétaire)

- **0.26.0** : mémoire (souvenirs pertinents seulement, plafond d’environ 500 jetons, interrupteur par personne, page pour les
  voir et les effacer, #74) ; recherche approfondie (#75) ; tâches planifiées (#76).
- **0.27.0** : Créations (#77), panneau d’aperçu des schémas, tableaux et pages générés, avec export.
- **0.28.0** : bureautique (complément Office local et LibreOffice, #79) et navigateur (« Demander à Hibou », #80).
- **0.29.0** : Hibou sur Linux sans Proxmox (#88). **0.30.0** : démonstration Windows par WSL2 (#89), tout en ligne, une commande
  pour installer, une pour tout désinstaller, une seule carte partagée avec l’affichage.
- **0.34.0** : idées restées sans suite (N530 à N540), voir plus haut.

- **0.33.0** : modèles candidats par palier, comparés sur les vraies cartes ; MTP et mode `tensor`.
- **1.0.0** : alertes par courriel (#35), analyse des images à la préparation (#36), premier passage guidé (#37), notifications
  personnelles (#38), évaluation sur les questions de l’équipe (#39), veille des versions en amont (#40).
- **À étudier** : Skills (#78). **De côté** : double authentification pour tous (#16), mises à jour npm (verrou à régénérer).
  **Écarté** : Projets (doublon des dossiers d’Open WebUI), compte rendu de réunion.

## Principes produit

- Le sélecteur du chat ne montre que « Hibou » et « Hibou · Code ». Une fonction de plus passe par un filtre, un bouton ou une
  lecture automatique, jamais par un modèle ou un outil laissé au choix du modèle.
- Tout en français, au tutoiement. Slogan : « Tes données restent chez toi. Tes IA aussi. »
- Une version mineure par lot, un correctif seulement pour un défaut bloquant.

## Façon de travailler

- Enchaîner les étapes sans attendre de feu vert ; les questions au propriétaire se posent avec des choix proposés.
- Une fonction n’est « faite » qu’essayée sur le banc ; une version n’est publiée qu’avec `hibou essai` réussi et sur message
  écrit du propriétaire. Ni fusion dans `main`, ni production sans son accord.
- Le banc ne reste jamais sans travail : enchaîner, ou le passer au fil suivant. Avant de l’éteindre, vérifier qu’aucune tâche
  ne tourne et que tout est poussé.
- Versions publiées à la chaîne : PDF, captures, README et site refaits seulement pour la dernière.

## Publication

Fusion `--no-ff` sur `main`, tag signé, archive signée (ed25519 et ML-DSA-87) et vérifiée, page précédente retirée, nouvelle page.
Les clés restent sur la machine de signature, jamais dans les secrets GitHub.
