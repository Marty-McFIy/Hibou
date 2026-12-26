"""Hibou : travaux de nuit de l'agent de code (N806, N807), lancés chaque soir sur forge par hibou-agent-nuit.

Pour chaque projet de l'organisation, au plus un travail par sorte et par semaine :
- « failles » : ce que Trivy et Semgrep trouvent de grave sur la branche principale, et que l'agent peut corriger ;
- « tests » : le fichier le plus souvent modifié qu'aucun test ne cite.
Chaque travail est un ticket ouvert par l'agent, traité aussitôt : il en sort une pull request, relue et fusionnée par une personne.
Une faille ou un fichier déjà proposé ne l'est jamais deux fois : fermer le ticket suffit pour dire non.
Le code des projets n'est lu que dans un conteneur jetable (« --relever ») ; ici, seulement son résultat.
"""
import fcntl, importlib.util, json, os, re, subprocess, sys, time

ICI = os.path.dirname(os.path.abspath(__file__))
SEMAINE = 7 * 86400
FIN = int(os.environ.get("HIBOU_AGENT_NUIT_FIN", "5"))   # heure après laquelle rien de neuf ne commence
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
    textes = {}
    for c in subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, errors="replace").stdout.split("\0"):
        if os.path.splitext(c)[1] in SOURCES and os.path.isfile(c) and not os.path.islink(c) and os.path.getsize(c) < 500_000:
            textes[c] = open(c, encoding="utf-8", errors="replace").read()
    t = lancer("trivy", "fs", "-q", "--scanners", "vuln,misconfig", "--severity", "HIGH,CRITICAL", "-f", "json", ".") if os.path.exists("/trivy/date") else None
    s = lancer("semgrep", "scan", "--config", "/semgrep/regles.yml", "--metrics=off", "--disable-version-check", "--quiet", "--json", ".") \
        if os.path.exists("/semgrep/regles.yml") else None
    print(json.dumps({"failles": failles(t, s), "tests": sans_test(textes, {c: commits.count(c) for c in textes})[:20]}))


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


def travail(a, depot, sorte, titre, corps, sigs, ids, d, enregistrer):
    """Ouvre le ticket et le fait traiter par l'agent, sous le même verrou que les tickets confiés par une personne."""
    with open(os.path.join(a.ETAT, "verrou"), "w") as v:
        fcntl.flock(v, fcntl.LOCK_EX)
        t = a.api("POST", f"/repos/{a.ORG}/{depot}/issues", {"title": titre, "body": corps})
        d[sorte], d["vus"] = {"ticket": t["number"], "le": int(time.time())}, (d["vus"] + sigs)[-500:]
        enregistrer()   # avant le travail : une nuit interrompue ne rouvre pas le même ticket
        a.traiter({**t, "repository": {"name": depot}}, ids, confie=True)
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

    def versions(genre, paquet):
        genre = TRIVY_FORGE.get(genre)
        r = a.api("GET", f"/packages/{a.ORG}?type={genre}&q={a.urllib.parse.quote(paquet)}&limit=50") if genre else []
        return [p["version"] for p in r or [] if p["name"].lower().replace("_", "-") == paquet.lower().replace("_", "-")]

    depots, page = [], 1
    while lot := a.api("GET", f"/orgs/{a.ORG}/repos?limit=50&page={page}"):
        depots += [r["name"] for r in lot if not (r.get("archived") or r.get("template") or r.get("empty") or EXCLUS.match(r["name"]))]
        page += 1
    n = 0
    # Le dépôt servi il y a le plus longtemps d'abord : une nuit courte n'en oublie aucun.
    for depot in sorted(depots, key=lambda r: max([x["le"] for x in etat.get(r, {}).values() if isinstance(x, dict)], default=0)):
        d, libres = etat.setdefault(depot, {"vus": []}), []
        for sorte in ("failles", "tests"):
            der = d.get(sorte)
            if not der or time.time() - der["le"] >= SEMAINE - 7200:
                libres.append(sorte)
        if not libres:
            continue
        if FIN <= time.localtime().tm_hour < 20:
            print("Heure de fin atteinte : la suite la nuit prochaine."); break
        try:
            libres = [s for s in libres if s not in d or not ticket_ouvert(a, depot, d[s]["ticket"])]
            if not libres:
                continue
            vu, nouveau = analyser(a, depot), lambda x: x not in d["vus"]
            choix = [f for f in vu["failles"] if nouveau(f["sig"]) and corrigeable(f, versions)][:5] if "failles" in libres else []
            fichiers = [c for c in vu["tests"] if nouveau(c)] if "tests" in libres else []
        except Exception as x:  # noqa: BLE001 : un dépôt en échec n'arrête pas la nuit
            print(f"{depot} : analyse impossible ({x.__class__.__name__}: {str(x)[-200:]})"); continue
        for sorte, quoi, sigs in (("failles", choix, [f["sig"] for f in choix]), ("tests", fichiers, fichiers[:1])):
            if quoi:
                titre, corps = ticket_failles(quoi) if sorte == "failles" else ticket_tests(quoi[0])
                try:
                    travail(a, depot, sorte, titre, corps, sigs, ids, d, enregistrer); n += 1
                except Exception as x:  # noqa: BLE001 : un dépôt en échec n'arrête pas la nuit
                    print(f"{depot} : {sorte} en échec ({x.__class__.__name__}: {str(x)[:200]})")
    enregistrer()
    print(f"BILAN depots={len(depots)} travaux={n}")
    return 0


if __name__ == "__main__":
    sys.exit(relever(sys.argv[2]) if sys.argv[1:2] == ["--relever"] else main())
