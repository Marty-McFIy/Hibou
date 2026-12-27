"""Hibou : pages de documentation réservées à une équipe, un dépôt par équipe (N844). Sur forge, bibliothèque standard et git.

Dépôt « hibou-equipes/<équipe> » : écrit et relu par les membres de l'équipe « <équipe> » de l'organisation hibou et par les
administrateurs. À la publication, ses pages rejoignent celles de hibou-docs, à la même adresse, pour l'équipe seulement.

    reserve.py suivre [outils]   dépôts, équipes et membres à jour ; « outils » : outils de Hibou posés aussi. Écrit « <dépôt> <commit> »
    reserve.py poser <dossier>   pages de ces dépôts (lignes de « suivre » sur l'entrée) ajoutées à une copie de hibou-docs
    reserve.py separer           pages réservées de hibou-docs rangées dans les dépôts des équipes, avec leur historique
                                 (compte administrateur de Forgejo sur l'entrée : nom:mot de passe)
"""
import base64, datetime, io, json, os, pathlib, posixpath, re, shutil, subprocess, sys, tarfile, tempfile
import urllib.error, urllib.parse, urllib.request

RACINE = os.environ.get("HIBOU_RACINE", "")
FORGE = os.environ.get("HIBOU_FORGE", "http://127.0.0.1:3000")
AMORCE = os.environ.get("HIBOU_DOCS_AMORCE", RACINE + "/usr/local/lib/hibou/docs-amorce")
SOURCE, ORG, ARCHIVES = "hibou", "hibou-equipes", "hibou-administration"
DOCS, NEUF = "hibou-docs", "hibou-docs-nouveau"
# Équipes créées par Hibou : pas de dépôt d'office. Pour l'une d'elles, il suffit de créer un dépôt de ce nom dans hibou-equipes.
TECHNIQUES = {"owners", "doc", "dev", "lecture", "relecture", "paquets", "administration"}
UNITES = ["repo.code", "repo.issues", "repo.pulls", "repo.actions"]
PROTECTION = {"rule_name": "main", "required_approvals": 1, "block_on_rejected_reviews": True, "dismiss_stale_approvals": True}
AUTEUR = {"GIT_AUTHOR_NAME": "Hibou", "GIT_AUTHOR_EMAIL": "hibou@localhost", "GIT_COMMITTER_NAME": "Hibou", "GIT_COMMITTER_EMAIL": "hibou@localhost"}
CHARTE = "docs/assets/"
SANS_TITRE = "Modification de la documentation\n"
# Posé quand la séparation est finie (reserve_installer, dans hibou).
CROCHET = f"/srv/forgejo/data/git/repositories/{SOURCE}/{DOCS}.git/hooks/pre-receive.d/hibou-reserve"
compte = ""   # « nom:mot de passe » ou « nom:jeton »

sys.path.insert(0, os.path.join(AMORCE, "outils"))
import equipes as eq   # noqa: E402 — mêmes règles que la publication


def api(methode, chemin, corps=None, au_nom_de=None, brut=False):
    """Réponse de Forgejo ; None si l'objet n'existe pas (404)."""
    entetes = {"Authorization": "Basic " + base64.b64encode(compte.encode()).decode(), "Content-Type": "application/json"}
    if au_nom_de:
        entetes["Sudo"] = au_nom_de
    r = urllib.request.Request(FORGE + "/api/v1" + chemin, None if corps is None else json.dumps(corps).encode(), entetes, method=methode)
    try:
        with urllib.request.urlopen(r, timeout=120) as f:
            t = f.read()
    except urllib.error.HTTPError as e:
        if e.code == 404 and methode in ("GET", "DELETE"):
            return None
        raise SystemExit(f"Forgejo refuse {methode} {chemin} ({e.code}) : {e.read()[:200].decode(errors='replace')}")
    except OSError as e:
        raise SystemExit(f"Forgejo injoignable ({e}).")
    return t if brut else json.loads(t) if t.strip() else {}


def liste(chemin):
    """Toutes les pages d'une liste ; un objet absent est une erreur, jamais une liste vide."""
    r, page = [], 1
    while True:
        x = api("GET", f"{chemin}{'&' if '?' in chemin else '?'}limit=50&page={page}")
        if x is None:
            raise SystemExit(f"Forgejo : {chemin} introuvable.")
        if not x or x == r[-len(x):]:   # certaines listes ignorent la page et rendent toujours la même chose
            return r
        r += x
        page += 1


def depot(org, nom):
    """Dépôt de ce nom exact : un ancien nom renvoie ailleurs."""
    d = api("GET", f"/repos/{org}/{nom}")
    return d if d and d["full_name"].lower() == f"{org}/{nom}".lower() else None


def git(dossier, *args, entree=None, texte=True, env=None):
    e = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0", **AUTEUR, **(env or {})}
    if compte:   # par l'environnement : ni dans la ligne de commande, ni dans un fichier
        e |= {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraHeader",
              "GIT_CONFIG_VALUE_0": "Authorization: Basic " + base64.b64encode(compte.encode()).decode()}
    r = subprocess.run(["git", "-C", str(dossier), "-c", "core.quotePath=false", *args], input=entree, capture_output=True, env=e)
    if r.returncode:
        raise SystemExit(f"git {args[0]} : {r.stderr.decode(errors='replace').strip()[-300:]}")
    return r.stdout.decode() if texte else r.stdout


def adresse_git(org, nom):
    return f"{FORGE}/{org}/{nom}.git"


# ─── Dépôts des équipes ────────────────────────────────────────────────────

def organisation():
    if api("GET", f"/orgs/{ORG}") is None:
        api("POST", "/orgs", {"username": ORG, "full_name": "Hibou · Pages réservées", "visibility": "private",
                              "description": "Un dépôt par équipe : ses pages de documentation réservées"})
    if not any(t["name"] == "administration" for t in liste(f"/orgs/{ORG}/teams")):
        api("POST", f"/orgs/{ORG}/teams", {"name": "administration", "description": "Administrateurs de Hibou, d’après l’équipe du même nom de l’organisation hibou",
                                           "permission": "write", "units": UNITES, "includes_all_repositories": True})


def creer(nom):
    return depot(ORG, nom) or api("POST", f"/orgs/{ORG}/repos", {
        "name": nom, "private": True, "default_branch": "main", "description": f"Pages de documentation réservées à l’équipe {nom}"})


def outils(nom):
    """Outils, workflow, gabarits et charte de cette version, posés sur main par Hibou ; les pages, elles, passent par une relecture."""
    with tempfile.TemporaryDirectory() as t:
        d = pathlib.Path(t, "d")
        git(t, "clone", "-q", adresse_git(ORG, nom), "d")
        shutil.copytree(AMORCE, d, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "README.md", "index.md"))
        if not (d / "README.md").exists():
            (d / "README.md").write_text(
                f"# Pages réservées à l’équipe {nom}\n\nCe dépôt n’est lu que par l’équipe `{nom}` et par les administrateurs.\n\n"
                "Écris une page dans `docs/`, comme dans `hibou-docs`, et propose-la par une pull request. Une fois relue et fusionnée, elle est sur "
                "le site et dans le chat, pour l’équipe seulement. Une ligne `equipes: autre-equipe` dans son en-tête la fait lire aussi à une autre "
                "équipe, sur le site et dans le chat.\n", encoding="utf-8")
        git(d, "add", "-A")
        if git(d, "status", "--porcelain"):
            git(d, "commit", "-qm", "Outils de Hibou")
            git(d, "push", "-q", "origin", "HEAD:refs/heads/main")


def equiper(nom, equipe):
    """Outils, protection de main, puis équipe : sans équipe, la préparation est reprise au passage suivant."""
    outils(nom)
    if api("GET", f"/repos/{ORG}/{nom}/branch_protections/main") is None:
        # Seul le compte administrateur de Hibou pousse sur main, pour les outils.
        api("POST", f"/repos/{ORG}/{nom}/branch_protections", {**PROTECTION, "enable_push": True, "enable_push_whitelist": True,
                                                               "push_whitelist_usernames": [compte.split(":", 1)[0]]})
    if equipe is None:
        equipe = api("POST", f"/orgs/{ORG}/teams", {"name": nom, "description": f"Équipe {nom}, d’après celle de l’organisation hibou",
                                                    "permission": "write", "units": UNITES, "includes_all_repositories": False})
    if not equipe.get("includes_all_repositories"):
        api("PUT", f"/teams/{equipe['id']}/repos/{ORG}/{nom}")
    return equipe


def membres(source, cible):
    """Mêmes personnes des deux côtés. Une équipe supprimée dans hibou ne laisse personne ici ; une liste illisible arrête tout."""
    noms = lambda t: {m["login"] for m in liste(f"/teams/{t['id']}/members")}   # noqa: E731
    voulus = {n for n in noms(source) if not n.startswith("hibou-")} if source else set()
    dans = noms(cible)
    for n in sorted(voulus - dans):
        api("PUT", f"/teams/{cible['id']}/members/{n}")
    for n in sorted(dans - voulus):
        api("DELETE", f"/teams/{cible['id']}/members/{n}")


def suivre(tout=False):
    """→ « <dépôt> <commit de main> » de chaque équipe."""
    organisation()
    r = []
    sources = {t["name"].lower(): t for t in liste(f"/orgs/{SOURCE}/teams")}
    ici = {t["name"].lower(): t for t in liste(f"/orgs/{ORG}/teams")}
    membres(sources.get("administration"), ici["administration"])
    depots = {d["name"].lower(): d for d in liste(f"/orgs/{ORG}/repos")}
    for nom in sorted(set(sources) - TECHNIQUES - set(depots)):
        depots[nom] = creer(nom)
    for nom, d in sorted(depots.items()):
        if d["archived"]:
            continue
        if tout or nom not in ici:
            ici[nom] = equiper(d["name"], ici.get(nom))
        if nom != "administration":
            membres(sources.get(nom), ici[nom])
        b = api("GET", f"/repos/{ORG}/{d['name']}/branches/main")
        if b:
            r.append(f"{d['name']} {b['commit']['id']}")
    return r


# ─── Publication ───────────────────────────────────────────────────────────

LIEN = re.compile(r"(\]\(\s*<?|^\[[^\]\n]+\]:\s*<?)([^)\s>#]+)(#[^)\s>]*)?", re.M)


def cible(page, lien):
    """Chemin dans le dépôt du fichier visé par un lien relatif ; "" sinon. Fonction pure."""
    if re.match(r"[a-z][a-z0-9+.-]*:|/", lien, re.I):
        return ""
    return posixpath.normpath(posixpath.join(posixpath.dirname(page), urllib.parse.unquote(lien)))


def ajouter(docs, reserve, equipe):
    """Pages d'un dépôt d'équipe dans une copie des pages communes → {chemin : équipes}. Une page commune n'est jamais remplacée."""
    pages, dossiers = eq.equipes(reserve)
    cites = {}   # image d'une page lue aussi par une autre équipe : elle la suit
    for p, e in pages.items():
        for m in LIEN.finditer((reserve / p).read_text(encoding="utf-8", errors="replace")):
            cites.setdefault(cible(p, m.group(2)), set()).update(e)
    vus = {}
    for f in sorted(p for p in reserve.rglob("*") if p.is_file() and not p.is_symlink()):
        rel = f.relative_to(reserve).as_posix()
        if any(x.startswith(".") for x in rel.split("/")):
            continue
        place = docs / rel
        if os.path.lexists(place) or rel == "nouveau.md":   # « Pour commencer » : la même pour tous
            if not rel.startswith("assets/"):
                print(f"{equipe} : {rel} non publiée, hibou-docs ou une autre équipe a déjà une page à cette adresse.", file=sys.stderr)
            continue
        try:
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, place)
        except OSError as e:
            print(f"{equipe} : {rel} non publiée ({e.strerror}).", file=sys.stderr)
            continue
        d = next((dossiers[x] for x in sorted(dossiers, key=len, reverse=True) if rel.startswith(x)), [])
        vus[rel] = sorted({equipe.lower(), *pages.get(rel, d), *cites.get(rel, ())})
    return vus


def poser(dossier, lignes):
    dossier = pathlib.Path(dossier)
    reservees = {}
    for l in lignes:
        nom, commit = l.split()
        with tempfile.TemporaryDirectory() as t:
            brut = api("GET", f"/repos/{ORG}/{nom}/archive/{commit}.tar.gz", brut=True)
            if brut is None:
                raise SystemExit(f"{ORG}/{nom} : archive introuvable.")
            with tarfile.open(fileobj=io.BytesIO(brut)) as a:
                a.extractall(t, [m for m in a if m.isfile() and m.name.split("/")[1:2] == ["docs"]], filter="data")
            d = next(pathlib.Path(t).glob("*/docs"), None)
            if d:
                for p in list(d.rglob("*.md")):   # la page illisible d'une équipe n'arrête pas la publication des autres
                    try:
                        p.read_text(encoding="utf-8")
                    except (OSError, ValueError):
                        print(f"{nom} : {p.relative_to(d)} non publiée, page illisible.", file=sys.stderr)
                        shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
                reservees |= ajouter(dossier / "docs", d, nom)
    (dossier / eq.LISTE).write_text(json.dumps(reservees, ensure_ascii=False), encoding="utf-8")


# ─── Pages réservées déjà dans hibou-docs ──────────────────────────────────

class Histoire:
    """Lecture d'un dépôt git nu, chaque fichier lu une seule fois."""

    def __init__(self, dossier):
        self.d, self.vus = dossier, {}

    def texte(self, sha):
        return git(self.d, "cat-file", "blob", sha, texte=False).decode("utf-8", "replace")

    def fichiers(self, commit):
        return {l.split("\t", 1)[1]: l.split("\t", 1)[0].split() for l in git(self.d, "ls-tree", "-r", "-z", commit, "--", "docs").split("\0") if l}

    def page(self, sha):
        """(équipes de l'en-tête, liens) d'une page."""
        if sha not in self.vus:
            t = self.texte(sha)
            self.vus[sha] = eq.en_tete(t), [m.group(2) for m in LIEN.finditer(t)]
        return self.vus[sha]

    def dossier(self, sha):
        if ("d", sha) not in self.vus:
            self.vus["d", sha] = eq.lignes_equipe(self.texte(sha))
        return self.vus["d", sha]

    def reservees(self, commit):
        """({chemin : équipes} des fichiers réservés, {chemins cités par une page commune})."""
        f = {p: x[2] for p, x in self.fichiers(commit).items() if x[1] == "blob"}
        dossiers = {p[:-len(".equipe")]: self.dossier(s) for p, s in f.items() if p.endswith("/.equipe")}
        r, liens, communs = {}, {}, set()
        for p, s in f.items():
            e, l = self.page(s) if p.endswith(".md") else ([], [])
            e = e or next((dossiers[d] for d in sorted(dossiers, key=len, reverse=True) if p.startswith(d) and dossiers[d]), [])
            if e and not (p.startswith(CHARTE) and dossiers.get("docs/")):   # docs/.equipe : les pages, pas la charte du site
                r[p] = e
            for c in {cible(p, x) for x in l} & set(f):
                liens.setdefault(c, e) if e else communs.add(c)
        # Image d'une page réservée : elle la suit, sauf si une page commune s'en sert aussi.
        r |= {c: e for c, e in liens.items() if c not in r and c not in communs and not c.endswith(".md")}
        return r, communs


def fiche(equipes, connues):
    """Dépôt d'une page : l'équipe la plus restreinte qui existe, sinon les administrateurs. Fonction pure."""
    e = [x.lower() for x in equipes if x.lower() in connues]
    return next((x for x in e if x not in TECHNIQUES), e[0] if e else "administration")


def extraire(source, cible_, refs, chemins, sans_titre=()):
    """Commits de ces références, limités à ces chemins, dans un dépôt neuf. sans_titre : commits dont le message est remplacé."""
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(cible_)], check=True)
    e = subprocess.Popen(["git", "-C", str(source), "fast-export", "--signed-tags=strip", "--reencode=yes", "--show-original-ids", *refs, "--", *chemins], stdout=subprocess.PIPE)
    i = subprocess.Popen(["git", "-C", str(cible_), "fast-import", "--quiet", "--force"], stdin=subprocess.PIPE)
    commit = False   # dans l'en-tête d'un commit à renommer : le prochain « data » est son message
    try:
        for l in e.stdout:
            if l.startswith(b"original-oid "):
                commit = l.split()[1].decode() in sans_titre
            elif l.startswith(b"data "):
                b = e.stdout.read(int(l[5:]))
                if commit:
                    b, commit = SANS_TITRE.encode(), False
                i.stdin.write(b"data %d\n" % len(b) + b)
                continue
            i.stdin.write(l)
        i.stdin.close()
    except BrokenPipeError:
        pass
    if e.wait() or i.wait():
        raise SystemExit("git : historique non recopié.")


def completer(d, garder, message, quand):
    """Commit de fin sur main pour que l'arbre soit exactement garder = {chemin : (mode, contenu)}. Rien si c'est déjà le cas."""
    deja = {l.split("\t", 1)[1]: tuple(l.split("\t", 1)[0].split()) for l in git(d, "ls-tree", "-r", "-z", "refs/heads/main").split("\0") if l}
    voulu = {p: (m, git(d, "hash-object", "-w", "--stdin", entree=c).strip()) for p, (m, c) in garder.items()}
    if {p: (x[0], x[2]) for p, x in deja.items()} == voulu:
        return
    with tempfile.TemporaryDirectory() as t:
        env = {"GIT_INDEX_FILE": t + "/index", "GIT_AUTHOR_DATE": quand, "GIT_COMMITTER_DATE": quand}   # date fixe : même commit si l'on recommence
        git(d, "update-index", "-z", "--index-info", entree="".join(f"{m} {s}\t{p}\0" for p, (m, s) in voulu.items()).encode(), env=env)
        c = git(d, "commit-tree", git(d, "write-tree", env=env).strip(), "-p", "refs/heads/main", "-m", message, env=env).strip()
    git(d, "update-ref", "refs/heads/main", c)


def proposer(d, ref, fichiers, qui):
    """Branche d'un seul commit sur main : fichiers = {chemin : (mode, contenu), ou None s'il est retiré}."""
    with tempfile.TemporaryDirectory() as t:
        env = {"GIT_INDEX_FILE": t + "/index", "GIT_AUTHOR_NAME": qui[0], "GIT_AUTHOR_EMAIL": qui[1], "GIT_AUTHOR_DATE": qui[2], "GIT_COMMITTER_DATE": qui[2]}
        git(d, "read-tree", "refs/heads/main", env=env)
        l = [f"{x[0]} {git(d, 'hash-object', '-w', '--stdin', entree=x[1]).strip()}\t{p}\0" if x else f"0 {'0' * 40}\t{p}\0" for p, x in fichiers.items()]
        git(d, "update-index", "-z", "--index-info", entree="".join(l).encode(), env=env)
        git(d, "update-ref", ref, git(d, "commit-tree", git(d, "write-tree", env=env).strip(), "-p", "refs/heads/main", "-m", qui[3] or "Proposition", env=env).strip())


def existe(d, ref):
    return subprocess.run(["git", "-C", str(d), "rev-parse", "-q", "--verify", ref + "^{commit}"], capture_output=True).returncode == 0


def change(d, ref):
    """La branche apporte-t-elle quelque chose à main ?"""
    return existe(d, ref) and bool(git(d, "diff", "--name-only", f"refs/heads/main...{ref}"))


def preparer(source, travail, connues, demandes):
    """Dépôts séparés, à partir d'un miroir de hibou-docs, sans rien envoyer. demandes = numéros des pull requests ouvertes.
    → None si rien n'est réservé, sinon ({équipe : dépôt nu}, dépôt nu commun, {numéro : équipes, ou None pour hibou-docs}, {numéros repris en entier})."""
    h, main = Histoire(source), "refs/heads/main"
    jamais, communs = {}, set()   # réservé à un moment, du plus ancien commit au plus récent
    for c in git(source, "rev-list", "--reverse", "--topo-order", "--all").split():
        r, k = h.reservees(c)
        jamais |= r
        communs |= k
    if not jamais:
        return None
    fin, _ = h.reservees(main)
    jamais = {p: e for p, e in (jamais | fin).items() if p in fin or p.endswith((".md", "/.equipe")) or p not in communs}
    lire = lambda x: git(source, "cat-file", "blob", x[2], texte=False)   # noqa: E731
    tout = {l.split("\t", 1)[1]: l.split("\t", 1)[0].split() for l in git(source, "ls-tree", "-r", "-z", main).split("\0") if l}
    quand = git(source, "log", "-1", "--format=%cI", main).strip()
    message = "Pages réservées : un dépôt par équipe"
    ou = {p: fiche(e, connues) for p, e in jamais.items()}
    touche = {n: set(git(source, "diff", "--name-only", f"{main}...refs/pull/{n}/head").splitlines()) for n in demandes}
    # Une demande qui touche une page réservée part dans le dépôt de l'équipe, jamais dans hibou-docs.
    vers = {n: sorted({ou[p] for p in t if p in ou}) for n, t in touche.items()}
    ref = lambda n: f"refs/pull/{n}/head"   # noqa: E731

    equipes, reprises = {}, {}
    for e in sorted(set(ou.values())):
        d = equipes[e] = pathlib.Path(travail, "equipe-" + e)
        siens = [p for p in ou if ou[p] == e]
        extraire(source, d, [main], [":(literal)" + p for p in siens])
        if not existe(d, main):   # aucune de ces pages n'a encore été fusionnée : le dépôt commence vide
            git(d, "update-ref", main, git(d, "commit-tree", git(d, "write-tree", env={"GIT_INDEX_FILE": str(d) + "/vide"}).strip(), "-m", message,
                                           env={"GIT_AUTHOR_DATE": quand, "GIT_COMMITTER_DATE": quand}).strip())
        completer(d, {p: (tout[p][0], lire(tout[p])) for p in siens if p in fin}, message, quand)
        for n in vers:
            siennes = [p for p in touche[n] if ou.get(p) == e]
            base = siennes and git(source, "merge-base", main, ref(n)).strip()
            # Page changée sur main depuis : la demande en effacerait une partie, elle est à proposer de nouveau.
            if siennes and not git(source, "diff", "--name-only", base, main, "--", *[":(literal)" + p for p in siennes]):
                f = {l.split("\t", 1)[1]: l.split("\t", 1)[0].split() for l in git(source, "ls-tree", "-r", "-z", ref(n)).split("\0") if l}
                proposer(d, ref(n), {p: (f[p][0], lire(f[p])) if p in f else None for p in siennes}, git(source, "log", "-1", "--format=%an%n%ae%n%cI%n%s", ref(n)).split("\n"))
                reprises.setdefault(n, []).append(e)

    # Un commit qui touchait aussi une page réservée garde sa partie commune, pas son message.
    siens = lambda c: {p: x for p, x in h.fichiers(c).items() if p in jamais}   # noqa: E731
    parents = [l.split() for l in git(source, "rev-list", "--parents", "--all").splitlines()]
    arbres = {c[0]: siens(c[0]) for c in parents}
    melanges = {c for c, *ps in parents if any(arbres[c] != arbres[p] for p in ps) or (not ps and arbres[c])}
    commun = pathlib.Path(travail, "commun")
    extraire(source, commun, [main] + [ref(n) for n in vers if not vers[n]], ["."] + [":(exclude,literal)" + p for p in jamais], melanges)
    garder = {}
    for p, x in tout.items():
        if p in fin:
            continue
        b = lire(x)
        if p.startswith("docs/") and p.endswith(".md"):   # lien vers une page partie : son adresse sur le site, qui ne change pas
            def lien(m, p=p):
                c = cible(p, m.group(2))
                return m.group(1) + (eq.adresse(c[5:]) if c in fin and c.endswith(".md") else m.group(2)) + (m.group(3) or "")
            b = LIEN.sub(lien, b.decode("utf-8", "surrogateescape")).encode("utf-8", "surrogateescape")
        garder[p] = (x[0], b)
    completer(commun, garder, message, quand)

    # Relu avant tout envoi : rien de réservé dans aucun commit du dépôt commun, et chaque page de main d'un côté ou de l'autre.
    n = Histoire(commun)
    for c in git(commun, "rev-list", "--all").split():
        if set(n.fichiers(c)) & set(fin) or n.reservees(c)[0]:
            raise SystemExit("Séparation incomplète : rien n’a été changé dans la forge.")
    arrives = set(git(commun, "ls-tree", "-r", "-z", "--name-only", main).split("\0"))
    for d in equipes.values():
        arrives |= set(git(d, "ls-tree", "-r", "-z", "--name-only", main).split("\0"))
    if arrives - {""} != set(tout):
        raise SystemExit("Séparation incomplète : rien n’a été changé dans la forge.")
    # Une demande qui touche aussi des pages communes n'est reprise qu'en partie : elle est signalée.
    entieres = {n for n in vers if (reprises.get(n, []) == vers[n] and not (vers[n] and touche[n] - set(ou)))}
    return equipes, commun, {n: reprises.get(n, []) if vers[n] else None for n in vers}, entieres


def finir():
    """L'ancien dépôt est chez les administrateurs : il est mis de côté, et le nouveau prend sa place. → nom de l'ancien."""
    archive = f"{DOCS}-avant-{datetime.datetime.now():%Y%m%d-%H%M%S}"
    if depot(ARCHIVES, DOCS):
        for c in liste(f"/repos/{ARCHIVES}/{DOCS}/collaborators"):
            api("DELETE", f"/repos/{ARCHIVES}/{DOCS}/collaborators/{c['login']}")
        api("PATCH", f"/repos/{ARCHIVES}/{DOCS}", {"name": archive})
        api("PATCH", f"/repos/{ARCHIVES}/{archive}", {"archived": True})
    if depot(SOURCE, NEUF):
        api("PATCH", f"/repos/{SOURCE}/{NEUF}", {"name": DOCS})
    return archive


def intact(nom, d, source):
    """Dépôt laissé par un passage arrêté : ni ticket, ni pull request, ni branche, et chaque commit vient de hibou-docs ou de Hibou."""
    if api("GET", f"/repos/{ORG}/{nom}/issues?state=all&limit=1") or len(liste(f"/repos/{ORG}/{nom}/branches")) > 1:
        return False
    auteurs = lambda x, *refs: set(git(x, "log", "--format=%an%x00%ae%x00%at", *refs).split("\n")) - {""}   # noqa: E731
    return all(a.startswith("Hibou\0hibou@localhost\0") for a in auteurs(d, "refs/heads/en-place") - auteurs(source, "--all"))


def separer():
    actuel = depot(SOURCE, DOCS)
    if actuel is None:   # arrêté en route
        finir()
        print(f"Pages réservées rangées. Ancien dépôt, complet, dans l’organisation {ARCHIVES}, administrateurs seulement. Ses pull requests ouvertes sont à proposer de nouveau.")
        return
    connues = {t["name"].lower() for t in liste(f"/orgs/{SOURCE}/teams")}
    with tempfile.TemporaryDirectory(dir=os.environ.get("HIBOU_TMP") or None) as t:
        source = pathlib.Path(t, "source.git")
        git(t, "clone", "-q", "--mirror", adresse_git(SOURCE, DOCS), str(source))
        ouvertes = {p["number"]: p for p in liste(f"/repos/{SOURCE}/{DOCS}/pulls?state=open") if not p["head"]["ref"].startswith("hibou/outils-")}
        r = preparer(source, t, connues, sorted(ouvertes))
        if r is None:
            return
        equipes, commun, vers, entieres = r
        organisation()
        for e, d in equipes.items():
            if not creer(e).get("empty", True):   # passage précédent arrêté : l'historique y est déjà, ou hibou-docs a changé depuis
                git(d, "fetch", "-q", adresse_git(ORG, e), "refs/heads/main:refs/heads/en-place")
                if not subprocess.run(["git", "-C", str(d), "merge-base", "--is-ancestor", "refs/heads/main", "refs/heads/en-place"]).returncode:
                    continue
                if not intact(e, d, source):
                    raise SystemExit(f"{ORG}/{e} sert déjà : rien n’a été changé dans hibou-docs. Mets ses pages de côté, supprime ce dépôt, puis relance la mise à jour.")
                api("DELETE", f"/repos/{ORG}/{e}")
                creer(e)
            git(d, "push", "-q", adresse_git(ORG, e), "refs/heads/main:refs/heads/main")
        suivre(True)   # équipes et membres : les pull requests y sont reprises au nom de leur auteur
        # Le nouveau dépôt est complet avant que l'ancien parte.
        if depot(SOURCE, NEUF):
            api("DELETE", f"/repos/{SOURCE}/{NEUF}")
        api("POST", f"/orgs/{SOURCE}/repos", {"name": NEUF, "private": True, "default_branch": "main", "description": actuel.get("description") or ""})
        git(commun, "push", "-q", adresse_git(SOURCE, NEUF), "refs/heads/main:refs/heads/main")
        api("POST", f"/repos/{SOURCE}/{NEUF}/branch_protections", {**PROTECTION, "enable_push": False})
        for c in liste(f"/repos/{SOURCE}/{DOCS}/collaborators"):
            droit = (api("GET", f"/repos/{SOURCE}/{DOCS}/collaborators/{c['login']}/permission") or {}).get("permission", "read")
            api("PUT", f"/repos/{SOURCE}/{NEUF}/collaborators/{c['login']}", {"permission": droit if droit in ("read", "write", "admin") else "write"})
        for t_ in liste(f"/repos/{SOURCE}/{DOCS}/teams"):   # équipe qui n'a accès qu'à certains dépôts
            if not t_.get("includes_all_repositories") and t_["name"].lower() != "owners":
                api("PUT", f"/teams/{t_['id']}/repos/{SOURCE}/{NEUF}")
        tickets = [i for i in liste(f"/repos/{SOURCE}/{DOCS}/issues?state=open&type=issues") if not i["user"]["login"].startswith("hibou-")]
        copies = [f["full_name"] for f in liste(f"/repos/{SOURCE}/{DOCS}/forks")]
        api("POST", f"/repos/{SOURCE}/{DOCS}/transfer", {"new_owner": ARCHIVES})
        archive = finir()
        perdues = [n for n in ouvertes if not (reprendre(ouvertes[n], vers[n], equipes, commun) and n in entieres)]
    print(f"Pages réservées rangées dans : {', '.join(f'{ORG}/{e}' for e in equipes)}. Ancien dépôt, complet : {ARCHIVES}/{archive}, administrateurs seulement.")
    if perdues:
        print("Pull requests à proposer de nouveau, depuis l’ancien dépôt : " + ", ".join(f"n° {n}" for n in perdues) + ".")
    if tickets:
        print(f"{len(tickets)} ticket(s) ouvert(s) restent dans l’ancien dépôt : recopie dans hibou-docs ceux qui ne parlent pas d’une page réservée.")
    if copies:
        print("Copies de l’ancien dépôt à supprimer par leur propriétaire : " + ", ".join(copies) + ".")


def reprendre(p, equipes_, depots, commun):
    """Pull request ouverte, proposée de nouveau au nom de son auteur dans le bon dépôt. → aucun refus."""
    n, complet = p["number"], True
    ref = f"refs/pull/{n}/head"
    branche = p["head"]["ref"] if (p["head"].get("repo") or {}).get("full_name", "").lower() == f"{SOURCE}/{DOCS}" else f"reprise-{n}"
    if branche == "main" or re.match(r"refs/", branche):
        branche = f"reprise-{n}"
    texte = f"{p.get('body') or ''}\n\nReprise de la pull request n° {n}, proposée par {p['user']['login']}.".strip()
    for org, nom, d in [(SOURCE, DOCS, commun)] if equipes_ is None else [(ORG, e, depots[e]) for e in equipes_]:
        if not change(d, ref):
            continue
        git(d, "push", "-q", "-f", adresse_git(org, nom), f"{ref}:refs/heads/{branche}")
        corps = {"head": branche, "base": "main", "title": p["title"], "body": texte}
        try:
            api("POST", f"/repos/{org}/{nom}/pulls", corps, au_nom_de=p["user"]["login"])
        except SystemExit:   # auteur parti, ou hors de l'équipe
            try:
                api("POST", f"/repos/{org}/{nom}/pulls", corps)
            except SystemExit:
                complet = False
    return complet


def main():
    global compte
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action == "separer":
        compte = sys.stdin.readline().rstrip("\n")
        return separer()
    e = dict(l.rstrip("\n").split("=", 1) for l in open(RACINE + "/srv/hibou/reserve.env", encoding="utf-8") if "=" in l)
    compte = f"{e['ADMIN']}:{e['JETON']}"
    if action == "suivre":
        if not os.path.exists(RACINE + CROCHET):   # séparation à faire ou à finir : rien n'est créé ici avant elle
            if api("GET", f"/orgs/{ARCHIVES}") and any(d["name"].startswith(DOCS) for d in liste(f"/orgs/{ARCHIVES}/repos")):
                sys.exit("Pages réservées : rangement à finir, relance la mise à jour.")
            return
        print("\n".join(suivre(sys.argv[2:3] == ["outils"])))
    elif action == "poser":
        poser(sys.argv[2], [l for l in sys.stdin.read().splitlines() if l.strip()])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
