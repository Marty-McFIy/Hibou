"""Hibou : travaux de nuit de l'agent de code (N806, N807, N821, N822), lancés chaque soir sur forge par hibou-agent-nuit.

Pour chaque projet de l'organisation, au plus un travail par sorte et par semaine :
- « failles » : ce que Trivy et Semgrep trouvent de grave sur la branche principale, et que l'agent peut corriger ;
- « tests » : le fichier le plus souvent modifié qu'aucun test ne cite ;
- « lenteurs » : la page la plus lente de l'application, si elle dépasse une seconde ;
- « menage » : un bloc répété, une fonction trop longue ou jamais appelée. La part du code à ranger donne au projet sa note, de A à E.
Chaque travail est un ticket ouvert par l'agent, traité aussitôt : il en sort une pull request, relue et fusionnée par une personne.
Une faille ou un fichier déjà proposé ne l'est jamais deux fois : fermer le ticket suffit pour dire non.
Le code des projets n'est lu que dans un conteneur jetable (« --relever ») ; ici, seulement son résultat.
"""
import fcntl, importlib.util, json, os, re, subprocess, sys, time

ICI = os.path.dirname(os.path.abspath(__file__))
SEMAINE = 7 * 86400
FIN = int(os.environ.get("HIBOU_AGENT_NUIT_FIN", "5"))   # heure après laquelle rien de neuf ne commence
METRIQUES = "/srv/supervision/metriques"
EXCLUS = re.compile(r"^(hibou-|modele-)")   # dépôts de Hibou et modèles de projet
TRIVY_FORGE = {"pip": "pypi", "pipenv": "pypi", "poetry": "pypi", "uv": "pypi", "npm": "npm", "yarn": "npm", "pnpm": "npm", "cargo": "cargo",
               "gomod": "go", "pom": "maven", "jar": "maven", "gradle": "maven", "nuget": "nuget", "dotnet-core": "nuget"}


# ─── Dans le conteneur jetable ───────────────────────────────────────────────
SOURCES = {".py", ".js", ".mjs", ".ts", ".jsx", ".tsx", ".go", ".java", ".cs", ".rs", ".kt", ".php", ".rb"}
FONCTION = re.compile(r"\b(def|function|func|fn|class)\s+\w|=>|\b(public|private|protected|static)\b[^;=]*\(")


def est_test(chemin):
    return bool(re.search(r"(^|/)(tests?|__tests__|specs?)/|(^|/)test_|[._-](test|spec)\.\w+$|_test\.\w+$|Tests?\.\w+$|\.Tests/", chemin))


def sans_test(fichiers, changements):
    """Fichiers source (15 lignes ou plus) dont aucun test ne cite le nom, le plus souvent modifié d'abord. Fonction pure, testée par autotest.

    fichiers : {chemin: texte} ; changements : {chemin: nombre de commits récents}.
    """
    tests = " ".join(t for c, t in fichiers.items() if est_test(c))
    if not tests:
        return []   # shortcut: projet sans aucun test ignoré (il faut d'abord choisir l'outil), à revoir si l'équipe le demande
    liste = []
    for c, t in fichiers.items():
        base, ext = os.path.splitext(os.path.basename(c))
        if ext not in SOURCES or est_test(c) or t.count("\n") < 15 or not FONCTION.search(t) or re.search(r"(^|/)(migrations|vendor|dist|build)/|\.min\.", c):
            continue
        nom = os.path.basename(os.path.dirname(c)) if base in ("index", "mod", "main", "__init__") and "/" in c else base
        if not re.search(rf"\b{re.escape(nom)}\b", tests):
            liste.append((-changements.get(c, 0), -t.count("\n"), c))
    return [c for _, _, c in sorted(liste)]


def version(v):
    return tuple(int(x) for x in re.findall(r"\d+", v.split("-")[0].split("+")[0])[:4])


def failles(trivy, semgrep):
    """[{sig, ordre, texte, paquet, type, corrige}] : ce qui est grave, un point par paquet ou par ligne de code. Fonction pure, testée par autotest."""
    sortie, rang = [], {"CRITICAL": 0, "HIGH": 1}
    for r in (trivy or {}).get("Results") or []:
        paquets = {}
        for v in r.get("Vulnerabilities") or []:
            if v.get("Severity") in rang and version(v.get("FixedVersion") or ""):
                paquets.setdefault((v["PkgName"], v.get("InstalledVersion", "?")), []).append(v)
        for (nom, installee), vs in paquets.items():
            # « 1.26.5, 2.0.2 » : une version corrigée par branche ; il faut la plus basse pour chaque faille, et la plus haute de toutes.
            corrige = max((min((x.strip() for x in v["FixedVersion"].split(",")), key=version) for v in vs), key=version)
            ids = [v["VulnerabilityID"] for v in vs]
            sortie.append({"sig": f"{nom}|{corrige}", "ordre": min(rang[v["Severity"]] for v in vs), "paquet": nom, "type": r.get("Type", ""), "corrige": corrige,
                           "texte": f"`{r['Target']}` : {nom} {installee}, {', '.join(ids[:3])}{' et ' + str(len(ids) - 3) + ' autres' if len(ids) > 3 else ''}, "
                                    f"corrigé à partir de {corrige}"})
        for m in r.get("Misconfigurations") or []:
            if m.get("Severity") in rang and m.get("Status", "FAIL") == "FAIL":
                sortie.append({"sig": f"{r['Target']}|{m['ID']}", "ordre": 1 + rang[m["Severity"]],
                               "texte": f"`{r['Target']}` ligne {(m.get('CauseMetadata') or {}).get('StartLine', '?')} : {m['ID']}, {m.get('Title', '')}. {m.get('Resolution', '')}"})
    for s in (semgrep or {}).get("results") or []:
        if (s.get("extra") or {}).get("severity") == "ERROR" and not est_test(s["path"]):
            dit = re.sub(r"\s+", " ", s["extra"].get("message", ""))[:400]
            sortie.append({"sig": f"{s['path']}|{s['check_id']}", "ordre": 1, "ou": f"{s['path']}:{s['start']['line']}",
                           "texte": f"`{s['path']}` ligne {s['start']['line']} : {dit}"})
    uniques = {}
    for f in sorted(sortie, key=lambda f: f["ordre"]):
        uniques.setdefault(f.get("ou") or f["sig"], f)   # plusieurs règles sur la même ligne : un seul point
    return list(uniques.values())


MOTS = re.compile(r"[A-Za-z_]\w+")
DEFINIE = re.compile(r"^(\s*)(?:export\s+)?(?:async\s+)?(?:pub(?:\(\w+\))?\s+)?(def|function|func|fn)\s+(?:\([^)]*\)\s*)?(\w+)")
METHODE = re.compile(r"^(\s+)(?:(?:public|private|protected|internal|static|final|async|override)\s+)+[\w<>\[\],.? ]*?(\w+)\s*\([^;=]*\{?\s*$")
BLOC, LONGUE, GROS = 12, 80, 800   # lignes répétées, lignes d'une fonction, lignes d'un fichier


def fonctions(texte):
    """[(nom, première ligne, nombre de lignes, appelable d'ailleurs sans être cité)], d'après les retraits."""
    lignes, sortie = texte.split("\n"), []
    for i, l in enumerate(lignes):
        m = DEFINIE.match(l)
        n = None if m else METHODE.match(l)
        if not (m or n):
            continue
        retrait, nom = len((m or n).group(1)), m.group(3) if m else n.group(2)
        fin = i + 1
        for j in range(i + 1, len(lignes)):
            t = lignes[j].strip()
            if t and len(lignes[j]) - len(lignes[j].lstrip()) <= retrait and t[0] not in "){":   # « ): » : fin d'une longue signature
                fin = j + 1 if t[0] == "}" else fin
                break
            fin = j + 1 if t else fin
        # Méthode, fonction exportée ou décorée : appelée par un cadre sans que son nom paraisse ailleurs.
        ailleurs = bool(n) or retrait > 0 or "export" in l[:m.start(2)] or "pub" in l[:m.start(2)] or i > 0 and lignes[i - 1].lstrip()[:1] in ("@", "#", ")") or nom[0].isupper() or nom in ("main", "init")
        sortie.append((nom, i + 1, fin - i, ailleurs))
    return sortie


def menage(fichiers, autres=""):
    """(part du code à ranger, points [{sig, texte}], le plus gros d'abord). Fonction pure, testée par autotest.

    fichiers : {chemin: texte} ; autres : texte des gabarits et réglages, où une fonction peut être citée.
    """
    code = {c: t for c, t in fichiers.items() if not est_test(c) and not re.search(r"(^|/)(migrations|vendor|dist|build|generated)/|\.min\.|_pb2", c)}
    total = sum(1 for t in code.values() for l in t.split("\n") if l.strip()) or 1
    points, a_ranger = [], 0
    # Blocs répétés : les mêmes lignes à la suite, retraits à part. Imports et accolades seules ne comptent pas.
    lus = {c: [(i + 1, l.strip()) for i, l in enumerate(t.split("\n")) if len(l.strip()) > 2 and not re.match(r"\s*((import|from|using|use|package)\b|#|//|\*)", l)] for c, t in code.items()}
    premiers = {}
    for c, ls in sorted(lus.items()):
        i = 0
        while i + BLOC <= len(ls):
            cle = hash(tuple(x for _, x in ls[i:i + BLOC]))
            vu = premiers.setdefault(cle, (c, i))
            d, j = vu
            if vu == (c, i) or d == c and i < j + BLOC:
                i += 1; continue
            k = 0
            while i + k < len(ls) and j + k < len(lus[d]) and ls[i + k][1] == lus[d][j + k][1] and not (d == c and j + k >= i):
                k += 1
            if k >= BLOC:   # moins : deux blocs différents à la même empreinte
                a_ranger += k
                points.append((k, {"sig": f"bloc|{d}|{c}|{ls[i][1][:80]}", "texte": f"`{d}` ligne {lus[d][j][0]} et `{c}` ligne {ls[i][0]} : {k} lignes identiques, à écrire une seule fois"}))
            i += max(k, 1)
    cites = {}
    for t in [*fichiers.values(), autres]:
        for m in MOTS.findall(t):
            cites[m] = cites.get(m, 0) + 1
    for c, t in code.items():
        for nom, ligne, n, ailleurs in fonctions(t):
            if n > LONGUE:
                a_ranger += n - LONGUE
                points.append((n - LONGUE, {"sig": f"longue|{c}|{nom}", "texte": f"`{c}` ligne {ligne} : `{nom}` fait {n} lignes, à couper en fonctions qui disent chacune ce qu'elles font"}))
            if not ailleurs and cites.get(nom) == 1:
                a_ranger += n
                points.append((n, {"sig": f"morte|{c}|{nom}", "texte": f"`{c}` ligne {ligne} : `{nom}` ({n} lignes) n'est citée nulle part, à retirer après l'avoir vérifié"}))
        lignes = t.count("\n")
        if lignes > GROS:
            a_ranger += (lignes - GROS) // 4
            points.append(((lignes - GROS) // 4, {"sig": f"gros|{c}", "texte": f"`{c}` fait {lignes} lignes : un sujet à sortir dans son propre fichier"}))
    return round(min(a_ranger / total, 1), 4), [p for _, p in sorted(points, key=lambda x: -x[0])]


def note(part):
    """Part du code à ranger → note. Mêmes seuils que le tableau « Agent de code ». Fonction pure, testée par autotest."""
    return next((n for n, seuil in (("A", 0.03), ("B", 0.08), ("C", 0.15), ("D", 0.25)) if part < seuil), "E")


def relever(adresse):
    """Clone, analyse, et écrit le résultat en JSON : lancé dans le conteneur, sans jeton."""
    def lancer(*cmd):
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900, errors="replace")
        try:
            return json.loads(r.stdout)
        except ValueError:
            return None
    subprocess.run(["git", "clone", "-q", "--shallow-since=6 months ago", adresse, "/tmp/d"], timeout=600)
    if not os.path.isdir("/tmp/d"):   # aucun commit depuis six mois : git refuse le clone
        subprocess.run(["git", "clone", "-q", "--depth", "1", adresse, "/tmp/d"], check=True, timeout=600)
    os.chdir("/tmp/d")
    commits = subprocess.run(["git", "log", "--name-only", "--format="], capture_output=True, text=True, errors="replace").stdout.split("\n")
    textes, autres = {}, []
    for c in subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, errors="replace").stdout.split("\0"):
        if os.path.splitext(c)[1] in SOURCES and os.path.isfile(c) and not os.path.islink(c) and os.path.getsize(c) < 500_000:
            textes[c] = open(c, encoding="utf-8", errors="replace").read()
        elif re.search(r"\.(html?|vue|svelte|ya?ml|toml|cfg|ini|json|sh|erb|jinja2?|twig|cshtml|xml)$|(^|/)(Makefile|Procfile|Dockerfile)$", c) and os.path.isfile(c) and not os.path.islink(c) and os.path.getsize(c) < 500_000:
            autres.append(open(c, encoding="utf-8", errors="replace").read())
    t = lancer("trivy", "fs", "-q", "--scanners", "vuln,misconfig", "--severity", "HIGH,CRITICAL", "-f", "json", ".") if os.path.exists("/trivy/date") else None
    s = lancer("semgrep", "scan", "--config", "/semgrep/regles.yml", "--metrics=off", "--disable-version-check", "--quiet", "--json", ".") \
        if os.path.exists("/semgrep/regles.yml") else None
    part, points = menage(textes, "\n".join(autres))
    print(json.dumps({"failles": failles(t, s), "tests": sans_test(textes, {c: commits.count(c) for c in textes})[:20], "part": part if textes else None,
                      # Sans test, rien ne dit si ranger a cassé quelque chose : la note reste, l'agent n'y touche pas.
                      "menage": points[:20] if any(est_test(c) for c in textes) else []}))


# ─── Sur forge ───────────────────────────────────────────────────────────────
def corrigeable(f, versions):
    """Une dépendance ne se corrige que si le miroir a une version corrigée ; le reste se corrige dans le code. Fonction pure, testée par autotest."""
    if "paquet" not in f:
        return True
    return any(version(v) >= version(f["corrige"]) for v in versions(f["type"], f["paquet"]))


def ticket_failles(choix):
    n = len(choix)
    return (f"Corriger {n} faille{'s' if n > 1 else ''} relevée{'s' if n > 1 else ''} par l'analyse",
            "L'analyse de la nuit a trouvé, sur la branche principale :\n\n" + "\n".join(f"- [ ] {f['texte']}" for f in choix)
            + "\n\nCorrige chacune par le plus petit changement, sans désactiver le contrôle ni changer le comportement du projet. Un paquet se met à jour "
            "à la version du miroir, avec son fichier de verrouillage. Une alerte qui n'est pas une vraie faille reste comme elle est : explique pourquoi dans "
            "la pull request. Ajoute un test quand la faille est dans le code.\n\nCe ticket ne te convient pas ? Ferme-le : ces points ne seront plus proposés.")


def ticket_tests(chemin):
    return (f"Écrire les tests de {chemin}",
            f"Aucun test ne cite `{chemin}`, souvent modifié ces derniers mois.\n\nÉcris ses tests avec l'outil et le style de ceux du projet : le cas courant, "
            "les limites (vide, zéro, valeur absente) et les erreurs attendues. Ils décrivent ce que le code fait aujourd'hui et doivent passer.\n\n"
            "Ne change aucun fichier hors des tests. Si un test montre un défaut, ne le corrige pas : décris-le dans la pull request.\n\n"
            "Ce ticket ne te convient pas ? Ferme-le : ce fichier ne sera plus proposé.")


def ticket_menage(point, part):
    return ("Ranger le code : " + re.sub(r"[`]", "", point["texte"].split(" : ")[0]),
            f"Note de qualité du projet : **{note(part)}** ({100 * part:.0f} % du code à ranger). Point le plus gros aujourd'hui :\n\n- [ ] {point['texte']}\n\n"
            "Change la forme, jamais ce que le code fait. Lance les tests avant et après ; si cette partie n'en a pas, écris d'abord ceux qui décrivent ce qu'elle fait aujourd'hui. "
            "Le plus petit changement qui règle ce point, rien d'autre. Si le ranger rend le code moins clair, laisse-le et explique pourquoi.\n\n"
            "Ce ticket ne te convient pas ? Ferme-le : ce point ne sera plus proposé.")


def ticket_lenteur(page, ms):
    return (f"Accélérer la page {page}",
            f"Cette nuit, `{page}` a mis {f'{ms / 1000:.1f}'.replace('.', ',')} s à répondre (durée médiane, sur la branche principale, application seule).\n\n"
            "Cherche d'abord la cause : `hibou-app demarrer`, `hibou-mesurer`, puis le journal et les mesures de l'application. Une requête dans une boucle, une table lue en entier et un calcul refait "
            "à chaque demande sont les causes les plus courantes. Corrige la cause, sans retirer d'information de la page. Mets la durée avant et après dans la pull request.\n\n"
            "Ce ticket ne te convient pas ? Ferme-le : cette page ne sera plus proposée.")


def mesurer(a, depot):
    """{page: ms} de l'application, sur la branche principale, dans un conteneur qui n'a que les paquets (celui des aperçus, N816) ; {} si elle ne se lance pas."""
    chemin = os.path.join(ICI, "apercus.py")
    if not os.path.exists(chemin) or not os.path.exists("/srv/hibou/apercus.env"):
        return {}
    sp = importlib.util.spec_from_file_location("apercus", chemin)
    ap = importlib.util.module_from_spec(sp); sp.loader.exec_module(ap)
    nom = f"mesure-{ap.nom_dns(depot, 0)}"
    d = os.path.join(ap.DOSSIER, nom)
    ap.retirer(nom); os.makedirs(f"{d}/main"); os.chown(f"{d}/main", 1000, 1000)
    try:
        ap.archive(depot, "main", f"{d}/main.tar.gz")
        code, sortie = ap.docker("run", "--rm", "--name", f"apercu-{nom}", "--network", "hibou-forge_default", *ap.BORNES, "-v", f"{d}:/apercu", "-w", "/apercu/main", *ap.PAQUETS,
                                 "--entrypoint", "sh", ap.IMAGE, "-c", "tar xzf ../main.tar.gz --strip-components=1 && hibou-mesurer --json 2>/dev/null", delai=1200)
        return json.loads(sortie.splitlines()[-1]) if code == 0 else {}
    finally:
        ap.retirer(nom)


def tableau(etat):
    """Mesures des projets pour Grafana : part du code à ranger (note), page la plus lente. Fonction pure, testée par autotest."""
    sortie = []
    for cle, nom, aide in (("part", "hibou_projet_a_ranger", "Part du code à ranger, de 0 à 1 (note de qualité)"), ("lente", "hibou_projet_page_lente_secondes", "Page la plus lente de l'application")):
        vus = sorted((r, d[cle]) for r, d in etat.items() if d.get(cle) is not None)
        if vus:
            sortie += [f"# HELP {nom} {aide}", f"# TYPE {nom} gauge"] + [f'{nom}{{depot="{r}"}} {v}' for r, v in vus]
    return "".join(l + "\n" for l in sortie)


def travail(a, depot, sorte, titre, corps, sigs, ids, d, enregistrer):
    """Ouvre le ticket et le fait traiter par l'agent, sous le même verrou que les tickets confiés par une personne."""
    with open(os.path.join(a.ETAT, "verrou"), "w") as v:
        fcntl.flock(v, fcntl.LOCK_EX)
        t = a.api("POST", f"/repos/{a.ORG}/{depot}/issues", {"title": titre, "body": corps})
        d[sorte], d["vus"] = {"ticket": t["number"], "le": int(time.time())}, (d["vus"] + sigs)[-500:]
        enregistrer()   # avant le travail : une nuit interrompue ne rouvre pas le même ticket
        a.traiter({**t, "repository": {"name": depot}}, ids, confie="hibou-dev")
        if sorte == "tests":
            pr = a.pr_du_ticket(depot, t["number"])
            hors = [f["filename"] for f in a.api("GET", f"/repos/{a.ORG}/{depot}/pulls/{pr['number']}/files?limit=50") or [] if not est_test(f["filename"]) and f["filename"] != ".gitignore"] if pr else []
            if hors:
                a.commenter(depot, pr["number"], "À vérifier : cette pull request devait seulement ajouter des tests, elle change aussi "
                            + ", ".join(f"`{f}`" for f in hors[:10]) + ".")


def ticket_ouvert(a, depot, n):
    try:
        return a.api("GET", f"/repos/{a.ORG}/{depot}/issues/{n}")["state"] == "open"
    except a.urllib.error.HTTPError as x:
        if x.code != 404:
            raise
        return False   # ticket effacé


def analyser(a, depot):
    """Résultat de « --relever » sur la branche principale, dans un conteneur jetable."""
    bases = [x for b in ("trivy", "semgrep") if os.path.exists(f"/srv/hibou/{b}/date") for x in ("-v", f"/srv/hibou/{b}:/{b}:ro")]
    nom = f"hibou-agent-nuit-{int(time.time())}"
    try:
        r = subprocess.run(["docker", "run", "--rm", "--name", nom, "--network", "hibou-forge_default", "--cap-drop", "ALL", "--security-opt",
                            "no-new-privileges:true", "--pids-limit", "4096", "-v", "/srv/hibou/ssh:/home/node/.ssh:ro",
                            "-v", f"{os.path.abspath(__file__)}:/nuit.py:ro", *bases,
                            "-e", "TRIVY_CACHE_DIR=/trivy", "-e", "TRIVY_CACHE_BACKEND=memory", "-e", "TRIVY_SKIP_DB_UPDATE=true", "-e", "TRIVY_SKIP_CHECK_UPDATE=true",
                            "-e", "TRIVY_OFFLINE_SCAN=true", "--entrypoint", "python3", "hibou/opencode:actuel", "-I", "/nuit.py", "--relever",
                            f"git@forge.{a.DOMAINE}:{a.ORG}/{depot}.git"], capture_output=True, text=True, timeout=3000)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", nom], capture_output=True)   # tuer « docker run » ne retire pas le conteneur
        raise
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        raise RuntimeError(r.stderr.strip()[-200:] or "aucun résultat") from None


def main():
    sp = importlib.util.spec_from_file_location("agent", os.path.join(ICI, "agent_etiquette.py"))
    a = importlib.util.module_from_spec(sp); sp.loader.exec_module(a)
    fichier, ids = os.path.join(a.ETAT, "nuit.json"), a.etiquettes()
    try:
        etat = json.load(open(fichier))
    except (OSError, ValueError):
        etat = {}

    def enregistrer():
        json.dump(etat, open(fichier + ".tmp", "w")); os.replace(fichier + ".tmp", fichier)
        if os.path.isdir(METRIQUES):
            open(f"{METRIQUES}/projets.tmp", "w").write(tableau(etat)); os.replace(f"{METRIQUES}/projets.tmp", f"{METRIQUES}/projets.prom")

    def versions(genre, paquet):
        genre = TRIVY_FORGE.get(genre)
        r = a.api("GET", f"/packages/{a.ORG}?type={genre}&q={a.urllib.parse.quote(paquet)}&limit=50") if genre else []
        return [p["version"] for p in r or [] if p["name"].lower().replace("_", "-") == paquet.lower().replace("_", "-")]

    depots, page = [], 1
    while lot := a.api("GET", f"/orgs/{a.ORG}/repos?limit=50&page={page}"):
        depots += [r["name"] for r in lot if not (r.get("archived") or r.get("template") or r.get("empty") or EXCLUS.match(r["name"]))]
        page += 1
    for parti in set(etat) - set(depots):   # projet effacé, archivé ou renommé
        del etat[parti]
    n, tard = 0, lambda: FIN <= time.localtime().tm_hour < 20
    # Le dépôt servi il y a le plus longtemps d'abord : une nuit courte n'en oublie aucun.
    for depot in sorted(depots, key=lambda r: max([x["le"] for x in etat.get(r, {}).values() if isinstance(x, dict)], default=0)):
        d, libres = etat.setdefault(depot, {"vus": []}), []
        for sorte in ("failles", "tests", "lenteurs", "menage"):
            der = d.get(sorte)
            if not der or time.time() - der["le"] >= SEMAINE - 7200:
                libres.append(sorte)
        if not libres:
            continue
        if tard():
            print("Heure de fin atteinte : la suite la nuit prochaine."); break
        try:
            libres = [s for s in libres if s not in d or not ticket_ouvert(a, depot, d[s]["ticket"])]
            if not libres:
                continue
            vu, nouveau = analyser(a, depot), lambda x: x not in d["vus"]
            choix = [f for f in vu["failles"] if nouveau(f["sig"]) and corrigeable(f, versions)][:5] if "failles" in libres else []
            fichiers = [c for c in vu["tests"] if nouveau(c)] if "tests" in libres else []
            d["part"] = vu.get("part")
            sales = [p for p in vu.get("menage", []) if nouveau(p["sig"])][:1] if "menage" in libres else []
        except Exception as x:  # noqa: BLE001 : un dépôt en échec n'arrête pas la nuit
            print(f"{depot} : analyse impossible ({x.__class__.__name__}: {str(x)[-200:]})"); continue
        lentes = []
        if "lenteurs" in libres:
            try:
                durees = mesurer(a, depot)
                d["lente"] = round(max(durees.values()) / 1000, 3) if durees else None
                lentes = [(p, ms) for p, ms in sorted(durees.items(), key=lambda x: -x[1]) if ms > 1000 and nouveau(f"lente|{p}")][:1]
            except Exception as x:  # noqa: BLE001 : sans mesure, les autres travaux se font
                print(f"{depot} : pages non mesurées ({x.__class__.__name__}: {str(x)[-200:]})")
        for sorte, quoi, sigs in (("failles", choix, [f["sig"] for f in choix]), ("tests", fichiers, fichiers[:1]),
                                  ("lenteurs", lentes, [f"lente|{p}" for p, _ in lentes]), ("menage", sales, [p["sig"] for p in sales])):
            if quoi and not tard():
                titre, corps = (ticket_failles(quoi) if sorte == "failles" else ticket_tests(quoi[0]) if sorte == "tests" else ticket_lenteur(*quoi[0]) if sorte == "lenteurs"
                                else ticket_menage(quoi[0], d["part"]))
                try:
                    travail(a, depot, sorte, titre, corps, sigs, ids, d, enregistrer); n += 1
                except Exception as x:  # noqa: BLE001 : un dépôt en échec n'arrête pas la nuit
                    print(f"{depot} : {sorte} en échec ({x.__class__.__name__}: {str(x)[:200]})")
    enregistrer()
    print(f"BILAN depots={len(depots)} travaux={n}")
    return 0


if __name__ == "__main__":
    sys.exit(relever(sys.argv[2]) if sys.argv[1:2] == ["--relever"] else main())
