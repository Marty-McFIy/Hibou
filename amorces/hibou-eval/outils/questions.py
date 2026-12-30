#!/usr/bin/env python3
"""Questions de l’équipe (1.0.0, #39) : lecture, contrôle et notation. Bibliothèque standard uniquement.

Un fichier Markdown par question, dans equipe/doc/ ou equipe/dev/ selon le serveur évalué. Format : equipe/README.md.
Sans argument (CI du dépôt) : contrôle toutes les questions ; code 1 s’il y a un défaut.
"""
import hashlib, pathlib, re, sys, tarfile, unicodedata

TAILLE_MAX, NOMBRE_MAX = 40_000, 50   # par question, par serveur : l’évaluation tient dans la nuit
CHEMIN = re.compile(r"(?:.*/)?equipe/(doc|dev)/([^/]+)\.md")
# Une question vient d’un échange réel : ce qui désigne une personne ou une machine n’a rien à faire dans le dépôt.
PERSONNEL = [
    ("adresse électronique", re.compile(r"[\w.+-]+@(?!ex[ae]mple\.)[\w-]+(?:\.[\w-]+)+")),
    ("numéro de téléphone", re.compile(r"(?<![\w.])(?:\+33 ?|0033 ?|0)[1-9](?:[ .-]?\d{2}){4}(?![\w])")),
    ("adresse IP", re.compile(r"(?<![\w.])(?!(?:192\.0\.2|198\.51\.100|203\.0\.113|127\.0\.0|0\.0\.0|255\.255\.\d+)\.)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\w]|\.\d)")),
]


def normaliser(t):
    """Accents, casse, apostrophes, espaces et mise en forme Markdown ne comptent pas."""
    t = unicodedata.normalize("NFKD", t.replace("’", "'").replace("‑", "-")).lower()
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.sub(r"[*_`]", "", t).split())


def lire(texte):
    """Markdown → (question, défauts). question : {titre, question, documents, attendus: [[variante, …], …]}."""
    parties = re.split(r"^##[ \t]+(Question|Documents|Attendus)[ \t]*$", re.sub(r"<!--.*?-->", "", texte, flags=re.S), flags=re.M)
    titre = re.search(r"^#[ \t]+(.+)$", parties[0], re.M)
    s = {n: c.strip() for n, c in zip(parties[1::2], parties[2::2])}
    attendus = [[v.strip() for v in l.split("|") if normaliser(v)] for l in re.findall(r"^[-*][ \t]+(.+)$", s.get("Attendus", ""), re.M)]
    q = {"titre": titre.group(1).strip() if titre else "", "question": s.get("Question", ""), "documents": s.get("Documents", ""),
         "attendus": [a for a in attendus if a]}
    defauts = [d for d, absent in (("titre « # » absent", not titre), ("section « ## Question » absente ou vide", not q["question"]),
                                   ("section « ## Attendus » sans élément « - »", not q["attendus"]), ("plus de 40 ko", len(texte.encode()) > TAILLE_MAX)) if absent]
    # Un attendu déjà présent dans la question ne mesure rien : le modèle n’a qu’à la répéter.
    defauts += [f"attendu déjà dans la question : {a[0]}" for a in q["attendus"] if present(a, q["question"])]
    defauts += [f"{nom} : à remplacer par un exemple" for nom, motif in PERSONNEL if motif.search(texte)]
    return q, defauts


def present(variantes, texte):
    texte = normaliser(texte)
    return any(re.search(rf"(?<!\w){re.escape(normaliser(v))}(?!\w)", texte) for v in variantes)


def noter(q, reponse):
    manquants = [a[0] for a in q["attendus"] if not present(a, reponse)]
    return 1 - len(manquants) / len(q["attendus"]), ", ".join(manquants)


def fichiers(source):
    """(serveur, nom, texte) des questions d’un dossier de dépôt ou d’une archive « git archive ». Les liens ne sont jamais suivis."""
    source = pathlib.Path(source)
    if source.is_dir():
        for serveur in ("doc", "dev"):
            d = source / "equipe" / serveur
            for p in sorted(d.glob("*.md")) if d.is_dir() and not d.is_symlink() else []:
                if p.is_file() and not p.is_symlink():
                    with p.open("rb") as f:
                        yield serveur, p.stem, f.read(TAILLE_MAX + 1).decode("utf-8", "replace")
        return
    with tarfile.open(source) as t:
        for m in sorted(t.getmembers(), key=lambda m: m.name):
            c = CHEMIN.fullmatch(m.name)
            if c and m.isfile():
                yield c.group(1), c.group(2), t.extractfile(m).read(TAILLE_MAX + 1).decode("utf-8", "replace")


def charger(source, serveur):
    """Questions valables d’un serveur : ([(nom, question)], [avertissement], empreinte du jeu)."""
    bonnes, avis, empreinte = [], [], hashlib.sha256()
    for s, nom, texte in fichiers(source):
        if s != serveur:
            continue
        q, defauts = lire(texte)
        if defauts:
            avis.append(f"{nom} : {' ; '.join(defauts)}")
        elif len(bonnes) == NOMBRE_MAX:
            avis.append(f"{nom} : au-delà de {NOMBRE_MAX} questions, laissée de côté")
        else:
            bonnes.append((nom, q)); empreinte.update(f"{nom}\0{texte}\0".encode())
    return bonnes, avis, empreinte.hexdigest()[:16] if bonnes else ""


if __name__ == "__main__":
    racine, mauvaises = pathlib.Path(__file__).resolve().parent.parent, 0
    for serveur in ("doc", "dev"):
        bonnes, avis, _ = charger(racine, serveur)
        print(f"{serveur} : {len(bonnes)} question(s) valable(s)")
        for a in avis:
            print(f"  À corriger, equipe/{serveur}/{a}")
        mauvaises += len(avis)
    sys.exit(1 if mauvaises else 0)
