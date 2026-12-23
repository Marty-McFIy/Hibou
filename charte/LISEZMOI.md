Hibou est une IA locale et hors ligne pour le traitement de texte et le code (OpenCode). Elle tourne sur les serveurs de l'équipe, dans un réseau isolé, n'envoie rien et ne parle que quand on lui demande. La marque dit la même chose : **une nuit calme, deux yeux d'ambre ouverts.**

## Promesse et ton

- Trois piliers, toujours dans cet ordre : **Local** (tes modèles tournent sur les serveurs de l'équipe), **Isolé** (aucune connexion sortante requise), **Discret** (il veille, il ne bavarde pas).
- Signature : « Tes données restent chez toi. Tes IA aussi. »
- Ton : calme, précis, discret. Tutoiement dans l'interface, phrases courtes, aucun jargon inutile. Hibou dit ce qu'il a fait (« J'ai relu ton chapitre »), jamais ce qu'il ressent.
- Pas de point d'exclamation, pas d'émoji, pas de superlatif. Majuscule initiale seule dans les titres et boutons.
- « hors ligne » est un état normal, jamais une erreur. Un message d'erreur dit quoi faire : « Port réservé. Choisis-en un au-dessus de 1024. »
- Nom : toujours « Hibou », jamais « HIBOU » ni « hibou » dans un texte (la commande `hibou` reste en minuscules).

## Épure

Un écran Hibou se lit avant de se regarder. Quand tu hésites, retire.

- **Une surface plutôt que des boîtes.** Les sections se posent sur `fond`, séparées par de l'espace (`espace-7` ou `espace-8`) et un titre. Une seule carte par écran : ce qui demande une action.
- **Des lignes plutôt que des cadres.** Listes et tableaux n'ont qu'un `filet` entre deux lignes.
- **Une action principale par écran.** Les autres sont discrètes : du texte, sans bord.
- **Un état est un point et un mot.** Ni pastille, ni fond coloré.
- **Une phrase avant un chiffre.** « Trois points demandent ton attention. Le reste va bien. »
- **Une icône seulement si elle dit plus que le mot.** Un seul symbole du hibou par écran.

## Couleurs

Cinq couleurs de marque, réparties **55 / 25 / 12 / 6 / 2** sur un support de marque : `nuit`, `brume`, `ardoise`, `ambre`, `pierre`. Deux thèmes : **Nuit** (par défaut) et **Brume** (clair), montrés et vérifiés à égalité. Une interface utilise les jetons sémantiques, pas les couleurs de marque.

- Fond : `fond`. Relief croissant : `fond-creux` → `surface` → `surface-haute`.
- Texte : `texte`, `texte-doux`.
- Action principale : `accent` avec `sur-accent` (jamais de blanc sur l'ambre), tranche `accent-fonce`.
- États : `succes`, `danger`, toujours avec un mot ou une icône. Fonds doux pour les suggestions : `succes-doux`, `danger-doux`, `accent-doux`.
- Bords de contrôles : `filet-fort` (≥ 3:1). `filet` est décoratif.
- Un bloc de code prend `fond-creux` : clair en Brume, sombre en Nuit. Seul le terminal reste `nuit` dans les deux thèmes.

### L'ambre

Dans une interface, l'ambre se compte en usages, pas en surface. Il en a trois :

1. **L'action principale** : un seul bouton `hb-bouton--principal` par écran.
2. **Le focus** : `anneau-focus` (en Nuit), le bord de l'invite.
3. **L'état actif** : une tranche de 2 px en `accent-texte` sur l'onglet ou la conversation ouverte, une bascule ou une case activée.

- La navigation reste en `texte` : onglets, listes de conversations, menus, fil d'Ariane, noms de fichiers.
- Un lien dans une phrase reste en `accent-texte`, toujours souligné.
- L'ambre n'est jamais un avertissement ni une série de graphique.

### Graphiques et seuils

- Séries, dans l'ordre : `serie-1` bleu, `serie-2` mauve, `serie-3` mousse, puis `texte`. Au-delà, regrouper dans « Autres ». La couleur suit la chose : dev et Hibou · Code en `serie-1`, doc et le chat en `serie-2`, l'éditeur en `serie-3`.
- Seuils : normal en `succes` plein, **à surveiller** en `danger` hachuré, **critique** en `danger` plein. Toujours avec l'icône et le mot ; la texture suffit sans la couleur.
- Ces couleurs se distinguent pour une vision deutéranope, protanope ou tritanope. Une nouvelle couleur de série passe le même contrôle dans les deux thèmes.

## Relief

Le relief de Hibou vient d'une seule lumière, **par le haut** : un reflet clair sur l'arête supérieure, une ombre portée dessous.

Il va à ce qui se presse ou flotte. Le reste est à plat : cartes, bandeaux, blocs de code, terminal.

- `creux` : enfoncé (champs, cases, rails, bouton pressé), sur `fond-creux`.
- `relief-1` : posé (boutons neutres, invite, carte haute). `relief-2` : soulevé (survol). `relief-3` : flottant (menus, panneau, confirmation, notification, icône d'application).
- `relief-accent` : le bouton principal, avec sa tranche de 2 px.
- `lueur` : le bord d'ambre de l'invite quand Hibou écoute, 1 px, sans halo.
- Une interaction traverse les niveaux : repos `relief-1` → survol `relief-2` (+1 px) → clic `creux` (−2 px).
- Le symbole reste plat ; seul son support (tuile d'application, ombre portée `hb-logo--relief`) prend du relief.

## Typographie

- Titres : **Fraunces 500** (`t-affiche` 132, `t-titre` 52, `t-sous-titre` 28, `t-intertitre` 22). Le 600 reste au logotype.
- Un `t-titre` par écran, puis des `t-intertitre` ; pas d'autre niveau dans une interface.
- Texte : **Inter 400 / 600** (`t-corps` 18, `t-corps-petit` 16, `t-legende` 14, `t-action` 15).
- Code : **JetBrains Mono 500** (`t-code` 16, `t-etiquette` 13 en capitales espacées).
- Les fichiers de police sont dans `fonts/` et fonctionnent hors ligne. Ne jamais charger de police depuis le réseau dans le produit.

## Mouvement

Hibou bouge peu et sans bruit. Chaque mouvement a une raison.

- Courbes : `courbe-sortie` par défaut, `courbe-entree` pour ce qui part, `courbe-ressort` pour ce qu'on touche, `courbe-veille` pour les boucles lentes.
- Durées : `duree-instant` 90, `duree-rapide` 160, `duree-posee` 280, `duree-lente` 480, `duree-veille` 4200 ms.
- Le symbole a six états (`veille`, `ecoute`, `reflexion`, `ecriture`, `erreur`, `endormi`) : voir la carte Etats du hibou. Un seul hibou animé par écran.
- Le texte généré apparaît mot à mot (`hb-reponse__mot`), l'attente se montre par deux yeux qui clignent (`hb-attente`), jamais par une toupie.
- Tout s'arrête sous `prefers-reduced-motion`.

## Logo

- Symbole : tête vue de face, deux oreilles, deux yeux, un bec, dans un carré de 120. Fichiers dans `assets/Logos/`, version vivante avec `Hibou.Logo()`.
- Sur fond sombre : tête `brume`, bec `ardoise`. Sur fond clair : tête `nuit`, bec `ambre`. Les iris sont toujours `ambre`.
- Zone de protection : un diamètre d'œil (un quart de la largeur). Taille minimale : 24 px, en dessous `hibou-favicon.svg` (les yeux seuls).
- À éviter : étirer ou incliner le logo, colorier la tête en ambre, ajouter ombre ou dégradé sur la silhouette, poser l'ambre en texte sur fond clair.

## Iconographie

- Jeu maison de 40 icônes au trait (grille 24, trait 1,75, bouts ronds), dans `assets/Icones/` et en classes `hb-icone hb-icone--<nom>` qui prennent la couleur du texte.
- Tailles 16 / 20 / 24 / 32. Toujours accompagnées d'un libellé, ou d'un `aria-label` sur le bouton. Une icône garde un seul sens : `personnes` pour les comptes, `message` pour une conversation ; `serveur` pour une machine de l'équipe, `disque` pour un stockage ; `maintenance` pour une intervention, `alerte` pour un échec.
- Pas d'émoji, pas d'icônes pleines, pas d'autre bibliothèque.

## Utiliser le système dans un projet

1. Charger `tokens.css`, puis `components/bundle.css`, puis (pour le logo vivant et les aides) `components/bundle.js` qui expose `window.Hibou`. Aucune dépendance, aucun appel réseau.
2. Poser `data-theme="nuit"` ou `data-theme="brume"` sur `<html>`.
3. Composer avec les classes `hb-` : `hb-barre`, `hb-onglets`, `hb-liste`, `hb-tableau`, `hb-jauge`, `hb-panneau`, `hb-confirmation`, `hb-notification`, `hb-bouton`, `hb-champ`, `hb-case`, `hb-invite`…
4. Prévoir chaque état : repos, survol, focus, désactivé, chargement, vide, erreur. Chaque composant montre les siens dans son aperçu.
5. Focus clavier : `anneau-focus` sur tout contrôle, plein, 2 px décollés de 2 px.
6. Pour un outil tiers (Open WebUI, Forgejo, Grafana, OpenCode, VSCodium, Mermaid, MkDocs), partir de la fiche `OUTILS.md` et des fichiers produits par `generer-themes.py`.
