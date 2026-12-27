#!/usr/bin/env python3
"""Pages réservées à une équipe (0.19.0, #58). Bibliothèque standard uniquement.

Une page est réservée par son en-tête (« equipe: rh » ou « equipes: rh, direction ») ou par un fichier « .equipe »
(une équipe Forgejo par ligne) dans son dossier ou un dossier parent. Les propriétaires (owners) lisent tout.
Elle s'écrit dans le dépôt de l'équipe, hibou-equipes/<équipe> (N844) : à la publication, « reserve.json » dit lesquelles en viennent.

    python3 outils/equipes.py config        écrit mkdocs-equipes.yml : pages réservées hors du menu du site
    python3 outils/equipes.py carte ../site écrit ../site/.equipes.json : adresses du site → équipes (lu par Caddy)
    python3 outils/equipes.py retirer docs  supprime les pages réservées d'une copie (partage réseau, copie hors ligne)
"""
import json, os, pathlib, re, shutil, sys

LISTE = "reserve.json"   # à côté de docs/ : {chemin : [équipes]}, écrit par forge à la publication


def en_tete(texte):
    """Équipes déclarées dans l'en-tête YAML d'une page, sur une ligne ou en liste. Fonction pure.
    Mêmes règles que le crochet de hibou-docs (crochet_reserve, dans hibou) : ce que l'un voit réservé, l'autre aussi."""
    lignes = texte.removeprefix("\ufeff").replace("\r", "\n").split("\n")
    if lignes[0].rstrip(" \t") != "---":
        return []
    e, dedans = set(), False
    for l in lignes[1:]:
        if re.fullmatch(r"(---|\.\.\.)[ \t]*", l):
            break
        m = re.match(r"[\"']?equipes?[\"']?[ \t]*:(.*)", l)
        if m:
            dedans, l = True, m.group(1)
        elif l and l[0] not in " \t-#":   # clé suivante
            dedans = False
        if dedans:
            l = re.sub(r"^[ \t]*-[ \t]+", "", re.sub(r"(^|[ \t])#.*", "", l))
            e |= {x.strip(" \t\"'") for x in re.split(r"[][,]", l)}
    return sorted(x for x in e if x.strip("-"))


def lignes_equipe(texte):
    """Équipes d'un fichier .equipe (une par ligne, # = commentaire). Fonction pure."""
    return sorted({l.split("#", 1)[0].strip() for l in texte.splitlines() if l.split("#", 1)[0].strip()})


def fichier_equipe(dossier):
    f = pathlib.Path(dossier) / ".equipe"
    return lignes_equipe(f.read_text(encoding="utf-8")) if f.is_file() else []


def equipes(docs):
    """{chemin relatif d'une page .md : [équipes]} pour les pages réservées ; dossiers et fichiers réservés : {« dossier/ » : [équipes]}.
    L'en-tête de la page l'emporte sur le dossier ; le dossier le plus proche l'emporte sur ses parents."""
    docs = pathlib.Path(docs)
    pages, dossiers = {}, {}
    for d in sorted([docs] + [p for p in docs.rglob("*") if p.is_dir()]):
        e = fichier_equipe(d)
        if e and d != docs:
            dossiers[d.relative_to(docs).as_posix() + "/"] = e
    for p in sorted(docs.rglob("*.md")):
        rel = p.relative_to(docs).as_posix()
        e = en_tete(p.read_text(encoding="utf-8"))
        if not e:
            for d in sorted(dossiers, key=len, reverse=True):
                if rel.startswith(d):
                    e = dossiers[d]
                    break
        if not e and fichier_equipe(docs):
            e = fichier_equipe(docs)
        if e:
            pages[rel] = e
    liste = docs.parent / LISTE
    for rel, e in (json.loads(liste.read_text(encoding="utf-8")) if liste.is_file() else {}).items():
        if (docs / rel).is_file():
            (pages if rel.endswith(".md") else dossiers)[rel] = e
    for rel, e in pages.items():   # schémas rendus à côté de la page : x.md → x-1.svg
        nom = pathlib.PurePosixPath(rel).stem
        for s in (docs / rel).parent.glob("*.svg"):
            if re.fullmatch(re.escape(nom) + r"-\d+\.svg", s.name):
                dossiers.setdefault(s.relative_to(docs).as_posix(), e)
    return pages, dossiers


def adresse(rel):
    """procedures/x.md → /procedures/x/ (adresses en dossiers de mkdocs). Fonction pure."""
    r = re.sub(r"(^|/)(index|README)$", r"\1", rel[:-3])
    return "/" + r + ("" if not r or r.endswith("/") else "/")


def carte(pages, dossiers):
    """Préfixes d'adresses du site → équipes, du plus précis au plus large. Fonction pure."""
    c = {adresse(r): e for r, e in pages.items()}
    for d, e in dossiers.items():
        c.setdefault("/" + d, e)   # images et fichiers aussi
    return dict(sorted(c.items(), key=lambda x: -len(x[0])))


def main(action, cible):
    docs = "docs"
    pages, dossiers = equipes(docs)
    if action == "config":
        motifs = "".join(f"  /{r}\n" for r in pages)
        with open("mkdocs-equipes.yml", "w", encoding="utf-8") as f:
            f.write("INHERIT: mkdocs.yml\n" + (f"not_in_nav: |\n{motifs}" if motifs else ""))
        print(f"{len(pages)} page(s) réservée(s), hors du menu du site.")
    elif action == "carte":
        pathlib.Path(cible, ".equipes.json").write_text(json.dumps(carte(pages, dossiers), ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Carte des pages réservées : {len(pages)} page(s), {len(dossiers)} dossier(s).")
    elif action == "retirer":
        p2, d2 = equipes(cible)
        for r in [*p2, *d2]:
            f = pathlib.Path(cible, r)
            shutil.rmtree(f) if f.is_dir() else f.unlink(missing_ok=True)
        print(f"{len(p2)} page(s) réservée(s) retirée(s) de {cible}.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2] if len(sys.argv) > 2 else "")
