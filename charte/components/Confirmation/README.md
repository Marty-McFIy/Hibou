# Confirmation

Demande un accord avant une action qui coupe un service, touche une personne ou ne se défait pas. C'est un `<dialog class="hb-confirmation">` ouvert avec `showModal()`. Le consommateur fournit `h2.hb-confirmation__titre` (l'action, à l'infinitif), `.hb-confirmation__texte` (sa conséquence) et `.hb-confirmation__actions`.

- Le bouton répète le verbe du titre : « Mettre à jour », jamais « OK ». « Annuler » est un bouton discret.
- Action qui retire : `hb-bouton--danger` à la place du bouton principal, et le focus sur « Annuler ».
- Chargement : `aria-busy="true"` sur le bouton, qui dit « En cours… ». Erreur : `hb-vide--erreur` au-dessus des boutons, la fenêtre reste ouverte.
- Rien à confirmer pour ce qui se défait en un clic : prendre une Notification avec « Annuler ».
