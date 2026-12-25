# Onglets

Navigation entre les vues d'un même espace, ou liste d'entrées dans une barre latérale avec `--colonne`. Du texte, et une tranche `accent-texte` de 2 px pour l'entrée active : c'est le seul ambre de la navigation. Le consommateur fournit `.hb-onglets` > `.hb-onglets__onglet` (bouton ou lien), avec une icône `hb-icone--sm` si elle aide.

- Actif : `aria-selected="true"` dans un `role="tablist"`, `aria-current="page"` sur un lien.
- Survol : le texte passe en `texte`. En colonne, l'entrée prend `surface-haute`.
- Focus : contour `anneau` de 2 px, à l'intérieur pour ne pas être coupé quand la barre défile.
- Désactivé : `disabled`. Préférer retirer un onglet que personne ne peut ouvrir.
- Un nombre à traiter : `<span class="hb-compte">1</span>`, neutre, caché quand il est vide.
- En colonne, un libellé long se coupe : l'entourer de `hb-onglets__libelle`.
