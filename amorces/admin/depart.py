"""Hibou : ce qui repose sur une personne, à confier avant son départ (N833). Sur forge, lu par la page d'administration
et par « hibou comptes ».

    python3 -I depart.py lister <identifiant>            rien n'est touché
    python3 -I depart.py confier <identifiant> <autre>   tickets et pages confiés ; compte Forgejo sur l'entrée (nom:mot de passe)

Lecture : base de Forgejo, dépôt hibou-docs, base du chat (nombre de tâches planifiées, jamais leur texte) et espace de travail de
l'agent, par son conteneur : un dépôt écrit par quelqu'un d'autre ne s'ouvre jamais avec les droits de forge.
"""
import base64
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import urllib.request

FORGEJO = os.environ.get("HIBOU_FORGEJO_DB", "/srv/forgejo/data/gitea/gitea.db")
WEBUI = os.environ.get("HIBOU_WEBUI_DB", "/var/lib/docker/volumes/hibou-forge_open-webui/_data/webui.db")
DEPOTS = os.environ.get("HIBOU_FORGEJO_DEPOTS", "/srv/forgejo/data/git/repositories")
API = os.environ.get("HIBOU_FORGEJO_API", "http://127.0.0.1:3000/api/v1")
DOCS, RESERVES = "hibou/hibou-docs", "hibou-equipes"   # pages communes ; un dépôt par équipe pour ses pages réservées (N844)
NOM = re.compile(r"[a-z0-9][a-z0-9._-]{1,39}")
SERVICE = re.compile(r"(hibou|essai)-")
# Dans le conteneur de l'agent : « dossier fichiers-modifiés commits-jamais-poussés », pour les dépôts où il reste du travail.
TRAVAIL = r"""cd /workspace && for d in */.git; do d=${d%/.git}; [ -d "$d/.git" ] || continue
f=$(git -C "$d" status --porcelain 2>/dev/null | wc -l); c=$(git -C "$d" log --oneline --branches --not --remotes 2>/dev/null | wc -l)
[ -n "$(git -C "$d" remote)" ] || c=$((c - 1)); [ "$f" -le 0 ] && [ "$c" -le 0 ] || echo "$d $f $c"; done"""


def lire(fichier, requete, *valeurs):
    """Lignes, ou None si la base est absente ou illisible."""
    try:
        b = sqlite3.connect(f"file:{fichier}?mode=ro", uri=True, timeout=10)
        try:
            return b.execute(requete, valeurs).fetchall()
        finally:
            b.close()
    except sqlite3.Error:
        return None


def git(*args, depot=DOCS):
    r = subprocess.run(["git", "-c", "safe.directory=*", "-c", "core.quotePath=false", "--git-dir", f"{DEPOTS}/{depot}.git", *args], capture_output=True, timeout=60)
    return r.stdout.decode(errors="replace") if r.returncode == 0 else ""


def depots_docs():
    d = f"{DEPOTS}/{RESERVES}"
    return [DOCS] + [f"{RESERVES}/{x[:-4]}" for x in (sorted(os.listdir(d)) if os.path.isdir(d) else []) if x.endswith(".git") and not x.endswith(".wiki.git")]


def ou(page):
    """« hibou-equipes/rh : docs/x.md » → (dépôt, chemin) ; un chemin seul est dans hibou-docs. Fonction pure."""
    d, s, p = page.partition(" : ")
    return (d, p) if s and d.startswith(RESERVES + "/") else (DOCS, page)


def travail(sortie):
    """Lignes du conteneur → [{depot, fichiers, commits}]. Il appartient à la personne : rien n'en est repris tel quel. Fonction pure."""
    r = [re.fullmatch(r"([A-Za-z0-9._-]{1,100}) +([0-9]{1,6}) +(-?[0-9]{1,6})", x.strip()) for x in sortie.splitlines()[:100]]
    return [{"depot": m.group(1), "fichiers": int(m.group(2)), "commits": max(0, int(m.group(3)))} for m in r if m]


def lister(nom):
    """→ ce qui repose sur la personne ; une clé à None n'a pas pu être lue."""
    fiche = 'SELECT r.owner_name || "/" || r.name, i."index", i.name, i.is_pull FROM issue i JOIN repository r ON r.id = i.repo_id '
    ouverts = " AND i.is_closed = 0 AND r.is_archived = 0 ORDER BY 1, 2"
    qui = "(SELECT id FROM user WHERE lower_name = ?)"

    def tickets(suite):
        x = lire(FORGEJO, fiche + suite + ouverts, nom)
        return None if x is None else [{"depot": d, "n": n, "titre": t, "pr": bool(p)} for d, n, t, p in x]
    r = {"assignes": tickets(f"WHERE i.id IN (SELECT issue_id FROM issue_assignees WHERE assignee_id = {qui})"),
         "pr": tickets(f"WHERE i.is_pull = 1 AND i.poster_id = {qui}"),
         "relectures": tickets(f"WHERE i.id IN (SELECT issue_id FROM review WHERE type = 4 AND reviewer_id = {qui})")}
    d = lire(FORGEJO, "SELECT owner_name || '/' || name FROM repository WHERE lower(owner_name) = ? AND lower_name != 'poste-opencode' ORDER BY 1", nom)
    r["depots"] = None if d is None else [x for (x,) in d]
    motif = "^responsable:[ \"']*" + re.escape(nom) + "[ \"']*(#.*)?$"
    r["pages"] = [("" if d == DOCS else d + " : ") + x.split(":", 1)[1] for d in depots_docs()
                  for x in git("grep", "-l", "-i", "-E", motif, "main", "--", "*.md", depot=d).splitlines()]
    if os.path.isdir(f"{DEPOTS}/{DOCS}.git") and not git("rev-parse", "main"):   # dépôt présent mais illisible ; absent : pas de documentation
        r["pages"] = None
    m = lire(FORGEJO, "SELECT lower(email) FROM user WHERE lower_name = ?", nom)
    t = lire(WEBUI, "SELECT count(*) FROM automation WHERE user_id IN (SELECT id FROM user WHERE lower(email) = ?)", m[0][0]) if m else None
    r["taches"] = t[0][0] if t else None
    try:
        s = subprocess.run(["docker", "exec", f"hibou-forge-opencode-{nom}-1", "sh", "-c", TRAVAIL], capture_output=True, text=True, errors="replace", timeout=60)
        r["travail"] = travail(s.stdout) if s.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        r["travail"] = None
    return r


def pl(n, mot):
    return f"{n} {mot}" + ("s" if n > 1 else "")


def phrases(r):
    """→ lignes à lire. Rien sur ce qui est vide ; ce qui n'a pas pu être lu est dit. Fonction pure."""
    ref = lambda x: f"{x['depot']}#{x['n']}"   # noqa: E731
    suite = lambda l: ", ".join(l[:12]) + (f" et {len(l) - 12} de plus" if len(l) > 12 else "")   # noqa: E731
    o = []
    if r["assignes"]:
        o.append(f"{pl(len(r['assignes']), 'ticket')} à son nom : {suite([ref(x) for x in r['assignes']])}.")
    if r["pages"]:
        o.append(f"{pl(len(r['pages']), 'page')} de documentation dont le responsable est cette personne : {suite(r['pages'])}.")
    if r["pr"]:
        o.append(f"{pl(len(r['pr']), 'pull request')} de sa main, à finir ou à fermer : {suite([ref(x) for x in r['pr']])}.")
    if r["relectures"]:
        o.append(f"{pl(len(r['relectures']), 'relecture')} attendue de sa part : {suite([ref(x) for x in r['relectures']])}.")
    if r["travail"]:
        o.append("Travail jamais poussé dans son espace de code : " + suite([f"{x['depot']} ({pl(x['fichiers'], 'fichier')}, {pl(x['commits'], 'commit')})" for x in r["travail"]]) + ".")
    if r["depots"]:
        o.append(f"{pl(len(r['depots']), 'dépôt')} à son nom, à transférer dans Forgejo s’il sert à l’équipe : {suite(r['depots'])}.")
    if r["taches"]:
        o.append(f"{pl(r['taches'], 'tâche')} du chat qu’elle a programmée, à refaire par quelqu’un d’autre.")
    if r["assignes"] is None:
        o.append("La base de Forgejo n’a pas pu être lue : liste incomplète.")
    if r["pages"] is None:
        o.append("La documentation n’a pas pu être lue : pages de cette personne inconnues.")
    return o


def confier_page(texte, nom, autre):
    """En-tête YAML seul : « responsable: » passe à l'autre personne, le reste de la ligne et de la page ne bouge pas. Fonction pure."""
    m = re.match(r"---\r?\n.*?\r?\n---\r?(?:\n|$)", texte, re.S)
    if not m:
        return texte
    return re.sub(rf"(?mi)^(responsable:[ \"']*){re.escape(nom)}(?=[ \"']*(?:#.*)?\r?$)", lambda x: x.group(1) + autre, m.group(0), count=1) + texte[m.end():]


def confier(nom, autre, compte, r=None):
    """Tickets réassignés un à un, pages par une seule pull request à relire. → (faits, refusés)."""
    entete = {"Authorization": "Basic " + base64.b64encode(compte.encode()).decode(), "Content-Type": "application/json"}

    def api(methode, chemin, corps=None):
        q = urllib.request.Request(API + chemin, method=methode, headers=entete, data=None if corps is None else json.dumps(corps).encode())
        with urllib.request.urlopen(q, timeout=60) as rep:
            return json.loads(rep.read() or b"{}")
    r, faits, refus = r or lister(nom), [], []
    for x in r["assignes"] or []:
        autres = [a for (a,) in lire(FORGEJO, 'SELECT u.lower_name FROM issue_assignees s JOIN user u ON u.id = s.assignee_id JOIN issue i ON i.id = s.issue_id '
                                     'JOIN repository r ON r.id = i.repo_id WHERE r.owner_name || "/" || r.name = ? AND i."index" = ?', x["depot"], x["n"]) or []]
        try:
            # Vérifié avant : Forgejo retire l'ancienne personne, puis refuse la nouvelle si elle n'a pas accès au dépôt.
            if autre not in {a["login"].lower() for a in api("GET", f"/repos/{x['depot']}/assignees")}:
                raise ValueError
            api("PATCH", f"/repos/{x['depot']}/issues/{x['n']}", {"assignees": sorted({autre, *autres} - {nom})})
            faits.append(f"{x['depot']}#{x['n']}")
        except (OSError, ValueError):
            refus.append(f"{x['depot']}#{x['n']}")
    par_depot = {}
    for d, p in map(ou, r["pages"] or []):
        fichiers = par_depot.setdefault(d, [])
        avant = git("show", f"main:{p}", depot=d)
        apres = confier_page(avant, nom, autre)
        if apres != avant:
            fichiers.append({"operation": "update", "path": p, "sha": git("rev-parse", f"main:{p}", depot=d).strip(), "content": base64.b64encode(apres.encode()).decode()})
    for d, fichiers in par_depot.items():
        if not fichiers:
            continue
        titre, branche = f"Pages de {nom} confiées à {autre}", f"responsable/{nom}-{time.strftime('%Y%m%d%H%M%S')}"
        try:
            api("POST", f"/repos/{d}/contents", {"branch": "main", "new_branch": branche, "message": titre, "files": fichiers})
            n = api("POST", f"/repos/{d}/pulls", {"head": branche, "base": "main", "title": titre, "assignees": [autre],
                                                     "body": f"{nom} quitte l’équipe. Relis, puis fusionne : {autre} devient responsable de ces pages."})["number"]
            faits.append(f"{pl(len(fichiers), 'page')}, par la pull request {d}#{n} à fusionner")
        except (OSError, ValueError, KeyError):
            refus.append(pl(len(fichiers), "page"))
    return faits, refus


def main():
    action, nom = sys.argv[1], sys.argv[2].lower()
    if not NOM.fullmatch(nom):
        sys.exit("Identifiant refusé.")
    if action == "lister":
        print("\n".join(phrases(lister(nom))))
        return
    autre = sys.argv[3].lower()
    ok = lire(FORGEJO, "SELECT 1 FROM user WHERE lower_name = ? AND type = 0 AND is_active = 1 AND prohibit_login = 0", autre)
    if not NOM.fullmatch(autre) or autre == nom or SERVICE.match(autre) or not ok:
        sys.exit(f"{autre} n’a pas de compte actif dans Forgejo : rien n’est confié.")
    faits, refus = confier(nom, autre, sys.stdin.readline().rstrip("\n"))
    if faits:
        print(f"Confié à {autre} : " + ", ".join(faits) + ".")
    if refus:
        print(f"Pas confié, {autre} n’a peut-être pas accès au dépôt : " + ", ".join(refus) + ". À faire dans Forgejo.")
    if not faits and not refus:
        print("Aucun ticket ni page à confier.")


assert confier_page("---\ntitre: A\nresponsable: Emma   # chargée\n---\nresponsable: emma\n", "emma", "bob") == "---\ntitre: A\nresponsable: bob   # chargée\n---\nresponsable: emma\n"
assert confier_page("---\nresponsable: emmanuel\n---\n", "emma", "bob") == "---\nresponsable: emmanuel\n---\n" and confier_page("responsable: emma\n", "emma", "bob") == "responsable: emma\n"
assert confier_page("---\r\nresponsable: \"emma\"\r\n---\r\nx", "emma", "bob") == "---\r\nresponsable: \"bob\"\r\n---\r\nx"
assert travail("api 2 3\n$(x) 1 1\nneuf 1 -1\n") == [{"depot": "api", "fichiers": 2, "commits": 3}, {"depot": "neuf", "fichiers": 1, "commits": 0}]
_v = {"assignes": [], "pages": [], "pr": [], "relectures": [], "travail": None, "depots": [], "taches": None}
assert phrases(_v) == [] and "incomplète" in phrases({**_v, "assignes": None})[0] and "documentation" in phrases({**_v, "pages": None})[0]
assert phrases({**_v, "assignes": [{"depot": "hibou/a", "n": k} for k in range(14)]})[0].endswith("hibou/a#11 et 2 de plus.")

if __name__ == "__main__" and os.environ.get("HIBOU_AUTOTEST") != "1":
    main()
