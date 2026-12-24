# hibou-docs

Documentation produite avec Hibou. Chaque document part d’un template de `templates/` et porte dans son en-tête le champ `modele`.

À chaque pull request, le runner vérifie le style Markdown, la présence des sections du template et la validité des schémas Mermaid. À la fusion dans `main`, le site est publié sur `docs.hibou.lan`.

Un template modifié ici sert dans le chat dès la fusion. Un nouveau type de document s’ajoute dans le paquet Hibou (`amorces/generer-amorces.py`), pas seulement dans `templates/`.
