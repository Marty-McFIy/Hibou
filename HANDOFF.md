# Relais — Hibou 0.14.0 « Hibou doc »

_Écrit le 10/12/2026, à la fin de la 0.14.0. Branche `developpement-0.14.0` (à jour de `main`)._

## 0.26.0 : conception (23/12/2026, sans VM ; branche developpement-0.26.0 partie de developpement-0.25.0)

**#74 Mémoire : seulement les souvenirs utiles** — `amorces/open-webui/souvenirs.py` (filtre Open WebUI).
- Souvenirs gardés par Open WebUI (table memory) : la personne les voit et les efface dans Réglages → Personnalisation →
  Mémoire, et coupe la mémoire au même endroit (interrupteur par personne, coupé par défaut).
- À chaque question : score cosinus de chaque souvenir avec la question (modèle d'embeddings déjà servi), seuil 0,45,
  plafond 500 jetons (estimés à 4 caractères), du plus pertinent au moins pertinent ; rien si rien ne passe le seuil.
- « Souviens-toi que … » ajoute un souvenir ; « oublie que … » efface ceux qui le contiennent. Aucune extraction automatique
  de souvenirs depuis les conversations (rien n'est retenu sans que la personne le demande).
- Fait sans VM : filtre installé avec le bouton d'export (fonction globale), ENABLE_MEMORIES=true dans l'environnement d'Open WebUI.
- Relu dans le code d'Open WebUI v0.13.5 (24/12) : API asynchrone (await partout), l'interrupteur arrive avec chaque demande
  (`features.memory`), l'injection d'origine joint tous les souvenirs « user » sans seuil : coupée par
  ENABLE_MEMORY_SYSTEM_CONTEXT=false (et ENABLE_MEMORY_BACKGROUND_REVIEW=false : aucune extraction automatique). Ajout et
  retrait par les routes de la mémoire (permission vérifiée, index tenu à jour) ; recherche par `query_memory` (index de la
  mémoire, score Chroma (1 + cos) / 2 ramené au cosinus) au lieu d'un calcul d'embeddings par souvenir.
- Reste à faire avec VM : essai réel ; vérifier qu'une configuration déjà enregistrée en base ne garde pas l'injection
  d'origine (configuration persistante) ; le relier aux modèles Hibou et Hibou · Code.

**#75 Recherche approfondie** — `amorces/open-webui/recherche_approfondie.py` (bouton sous la réponse, comme l'export).
- Découpage en 2 à 4 sous-questions par le modèle, recherche de chacune dans les bases de connaissances lisibles par la
  personne (documentation, Hibou · Matériel ; droits vérifiés par `check_access_by_user_id`) et dans la forge (outil
  rechercher_code, avec sa clé de service lue dans ses réglages), 12 extraits
  numérotés au plus, rapport rédigé à partir des seuls extraits, renvois sans source retirés, liste des sources. Export par
  les boutons existants (PDF, Word…). Reste à faire avec VM : installation, essai sur la base Exemplia et le dépôt materiel.

**#76 Tâches planifiées** — `amorces/taches/taches.py` (forge) et actions `tache-ajouter` / `tache-retirer` (liste fermée).
- Nom, heure HH:MM, jours (tous, ouvres, ou lun,mar…), envoi (notification ntfy, ou ticket dans un dépôt Forgejo), invite
  (5 à 4000 caractères, sur l'entrée standard, jamais dans la ligne de commande) ; 50 tâches au plus.
- Minuteur chaque minute : une tâche part entre l'heure et 15 min après, une fois par jour ; machine éteinte : sautée, pas
  rattrapée. Notée comme partie avant de lancer (pas de boucle si elle plante). Journal : date, tâche, statut, durée, jamais
  la réponse.
- Fait sans VM : « hibou taches ajouter|retirer|liste », minuteur hibou-taches sur forge (installé avec le résumé de la semaine).
- Fait le 24/12 sans VM : Open WebUI appelé au port 8081 de la boucle locale (8080 n'y est pas publié) avec la clé de
  owui-cle.env (relue à chaque passage) ; service.env = jeton Forgejo de l'administrateur limité aux tickets, posé par
  taches_installer. Les tâches tournent donc avec les droits de l'administrateur : seuls les administrateurs en créent.
- Reste à faire avec VM : essai d'une tâche notification et ticket,
  onglet « Tâches » de la page d'administration après la charte 3 (assert ACTIONS_SANS_BOUTON à retirer alors).

Autotests : `python3 -I amorces/taches/taches.py autotest`, `python3 -I amorces/open-webui/recherche_approfondie.py`,
fonctions pures de souvenirs.py (choisir, demande, memoire_active), actions.py (verifier, commande des tâches).

## Charte 3 : état au 23/12/2026, branche `developpement-charte-3`

Charte posée sur la 0.24.0, puis `developpement-0.25.0` (54181a0) fusionnée dedans. Décision du propriétaire (23/12) : fonctions
de la page d’administration 0.25.0, habillage de la charte 3. Corrections de la charte renumérotées N147 à N154.
Rien n’est encore essayé sur un serveur. Reste, une fois le banc libre : fusionner la fin de la 0.25.0 ; bundle (`telecharger`,
« La garder ») ; `mettre-a-jour forge`, `diagnostic`, `essai` ; pull request « mise à jour des outils » de `hibou-docs`, puis bloc
palette de `amorces/hibou-docs/mkdocs.yml` ; écrans en Nuit et en Brume ; éditeur sous Windows ; captures (celles de
l’administration dans `docs/captures/charte-3/` montrent la page d’avant la fusion), note de version, PDF du manuel.

## 0.25.0 : point de reprise au 23/12/2026

Fait depuis : #87 installation en une commande ; #71 `hibou nuit revoquer` ; /remote « piloter le poste » (N145 : tunnel SSH
sortant vers un compte bridé, relais dans hibou-remote, verrou, clés retirées avec le compte, port 22 documenté ; essayé sur un
poste Linux, Windows à essayer par le propriétaire) ; #91 « Hibou de nuit » devient « Hibou · Infra » (textes lus seulement).
#90 premières mesures (carte de 8 Go, 15 exemples à trou en Python, PowerShell, Bash, YAML, JavaScript, contexte 8192) :
3B Q8 : 12/15 (infill et completions), total médian 80 ms, 3,7 Go ; 7B Q4_K_M : 14/15 infill, 13/15 completions, total médian
105-112 ms, 5,1 Go. Reste : 7B Q6_K (téléchargé, pas encore mesuré), mémoire au pic avec le contexte principal plein sur les
paliers 32 à 96 Go (non mesurables ici : ils gardent le 3B tant que non prouvés), Continue et /infill vérifiés sur carte de 8 Go.
#90 mesures sur 100 exemples à trou tirés de vrais fichiers (20 par langage, une ligne masquée, réponse exacte), carte de 8 Go,
contexte 8192 : 3B Q8 26/100 (PowerShell 0/20), similarité 0,62, délai médian 0,56-0,78 s, p90 0,95 s, 3,8 Go ;
7B Q4_K_M 32-34/100, similarité 0,67-0,68, médian 0,69-0,76 s, p90 1,5 s, 5,1 Go ; 7B Q6_K 34/100, similarité 0,68-0,69,
médian 0,74-0,91 s, p90 1,7-1,8 s, 6,5 Go. Format FIM du 7B validé avec /infill et /v1/completions (celui de Continue).
Aucun palier changé : les paliers à 3B (dev 32 à 96 Go) ne sont pas mesurables au banc (pic mémoire avec le contexte principal plein).
#83 fait (23/12 soir, N146) : nouvelle page d’administration à six onglets, déployée à chaud sur la forge d’essai (anciens
page.py et actions.py gardés dans /root/avant-83 sur la VM), captures bureau et téléphone dans docs/captures/0.25.0.
Nouvelles actions nuit-autonomie et mettre-a-jour-programmee ; l’hôte refuse un rejeu (liste /var/lib/hibou/admin-faites)
et décide de l’heure par actions.horaire. Le bundle de l’hôte d’essai n’a pas encore ces changements : à signer et déployer
avant d’essayer ces deux actions de bout en bout (même geste que « Mettre à jour tout »).
Décision du propriétaire (#90, 23/12) : complétion 7B avec contrôle sur la vraie carte et retour automatique au 3B ;
paliers dev 48 et 64 Go en 7B Q8, 32 et 96 Go en 7B Q6_K ; contexte 8192 ; bundle avec les deux modèles. À faire ensuite.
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

## 0.25.0 : état au 15/12/2026, 23 h 30

0.24.0 publiée (tag signé v0.24.0, page de version, 0.23.0 retirée, #70 et jalon fermés). `main` fusionnée dans
`developpement-0.25.0`. Fait sur cette branche : #71 palier 4 (autonomie par action et par équipement, instantané, retour
arrière, arrêt d'urgence ; N135) ; conception de /remote « piloter le poste » dans le CHANGELOG.
À faire : coder /remote « piloter le poste » ; #71 en liste fermée (titre et texte du ticket à revoir sur message écrit du
propriétaire) ; essai complet, captures, note de version, CI verte, publication sur message écrit.
Ajouts du 16/12 (jalon 0.25.0) : #81 hibou-code bloqué par la stratégie d’exécution PowerShell (contournement constaté :
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, à intégrer à l’installateur) ; #82 actions de la page d’administration
en file d’attente sans explication, « Annonces » renommée « Maintenance » (bandeau de maintenance d’Open WebUI) ; #83 refonte
de la page d’administration dans le style de l’accueil et du site.
#84 Hibou · Code : l’acceptation automatique des permissions redemande à chaque fois ou reste grisée (constaté en prod).
À faire aussi : essai complet de « Mettre à jour tout » depuis la page d’administration sur le banc, et dire clairement dans la page
ses prérequis (`hibou admin-web activer` sur l’hôte).
#85 Bundle de référence sur le partage NFS : la mise à jour copie d’abord le nouveau bundle du disque vers le partage, le
vérifie, garde config, secrets et l’ancienne version, puis met la prod à jour depuis le partage (plus besoin du disque ensuite).
#86 Création d’images (ComfyUI) hors service après la mise à jour sur la VM doc ; un arrêt puis démarrage de la VM l’a
réparée (un reboot faisait planter l’hôte). Cause à prouver. Règle : VM avec carte redémarrée par qm shutdown puis qm start,
jamais reboot ; la mise à jour finit par une petite image de contrôle si le service d’images est déployé.
#86 : contrôle par image fait (N139) ; cause non prouvée, journaux de prod attendus vers le 6 janvier (ne pas attendre).
#87 Installation en ligne en une commande (amorce servie par le site, empreinte et signatures vérifiées avant toute exécution,
lecture sur /dev/tty, tout dans une fonction appelée en dernière ligne, puis `hibou en-ligne`).
#90 Complétion (`fim`) : remplacer Qwen2.5-Coder 3B (licence recherche et évaluation seulement) sans aucune perte (qualité,
contexte des modèles principaux, vitesse). Comparatif reproductible (exemples à trou Python, PowerShell, Bash, YAML, JavaScript ;
taux de bonnes réponses, premier jeton, délai total, mémoire de carte ; 3B en référence), jetons FIM vérifiés avec /infill et
Continue, cartes de 8 Go comprises ; licence lue sur la fiche officielle. Changer seulement là où le nouveau fait au moins aussi
bien. Candidat : Qwen2.5-Coder 7B base (licence à lire sur la fiche), contexte 8192 ; dev 48/64 Go Q8_0
(ggml-org/Qwen2.5-Coder-7B-Q8_0-GGUF), 96 Go Q6_K, 32 Go Q6_K sinon Q4_K_M (dépôt tiers : vérifier noms et empreintes) ;
instruct officiel seulement si au moins aussi bon. Autres paliers : 3B gardé. Risque principal : délai (≈ 2× le 3B).
Paliers mesurés sur le banc à distinguer des estimés ; un palier estimé garde le 3B.
Ordre : #81, #82, #84, #85, #87, fin de #71, /remote ; #83 maquette d’abord. Dernière activité par personne : date et outil.
Vitesse, après la 0.25.0 (à essayer au banc, rien de mesuré chez nous) : MTP sur Qwen4 (gains publiés 0,9 à 1,9×) ;
mode `tensor` de llama.cpp pour un rôle à plusieurs cartes (18 à 20 % publiés avec deux cartes identiques, expérimental,
mémoire en plus possible, gain inconnu sur cartes différentes).
#83 : maquette préparée par le coordinateur ; rien à développer avant l’avis du propriétaire.
Essais Windows à faire par le propriétaire, en une fois avant publication : (1) réinstaller le poste depuis poste-opencode
retéléchargé, sans Set-ExecutionPolicy ; (2) nouveau terminal, `hibou-code` démarre (#81) ; (3) dans hibou-code, `/remote` :
message « Pilotage ouvert », puis code.<domaine>/hibou-poste/ au téléphone : Ouvrir, envoyer un message, autoriser une commande,
vérifier le fichier sur le PC ; (4) `/remote` coupe : le poste disparaît de la liste ; (5) `/remote copier` hors hibou-code.
Après : 0.26.0 (Mémoire, Recherche approfondie, Tâches planifiées), 0.27.0 (Créations), 0.28.0 (bureautique, navigateur).

## 0.24.0 : état au 15/12/2026, 11 h

Branche `developpement-0.24.0` (partie de la 0.23.0 à l'historique réécrit), jalons : #70 → 0.24.0, #71 → 0.25.0.
Fait et essayé à l'essai :
- #70 palier 3 : ticket « à préparer » → trois propositions typées (VLAN, port en accès, description) ; appliquées depuis
  la page d'administration avec contrôle réussi ; une appliquée dans le mauvais ordre : contrôle échoué, retour arrière
  fait ; re-préparation : seule la ligne manquante est proposée. Commutateur d'essai : faux IOS en SSH (hors dépôt).
- N127 (clés relues sans redémarrage : 200 / 401 vérifiés), N129 (clés dans la page, clé commune affichée),
  N130 à N132 (défauts trouvés pendant l'essai).
Reste : N128 non essayé sous Windows ni de bout en bout sous Linux ; manuel (captures onglet Nuit et clés) ; note de
version ; CI verte ; publication sur message écrit du propriétaire. La 0.23.0 attend toujours son push forcé (accord écrit)
et la liste des captures à refaire.

## 0.23.0 : état au 15/12/2026, 01 h

Branche `developpement-0.23.0`, poussée, CI verte. Fait : refonte du README et du site, captures 3200 × 2000 refaites,
N123 à N126. Rien n'est fusionné ni publié.

À faire, dans l'ordre :
1. Réécrire l'historique de `developpement-0.23.0` (accord du propriétaire du 14/12) pour en retirer les anciennes captures
   de supervision qui montraient des détails de l'installation d'essai ; sauvegarde locale de la branche d'abord,
   `--force-with-lease`, branche de version seulement (jamais `main` ni les tags), puis vérification sur les blobs.
2. Refaire `opencode.png` après mise à jour : session neuve où l'agent écrit le code, passe les tests sans en retirer,
   lance gitleaks et ouvre la pull request ; modèle « Hibou · Code » ; onglet Contexte à droite sur 1/4 (preuve de N126).
3. Note de version, PDF du manuel, CI verte, puis publication sur message écrit du propriétaire.
4. Ensuite : Hibou de nuit, puis #70 palier 3 (Code Mode et actions typées) sur sa propre branche.

## 0.20.0 : décision #62 (13/12/2026)

Le propriétaire : « Je veux pouvoir tout faire depuis la page d'administration ». Retenu : page sur forge (connexion unique,
administrateurs) + service sur l'hôte qui va chercher les demandes (jamais de connexion VM → hôte), liste fermée
d'actions, demandes signées par la page et vérifiées par l'hôte, journal et compte rendu. Fait : N100, déployé à l'essai :
demande « diagnostic » exécutée par l'hôte et rendue dans la page, signature fausse et action hors liste refusées,
accès anonyme renvoyé à la connexion.

Fait ensuite : essai navigateur (administrateur : page et action réussie ; autre compte : « Accès réservé »), deux
défauts corrigés (en-têtes de connexion retirés par Caddy, appel des commandes), #73 (N101), essai complet 26/26.

Reste pour 0.20.0 : manuel, captures, note de version, version 0.20.0, puis publication sur demande du propriétaire.
Ensuite #68 (Hibou de nuit) en 0.21.0, branche `developpement-0.21.0` déjà amorcée.

## 0.15.0 en cours (mise à jour du 10/12/2026, fin de soirée)

Branche `developpement-0.15.0`, poussée. Fait, autotest vert, essayé à l’essai : N64 maintenance annoncée, N65 clavier
AZERTY, N66 usage par équipe (Grafana, seuil 3, aucun nom), N67 consommation électrique (cartes ; serveurs par Redfish en
lecture seule, jamais de bridage), N68 « Pour toi » sur l’accueil (tickets, PR à relire, documents ; jeton oauth2-proxy
ajouté par Caddy, trois lectures GET seulement), B150 à B153. Détail : `docs/journal-corrections.md`, section
« Exploitation et confort (0.15.0) ».

Reste avant publication :
1. Lecture Redfish réelle : impossible hors du site (réseau isolé). Ne bloque pas la publication ; à vérifier sur site
   après la mise à jour de prod, limite écrite dans la note de version.
2. Essai complet (`hibou essai`) après `mettre-a-jour` forge, doc et dev ; captures de la galerie 0.15.0.
3. Note de version `docs/notes-de-version/v0.15.0.md`, README, PDF du manuel, puis publication (fusion `--no-ff`, tag signé,
   archive signée, page 0.14.0 retirée).
4. Piste N68 : le jeton Forgejo vit une heure ; au-delà, la section propose de se reconnecter (envisager le
   rafraîchissement par oauth2-proxy, `OAUTH2_PROXY_COOKIE_REFRESH`).

## Où on en est en une phrase

La **0.14.0 est publiée** : tag signé `v0.14.0`, fusion `--no-ff` sur `main`, archive signée, page de version GitHub,
CI verte, `hibou essai` 26/26 à l’essai. Il n’y a plus de développement 0.14.0 en cours. La suite concerne la
production (passage des serveurs en 0.14.0) puis la 0.15.0.

## 1. Objectif de la 0.14.0 et état des tickets

Objectif : faire de Hibou l’outil de documentation de l’équipe. On reprend l’existant (schémas, anciens documents), on
relit et traduit avant de publier, on cite la section exacte, chaque alerte mène à sa procédure, et la documentation se lit
sans serveur.

| Sujet | Ticket | État | Où |
| --- | --- | --- | --- |
| Import des schémas draw.io dans le chat | #28 | **Fait**, fermé | `amorces/open-webui/importer_drawio.py` (journal N50) |
| Import en masse (`hibou-import`) | #29 | **Fait**, fermé | `hibou` (`import_documents_installer`, `import.py` écrit par le script) (N51) |
| Bouton « Relire » | #30 | **Fait**, fermé | `amorces/open-webui/bouton_relire.py` (N52) |
| Gabarits lus en direct dans `hibou-docs` | #31 | **Fait**, fermé | outil `gabarits` généré par `amorces/generer-amorces.py` (N53) |
| Partage réseau en lecture seule | #32 | **Fait**, fermé | `hibou` (`partage_installer`, `runner_volumes`), `amorces/hibou-docs/outils/hors_ligne.py`, `iframe-worker-shim.js` (N55) |
| Bouton « Traduire » | pas de ticket | **Fait** | `amorces/open-webui/bouton_traduire.py` (N57) |
| Alerte → procédure | pas de ticket | **Fait** | `hibou` (`supervision`, export `alertes.json`, bloc Caddy), `amorces/hibou-docs/outils/alertes.py`, `gabarit_auto.py` (N58) |
| Questions fréquentes → pages | pas de ticket | **Fait** | `hibou` (`questions_frequentes_installer`, heredoc `PYQF`) (N59) |
| Sources précises (lien vers la section) | pas de ticket | **Fait** | `amorces/hibou-docs/outils/synchroniser_owui.py`, `gabarit_auto.py` 0.7.0 `ajouter_sources` (N60, N63) |

Corrections livrées avec la 0.14.0 : N54 (minuteries au redémarrage de forge, dnsmasq sur doc et dev), N56 (mémoire laissée
à l’hôte), N61 (variables `HIBOU_*` de la ligne de commande prioritaires sur `config.env`), N62 (symbole affiché une seule fois).
Le détail et les preuves de chacune sont dans `docs/journal-corrections.md`, section « Documentation (0.14.0) ».

## 2. Ce qui est en cours précisément

Rien côté code. Voici les travaux ouverts, dans l’ordre.

1. **Passer la production en 0.14.0.** Les serveurs réels sont encore en 0.11.1.
   - Ce qu’il faut faire : préparer un bundle 0.14.0 sur la machine connectée (`./hibou telecharger`, « La garder » au
     menu). Dans `config.env`, mettre `HIBOU_VLAN` à la valeur du site et cocher « partage » si on le veut. Produire
     ensuite un différentiel (`./hibou differentiel`), le poser sur le disque de transport (`./hibou appliquer`),
     puis lancer `hibou mettre-a-jour forge`, puis doc, puis dev.
   - **Ce travail demande les machines** : il ne se fait pas depuis le dépôt seul. Prochaine étape concrète : demander
     au propriétaire si l’installation de dev en 0.11.1 est terminée, puis lui donner cette marche à suivre.
   - Après coup, sur l’hôte doc : `qm set <vmid doc> --onboot 1` (désactivé pendant l’incident mémoire, N56).
2. **Fermer les tickets 0.12.0 déjà livrés** (section 8).
3. **Cadrer la 0.15.0** avec le propriétaire. D’après la feuille de route : exploitation et confort, puis administration
   de nuit (à cadrer), Windows (WSL2) en dernier. Les tickets #33 à #40 sont étiquetés « 1.0.0 » ou « veille ».

Petits défauts vus à l’essai, sans correctif, candidats pour la 0.15.0 (fichiers concernés) :

- **Titre de la procédure née d’une alerte** : il reste parfois générique (« Procédure »). Fichier :
  `amorces/hibou-docs/outils/alertes.py`, texte de la demande dans la page `INCONNUE`. Piste : mettre le nom de
  l’alerte dans le titre demandé.
- **En-tête du document dans la traduction** : il s’affiche en gros titres dans le chat. Les lignes `---` du front
  matter sont lues comme des titres soulignés par le rendu Markdown. Fichier : `amorces/open-webui/bouton_traduire.py`,
  `mise_en_forme`. Piste : mettre l’en-tête dans un bloc de code `yaml`.
- **« Sources : » visible seulement après rechargement** : la ligne s’affiche une fois la réponse finie, parfois
  seulement en rechargeant la page. L’outlet modifie la réponse déjà enregistrée et l’interface ne la relit pas
  toujours. À creuser dans Open WebUI (événement `chat:message` ?) avant de toucher au code.

## 3. Décisions prises et pourquoi

- **Partage : un compte unique `lecture`**, et non les comptes de chacun ou un accès invité. C'est le choix du
  propriétaire : simple à donner, lecture seule, sans annuaire à brancher sur Samba. Composant « partage » **décoché par
  défaut** (`COMPOSANTS_DEFAUT`) : il ouvre un service réseau de plus. SMB3 minimum, sans NetBIOS, réseaux privés seulement
  (`HIBOU_PARTAGE_RESEAUX`).
- **Copie hors ligne** : mkdocs avec le plugin `offline` et `use_directory_urls: false`, plutôt qu’un aspirateur de site.
  Le plugin chargeait un script depuis unpkg.com : on l'a copié dans le dépôt (`iframe-worker-shim.js`, MIT) et
  `hors_ligne.py` échoue s’il reste une ressource externe dans le HTML.
- **Questions fréquentes : anonymisé, seuil de 3 personnes**, choix du propriétaire (RGPD). Ni question brute, ni auteur, ni
  date dans le ticket ; seulement un titre neutre rédigé par le modèle.
- **Sources : le lien est ajouté par le filtre de sortie (`ajouter_sources`)**, pas laissé au modèle. Le 9B ne recopiait
  pas les lignes « Source : » malgré la consigne. On a écarté le renforcement de la consigne, qui donnait des résultats
  irréguliers. Le filtre transforme les citations `[n]` en liens et retire les identifiants internes de fichiers.
- **Open WebUI affiche le champ `output` du message, pas `content`** : tout filtre de sortie doit modifier les deux. C'est
  déjà fait dans `gabarit_auto.outlet`.
- **Alerte → procédure** : on n'utilise pas `urlquery` dans le modèle ntfy. ntfy le refuse (400) et Alertmanager compte
  pourtant l’envoi comme réussi : **toutes** les alertes étaient perdues. Le lien ne porte donc que le nom de l’alerte, et
  la page lit le message dans `alertes.json`, servi derrière la connexion.
- **Le chat s’ouvre avec la demande remplie, sans l’envoyer** (`?models=hibou&q=`) : la personne relit avant d’envoyer.
- **Mémoire laissée à l’hôte : max(16 Go, ¼ de la mémoire)**. Avec des cartes en passthrough, toute la mémoire de la VM est
  verrouillée au démarrage : 16 Go fixes ont figé un hôte de 251 Go. Le script ne redimensionne pas une VM existante, pour
  ne rien changer sans le dire.
- **Variables `HIBOU_*` de la ligne de commande avant `config.env`** : elles sont relues après le `source` en tête du script.
- **Traduction et relecture en boutons (actions)**, pas en outils du modèle : un bouton marche à chaque fois, un outil
  dépend du modèle.
- **Écarté** : suggestions « applicables » dans le relecteur (pas vérifié que Forgejo les gère) ; mises à jour npm (verrou
  à régénérer, plus tard).

## 4. Conventions

Voir aussi `CONTRIBUTING.md`, qui fait foi.

- **Un seul fichier Bash `hibou`** (≈ 10 000 lignes). Vérifier avec `bash -n hibou` et `./hibou autotest` avant chaque envoi.
- **Structure du script**, de haut en bas :
  1. `VERSION_HIBOU`, lecture de `config.env` (avec la remise des `HIBOU_*` de la ligne de commande) ;
  2. réglages figés (images, versions, empreintes) ;
  3. couleurs et affichage (`symbole`, `etape`, `dire`, `note`, `fait`, `erreur`) ;
  4. menu et configuration (`demander`, `choisir`, `ecrire_config`) ;
  5. `telecharger` ;
  6. installation par rôle (forge, doc, dev) ;
  7. composants ;
  8. `autotest` ;
  9. `aide` ;
  10. aiguillage `case "${1:-menu}"` en fin de fichier.
- **Fonctions et variables en français**, sans accents dans les noms (`partage_installer`, `runner_volumes`). Variables de
  réglage en `HIBOU_*`. Les programmes Python embarqués sont des heredocs nommés (`<<'PYQF'`, `<<'PYA'`).
- **Une minuterie** se pose avec `minuterie <composant> <service> <fonction d’installation>`. Elle reçoit d’office l’attente
  de Forgejo.
- **Un composant** s’ajoute dans `COMPOSANTS`, et dans `COMPOSANTS_DEFAUT` s’il est coché par défaut. Il doit avoir un
  libellé, ses dépendances, et un retrait propre quand on le décoche.
- **Amorces Open WebUI** dans `amorces/open-webui/`. Chaque fichier porte un en-tête `version:` à incrémenter. Certains
  fichiers sont **générés** par `amorces/generer-amorces.py` (gabarits, publier_forgejo, workflow `documentation.yml`) :
  modifier le générateur, puis `python3 -B amorces/generer-amorces.py --ecrire`. L’autotest échoue si un fichier généré
  diffère. Dans le générateur, les chaînes non brutes interprètent `\n` : c’est ce qui a cassé le YAML (N55).
- **Langue** : tout en français, au tutoiement, ton calme, sans point d’exclamation ni émoji (messages, consignes,
  documentation, commits).
- **Rien de propre à un site** dans le dépôt : pas d’adresse, de nom de machine, de domaine réel ni de compte réel. Aucun
  secret : remplacer par `***`.
- **Chaque correction** entre au journal (`docs/journal-corrections.md` : symptôme, cause, correctif, preuve) et au CHANGELOG.
  Numérotation : `N` pour une nouveauté ou un retour de production, `B` pour un bogue. Les prochains numéros libres sont **N71**
  et **B154**.
- **Versions** : une mineure par lot, une seule page de version sur GitHub (supprimer la précédente, garder son tag), tag et
  archive signés (ed25519 + ML-DSA-87, `docs/signature.md`). La clé privée n’est pas dans le dépôt : seul le propriétaire
  peut signer.

## 5. Comment tester

### Ce qui marche sans le essai (depuis le dépôt seul)

Prérequis (Ubuntu / Debian) : `bash`, `python3` avec `python3-yaml`, `jq`, `rsync`, `openssl` (3.5 pour ML-DSA),
`ssh-keygen`, `zstd`, `shellcheck`.

```bash
bash -n hibou
python3 -m venv /tmp/v && /tmp/v/bin/pip install -q numpy pillow 'vtracer>=1,<2' requests
PATH="/tmp/v/bin:$PATH" NO_COLOR=1 ./hibou autotest      # doit finir par « Configuration cohérente : … »
python3 -B amorces/generer-amorces.py                    # « 0 différent(s) » attendu
python3 .github/scripts/liens.py                         # liens et images de la documentation
```

La CI (`.github/workflows/controles.yml`) lance exactement cela à chaque envoi. `pages.yml` construit le site (mkdocs-material).

Le PDF du manuel se construit avec `docs/manuel/construire-pdf.py` (venv avec `markdown` et `playwright`, puis
`playwright install chromium`).

### Tests connus pour échouer, et pourquoi

- **Autotest sans `requests`** : l’import en masse échoue avec « Import en masse : fichiers ou types mal reconnus ». En
  production, ce module est fourni par le conteneur Open WebUI. Il faut l’installer dans le venv (voir plus haut).
- **Sans `vtracer`** : la vectorisation des icônes est sautée (note, pas d’échec).
- **`hibou essai`, `hibou diagnostic`, `mettre-a-jour`, `installer`** : ils demandent un hôte Proxmox, le bundle et la
  phrase de passe. Ils ne se lancent **pas** depuis le dépôt. Sur le essai, la dernière exécution donne
  `Essai réussi : 26 contrôles OK, 0 point(s) d’attention, 8 min`.
- **Vérifications dans le navigateur** (Traduire, Relire, sources, alerte, draw.io) : elles ont été faites à l’essai avec des
  scripts Playwright hors dépôt (adresses de l’essai). Elles ne sont pas reproductibles sans une installation.

## 6. Bugs et limites connus

- Les liens « Sources : » ne s’affichent qu’à la fin de la réponse, parfois après rechargement (section 2).
- Titre générique d’une procédure née d’une alerte ; en-tête affiché en titres dans la traduction (section 2).
- Une VM doc ou dev déjà créée garde sa mémoire. À réduire à la main si elle dépasse les ¾ de l’hôte :
  `qm set <vmid> --memory <Mo>`.
- Questions fréquentes : regroupement jamais observé avec plusieurs personnes (l’essai n’avait qu’une personne).
- Copie hors ligne : `bundle.js` de mkdocs-material garde des références unpkg (polyfill, mermaid) inutilisées. Le site
  marche réseau coupé.
- Avis du modèle (Relire, relecteur) : il est consultatif, le 9B peut se tromper.
- Production : le correctif mémoire (N56) et le correctif VLAN (N61) n’ont pas encore tourné sur les vrais serveurs, qui
  sont en 0.11.1.

## 7. Questions ouvertes pour le propriétaire

1. Production : l’installation de dev en 0.11.1 est-elle terminée ? Le VLAN a-t-il été posé à la main sur sa carte réseau ?
2. Passage de la production en 0.14.0 : maintenant, ou après une période d’usage en 0.11.1 ?
3. Partage réseau : l’activer en production ? Faut-il restreindre `HIBOU_PARTAGE_RESEAUX` à certains sous-réseaux ?
4. ~~Contenu de la 0.15.0~~ : tranché le 10/12, voir section 10.
5. ~~Petits défauts de la section 2~~ : gardés pour la 0.15.0 (pas de 0.14.1), voir section 10.

## 8. Tickets 0.12.0 livrés, encore ouverts, à fermer

Ils sont livrés dans la 0.12.0 (voir `CHANGELOG.md` et le journal). À fermer avec un commentaire « Livré dans Hibou 0.12.0 » :

| Ticket | Titre | Preuve au journal |
| --- | --- | --- |
| #15 | Haute disponibilité de forge | N35 (bascule réelle encore à valider sur un vrai cluster) |
| #18 | Restauration de forge essayée automatiquement | N36 |
| #20 | Comptes et groupes depuis l’annuaire d’entreprise (AD/LDAP) | N32 |
| #21 | Inventaire vivant | N39 |
| #22 | Pages à revoir | N39 |
| #23 | Retour des utilisateurs sur les réponses (👍/👎) | N40 |

Restent ouverts à juste titre : #16 (double authentification), #17 (paliers 16 Go et plus, à valider sur les serveurs de
production), #19 (transcription audio), #33 à #40 (1.0.0, veille).

## 9. Feuille de route et décisions produit (validées par le propriétaire)

### Versions suivantes
- **0.15.0 « exploitation et confort »** (prochaine) : page d’accueil personnelle, maintenance annoncée aux utilisateurs,
  tableau d’usage, consommation électrique dans Grafana (mesurée seulement).
- **Administration (1.0.0)** : mettre à jour tout le cluster d’une commande (#33), page d’administration web (#34), alertes
  par courriel (#35), analyse des images à la préparation (#36).
- **Utilisateurs (1.0.0)** : premier passage guidé (#37), notifications personnelles (#38), évaluation sur les questions de
  l’équipe (#39). Veille des versions en amont (#40).
- **À cadrer plus tard avec le propriétaire : « Hibou administrateur de nuit »** : tâches d’administration du SI la nuit et
  le week-end, quand personne n’utilise Hibou. C’est pourquoi **les modèles ne sont jamais déchargés la nuit**.
- **Veille (13/12/2026) : pas de fork d'ODS ni d'un autre projet « local-ai »**, choix du propriétaire. Idées à
  reprendre : moteur de règles pour agents (APE) pour l'administration de nuit, choix du modèle selon la carte,
  guide « Offline and mirroring ».
- **Mis de côté** : double authentification pour tous (#16). Le site n’a ni serveur de courriel ni téléphone par personne :
  le moment venu, TOTP ou clés WebAuthn. Mises à jour npm (verrou à régénérer). Compte rendu de réunion (refusé).
- **Hibou sous Windows, en dernier, pas prioritaire.** WSL2 + Docker, tout-en-un (forge + un seul serveur de modèles), sans
  Proxmox. Pour une personne seule qui teste ou construit un projet. Une seule carte NVIDIA, partagée avec l’affichage, 8 Go visés (à prouver), accès depuis ce PC
  seulement (fichier hosts), installation tout en ligne (pas de mode hors ligne), installateur PowerShell, rôle « seul ». **Exigence forte :
  désinstallation facile et complète** (distribution WSL, disque virtuel, modèles, pare-feu, hosts, autorité installée,
  raccourcis, tâches planifiées), sans jamais toucher à ce qui existait avant. Tout ce qui est ajouté est noté pour être retiré.

- **Idées retenues le 15/12/2026 (après la 0.25.0)** ; toujours des boutons, filtres ou lectures automatiques, pas d'outils en plus :
  - **0.26.0** : *Mémoire* (seuls les souvenirs pertinents, trouvés par recherche, plafond de jetons vers 500, interrupteur par
    personne, page pour les voir et les effacer ; rien n'est injecté si rien n'est pertinent) ; *Recherche approfondie* (bouton
    du chat, plusieurs étapes dans la doc, le matériel et Forgejo, rapport sourcé) ; *Tâches planifiées* (depuis la page
    d'administration, une demande à heure fixe, résultat par ntfy, ticket ou message).
  - **0.27.0** : *Créations* (nom choisi par le propriétaire) : panneau d'aperçu des schémas, tableaux et pages générés, avec export.
  - **0.28.0** (pas avant la fin de la 0.27.0) : intégrations *Bureautique* (complément Office dans le ruban, servi localement,
    et extension LibreOffice) et *Navigateur* (extension Edge et Firefox, « Demander à Hibou » sur un texte sélectionné) ;
    installation hors ligne en une commande, avec la clé de la personne.
  - **0.29.0** : Hibou sur Linux sans Proxmox, une seule machine Ubuntu ou Debian (#88).
  - **0.30.0** : démo Windows par WSL2 (#89) : tout en ligne, une commande pour installer, une pour tout désinstaller,
    une seule carte graphique partagée avec l’affichage (8 Go visés, à prouver).
  - **À étudier** : *Skills* (procédures maison relues une fois, réutilisables).
  - **Abandonné** : *Projets* (doublon des dossiers d'Open WebUI) ; idée gardée : préconfigurer ces dossiers.

### Principes produit (à garder)
- **Le moins de modèles possible dans le chat** : le sélecteur ne montre que « Hibou » et « Hibou · Code ». Toute nouvelle
  fonction passe par Hibou (filtre qui reconnaît la demande, bouton, outil en secours), jamais par un modèle de plus. Les
  modèles techniques sont masqués (`meta.hidden`).
- **Boutons et automatismes plutôt qu’outils laissés au choix du modèle** : le 9B oublie d’appeler ses outils.
- **Jamais de bridage des cartes** (limite de puissance) : 100 % de performance voulue ; la consommation est seulement mesurée.
- **Semver** : 0.x.0 par lot, 0.x.y pour un défaut bloquant seulement ; ne pas renuméroter (pas de « 0.09 »).
- Slogan : « Tes données restent chez toi. Tes IA aussi. »
- Signatures hybrides ed25519 + ML-DSA-87 (post-quantique) pour le bundle et les versions ; TLS et SSH déjà post-quantiques.
- Conformité : page vivante dans `hibou-docs` et PDF daté (NIS2 art. 21, 42 mesures d’hygiène ANSSI, RGPD).

### Contexte de l’entreprise (sans détail de site)
- L’entreprise a un **Active Directory** (comptes et groupes importés par `hibou annuaire`). Sa documentation existante est
  surtout faite de **schémas draw.io** (d’où #28).
- Production : cluster Proxmox de trois nœuds (forge, doc, dev), cartes NVIDIA en passthrough, réseau isolé sur un VLAN
  (`HIBOU_VLAN`), bundle apporté par disque de transport. Le détail du matériel reste hors du dépôt.
- Environnement d’essai : petites cartes ; les paliers de 16 Go et plus se valident en production (#17).

### Façon de travailler attendue
- Enchaîner les étapes sans attendre de feu vert. Poser les questions au propriétaire avec des choix proposés, pas en texte libre.
- Une fonction n’est « faite » qu’essayée à l’essai, et la version n’est publiée qu’avec `hibou essai` réussi.
- Aucun secret dans les rapports, les commits ou les issues (`***`).

## 10. Cadrage de la 0.15.0 « exploitation et confort » (décidé le 10/12/2026)

Choix du propriétaire, posés sous forme de choix. Branche de travail : `developpement-0.15.0` (à créer depuis `main`).
Prochains numéros : N64, B150. Administration de nuit et Windows restent hors de cette version.

| Sujet | Décision | Piste |
| --- | --- | --- |
| Accueil personnel | Sur la page d’accueil existante : tes tickets, tes PR à relire, tes derniers documents | Lecture de l’API Forgejo avec la session de la personne ; rien de stocké |
| Maintenance annoncée | Bannière dans le chat et notification ntfy ; `hibou mettre-a-jour` l’annonce d’office | Bannières Open WebUI ; commande `hibou maintenance` pour une annonce à la main |
| Tableau d’usage | **Par équipe, avec un seuil de 3 personnes** : une équipe plus petite est regroupée avec les autres. Aucun nom | Questions, documents publiés, PR, durée d’occupation des cartes ; tableau Grafana |
| Consommation électrique | **Cartes et serveurs entiers**, mesurée seulement, **jamais de bridage** | Cartes : exportateur GPU déjà en place. Serveurs : carte d’administration (IPMI/Redfish) avec un compte en lecture seule créé par l’exploitant, mot de passe lu dans un fichier |
| Petits défauts de la 0.14.0 | Corrigés dans la 0.15.0 (section 2) | Titre de procédure avec le nom de l’alerte ; en-tête en bloc `yaml` dans la traduction ; « Sources : » sans rechargement |

Même règle que les questions fréquentes pour le tableau d’usage : rien qui désigne une personne (RGPD). La consommation des
serveurs est un composant optionnel : sans carte d’administration joignable, seules les cartes sont mesurées.

## 11. Publication (décidé le 11/12/2026)

Les clés de signature restent sur la machine de signature, hors ligne, jamais dans les secrets GitHub. Une version se publie
depuis le essai : fusion `--no-ff` sur `main`, tag signé, archive signée (ed25519 + ML-DSA-87) vérifiée, page précédente
retirée, nouvelle page. Le workflow `publier` de la 0.15.0 est retiré en 0.16.0.

## 12. 0.16.0 en cours (11/12/2026, après-midi)

Branche `developpement-0.16.0` (main 0.15.0 fusionnée). Jalon GitHub 0.16.0 : #41 registres Forgejo, #42 .zip, #43 bundle
partagé (emplacement à choisir par le propriétaire), #44 chartes d’entreprise. Fait, autotest vert hors essai : N70 (.zip
dans le chat, filtre `lire_zip`), N71 (chartes : `exporter_document` 0.5.0, dépôt `hibou-chartes` et minuterie
`hibou-chartes`, « range cette charte » depuis un .zip). Reste : essai à l’essai (zip, charte, trois exports, `hibou essai`),
.zip dans l’import en masse, #41, #43. Reprise : essai à revérifier avec 05d8d07 (B158 : forge démarre, membres Forgejo avec poste-opencode ; B157 : consigne SSH
de Hibou · Code, titre PDF à gauche, forgejo-pr depuis un clone renommé). Puis .zip dans l’import en masse, #41, #43 (carte
en attente), essai de l’installateur Windows, image OpenCode à reconstruire à la publication. Prochains numéros : N85, B160.

### 0.17.0 : déploiement centralisé (validé le 13/12)
En plus de #48–#51 et #65 : (1) modèles posés une fois sur le stockage partagé, lus en lecture seule par doc et dev
(vérifier d'abord comment ils sont stockés aujourd'hui) ; (2) sauvegardes VM et Forgejo sur le HDD, rotation, essai de
restauration mensuel visible dans le diagnostic ; (3) `hibou reprendre <vm> <nœud>` (recréer sur un nœud avec carte libre) ;
(4) réglages Hibou dans l'espace partagé du cluster, comme le bundle.

### 0.17.0 : état au 13/12 (après-midi)
Fait et essayé en essai : N82 (liens durs, `stat -c %h` = 2 sur tous les .gguf de doc et dev), N83 (PR sans arguments,
titre et description tirés des commits ; branche avec faux secret jamais poussée), N84 avec B160 (règle du dépôt suivie,
fil résolu non reproposé), N85 #65 (Trivy 0.77.0 et Semgrep 1.189.0 dans l'image, bases dans le bundle, job « securite » :
5 failles et 2 configurations trouvées par Trivy, 2 remarques Semgrep sur un dépôt piégé), N86 #51 (page « Fiche technique »
du wiki créée puis réécrite, tableau Grafana « Hibou · Dev » alimenté). `hibou essai` : 25 OK, 1 attention (consignes du
gabarit laissées par le modèle). Prochains numéros : N90, B161.
À faire à la publication : reconstruire l'image du relecteur (B160 essayé par copie à chaud dans le conteneur d’essai).
Points notés : la base Trivy pèse 1,9 Go dans le bundle ; l'empreinte figée de llama-swap (`cuda`) n'existe plus sur ghcr.io
(image locale gardée, à actualiser au prochain « Tout refaire »).

### Consigne du propriétaire (13/12) : versions à la chaîne
Quand plusieurs versions sont publiées à la suite, ne refaire aucune tâche récurrente (PDF du manuel, captures, README, site, démos,
et toute tâche du même genre) que pour la dernière de la série : les intermédiaires seraient écrasées.
Bilan du 13/12 après lecture du script : seul (1) manquait vraiment, fait en N82 (liens durs, pas de montage réseau dans les
VM). (2) existe déjà (vzdump nocturne sur HIBOU_STOCKAGE_SAUVEGARDE, 7 jours et 4 semaines, essai de restauration mensuel),
(3) aussi pour forge (haute-disponibilite, restaurer, reconstruire ; doc et dev se réinstallent depuis le bundle sur n'importe
quel nœud), (4) est couvert par le bundle partagé N78 avec B159.

### Consigne du propriétaire (13/12) : environnement d’essai jamais allumé pour rien
L’environnement d’essai ne reste jamais allumé sans travail. Quand une question attend le propriétaire, avancer sur la version
suivante en attendant. Seulement s'il n'y a vraiment plus rien à faire : pousser le travail, mettre HANDOFF à jour, arrêter proprement ses VM, puis éteindre son hôte Proxmox (jamais la production).
Java et .NET (#64) : modèles de projet en 0.19.0, avec le miroir Maven et NuGet (#55), choix du propriétaire le 13/12.

### 0.18.0 : état au 13/12 (soir)
Fait et essayé : N87 (go, python, node : dépôts créés par `forgejo-nouveau-depot`, CI verte), N88 (ticket flou : questions
postées + `hibou-questions`, réponses, « hibou » reposé, PR ; ticket qui casse un test : PR avec tests mis à jour, CI verte),
N89 (portail : connexion Forgejo dans le cadre, message envoyé et réponse dans Chat et Code ; OpenCode web n'envoie aucun
en-tête de cadre, bloc « cadre » de Caddy suffisant), N90 #52 (Continue dans le bundle et `poste-opencode`), N91 #56
(`/remote` de bout en bout, clé fausse refusée), B161 (base OSV Go). `hibou essai` : 26 OK, 0 attention. Prochains numéros : N94, B162.
Reste pour publier : décision de publication 0.18.0, puis version, manuel et PDF, captures (portail, Continue), note de version.
Point noté : Go de l'image est celui de Debian (1.19) ; les modèles déclarent `go 1.19`.
Veille modèles (13/12) : tableau inchangé (choix du propriétaire). Candidat à surveiller : Inkling 2 Mini (26B MoE, Apache 2.0, BenchLM 56,4 contre 53,7 pour Qwen3.8-27B), architecture nouvelle à vérifier dans llama.cpp puis à mesurer avec hibou-eval avant tout changement.
Veille Google (13/12) : Gemma 4 derrière nos Qwen à taille égale. EmbeddingGemma 2 (Apache 2.0) meilleur sur le code, moins bon en multilingue que Qwen3-Embedding, préfixes à gérer : piste éventuelle pour la recherche dans le code, à mesurer avant tout changement.

### 0.19.0 : état au 13/12 (nuit)
Fait et essayé : N92 #59 (`.revue-mois` à 0 → pages dans le ticket, PagesARevoir), N93 #57 (connaissance perso invisible des
autres), N94 #55 #64 (miroir Maven, NuGet, Cargo, Go, Debian, RPM ; `modele-java` et `modele-dotnet` : PR vertes, tests et
sécurité, hors ligne par le miroir ; alerte DependanceManquante), N95 #58 (pages réservées : site, index, partage, chat).
Bogues : B162 (montages absents), B163 (envois du miroir), B164 (magasin Java, bases OSV Maven/NuGet/crates.io).
Limite : le vieux POM plexus 1.0.4 est refusé par Forgejo, laissé de côté sans bloquer. Prochains numéros : N96, B165.
Reste pour publier : décision de publication 0.19.0, puis manuel et PDF, captures, note de version.
Consigne (13/12, 16:55 UTC) : environnement d'essai laissé allumé, le propriétaire est absent et ne peut pas le rallumer.

### 0.20.0 : état au 13/12 (nuit) et cadrage de 0.21.0
0.20.0 : N96 (#67 retour automatique), N97 (#61 renouveler-secrets), N98 (#60/#66 essai de reprise hors cluster), N99 (#23
qualité par base). En attente du propriétaire : #62 (page d'administration, trois options proposées, recommandée : page sur
forge sans ordres vers l'hôte).
Décision du propriétaire (13/12) pour Hibou de nuit : lecture **générique** des équipements dès 0.21.0 (SSH, SNMP ou API,
déclarés au menu du bundle), **connecteurs par famille** ajoutés pour les changements réseau du palier 3 (0.23.0).
0.21.0 (#68, palier 1, lecture et rapports) : découverte du cluster Proxmox, de Prometheus et de l'annuaire ; plage horaire
réglable, modèle de dev, comptes de service en lecture seule, journal, arrêt d'urgence, rapport du matin dans Forgejo et ntfy.

### 0.21.0 : état au 14/12
0.20.0 publiée le 14/12 (page de version unique). 0.21.0 : N102 (#68 palier 1) fait et vérifié à l'essai : activation,
équipement SSH, rapport du matin (en-tête relevé par le code, analyse du modèle de dev sous garde-fous), ntfy, écarts,
arrêt d'urgence, journal d'audit. Reste : essai complet (`hibou essai`) après mise à jour doc et dev, manuel PDF,
captures (rapport du matin), note de version, puis publication sur demande du propriétaire. Palier 2 (0.22.0) ensuite.

### Hibou de nuit : quatre paliers (feuille de route)
- Palier 1, 0.21.0 (#68) : lecture seule, rapport du matin dans Forgejo et ntfy.
- Palier 2, 0.22.0 (#69) : actions sûres faites seules, liste fermée, permises une par une (`hibou nuit actions`).
  Périmètre décidé le 14/12 : Hibou et cluster Proxmox (relancer conteneur ou service Hibou, minuterie de nuit en échec,
  sauvegarde vzdump ratée, sauvegarde hors cluster ratée ; nettoyage au-delà de 85 %). Chaque action est réversible ou
  ne fait qu'ajouter (une sauvegarde de plus).
- Palier 3, 0.23.0 (#70) : changements réseau préparés la nuit et validés le matin, connecteurs par famille.
- Palier 4, 0.24.0 (#71) : toute action sur le SI la nuit.

### 0.22.0 : état au 14/12
Moteur `amorces/nuit/agir.py` : relancer-conteneur, relancer-tache, nettoyer-disque, relancer-sauvegarde (jeton Proxmox
« sauvegarde » séparé, rôle HibouNuitSauvegarde, créé seulement si l'action est permise). Sauvegarde hors cluster : avec
relancer-tache, l'hôte lui donne une relance 20 min après un échec (drop-in systemd). Rapport : « Fait seul cette nuit ».

## Arrêt pour maintenance (14/12, 17 h 30) : ce qu'il reste de la 0.22.0

- Code terminé et poussé : charte (bouton « Garder la charte »), tableaux compacts, repli de contexte, réglages RAG/échantillonnage, renfort doc→dev, paliers revus, fichiers de toute extension, `hibou bench` (N113 à N119).
- Le redéploiement final a été arrêté avant les mises à jour doc, dev et forge : relancer maj-bundle, `partage publier`, puis « Mettre à jour tout ». Un dossier de publication partiel caché (préfixe « . ») peut rester dans le partage : le supprimer avant de republier.
- Pas encore essayé en vrai : renfort (requêtes concurrentes, arrivée de Hibou · Code, longue conversation), charte dans le chat, fichiers de toute extension, `hibou bench`, `hibou essai` complet.
- Restent à écrire : CHANGELOG 0.22.0, page de version, manuel PDF.
- Publication de la 0.21.0 et de la 0.22.0 : seulement sur message écrit du propriétaire.
- Disques : un ancien disque de bundle a été rebranché (étiquette HIBOU). Il ne faut ni le monter en écriture ni écrire dessus. Le bundle d'hier revient demain.
