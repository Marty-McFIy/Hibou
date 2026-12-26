"""Hibou : aperçu des pull requests (N816) et leurs lenteurs (N821), lancé chaque minute sur forge par hibou-apercus.

Pour chaque pull request ouverte d'un projet qui sait se lancer (hibou-app) : l'application de la branche tourne dans un conteneur, à l'adresse
https://<projet>-<numéro>.apercu.<domaine>, réservée à l'équipe dev. Refaite à chaque envoi, retirée quand la pull request se ferme.
Le code d'une branche n'est pas sûr. Il arrive ici en archive, sans clé ni jeton de forge ; il est ouvert et préparé dans un conteneur jetable qui n'a que la lecture
des paquets, comme la CI ; il tourne ensuite sur un réseau à lui, sans sortie, où seul Caddy entre. Mémoire et processeur bornés.
Bibliothèque standard seulement.
"""
import hashlib, json, os, re, shutil, subprocess, sys, time, urllib.parse, urllib.request

ENV = dict(l.rstrip("\n").split("=", 1) for l in open(os.environ.get("HIBOU_AGENT_ENV", "/srv/hibou/opencode.env")) if "=" in l and not l.startswith("#"))
API = "http://127.0.0.1:3000/api/v1"
ORG = ENV.get("FORGEJO_ORG", "hibou")
H = {"Authorization": f"token {ENV['FORGEJO_TOKEN']}", "Content-Type": "application/json"}
DOMAINE = ENV.get("FORGEJO_URL", "https://forge.hibou.lan").split("//", 1)[-1].split("/", 1)[0].split(".", 1)[-1]
MAXI = int(os.environ.get("HIBOU_APERCUS", "3"))   # aperçus ouverts à la fois : les pull requests envoyées le plus récemment
DOSSIER, IMAGE = "/srv/hibou/apercus", "hibou/opencode:actuel"
ETAT = os.path.join(DOSSIER, "etat.json")
EXCLUS = re.compile(r"^(hibou-|modele-)")
MARQUE = "<!-- hibou-apercu -->"
BORNES = ["--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--pids-limit", "512", "--memory", "1g", "--memory-swap", "1g", "--cpus", "1", "--label", "hibou.apercu=1"]

# Paquets par le miroir de forge, avec le jeton en lecture seule de la CI.
CI = "/srv/hibou/paquets-ci"
PAQUETS = ["--env-file", "/srv/hibou/apercus.env"] + [x for v in ("/srv/hibou/ca-bundle.crt:/etc/hibou/ca-bundle.crt", f"{CI}:/etc/hibou/paquets", f"{CI}/npmrc:/home/node/.npmrc",
                                                                  f"{CI}/settings.xml:/etc/maven/settings.xml", f"{CI}/NuGet.Config:/nuget.config", f"{CI}/cargo.toml:/.cargo/config.toml")
                                                      for x in ("-v", v + ":ro")]


def api(m, p, corps=None):
    r = urllib.request.Request(API + p, method=m, headers=H, data=json.dumps(corps).encode() if corps is not None else None)
    with urllib.request.urlopen(r, timeout=60) as f:
        d = f.read()
        return json.loads(d) if d else None


def nom_dns(depot, n):
    """Nom de site valable et unique : 63 caractères au plus, minuscules, chiffres et tirets. Fonction pure, testée par autotest."""
    s = re.sub(r"[^a-z0-9]+", "-", depot.lower()).strip("-") or "projet"
    # Deux projets au même nom une fois simplifié (« a.b » et « a-b ») : leur vrai nom les départage.
    if s != depot:
        s += "-" + hashlib.sha256(depot.encode()).hexdigest()[:4]
    return f"{s[:50].strip('-')}-{n}"


def choisir(ouvertes, etat, maxi):
    """(à garder, à refaire) parmi les pull requests ouvertes, les plus récentes d'abord. Fonction pure, testée par autotest.

    ouvertes : [{cle, sha, maj}] ; etat : {cle: {sha, code}} ; code 3 : le projet ne sait pas se lancer, il ne prend pas de place.
    """
    garder, refaire = [], []
    for p in sorted(ouvertes, key=lambda p: p["maj"], reverse=True):
        vu = etat.get(p["cle"], {})
        if vu.get("sha") == p["sha"] and vu.get("code") == 3:
            continue
        if len(garder) >= maxi:
            break
        garder.append(p["cle"])
        if vu.get("sha") != p["sha"]:
            refaire.append(p)
    return garder, refaire


def docker(*a, delai=120):
    try:
        r = subprocess.run(["docker", *a], capture_output=True, text=True, errors="replace", timeout=delai)
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, "délai dépassé"


def retirer(nom):
    docker("rm", "-f", f"apercu-{nom}", f"apercu-{nom}-prep")
    shutil.rmtree(os.path.join(DOSSIER, nom), ignore_errors=True)


def dire(depot, n, texte):
    """Un seul message par pull request, réécrit : une notification au premier aperçu, pas à chaque envoi."""
    base = f"/repos/{ORG}/{depot}/issues"
    corps = f"{MARQUE}\n{texte}"
    ancien = next((c for c in api("GET", f"{base}/{n}/comments") or [] if (c.get("body") or "").startswith(MARQUE) and (c.get("user") or {}).get("login") == "hibou-dev"), None)
    if not ancien:
        api("POST", f"{base}/{n}/comments", {"body": corps})
    elif ancien["body"] != corps:
        api("PATCH", f"{base}/comments/{ancien['id']}", {"body": corps})


def archive(depot, sha, fichier):
    q = urllib.request.Request(f"{API}/repos/{ORG}/{depot}/archive/{sha}.tar.gz", headers=H)
    with urllib.request.urlopen(q, timeout=300) as r, open(fichier, "wb") as f:
        shutil.copyfileobj(r, f)


def ouvrir(p):
    """Prépare et lance l'aperçu. Rend le code : 0 ouvert, 3 projet sans application, autre : échec dit dans la pull request."""
    depot, n, sha, nom = p["depot"], p["n"], p["sha"], nom_dns(p["depot"], p["n"])
    retirer(nom)
    d = os.path.join(DOSSIER, nom)
    for s in ("app", "main"):
        os.makedirs(f"{d}/{s}"); os.chown(f"{d}/{s}", 1000, 1000)
    archive(depot, sha, f"{d}/app.tar.gz"); archive(depot, p["base"], f"{d}/main.tar.gz")
    code, sortie = docker("run", "--rm", "--name", f"apercu-{nom}-prep", "--network", "hibou-forge_default", *BORNES, "-v", f"{d}:/apercu", "-w", "/apercu/app",
                          *PAQUETS, "--entrypoint", "sh", IMAGE, "-c", "tar xzf ../app.tar.gz --strip-components=1 && exec hibou-app preparer", delai=900)
    bout = lambda t: "\n".join(l[:300] for l in t.splitlines()[-25:]).replace("```", "")
    if code == 3:
        retirer(nom); return 3
    if code == 0:
        code, sortie = docker("run", "-d", "--name", f"apercu-{nom}", "--network", "hibou-apercus", "--restart", "unless-stopped", *BORNES,
                              "-v", f"{d}/app:/apercu", "-w", "/apercu", "--entrypoint", "hibou-app", IMAGE, "servir")
        for _ in range(65):
            if code:
                break
            _, sortie = docker("logs", "--tail", "40", f"apercu-{nom}")
            if "Application prête" in sortie:
                break
            if docker("inspect", "-f", "{{.RestartCount}}", f"apercu-{nom}")[1] not in ("0", ""):
                code = 1; break
            time.sleep(2)
        else:
            code = 1
    if code:
        dire(depot, n, f"Aperçu impossible pour `{sha[:10]}` : l'application ne démarre pas.\n\n```\n{bout(sortie)}\n```\n\n"
                       "Si la commande trouvée n'est pas la bonne, écris-la dans `.hibou/demarrer` (elle écoute sur le port `$PORT`).")
        docker("rm", "-f", f"apercu-{nom}")
        return 1
    texte = f"**Aperçu prêt** : https://{nom}.apercu.{DOMAINE} (version `{sha[:10]}`, équipe dev). Il suit chaque envoi et disparaît à la fermeture."
    dire(depot, n, texte)
    lent = lenteurs(p, d, nom)
    if lent:
        dire(depot, n, texte + "\n\n" + lent)
    return 0


def lenteurs(p, d, nom):
    """N821 : les mêmes pages, mesurées sur la branche principale puis sur celle-ci, dans le même conteneur. Texte à ajouter, ou ""."""
    code, sortie = docker("run", "--rm", "--name", f"apercu-{nom}-prep", "--network", "hibou-forge_default", *BORNES, "-v", f"{d}:/apercu", "-w", "/apercu/main",
                          *PAQUETS, "--entrypoint", "sh", IMAGE, "-c", "tar xzf ../main.tar.gz --strip-components=1 && cp -r /apercu/app /tmp/app && cd /tmp/app && exec hibou-mesurer /apercu/main", delai=900)
    shutil.rmtree(f"{d}/main", ignore_errors=True)
    if code == 1 and "| Page |" in sortie:
        return "**Plus lent qu'avant** : à regarder avant de fusionner.\n\n" + "\n".join(l for l in sortie.splitlines() if l.startswith("|"))
    if code not in (0, 1, 3):
        print(f"{p['cle']} : lenteurs non mesurées ({sortie[-200:]})")
    return ""


def main():
    os.makedirs(DOSSIER, mode=0o755, exist_ok=True)
    try:
        etat = json.load(open(ETAT))
    except (OSError, ValueError):
        etat = {}

    def garder():
        json.dump(etat, open(ETAT + ".tmp", "w")); os.replace(ETAT + ".tmp", ETAT)

    ouvertes = []
    if MAXI:
        for t in api("GET", f"/repos/issues/search?owner={ORG}&state=open&type=pulls&limit=100") or []:
            depot, n = t["repository"]["name"], t["number"]
            if EXCLUS.match(depot):
                continue
            cle = f"{depot}#{n}"
            vu = etat.setdefault(cle, {"sha": "", "tete": "", "envoi": 0})
            if vu.get("maj") != t["updated_at"]:
                pr = api("GET", f"/repos/{ORG}/{depot}/pulls/{n}")
                if (pr["head"].get("repo") or {}).get("id") != pr["base"]["repo"]["id"]:   # branche d'une copie personnelle : pas lancée ici
                    del etat[cle]; continue
                if vu["tete"] != pr["head"]["sha"]:
                    vu |= {"tete": pr["head"]["sha"], "envoi": int(time.time())}
                vu |= {"maj": t["updated_at"], "base": pr["merge_base"]}
            ouvertes.append({"cle": cle, "depot": depot, "n": n, "sha": vu["tete"], "base": vu["base"], "maj": vu["envoi"]})
    gardes, refaire = choisir(ouvertes, etat, MAXI)
    for cle in list(etat):
        depot, n = cle.rsplit("#", 1)
        ferme = cle not in {p["cle"] for p in ouvertes}
        if ferme:
            retirer(nom_dns(depot, n)); del etat[cle]
        elif cle not in gardes and etat[cle].get("code") == 0:
            retirer(nom_dns(depot, n))
            etat[cle] |= {"sha": "", "code": 2}   # refait dès qu'une place se libère
            dire(depot, int(n), f"Aperçu fermé pour l'instant : {MAXI} à la fois, ceux des envois les plus récents. Il revient dès qu'une place se libère.")
    garder()
    for p in refaire[:1]:   # un par passage : la forge reste disponible pour le reste
        try:
            code = ouvrir(p)
        except Exception as x:  # noqa: BLE001 : une pull request en échec n'arrête pas les autres
            print(f"{p['cle']} : aperçu en échec ({x.__class__.__name__}: {str(x)[:200]})"); code = 1
        etat[p["cle"]] |= {"sha": p["sha"], "code": code}
        garder()
        print(f"{p['cle']} : {({0: 'aperçu ouvert', 3: 'pas d’application à lancer'}).get(code, 'aperçu en échec')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
