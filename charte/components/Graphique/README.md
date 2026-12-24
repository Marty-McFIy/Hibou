# Graphique

Couleurs et marques des graphiques. `data-serie="1"`, `"2"` ou `"3"` sur une ligne, une légende ou un tracé pose `serie-1` (bleu), `serie-2` (mauve) ou `serie-3` (mousse) ; une quatrième série prend `texte`. Au-delà, regrouper dans « Autres ».

- La couleur suit la chose, jamais son rang : `serie-1` est Hibou · Code et dev, `serie-2` le chat et doc, `serie-3` l'éditeur, sur tous les écrans et dans Grafana.
- Barres : `.hb-barres` > `[data-serie]` > `.hb-barres__tete` et `.hb-barres__trait`. Courbe : `path.hb-courbe[data-serie]`, 2 px.
- Chaque série est nommée à côté de sa marque, ou dans `ul.hb-legende` dès deux séries. Le texte reste en `texte`.
- Les trois couleurs se distinguent pour une vision deutéranope, protanope ou tritanope, dans les deux thèmes. Elles ne servent qu'aux données : un seuil s'écrit avec la Jauge, un état avec `hb-etat`.
- Vide : `hb-vide`, « Aucune réponse sur 7 jours ». Chargement : des `hb-squelette`.
