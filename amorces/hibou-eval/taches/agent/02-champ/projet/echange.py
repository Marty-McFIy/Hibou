"""Import et export CSV, séparateur point-virgule."""
import csv

from article import Article

COLONNES = ["code", "nom", "quantite", "emplacement"]


def exporter(articles, chemin):
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(COLONNES)
        for a in articles:
            w.writerow([getattr(a, c) for c in COLONNES])


def importer(chemin):
    with open(chemin, encoding="utf-8", newline="") as f:
        lignes = csv.reader(f, delimiter=";")
        next(lignes)
        return [Article(code, nom, int(quantite), emplacement) for code, nom, quantite, emplacement in lignes]
