# hibou-docs

Documentation produite avec Hibou. Chaque document part d’un template de `templates/` et porte dans son en-tête le champ `modele`.

À chaque pull request, le runner vérifie le style Markdown, la présence des sections du template et la validité des schémas Mermaid. À la fusion dans `main`, le site est publié sur `docs.hibou.lan`.

Une procédure relue peut se lancer d’un mot : ajoute `reutilisable: oui` à son en-tête (et, si tu veux, `description:`). Après la fusion, `/procedure-<nom de la page>` la joint à la question dans le chat et dans Hibou · Code.

Une personne qui arrive dans l’équipe lit la page « Pour commencer », faite à chaque publication. Choisis ce qu’elle y trouve avec `nouveaux: 1` dans l’en-tête d’une page, `nouveaux: 2` pour la suivante.

Une page réservée à une équipe ne s’écrit pas ici, mais dans le dépôt de cette équipe, `hibou-equipes/<équipe>`. Elle est publiée sur le même site, pour l’équipe seulement.

Un template modifié ici sert dans le chat dès la fusion. Un nouveau type de document s’ajoute dans le paquet Hibou (`amorces/generer-amorces.py`), pas seulement dans `templates/`.
