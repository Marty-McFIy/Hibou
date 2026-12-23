# Tableau

Données à comparer ligne à ligne : en-têtes légers en `texte-doux`, un `filet` par ligne, ni cadre ni colonnes tracées. Le consommateur fournit `div.hb-tableau__cadre` > `table.hb-tableau`, avec des `th scope="col"`. Le cadre défile en largeur sur téléphone.

- Ligne qui s'ouvre : un seul `button.hb-tableau__ouvrir` dans la première cellule ; il s'étend à toute la ligne. Survol : son texte se souligne. Focus : contour `anneau` autour de la ligne.
- Chargement : `aria-busy="true"` sur le tableau, une ligne de `hb-squelette` par ligne attendue.
- Vide et erreur : `hb-vide` sous les en-têtes, comme dans une Liste.
- Un état s'écrit avec `hb-etat`, un nombre se cale à droite.
