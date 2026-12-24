# Bouton

`<button class="hb-bouton">` : un bouton en relief. Il se soulève au survol (`relief-2`), s'enfonce au clic (`creux`) et montre `anneau-focus` au clavier.

- `--principal` : ambre, tranche `accent-fonce`. Une seule fois par écran, pour l'action pour laquelle il existe.
- défaut : neutre, `surface-haute` bordée de `filet-fort`.
- `--discret` : texte `texte`, ni bord ni relief, `surface-haute` au survol. Annuler, Voir, actions secondaires. Jamais en ambre.
- `--danger` : texte et bord `danger`. Ce qui retire ou supprime, toujours suivi d'une Confirmation.
- `--rond` (icône seule, `aria-label` obligatoire), `--petit` (32 px), `--grand` (48 px, le libellé peut passer à la ligne).
- Désactivé : `disabled`. En cours : `aria-busy="true"`, et le libellé dit « En cours… ».
- Libellé : verbe à l'infinitif, majuscule initiale seule, sans point : « Lancer le modèle ».
