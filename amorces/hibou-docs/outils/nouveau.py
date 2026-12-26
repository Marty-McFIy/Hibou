#!/usr/bin/env python3
"""« Pour commencer » : la page à lire quand on arrive dans l'équipe (N836). Bibliothèque standard uniquement.

Une page dont l'en-tête porte « nouveaux: 1 » est à lire d'abord, « nouveaux: 2 » ensuite, et ainsi de suite. Sans aucune page
choisie, les procédures de l'équipe la remplacent. Les pages réservées à une équipe n'y figurent pas : tout le monde lit celle-ci.

    python3 outils/nouveau.py docs   écrit docs/nouveau.md (rien si le dépôt a déjà la sienne)
"""
import os, pathlib, re, sys, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import equipes as eq
import procedures as pr

MAXIMUM = 12   # une première semaine, pas toute la documentation
CHARTE = "conformite/charte-ia.md"
DEMANDES = ("Je viens d’arriver dans l’équipe. D’après la documentation, que dois-je connaître en premier ?",
            "Quels sont les principaux services de l’équipe, et à quoi sert chacun ? Cite les pages de la documentation.",
            "Quelles procédures vais-je utiliser le plus souvent, et dans quel cas ?")


def lien(rel, titre):
    """Lien Markdown vers une page ; les crochets d'un titre ne le coupent pas. Fonction pure."""
    titre = re.sub(r"([][])", r"\\\1", titre)
    return f"[{titre}]({urllib.parse.quote(rel)})"


def page(docs, domaine):
    """Texte de la page « Pour commencer »."""
    docs = pathlib.Path(docs)
    reservees, _ = eq.equipes(docs)
    choisies, procedures = [], []
    for p in sorted(docs.rglob("*.md")):
        rel = p.relative_to(docs).as_posix()
        if rel in reservees or rel == CHARTE:
            continue
        champs, corps = pr.en_tete(p.read_text(encoding="utf-8"))
        h1 = re.search(r"^# +(.+?) *#*$", corps, re.M)
        ligne = "- " + lien(rel, champs.get("titre") or (h1.group(1) if h1 else p.stem))
        if champs.get("description"):
            ligne += " : " + champs["description"]
        if champs.get("nouveaux", "").isdigit():
            choisies.append((int(champs["nouveaux"]), rel, ligne))
        elif champs.get("modele") == "procedure":
            procedures.append(ligne)
    t = ["# Pour commencer", "", "Tu arrives dans l’équipe : voici de quoi trouver tes repères la première semaine.", "",
         "## Tes outils", "",
         f"- [Le chat](https://chat.{domaine}/) : pose une question sur la documentation, résume un fichier, rédige une page.",
         f"- [La forge](https://forge.{domaine}/) : les dépôts et les tickets auxquels tu as accès.",
         f"- [La documentation](https://docs.{domaine}/) : les pages relues par l’équipe.",
         f"- [La page d’accueil](https://accueil.{domaine}/) : tous les outils, tes tickets et tes relectures.", ""]
    if choisies:
        t += ["## À lire d’abord", ""] + [l for _, _, l in sorted(choisies)[:MAXIMUM]] + [""]
    elif procedures:
        t += ["## Les procédures de l’équipe", ""] + procedures[:MAXIMUM] + [""]
    if (docs / CHARTE).is_file() and CHARTE not in reservees:
        t += ["## Les règles d’usage", "", f"- {lien(CHARTE, 'Charte d’usage de l’IA')} : ce que tu peux demander à Hibou, et ce que tu relis toujours.", ""]
    t += ["## Demande à Hibou", "", "Chaque lien écrit la question dans le chat. Relis-la, puis envoie-la.", ""]
    t += [f"- [{q}](https://chat.{domaine}/?q={urllib.parse.quote(q)})" for q in DEMANDES]
    return "\n".join(t) + "\n"


if __name__ == "__main__":
    cible = pathlib.Path(sys.argv[1], "nouveau.md")
    if cible.exists():
        print("Pour commencer : page écrite par l’équipe, gardée.")
    else:
        site = re.search(r"^site_url:\s*https?://docs\.([^/\s]+)", pathlib.Path("mkdocs.yml").read_text(encoding="utf-8"), re.M)
        cible.write_text(page(sys.argv[1], site.group(1) if site else "hibou.lan"), encoding="utf-8")
        print("Pour commencer : page écrite.")
