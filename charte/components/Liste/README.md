# Liste

Lignes séparées par un `filet`, sans cadre autour. Chaque ligne a un titre, un détail en `texte-doux` et, à droite, un état ou une action. Le consommateur fournit `ul.hb-liste` > `li.hb-liste__ligne` > `.hb-liste__corps` (`.hb-liste__titre`, `.hb-liste__detail`).

- Une icône seulement si elle dit quelque chose de plus que le titre. En erreur : `hb-liste__ligne--erreur`, l'icône passe en `danger`.
- Ligne qui s'ouvre : `hb-liste__ligne--lien` sur le `<a>` ou le `<button>`. Survol : titre souligné. Focus : `anneau-focus`.
- Chargement : `aria-busy="true"` sur la liste, des `hb-squelette` à la place des textes.
- Vide : `<p class="hb-vide">` dit ce qui se passe, « Rien à valider », sans illustration.
- Erreur : `hb-vide hb-vide--erreur` dit quoi faire et propose de réessayer.
