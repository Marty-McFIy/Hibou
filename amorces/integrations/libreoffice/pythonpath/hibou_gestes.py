"""Hibou agit (0.31.0) : contrôle de ce que le modèle propose pour Writer, Calc et Impress. Mêmes règles que panneau/gestes.js ; essais communs : essais-agir.json."""
import json, math, re

STYLES = {"titre": "Titre du document", "titre1": "Titre 1", "titre2": "Titre 2", "titre3": "Titre 3", "normal": "Texte normal", "citation": "Citation", "puces": "Liste à puces", "numeros": "Liste numérotée"}
EFFETS = {"gras": "Gras", "italique": "Italique", "souligne": "Souligné", "surligne": "Surligné"}
SENS = {"gauche": "Aligner à gauche", "centre": "Centrer", "droite": "Aligner à droite", "justifie": "Justifier"}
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


def document(plan, lignes, commentaires=(), tableaux=()):
    """lignes : [{n, style, texte}], à partir de 1 ; commentaires : [{auteur, texte}] ; tableaux : [[[cellule]]].
    → (gestes, nombre de propositions écartées)"""
    gestes, pris, bons, refait, ecartes, toutes = [], set(), set(), set(), 0, [b for a in actions(plan) for b in ranger(a)]
    la = lambda n: entier(n) and 1 <= n <= len(lignes)
    ligne = lambda n: lignes[n - 1]
    liste = lambda n: isinstance(n, list) and bool(n) and all(map(la, n))
    plage = lambda a: la(a.get("de")) and la(a.get("a")) and a["de"] <= a["a"]
    texte = lambda t: isinstance(t, str) and bool(une(t))
    apres = lambda a: entier(a.get("apres")) and (a["apres"] == 0 or la(a["apres"]))
    libre = lambda n: la(n) and n not in pris
    nom = lambda s, d: isinstance(s, str) and s in d

    def cellule(a):
        """Contenu de la cellule visée, None si elle n'existe pas."""
        t, y, x = a.get("t"), a.get("l"), a.get("c")
        return tableaux[t - 1][y - 1][x - 1] if all(map(entier, (t, y, x))) and min(t, y, x) >= 1 and t <= len(tableaux) and y <= len(tableaux[t - 1]) and x <= len(tableaux[t - 1][y - 1]) else None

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
        elif t == "aligner" and liste(a.get("n")) and nom(a.get("sens"), SENS):
            n = [x for x in dict.fromkeys(a["n"]) if libre(x) and ligne(x)["texte"].strip()]
            if n:
                gestes.append({"type": t, "n": n, "sens": a["sens"], "titre": SENS[a["sens"]], "apres": "\n".join(court(ligne(x)["texte"]) for x in n)})
        elif t == "commenter" and libre(a.get("n")) and texte(a.get("texte")) and len(a["texte"]) <= 2000 and isinstance(a.get("extrait"), str) and a["extrait"] in ligne(a["n"])["texte"] and ligne(a["n"])["texte"].strip():
            extrait = a["extrait"] if a["extrait"].strip() else ""
            gestes.append({"type": t, "n": a["n"], "extrait": extrait, "texte": a["texte"].strip(), "titre": f"Commenter « {court(extrait or ligne(a['n'])['texte'])} »", "apres": a["texte"].strip()})
        elif t == "repondre" and entier(a.get("c")) and 1 <= a["c"] <= len(commentaires) and texte(a.get("texte")) and len(a["texte"]) <= 2000:
            c = commentaires[a["c"] - 1]
            gestes.append({"type": t, "c": a["c"], "texte": a["texte"].strip(), "titre": f"Répondre à {une(c['auteur']) or 'ce commentaire'} : « {court(c['texte'])} »", "apres": a["texte"].strip()})
        elif t == "cellule" and isinstance(a.get("texte"), str) and cellule(a) is not None:
            if une(a["texte"]) != une(cellule(a)):
                gestes.append({"type": t, "t": a["t"], "l": a["l"], "c": a["c"], "texte": une(a["texte"]), "titre": f"Tableau {a['t']}, ligne {a['l']}, colonne {a['c']}", "avant": cellule(a), "apres": une(a["texte"])})
        elif t == "ligne_tableau" and cellule({"t": a.get("t"), "l": 1, "c": 1}) is not None and tableau([a.get("valeurs")]) and len(a["valeurs"]) <= len(tableaux[a["t"] - 1][0]):
            v = carre([a["valeurs"], tableaux[a["t"] - 1][0]])[0]
            gestes.append({"type": t, "t": a["t"], "valeurs": v, "titre": f"Tableau {a['t']} : ajouter une ligne", "apres": " | ".join(v)})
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


COULEURS = ("vert", "rouge", "jaune", "orange", "bleu", "gris")
NOMBRES = {"standard": "standard", "entier": "sans décimale", "decimal": "deux décimales", "euros": "en euros", "pourcentage": "en pourcentage", "date": "date", "texte": "texte"}
REGLES = {"superieur": "plus grand que", "inferieur": "plus petit que", "egal": "égal à", "contient": "contient", "echelle": "dégradé de couleurs", "barres": "barres de données"}
FORMES = {"colonnes": "en colonnes", "barres": "en barres", "courbes": "en courbes", "secteurs": "en secteurs"}
CALCULS = {"somme": "Somme", "nombre": "Nombre", "moyenne": "Moyenne"}


def mot(t, n=200):
    return isinstance(t, str) and 0 < len(une(t)) <= n


def mots(v, n, long=200):
    return isinstance(v, list) and 0 < len(v) <= n and all(mot(x, long) for x in v)


def nomme(d, k):
    return isinstance(k, str) and k in d


def reel(v):
    try:
        x = float(v.replace(",", ".")) if isinstance(v, str) and re.fullmatch(r"[+-]?[\d.,]+", v) else v
    except ValueError:
        return None
    return (int(x) if x == int(x) else x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def cellules(plan, feuilles=(), active=""):
    """feuilles : noms du classeur ; active : celle qui est ouverte. → (gestes, nombre de propositions écartées)"""
    connues = [active, *feuilles]

    def geste(a):
        t = a.get("type")
        if t == "feuille":
            nom = une(a["nom"]) if mot(a.get("nom"), 31) and not re.search(r"[\[\]:*?/\\']", a["nom"]) else ""
            if not nom or nom.lower() in map(str.lower, connues):
                return None
            connues.append(nom)
            return {"type": t, "nom": nom, "titre": "Nouvelle feuille", "apres": nom}
        feuille = next((x for x in connues if isinstance(a["feuille"], str) and x.lower() == a["feuille"].strip().lower()), None) if a.get("feuille") else active
        d = adresse(a.get("cellule"))
        f = d if a.get("fin", "") == "" else adresse(a["fin"])
        if feuille is None or not d or not f or d[0] > f[0] or d[1] > f[1]:
            return None
        l, h_, plage = f[0] - d[0] + 1, f[1] - d[1] + 1, d[2] if d[2] == f[2] else f"{d[2]}:{f[2]}"
        ou = plage if feuille == active else f"{feuille}!{plage}"

        def g(x, titre, apres):
            return {"type": t, "feuille": feuille, "plage": plage, "x": d[0], "y": d[1], "l": l, "h": h_, **x, "titre": titre, "apres": apres}

        c = adresse(f"{a['colonne']}1") if isinstance(a.get("colonne"), str) else None
        colonne = c[2][:-1] if c and d[0] <= c[0] <= f[0] else None
        if t == "ecrire":
            c = anglais(a.get("contenu"))
            nombre = isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c)
            return g({"contenu": c}, f"Effacer {ou}" if c == "" else ou, str(c)) if l * h_ <= 10000 and (nombre or isinstance(c, str) and len(c) <= 8000 and not dangereuse(c)) else None
        if t == "inserer":
            n, lignes = a.get("nombre"), a.get("quoi") == "lignes"
            return g({"quoi": a["quoi"], "nombre": n}, f"Insérer {n} {'ligne' if lignes else 'colonne'}{'s' if n > 1 else ''} avant {ou}", "Le reste est décalé.") if (lignes or a.get("quoi") == "colonnes") and entier(n) and 1 <= n <= 100 else None
        if l * h_ > 1000000:
            return None
        if t == "format":
            x, m = {}, []
            for k in ("gras", "italique"):
                if isinstance(a.get(k), bool):
                    x[k] = a[k]
                    m.append(k if a[k] else f"sans {k}")
            if a.get("fond") in (*COULEURS, "aucun"):
                x["fond"] = a["fond"]
                m.append("sans fond" if a["fond"] == "aucun" else f"fond {a['fond']}")
            if a.get("encre") in (*COULEURS, "noir"):
                x["encre"] = a["encre"]
                m.append(f"texte {a['encre']}")
            if nomme(NOMBRES, a.get("nombre")):
                x["nombre"] = a["nombre"]
                m.append(f"nombres : {NOMBRES[a['nombre']]}")
            if a.get("aligner") in ("gauche", "centre", "droite"):
                x["aligner"] = a["aligner"]
                m.append(SENS[a["aligner"]].lower())
            return g(x, f"Présenter {ou}", ", ".join(m)) if m else None
        if t == "trier":
            titres = a.get("titres") is not False
            return g({"cle": c[0] - d[0], "croissant": a["ordre"] == "croissant", "titres": titres}, f"Trier {ou}", f"Selon la colonne {colonne}, ordre {'croissant' if a['ordre'] == 'croissant' else 'décroissant'}{', première ligne gardée en tête' if titres else ''}") if colonne and h_ > 1 and a.get("ordre") in ("croissant", "decroissant") else None
        if t == "filtrer":
            return g({"cle": c[0] - d[0], "valeurs": [une(v) for v in a["valeurs"]]}, f"Filtrer {ou}", f"Garder à l'écran, colonne {colonne} : {', '.join(map(une, a['valeurs']))}") if colonne and h_ > 1 and mots(a.get("valeurs"), 50) else None
        if t == "regle":
            q, v = a.get("regle"), a.get("valeur")
            v = une(v) if isinstance(v, str) else v if reel(v) is not None else ""
            seuil = q in ("superieur", "inferieur", "egal", "contient")
            if not nomme(REGLES, q) or seuil and (v == "" or a.get("fond") not in COULEURS or q.endswith("eur") and reel(v) is None or re.search(r'["=]', str(v))):
                return None
            return g({"regle": q, **({"valeur": str(v) if q == "contient" or reel(v) is None else reel(v), "fond": a["fond"]} if seuil else {})}, f"Mise en forme automatique de {ou}", f"Fond {a['fond']} si {REGLES[q]} {v}" if seuil else REGLES[q])
        if t == "liste":
            return g({"valeurs": [une(v) for v in a["valeurs"]]}, f"Liste de choix dans {ou}", ", ".join(map(une, a["valeurs"]))) if mots(a.get("valeurs"), 50) and not any(re.search('[",;=]', v) for v in a["valeurs"]) and len(",".join(a["valeurs"])) <= 250 else None
        if t == "graphique":
            return g({"forme": a["forme"], "nom": court(a["titre"], 100)}, f"Graphique {FORMES[a['forme']]} de {ou}", court(a["titre"], 100) or "Sans titre") if nomme(FORMES, a.get("forme")) and l * h_ > 1 and isinstance(a.get("titre"), str) else None
        if t == "croise":
            if not (mot(a.get("lignes")) and mot(a.get("valeurs")) and nomme(CALCULS, a.get("calcul")) and h_ > 1 and (not a.get("colonnes") or mot(a["colonnes"]))):
                return None
            col = une(a["colonnes"]) if a.get("colonnes") else ""
            return g({"lignes": une(a["lignes"]), "colonnes": col, "valeurs": une(a["valeurs"]), "calcul": a["calcul"]}, f"Tableau croisé de {ou}, dans une nouvelle feuille", f"{CALCULS[a['calcul']]} de « {une(a['valeurs'])} » par « {une(a['lignes'])} »" + (f" et « {col} »" if col else ""))
        return None

    tous = [geste(a) for a in actions(plan)]
    gestes = [x for x in tous if x]
    return gestes, len(tous) - len(gestes)


def diapos(plan, pages):
    """Présentation. pages : [{textes: [contenu de chaque zone de texte]}], numérotées à partir de 1. → (gestes, nombre de propositions écartées)"""
    la = lambda d: entier(d) and 1 <= d <= len(pages)
    apres = lambda a: entier(a.get("apres")) and (a["apres"] == 0 or la(a["apres"]))
    propre = lambda t: "\n".join(filter(None, map(une, re.split(r"[\r\n\v]+", t))))
    place = lambda n: f"après la diapositive {n}" if n else "au début"
    otees = set()

    def geste(a):
        t, titre = a.get("type"), une(a["titre"]) if isinstance(a.get("titre"), str) else ""
        neuve = apres(a) and titre
        if t == "remplacer" and la(a.get("d")) and entier(a.get("z")) and 1 <= a["z"] <= len(pages[a["d"] - 1]["textes"]) and isinstance(a.get("texte"), str) and propre(a["texte"]):
            avant, x = pages[a["d"] - 1]["textes"][a["z"] - 1], propre(re.sub(r"^\s*\[[\d.]+\]\s*", "", a["texte"]))
            return {} if x == propre(avant) else {"type": t, "d": a["d"], "z": a["z"], "texte": x, "titre": f"Diapositive {a['d']} : remplacer", "avant": avant, "apres": x}
        if t == "ajouter" and neuve and (a.get("points") == [] or mots(a.get("points"), 12, 400)):
            p = [une(x) for x in a["points"]]
            return {"type": t, "apres_n": a["apres"], "nom": titre, "points": p, "titre": f"Nouvelle diapositive, {place(a['apres'])}", "apres": "\n".join([titre, *(f"• {x}" for x in p)])}
        if t == "tableau" and neuve and isinstance(a.get("lignes"), list) and 0 < len(a["lignes"]) <= 15 and all(isinstance(x, list) and 0 < len(x) <= 8 and all(isinstance(c, str) for c in x) for x in a["lignes"]):
            n = max(map(len, a["lignes"]))
            v = [[une(c) for c in x] + [""] * (n - len(x)) for x in a["lignes"]]
            return {"type": t, "apres_n": a["apres"], "nom": titre, "lignes": v, "titre": f"Nouvelle diapositive avec un tableau, {place(a['apres'])}", "apres": "\n".join([titre, *(" | ".join(x) for x in v)])}
        if t == "schema" and neuve and mots(a.get("etapes"), 6, 400) and len(a["etapes"]) > 1:
            e = [une(x) for x in a["etapes"]]
            return {"type": t, "apres_n": a["apres"], "nom": titre, "etapes": e, "titre": f"Nouvelle diapositive avec un schéma, {place(a['apres'])}", "apres": f"{titre}\n{' → '.join(e)}"}
        if t == "supprimer" and la(a.get("d")) and a["d"] not in otees and len(otees) < len(pages) - 1:
            otees.add(a["d"])
            return {"type": t, "d": a["d"], "titre": f"Supprimer la diapositive {a['d']}", "avant": "\n".join(pages[a["d"] - 1]["textes"])}
        if t == "deplacer" and la(a.get("d")) and apres(a) and a["apres"] not in (a["d"], a["d"] - 1):
            return {"type": t, "d": a["d"], "apres_n": a["apres"], "titre": f"Déplacer la diapositive {a['d']} {place(a['apres'])}", "apres": court((pages[a["d"] - 1]["textes"] or [""])[0])}
        return None

    tous = [geste(a) for a in actions(plan)]
    return [x for x in tous if x], tous.count(None)


def montrer(gestes):
    """Le plan, en texte, pour la boîte de LibreOffice."""
    return "\n\n".join("\n".join([f"{i}. {g['titre']}"] + [f"   {signe} {l}" for signe, k in (("avant :", "avant"), ("après :" if g.get("avant") else "·", "apres")) if g.get(k) for l in g[k].split("\n")]) for i, g in enumerate(gestes, 1))
