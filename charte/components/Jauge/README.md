# Jauge

Part d'une capacité : mémoire d'une carte, espace disque. Le seuil se lit de trois façons, jamais par la couleur seule : la texture, une icône et le mot. Le consommateur fournit `.hb-jauge` > `.hb-jauge__tete` (nom, `.hb-jauge__valeur`) et `.hb-jauge__rail[role=meter]` > `.hb-jauge__part` avec sa largeur.

- Normal : partie pleine en `succes`.
- À surveiller : `data-etat="surveiller"`, hachures `danger` sur `danger-doux`, icône `alerte` et le mot. Par défaut à 80 %.
- Critique : `data-etat="critique"`, partie pleine en `danger`. Par défaut à 90 %.
- Chargement : un `hb-squelette` à la place du rail. Sans mesure : le rail vide et « pas de mesure ».
- L'ambre n'est jamais un seuil : il dit « agis ici », pas « attention ».
