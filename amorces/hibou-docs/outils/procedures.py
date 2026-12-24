#!/usr/bin/env python3
"""Procédures réutilisables (0.32.0, #78). Bibliothèque standard uniquement.

Une page au gabarit « procedure » dont l'en-tête porte « reutilisable: oui » devient un skill « procedure-<nom de la page> », à
lancer par « / » dans le chat et dans Hibou · Code. Elle est relue comme toute page : rien n'est écrit ailleurs que dans hibou-docs.

    python3 outils/procedures.py docs /procedures   écrit un dossier par procédure pour Hibou · Code (pages réservées exclues)
"""
import json, os, pathlib, re, shutil, sys, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import equipes as eq

PREFIXE = "procedure-"   # aussi le motif autorisé dans opencode.json : les autres skills (dépôt cloné) ne sont pas proposés à l'agent
CONSIGNE = ("Procédure relue par l’équipe. Suis ses étapes dans l’ordre, avec ses commandes exactes, sans en ajouter ni en sauter. "
            "Adapte seulement les noms et les valeurs donnés par la personne ; s’il en manque un, demande-le. "
            "Avant une étape qui supprime, arrête ou remplace quelque chose, demande son accord. "
            "Finis par la vérification ; si une étape échoue, arrête-toi et propose le retour arrière.")


def en_tete(texte):
    """(champs simples de l'en-tête YAML, corps de la page). Fonction pure."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", texte, re.S)
    if not m:
        return {}, texte
    champs = re.findall(r"^(\w+):[ \t]*(.*?)[ \t]*$", m.group(1), re.M)
    return {c: v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'" else v for c, v in champs}, texte[m.end():]


def identifiant(rel):
    """procedures/Remplacer un disque.md → procedure-remplacer-un-disque (64 caractères au plus, règle des skills). Fonction pure."""
    t = unicodedata.normalize("NFKD", pathlib.PurePosixPath(rel).stem.replace("’", "-")).encode("ascii", "ignore").decode().lower()
    return (PREFIXE + re.sub(r"[^a-z0-9]+", "-", t).strip("-"))[:64].strip("-")


def procedures(docs):
    """([{id, titre, description, contenu, page, equipes}], [erreurs]) des pages réutilisables."""
    docs = pathlib.Path(docs)
    reservees, _ = eq.equipes(docs)
    liste, erreurs, vues = [], [], {}
    for p in sorted(docs.rglob("*.md")):
        rel = p.relative_to(docs).as_posix()
        champs, corps = en_tete(p.read_text(encoding="utf-8"))
        if champs.get("reutilisable", "").lower() not in ("oui", "true"):
            continue
        i = identifiant(rel)
        titre = champs.get("titre") or pathlib.PurePosixPath(rel).stem
        double = vues.get(i) or vues.get(titre)
        if champs.get("modele") != "procedure":
            erreurs.append(f"{rel} : « reutilisable: oui » demande le gabarit « procedure ».")
        elif double:
            erreurs.append(f"{rel} : même nom de page ou même titre que {double}. Renomme l'une des deux.")
        else:
            vues[i] = vues[titre] = rel
            description = (champs.get("description") or titre)[:1024]
            contenu = (f"---\nname: {i}\ndescription: {json.dumps(description, ensure_ascii=False)}\n---\n\n{CONSIGNE}\n\n{corps.strip()}\n")
            liste.append({"id": i, "titre": titre, "description": description, "contenu": contenu, "page": rel,
                          "equipes": reservees.get(rel, [])})
    return liste, erreurs


def ecrire(docs, cible):
    """Un dossier <id>/SKILL.md par procédure lisible de tous ; celles qui n'existent plus sont retirées."""
    cible = pathlib.Path(cible)
    liste, erreurs = procedures(docs)
    gardees = {p["id"]: p["contenu"] for p in liste if not p["equipes"]}   # l'espace de code est commun : pas de page réservée
    for d in cible.glob(PREFIXE + "*"):
        if d.name not in gardees:
            shutil.rmtree(d)
    for i, contenu in gardees.items():
        (cible / i).mkdir(exist_ok=True)
        (cible / i / "SKILL.md").write_text(contenu, encoding="utf-8")
    for e in erreurs:
        print(e)
    print(f"{len(gardees)} procédure(s) réutilisable(s) pour Hibou · Code.")


if __name__ == "__main__":
    ecrire(sys.argv[1], sys.argv[2])
