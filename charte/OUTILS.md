# Outils tiers

Les outils que Hibou assemble gardent leur interface. La charte leur donne les mêmes couleurs, les mêmes polices et la même retenue, là où ils l'acceptent. Cette fiche dit ce qui change, par quel fichier, et ce qu'on laisse.

`python3 charte/generer-themes.py` écrit ces fichiers depuis `tokens.json`, le script `hibou` les pose. Rien n'est chargé depuis Internet. Les chemins partent de `charte/`, sauf mention contraire.

| Outil | Ce que la charte change | Par quel fichier | Ce qu'on laisse |
| --- | --- | --- | --- |
| **Open WebUI** 0.13 | Couleurs, polices, conversation ouverte, invite, bouton d'envoi, blocs de code, schémas, bandeau, logos | `open-webui/custom.css`, `open-webui/static/` | Ses icônes, la coloration du code, la mention « (Open WebUI) » demandée par sa licence, les boutons vocaux pour les administrateurs |
| **Créations**, panneau du chat | Tout : jetons et composants `hb-` de la charte, dans un shadow DOM ; les schémas restent en Brume | `open-webui/hibou/creations.css` ; le panneau est `amorces/open-webui/creations.js` (à la racine du dépôt) | Le contenu d’une page écrite par Hibou |
| **Forgejo** 17 | Trois thèmes (Nuit, Brume, selon le poste) : toutes ses couleurs, la coloration du code, les polices, le logo de chaque thème ; avatars de l'organisation et des comptes de Hibou | `forgejo/public/assets/`, `avatars_hibou` dans le script `hibou` | Ses icônes, la couleur de chaque langage, l'avatar de chaque personne. L'éditeur de fichiers garde ses couleurs, assombries sur Brume pour rester lisibles |
| **Grafana** 13.3 | Couleurs des tableaux, logo, thème par défaut | Jetons écrits `@serie-1`, `@danger`… dans le script `hibou` | Les couleurs et la police de l'interface : Grafana n'accepte que ses thèmes, `sapphiredusk` est le plus proche de Nuit. Pas de Brume, pas de hachures : le seuil « à surveiller » passe en `texte-doux` |
| **OpenCode**, page web 1.19 | Couleurs, coloration du code, bouton d'envoi, Nuit ou Brume selon le poste | `opencode/page-web.js` | Son logo, ses icônes, ses polices |
| **OpenCode**, terminal | Couleurs, coloration du code | `opencode/themes/hibou.json` | Brume : un terminal reste nuit |
| **VSCodium** 1.143 | Deux thèmes, « Hibou Nuit » et « Hibou Brume », choisis selon le poste | `vscodium/theme-hibou.vsix`, `vscodium/reglages.json` | Les icônes de fichiers, les 16 couleurs du terminal intégré, les réglages d'une personne qui a déjà les siens, les éditeurs JetBrains |
| **Mermaid** 11 | Schémas en image (exports, documentation), toujours en Brume puisque posés sur du papier | `mermaid/hibou.json` ; dans le chat, `open-webui/custom.css` | Une couleur écrite dans un schéma par son auteur |
| **ntfy** 2.38 (alertes) | Couleurs, polices, logo, Nuit ou Brume selon le poste ; aucun émoji dans les notifications de Hibou | `outils/ntfy.css` | Ses icônes, les flèches rouges de priorité |
| **Uptime Kuma** 2 (état des services) | Couleurs, polices, logo, relevés, Nuit ou Brume selon le poste ou le réglage de la personne ; l'ambre à une seule action par écran | `outils/uptime-kuma.css` | Son nom, ses icônes, la forme de ses boutons, les couleurs du graphique de temps de réponse |
| **oauth2-proxy** 7 (connexion unique) | Page de connexion refusée ou interrompue | `page_erreur` dans le script `hibou` | Le détail technique, en anglais, sous le message |
| **MkDocs** (Material 9) | Couleurs, polices, code, encadrés, logo, Nuit ou Brume selon le poste | `commun/hibou-jetons.css`, `amorces/hibou-docs/docs/assets/hibou-mkdocs.css` (à la racine du dépôt) | Ses icônes |

## Règles communes

- **Les mêmes usages de l'ambre** : l'action principale, le focus, l'état actif. Une liste de conversations ou de dépôts reste en `texte`.
- **Le code a la même coloration partout où on la choisit** (Forgejo, OpenCode, VSCodium, MkDocs) : mots-clés en `accent-texte`, chaînes en `succes`, nombres en `danger`, commentaires et ponctuation en `texte-doux`, le reste en `texte`.
- **Aucune valeur en dur dans le script `hibou`** : un tableau Grafana écrit `@serie-2`, remplacé par la valeur du jeton au déploiement. Un nom inconnu arrête le script.
- **Un outil sans thème, servi par Caddy** (ntfy, Uptime Kuma) charge notre feuille après la sienne : l'application n'est pas modifiée, et sans notre feuille elle reprend son apparence d'origine.
- **Un outil absent de cette liste** reçoit d'abord `commun/hibou-jetons.css` : les jetons, les polices et les deux thèmes suffisent à une page simple.

## À revérifier quand un outil change de version

| Outil | Ce qui peut bouger | Ce qui se passe alors |
| --- | --- | --- |
| Open WebUI | Les sélecteurs de `custom.css` | La zone touchée reprend les gris d'origine, déjà ramenés aux teintes de la charte |
| Open WebUI, panneau « Créations » | Le fichier `/static/loader.js`, l’API `/api/v1/chats/<id>`, les identifiants `message-…` des messages | Le bouton « Créations » n’apparaît plus, ou plus à jour ; le chat marche |
| Grafana | Le nom du fichier du logo, qui porte une empreinte (`grafana_icon.8da070fb.svg`) | Le logo de Grafana revient |
| OpenCode | Le nom du fichier du thème remplacé (`/assets/ayu-….js`) et la clé `opencode-theme-id` | Le thème « ayu » d'origine s'affiche, fond nuit à un point près |
| Forgejo | Les variables de ses thèmes et leurs deux gammes de gris (`--steel-…`, `--zinc-…`) | Une couleur ajoutée par Forgejo garde sa valeur d'origine |
| Uptime Kuma | Le nom de sa feuille principale (`/assets/index-….css`) et ses classes | Ses couleurs d'origine reviennent, en entier ou par endroits |
| ntfy | Le chemin `/config.js` et les classes `Mui…` | Ses couleurs d'origine reviennent, en entier ou par endroits |
| oauth2-proxy | Les champs du modèle `error.html` | La connexion unique ne démarre plus : relancer le conteneur et lire son journal avant de livrer la version |
| VSCodium, Mermaid, MkDocs | Rien de prévu : ce sont leurs réglages publics | |
