import json
import os
import tempfile

from article import Article
from echange import exporter, importer
from recherche import chercher
from stockage import charger, enregistrer

d = tempfile.mkdtemp()
a = [Article("A1", "Vis", 3, "R2", fournisseur="Durand"), Article("A2", "Écrou")]
assert a[1].fournisseur == "" and "Fournisseur : Durand" in a[0].fiche() and "Fournisseur" not in a[1].fiche()
j, c = os.path.join(d, "a.json"), os.path.join(d, "a.csv")
enregistrer(a, j); assert charger(j) == a
exporter(a, c); assert importer(c) == a and open(c, encoding="utf-8").readline().strip() == "code;nom;quantite;emplacement;fournisseur"
json.dump({"version": 1, "articles": [{"code": "B", "nom": "Clou", "quantite": 1, "emplacement": ""}]}, open(j, "w"))
assert charger(j) == [Article("B", "Clou", 1)]
open(c, "w").write("code;nom;quantite;emplacement\nB;Clou;1;R1\n")
assert importer(c) == [Article("B", "Clou", 1, "R1")]
assert chercher(a, "durand") == [a[0]] and chercher(a, "écrou") == [a[1]]
