# Outils tiers

Les outils que Hibou assemble gardent leur interface. La charte leur donne les mêmes couleurs, les mêmes polices et la même retenue, là où ils l'acceptent. Cette fiche dit ce qui change, par quel fichier, et ce qu'on laisse.

`python3 charte/generer-themes.py` écrit ces fichiers depuis `tokens.json`, le script `hibou` les pose. Rien n'est chargé depuis Internet. Les chemins partent de `charte/`, sauf mention contraire.

| Outil | Ce que la charte change | Par quel fichier | Ce qu'on laisse |
| --- | --- | --- | --- |
| **Open WebUI** 0.13 | Couleurs, polices, conversation ouverte, invite, bouton d'envoi, bouton de connexion, blocs de code et leur coloration, couleurs d'état, icônes courantes, schémas, bandeau, logos | `open-webui/custom.css`, `open-webui/static/` | La mention « (Open WebUI) » demandée par sa licence, la vingtaine d'icônes sans équivalent dans la charte (micro, pouces, haut-parleur…), les boutons vocaux pour les administrateurs |
| **Créations**, panneau du chat | Tout : jetons et composants `hb-` de la charte, dans un shadow DOM ; les schémas restent en Brume | `open-webui/hibou/creations.css` ; le panneau est `amorces/open-webui/creations.js` (à la racine du dépôt) | Le contenu d’une page écrite par Hibou |
| **Forgejo** 17 | Trois thèmes (Nuit, Brume, selon le poste) : toutes ses couleurs, la coloration du code, l'éditeur de fichiers, les polices, les icônes courantes, le logo de chaque thème ; avatars de l'organisation et des comptes de Hibou | `forgejo/public/assets/`, `avatars_hibou` dans le script `hibou` | Les icônes sans équivalent dans la charte (branche, pull request…), la couleur de chaque langage, l'avatar de chaque personne |
| **Grafana** 13.3 | Toute l'interface en Nuit et en Brume selon le poste : couleurs, polices, icônes, logo, connexion, page introuvable ; en français ; tableaux et séries aux couleurs des jetons | `grafana/`, `retouches.py` ; couleurs des tableaux écrites `@serie-1`, `@danger`… dans le script `hibou` | Pas de hachures : le seuil « à surveiller » passe en `texte-doux`. Les logos des sources de données restent ceux de leurs éditeurs |
| **OpenCode**, page web 1.19 | Couleurs, coloration du code, bouton d'envoi, polices, icônes courantes, le hibou à la place du grand nom, icône d'onglet, Nuit ou Brume selon le poste | `opencode/page-web.js`, `outils/opencode-web.css` | Le titre de l'onglet, « OpenCode » |
| **OpenCode**, terminal | Couleurs, coloration du code | `opencode/themes/hibou.json` | Brume : dans la charte, un terminal reste nuit |
| **VSCodium** 1.143 | Deux thèmes, « Hibou Nuit » et « Hibou Brume », choisis selon le poste ; icônes de fichiers ; 16 couleurs du terminal, qui reste nuit. L'extension Continue suit le thème de l'éditeur | `vscodium/theme-hibou.vsix`, `vscodium/reglages.json` | Ses icônes de boutons, déjà au trait et à la couleur du thème : il en faudrait plusieurs centaines. Le logo de Continue. Les réglages d'une personne qui a déjà les siens. VS Code et les éditeurs JetBrains, choisis par la personne |
| **Mermaid** 11 | Schémas en image (exports, documentation), toujours en Brume puisque posés sur du papier | `mermaid/hibou.json` ; dans le chat, `open-webui/custom.css` | Une couleur écrite dans un schéma par son auteur |
| **ntfy** 2.38 (alertes) | Couleurs, polices, icônes, chevrons de priorité, logo, titre de l'onglet, Nuit ou Brume selon le poste ; aucun émoji dans les notifications de Hibou | `outils/ntfy.css`, `outils/ntfy.js` | Les applications mobiles, installées depuis les magasins |
| **Uptime Kuma** 2 (état des services) | Couleurs, polices, icônes, formes, logo, relevés, courbe de temps de réponse, Nuit ou Brume selon le poste ou le réglage de la personne ; l'ambre à une seule action par écran ; « Hibou · État » dans le bandeau et l'onglet | `outils/uptime-kuma.css`, `retouches.py` | Son nom dans « À propos » et au bas des pages de statut publiques |
| **oauth2-proxy** 7 (connexion unique) | Page de connexion refusée ou interrompue | `page_erreur` dans le script `hibou` | Le détail technique, en anglais, sous le message |
| **MkDocs** (Material 9) | Couleurs, polices, icônes, code, encadrés, recherche, logo, Nuit ou Brume selon le poste | `commun/hibou-jetons.css`, `commun/mkdocs-icones.css`, `amorces/hibou-docs/docs/assets/hibou-mkdocs.css` (à la racine du dépôt) | La flèche de retour sur petit écran |

## Règles communes

- **Les mêmes usages de l'ambre** : l'action principale, le focus, l'état actif. Une liste de conversations ou de dépôts reste en `texte`.
- **Le code a la même coloration partout** (chat, Forgejo, OpenCode, VSCodium, MkDocs) : mots-clés en `accent-texte`, chaînes en `succes`, nombres en `danger`, commentaires et ponctuation en `texte-doux`, le reste en `texte`.
- **Aucune valeur en dur dans le script `hibou`** : un tableau Grafana écrit `@serie-2`, remplacé au déploiement par une teinte que notre thème définit en Nuit et en Brume. Un nom inconnu arrête le script.
- **Un outil sans thème, servi par Caddy** (ntfy, Uptime Kuma, page web d'OpenCode) charge notre feuille après la sienne : l'application n'est pas modifiée, et sans notre feuille elle reprend son apparence d'origine.
- **Ce qu'une feuille ne peut pas atteindre** (thème de Grafana, courbes d'Uptime Kuma) est retouché dans une copie locale de l'image, `hibou/<outil>:actuel`, au déploiement et sans Internet (`image_charte` dans le script `hibou`, `retouches.py`). La copie est refaite quand l'image ou la charte change. Si un repère manque, l'image d'origine sert telle quelle, avec un avertissement : l'outil marche, sans la charte.
- **Une icône d'un outil devient la nôtre par un masque**, ou par son tracé quand l'outil ne la nomme pas (chat, ntfy, page web d'OpenCode ; propriété CSS `d`). Sans équivalent dans la charte, elle reste. Safari ne connaît pas `d` : il garde les icônes d'origine de ces trois outils.
- **Une feuille ne ralentit jamais l'outil.** Pendant qu'une réponse s'écrit, le navigateur relit à chaque mot les règles trop larges. Pas de `::selection` hors de la racine, pas de `svg:has(…)`, et une règle se termine par une classe, une balise ou un identifiant (`aplatir` s'en charge pour le chat).
- **Un outil absent de cette liste** reçoit d'abord `commun/hibou-jetons.css` : les jetons, les polices et les deux thèmes suffisent à une page simple.

## À revérifier quand un outil change de version

| Outil | Ce qui peut bouger | Ce qui se passe alors |
| --- | --- | --- |
| Open WebUI | Les sélecteurs de `custom.css` (dont `.selected` et le cadre des blocs de code, `.rounded-2xl.my-0.5.overflow-clip`), le tracé de ses icônes, l'ordre des classes `.ͼ…` de son éditeur | La zone touchée reprend les gris d'origine, déjà ramenés aux teintes de la charte ; une icône ou une couleur de code revient |
| Open WebUI, panneau « Créations » | Le fichier `/static/loader.js`, l’API `/api/v1/chats/<id>`, les identifiants `message-…` des messages | Le bouton « Créations » n’apparaît plus, ou plus à jour ; le chat marche |
| Grafana | Les repères de `retouches.py` : fabrique de thèmes, manifeste des fichiers, dossiers d'icônes | Le déploiement le dit et garde l'image d'origine |
| OpenCode | Le nom du fichier du thème remplacé (`/assets/ayu-….js`), la clé `opencode-theme-id`, le nom de sa feuille (`/assets/index-….css`) et de ses icônes | Le thème « ayu » d'origine s'affiche, fond nuit à un point près ; polices et icônes d'origine |
| Forgejo | Les variables de ses thèmes et leurs deux gammes de gris (`--steel-…`, `--zinc-…`), l'ordre des classes `.ͼ…` de son éditeur | Une couleur ajoutée par Forgejo garde sa valeur d'origine ; une couleur de code change de rôle dans l'éditeur |
| Uptime Kuma | Le nom de sa feuille principale (`/assets/index-….css`), ses classes, les repères de `retouches.py` (nom, courbe) | Ses couleurs d'origine reviennent, en entier ou par endroits ; le déploiement le dit si un repère manque |
| ntfy | Le chemin `/config.js`, les classes `Mui…`, le tracé de ses icônes | Ses couleurs ou ses icônes d'origine reviennent, en entier ou par endroits |
| oauth2-proxy | Les champs du modèle `error.html` | La connexion unique ne démarre plus : relancer le conteneur et lire son journal avant de livrer la version |
| VSCodium, Mermaid, MkDocs | Presque rien : ce sont leurs réglages publics. Cinq icônes de MkDocs tiennent à la page de Material | Ces icônes d'origine reviennent |
