# Code

Bloc de code dans une page ou une réponse : `fond-creux` du thème en cours, donc clair en Brume. Le Terminal, lui, reste `nuit` dans les deux thèmes. Le consommateur fournit `.hb-code` > `.hb-code__tete` (langage, bouton Copier) et un `pre`.

- Une seule ligne à copier : `hb-code hb-code--ligne` > `code` et un bouton Copier.
- Dans une phrase : `<code class="hb-code">`, sur `surface`, sans bord.
- Copie : le bouton dit « Copié » deux secondes, sans changer de couleur.
- Un `pre` qui défile prend `tabindex="0"` pour être atteint au clavier.
