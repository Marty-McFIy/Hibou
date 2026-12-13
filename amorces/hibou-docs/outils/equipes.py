#!/usr/bin/env python3
"""Pages réservées à une équipe (0.19.0, #58). Bibliothèque standard uniquement.

Une page est réservée par son en-tête (« equipe: rh » ou « equipes: rh, direction ») ou par un fichier « .equipe »
(une équipe Forgejo par ligne) dans son dossier ou un dossier parent. Les propriétaires (owners) lisent tout.

    python3 outils/equipes.py config        écrit mkdocs-equipes.yml : pages réservées hors du menu du site
    python3 outils/equipes.py carte ../site écrit ../site/.equipes.json : adresses du site → équipes (lu par Caddy)
    python3 outils/equipes.py retirer docs  supprime les pages réservées d'une copie (partage réseau, copie hors ligne)
"""
import json, os, pathlib, re, sys


def en_tete(texte):
    """Équipes déclarées dans l'en-tête YAML d'une page. Fonction pure."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", texte, re.S)
    if not m:
        return []
    e = re.search(r"^equipes?:\s*(.+)$", m.group(1), re.M)
    if not e:
        return []
    v = e.group(1).strip().strip("[]")
    return sorted({x.strip().strip("\"'") for x in v.split(",") if x.strip().strip("\"'")})


def fichier_equipe(dossier):
    """Équipes d'un fichier .equipe (une par ligne, # = commentaire)."""
    f = pathlib.Path(dossier) / ".equipe"
    if not f.is_file():
        return []
    return sorted({l.split("#", 1)[0].strip() for l in f.read_text(encoding="utf-8").splitlines() if l.split("#", 1)[0].strip()})


def equipes(docs):
    """{chemin relatif d'une page .md : [équipes]} pour les pages réservées ; dossiers réservés : {« dossier/ » : [équipes]}.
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
    return pages, dossiers


def adresse(rel):
    """procedures/x.md → /procedures/x/ (adresses en dossiers de mkdocs). Fonction pure."""
    r = rel[:-3]
    r = "" if r == "index" else r[:-5] if r.endswith("/index") else r + "/"
    return "/" + r


def carte(pages, dossiers):
    """Préfixes d'adresses du site → équipes, du plus précis au plus large. Fonction pure."""
    c = {adresse(r): e for r, e in pages.items()}
    for d, e in dossiers.items():
        c.setdefault("/" + d, e)   # images et fichiers du dossier aussi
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
        p2, _ = equipes(cible)
        for r in p2:
            os.remove(pathlib.Path(cible, r))
        print(f"{len(p2)} page(s) réservée(s) retirée(s) de {cible}.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2] if len(sys.argv) > 2 else "")
