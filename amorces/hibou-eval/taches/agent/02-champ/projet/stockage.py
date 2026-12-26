"""Articles enregistrés en JSON."""
import json

from article import Article


def enregistrer(articles, chemin):
    donnees = [{"code": a.code, "nom": a.nom, "quantite": a.quantite, "emplacement": a.emplacement} for a in articles]
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump({"version": 1, "articles": donnees}, f, ensure_ascii=False)


def charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        donnees = json.load(f)["articles"]
    return [Article(d["code"], d["nom"], d["quantite"], d["emplacement"]) for d in donnees]
