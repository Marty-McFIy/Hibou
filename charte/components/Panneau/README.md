# Panneau

Fiche ou formulaire qui glisse depuis la droite sans quitter la liste. C'est un `<dialog class="hb-panneau">` ouvert avec `showModal()` : le navigateur garde le focus dedans, Échap ferme, et le voile `nuit` couvre la page. Le consommateur fournit `.hb-panneau__tete` (`h2.hb-panneau__titre` et un bouton rond Fermer) puis des `.hb-panneau__section`.

- 440 px, toute la largeur sur téléphone.
- Un seul bouton principal. L'action qui retire est en dernier, en `hb-bouton--danger`, et passe par une Confirmation.
- Chargement : `aria-busy="true"` et des `hb-squelette`. Erreur : `hb-vide--erreur` sous la tête, ou l'aide du champ fautif.
- À la fermeture, le focus revient sur ce qui l'a ouvert (le navigateur s'en charge).
