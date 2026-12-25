# Barre

Barre d'en-tête d'un écran Hibou : le symbole, le nom de l'espace, ses onglets et, à droite, qui est connecté. Le consommateur fournit `header.hb-barre` > `a.hb-barre__nom` (symbole puis nom), `div.hb-onglets`, `span.hb-barre__fin`.

- Sur le fond de la page, avec un seul `filet` dessous. Pas de fond, pas d'ombre.
- Sous 1000 px, s'il y a un `hb-barre__fin`, les onglets passent sur une seconde ligne et défilent.
- Un seul symbole par écran : s'il est dans la barre, il n'est pas répété dans la page.
