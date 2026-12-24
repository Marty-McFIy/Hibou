# Invite

Zone d'invite du chat et du traitement de texte, posée sur `surface-haute`. Quand elle a le focus, son bord passe en `accent-fonce` et gagne 1 px (`lueur`) : Hibou écoute, et le logo passe en `ecoute`. Le consommateur fournit `.hb-invite` > `textarea.hb-invite__texte` et ses boutons.

- `--bloc` : le texte au-dessus, les commandes dessous dans `.hb-invite__commandes`. C'est la forme du chat.
- Un seul bouton principal : Envoyer, qui devient Arrêter (`hb-icone--arreter`) pendant la génération. Les autres boutons sont discrets.
- Vide : l'invite dit quoi demander, et Envoyer est désactivé.
