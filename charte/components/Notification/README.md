# Notification

Le résultat d'une action, en bas à droite, une phrase. Elle flotte (`relief-3`) et ne prend jamais le focus. Le consommateur fournit `.hb-notifications` (une fois par page, `aria-live="polite"`) et y ajoute des `.hb-notification` > icône, `.hb-notification__texte`, bouton facultatif.

- Au-dessus d'un panneau ouvert : `popover="manual"` sur `.hb-notifications`, puis `hidePopover()` et `showPopover()` à chaque ajout.
- Neutre : icône `info`. Réussie : `--reussie`, icône `valider`. Erreur : `--erreur`, icône `alerte`.
- En cours : `hb-attente` à la place de l'icône.
- Neutre et réussie disparaissent après 5 secondes ; une erreur reste jusqu'à ce qu'on la ferme.
- Une seule action possible, en bouton discret : « Annuler », « Voir ».
