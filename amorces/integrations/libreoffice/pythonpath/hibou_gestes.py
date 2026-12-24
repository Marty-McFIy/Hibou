"""Hibou agit (0.31.0) : contrôle de ce que le modèle propose pour Writer et Calc. Mêmes règles que panneau/gestes.js ; essais communs : essais-agir.json."""
import json, math, re

STYLES = {"titre": "Titre du document", "titre1": "Titre 1", "titre2": "Titre 2", "titre3": "Titre 3", "normal": "Texte normal", "citation": "Citation", "puces": "Liste à puces", "numeros": "Liste numérotée"}
EFFETS = {"gras": "Gras", "italique": "Italique", "souligne": "Souligné"}
DANGER = re.compile(r"\b(WEBSERVICE|SERVICEWEB|HYPERLINK|LIEN[._]HYPERTEXTE|IMAGE|DDE|RTD|CALL|REGISTER(\.ID)?|EXEC|FILTERXML|STOCKHISTORY|IMPORT\w*|CUBE\w*|MACRO)\s*\(|://|\\\\|\[[^\]]*\.\w+\]|'?file:|#\$", re.I)


def lire(t):
    try:
        p = json.loads(t[t.index("{"):t.rindex("}") + 1])
        return p if isinstance(p, dict) else None
    except ValueError:
        return None


def une(t):
    return re.sub(r"[\r\n\t\v]+", " ", t).strip()


REPERE = re.compile(r"\s*\[\d+\|(\w+)\]\s*")


def ranger(a):
    """Un petit modèle recopie parfois le repère « [4|titre1] », ou met plusieurs paragraphes dans un seul ajout : remis en ordre."""
    if not isinstance(a.get("texte"), str):
        return [a]
    if a.get("type") != "inserer":
        return [{**a, "texte": REPERE.sub("", a["texte"], count=1) if REPERE.match(a["texte"]) else a["texte"]}]
    r = []
    for t in filter(str.strip, a["texte"].split("\n")):
        m = REPERE.match(t)
        r.append({**a, "texte": t[m.end():] if m else t, "style": m[1] if m and m[1] in STYLES else a.get("style")})
    return r


def court(t, n=70):
    t = une(t)
    return t[:n] + "…" if len(t) > n else t


def actions(p):
    a = (p or {}).get("actions")
    return [x for x in a if isinstance(x, dict)] if isinstance(a, list) else []


def entier(n):
    return isinstance(n, int) and not isinstance(n, bool)


def document(plan, lignes):
    """lignes : [{n, style, texte}], à partir de 1. → (gestes, nombre de propositions écartées)"""
    gestes, pris, bons, refait, ecartes, toutes = [], set(), set(), set(), 0, [b for a in actions(plan) for b in ranger(a)]
    la = lambda n: entier(n) and 1 <= n <= len(lignes)
    ligne = lambda n: lignes[n - 1]
    liste = lambda n: isinstance(n, list) and bool(n) and all(map(la, n))
    plage = lambda a: la(a.get("de")) and la(a.get("a")) and a["de"] <= a["a"]
    texte = lambda t: isinstance(t, str) and bool(une(t))
    apres = lambda a: entier(a.get("apres")) and (a["apres"] == 0 or la(a["apres"]))
    libre = lambda n: la(n) and n not in pris
    nom = lambda s, d: isinstance(s, str) and s in d

    def tableau(t):
        return isinstance(t, list) and 0 < len(t) <= 60 and all(isinstance(r, list) and 0 < len(r) <= 12 and all(isinstance(c, str) for c in r) for r in t)

    def carre(t):   # rangée trop courte : complétée
        n = max(map(len, t))
        return [[une(c) for c in r] + [""] * (n - len(r)) for r in t]

    mots = lambda t: "\n".join(" | ".join(map(une, r)) for r in t)
    # D'abord ce qui fait disparaître un paragraphe : les autres actions sur ce paragraphe n'ont plus de sens.
    for i, a in enumerate(toutes):
        p = [a["n"]] if a.get("type") == "supprimer" and la(a.get("n")) else range(a["de"], a["a"] + 1) if a.get("type") == "tableau" and plage(a) and tableau(a.get("lignes")) else ()
        if p and not pris.intersection(p):
            bons.add(i)
            pris.update(p)
    ajouts = 0
    pose = {n: i for i, a in enumerate(toutes) if a.get("type") == "style" and liste(a.get("n")) and nom(a.get("style"), STYLES) for n in a["n"]}   # deux styles pour un paragraphe : le dernier compte
    for i, a in enumerate(toutes):
        t = a.get("type")
        if t in ("inserer", "inserer_tableau"):
            if ajouts and entier(a.get("apres")) and len(lignes) < a["apres"] <= len(lignes) + ajouts:   # le modèle a compté le paragraphe qu'il vient d'ajouter à la fin
                a = {**a, "apres": len(lignes)}
            ajouts += 1
        if t == "style" and liste(a.get("n")) and nom(a.get("style"), STYLES):
            n = [x for x in dict.fromkeys(a["n"]) if libre(x) and pose[x] == i and ligne(x)["style"] != a["style"] and ligne(x)["texte"].strip()]
            if n:
                gestes.append({"type": t, "n": n, "style": a["style"], "titre": STYLES[a["style"]], "apres": "\n".join(court(ligne(x)["texte"]) for x in n)})
        elif t == "remplacer" and libre(a.get("n")) and a["n"] not in refait and texte(a.get("texte")):
            refait.add(a["n"])
            if une(a["texte"]) != une(ligne(a["n"])["texte"]):
                gestes.append({"type": t, "n": a["n"], "texte": une(a["texte"]), "titre": "Remplacer", "avant": ligne(a["n"])["texte"], "apres": une(a["texte"])})
        elif t == "inserer" and apres(a) and texte(a.get("texte")) and nom(a.get("style"), STYLES):
            gestes.append({"type": t, "apres_n": a["apres"], "texte": une(a["texte"]), "style": a["style"], "titre": f"Ajouter · {STYLES[a['style']]}", "apres": une(a["texte"])})
        elif t == "accent" and libre(a.get("n")) and nom(a.get("effet"), EFFETS) and isinstance(a.get("extrait"), str) and a["extrait"].strip() and len(a["extrait"]) <= 200 and a["extrait"] in ligne(a["n"])["texte"]:
            gestes.append({"type": t, "n": a["n"], "extrait": a["extrait"], "effet": a["effet"], "titre": EFFETS[a["effet"]], "apres": a["extrait"]})
        elif t == "inserer_tableau" and apres(a) and tableau(a.get("lignes")):
            gestes.append({"type": t, "apres_n": a["apres"], "lignes": carre(a["lignes"]), "titre": "Ajouter un tableau", "apres": mots(a["lignes"])})
        elif t == "supprimer" and i in bons:
            gestes.append({"type": t, "n": a["n"], "titre": "Supprimer", "avant": ligne(a["n"])["texte"]})
        elif t == "tableau" and i in bons:
            gestes.append({"type": t, "de": a["de"], "a": a["a"], "lignes": carre(a["lignes"]), "titre": "Mettre en tableau", "avant": "\n".join(ligne(n)["texte"] for n in range(a["de"], a["a"] + 1)), "apres": mots(a["lignes"])})
        else:
            ecartes += 1
    return gestes, ecartes


def dangereuse(c):
    """Formule qui sort de la feuille : adresse extérieure, autre classeur, programme (DDE)."""
    if not isinstance(c, str) or not re.match(r"\s*[=+\-@]", c) or re.fullmatch(r"\s*[+-]?[\d.,\s]+%?", c):
        return False
    return bool(DANGER.search(c)) or "|" in re.sub(r'"(?:[^"]|"")*"', '""', c)


# Les feuilles attendent les noms anglais ; un petit modèle garde parfois le français. Les textes entre guillemets ne bougent pas.
NOMS = {"SOMME": "SUM", "MOYENNE": "AVERAGE", "SI": "IF", "SI.CONDITIONS": "IFS", "SIERREUR": "IFERROR", "NB": "COUNT", "NBVAL": "COUNTA", "NB.SI": "COUNTIF", "NB.SI.ENS": "COUNTIFS", "SOMME.SI": "SUMIF", "SOMME.SI.ENS": "SUMIFS", "SOMMEPROD": "SUMPRODUCT", "RECHERCHEV": "VLOOKUP", "RECHERCHEX": "XLOOKUP", "EQUIV": "MATCH", "ARRONDI": "ROUND", "ET": "AND", "OU": "OR", "NON": "NOT", "AUJOURDHUI": "TODAY", "ANNEE": "YEAR", "MOIS": "MONTH", "JOUR": "DAY", "GAUCHE": "LEFT", "DROITE": "RIGHT", "STXT": "MID", "NBCAR": "LEN"}


def anglais(c):
    return re.sub(r'"(?:[^"]|"")*"|[A-Z.]+(?=\()', lambda m: NOMS.get(m[0].upper(), m[0]), c, flags=re.I) if isinstance(c, str) and c.startswith("=") else c


def adresse(t):
    m = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6})", t.strip().upper().replace("$", "")) if isinstance(t, str) else None
    if not m:
        return None
    x = 0
    for c in m[1]:
        x = x * 26 + ord(c) - 64
    return (x - 1, int(m[2]) - 1, m[0]) if x <= 16384 and int(m[2]) <= 1048576 else None


def cellules(plan):
    gestes, ecartes = [], 0
    for a in actions(plan):
        d, c = adresse(a.get("cellule")), anglais(a.get("contenu"))
        f = d if a.get("fin", "") == "" else adresse(a["fin"])
        nombre = isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c)
        if not (a.get("type") == "ecrire" and d and f and d[0] <= f[0] and d[1] <= f[1] and (f[0] - d[0] + 1) * (f[1] - d[1] + 1) <= 10000
                and (nombre or isinstance(c, str) and len(c) <= 8000 and not dangereuse(c))):
            ecartes += 1
            continue
        plage = d[2] if d[2] == f[2] else f"{d[2]}:{f[2]}"
        gestes.append({"type": "ecrire", "plage": plage, "x": d[0], "y": d[1], "l": f[0] - d[0] + 1, "h": f[1] - d[1] + 1, "contenu": c, "titre": f"Effacer {plage}" if c == "" else plage, "apres": str(c)})
    return gestes, ecartes


def montrer(gestes):
    """Le plan, en texte, pour la boîte de LibreOffice."""
    return "\n\n".join("\n".join([f"{i}. {g['titre']}"] + [f"   {signe} {l}" for signe, k in (("avant :", "avant"), ("après :" if g.get("avant") else "·", "apres")) if g.get(k) for l in g[k].split("\n")]) for i, g in enumerate(gestes, 1))
