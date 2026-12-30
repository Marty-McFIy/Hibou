"""Hibou : notifications personnelles et première visite (1.0.0, #37 et #38), service hibou-moi de forge.

Une seule adresse, /moi/etat, en GET (réglages, avis, équipes) et en PUT (ce que la personne change). Caddy ajoute le jeton de la
session ; Forgejo dit à qui il est. Un jeton d'accès de la forge est refusé : il a des droits limités, il n'ouvre pas ceux-ci.
Chaque personne choisit ce qui la prévient ; tout est éteint au départ. Les avis se lisent sur l'accueil et dans l'espace de
travail, et partent par courriel si la personne le demande et si un relais est réglé (« hibou courriel »).
Chaque minute : pull requests à relire, réponses de l'agent (déposées par agent_etiquette.py), pages à revoir (ticket de l'inventaire).
"""
import email.utils, hmac, http.server, json, os, pathlib, re, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request

FORGE = os.environ.get("HIBOU_FORGE", "http://127.0.0.1:3000/api/v1")
PUBLIC = os.environ.get("HIBOU_FORGE_PUBLIC", "https://forge.hibou.lan")
ACCUEIL = os.environ.get("HIBOU_ACCUEIL", "https://accueil.hibou.lan")
DOCS = os.environ.get("HIBOU_DOCS_DEPOT", "hibou/hibou-docs")
LIENS = json.loads(os.environ.get("HIBOU_LIENS", "{}"))   # services installés : {"chat": url, "code": url, "docs": url, "forge": url}
JETON = os.environ.get("JETON", "")                         # administrateur, lecture seule
ETAT = pathlib.Path(os.environ.get("STATE_DIRECTORY", ".")) / "etat.json"
EVENEMENTS = pathlib.Path(os.environ.get("HIBOU_EVENEMENTS", "/srv/hibou/moi/evenements"))
SECRETS = pathlib.Path(os.environ.get("CREDENTIALS_DIRECTORY", "/nulle-part"))
RELAIS, AMONT = SECRETS / "courriel", SECRETS / "amont"
GENRES = ("pr", "agent", "page")
AVIS_MAX, JOUR = 30, 86400

verrou = threading.Lock()       # etat et equipes
etat = {"suite": 0, "evenements": [], "personnes": {}}
equipes = {}                    # {nom: {identifiant: compte}} ; vide tant que Forgejo n'a pas répondu


def lire(chemin, autorisation=None):
    r = urllib.request.Request(FORGE + chemin, headers={"Authorization": autorisation or f"token {JETON}"})
    with urllib.request.urlopen(r, timeout=20) as f:
        return json.load(f)


def tout(chemin):
    page, sep = 1, "&" if "?" in chemin else "?"
    while lot := lire(f"{chemin}{sep}limit=50&page={page}"):
        yield from lot
        page += 1


def ecrire():
    """Verrou tenu."""
    t = ETAT.with_suffix(".tmp")
    t.write_text(json.dumps(etat, ensure_ascii=False))
    t.replace(ETAT)


# ─── Règles (fonctions pures, testées par l'autotest) ───────────────────────
def personne_neuve(compte):
    return {"login": compte["login"], "courriel": compte.get("email", ""), "reglages": dict.fromkeys((*GENRES, "courriel"), False),
            "visite": False, "vus": {}, "avis": [], "lus": 0}


def ont_relu(revues):
    """Revues d'une PR → identifiants de ceux dont l'avis vaut toujours : ni redemandé, ni écarté, ni dépassé par un commit."""
    d = {}
    for v in revues:
        if v["state"] in ("APPROVED", "REQUEST_CHANGES", "REQUEST_REVIEW") and v.get("user"):
            d[str(v["user"]["id"])] = v["state"] != "REQUEST_REVIEW" and not v["stale"] and not v["dismissed"]
    return {i for i, fait in d.items() if fait}


def a_relire(prs, eq):
    """PR ouvertes → {identifiant: {clé: avis}}. Relecteurs demandés ; à défaut, l'équipe qui relit ce dépôt. Jamais l'auteur,
    ni qui a déjà donné son avis (« relu », ajouté par la ronde : Forgejo garde le relecteur parmi les demandés)."""
    r = {}
    for p in prs:
        if p.get("draft"):
            continue
        depot = p["base"]["repo"]["full_name"]
        qui = {str(u["id"]) for u in p.get("requested_reviewers") or []}
        for t in p.get("requested_reviewers_teams") or []:
            qui |= set(eq.get(t["name"].lower(), {}))
        if not qui:
            qui = set(eq.get("doc" if depot == DOCS else "dev", {}))
        for i in qui - {str(p["user"]["id"])} - p.get("relu", set()):
            r.setdefault(i, {})[f"{depot}#{p['number']}"] = {"titre": p["title"], "detail": f"{depot} · à relire", "lien": p["html_url"]}
    return r


def a_revoir(corps):
    """Tableau du ticket « Pages à revoir » → {compte: {clé: avis}}."""
    r = {}
    for titre, lien, raison, qui in re.findall(r"^\| \[(.*)\]\((\S+)\) \| (.*) \| @(\S+) \|\r?$", corps or "", re.M):
        if lien.startswith(PUBLIC + "/"):
            r.setdefault(qui.lower(), {})[lien] = {"titre": titre, "detail": f"Page à revoir · {raison}", "lien": lien}
    return r


def ajouter(p, genre, cle, avis, suite, maintenant):
    p["avis"] = [*p["avis"], {"id": suite, "genre": genre, "cle": cle, "quand": int(maintenant), "envoyer": p["reglages"]["courriel"],
                             "titre": avis["titre"][:200], "detail": avis["detail"][:200], "lien": avis["lien"]}][-AVIS_MAX:]


def avancer(p, genre, courants, suite, maintenant):
    """Un avis par élément nouveau ; ce qui n'est plus d'actualité (PR fusionnée, page revue) disparaît. Rend le compteur d'avis."""
    if not p["reglages"][genre]:
        return suite
    vus = p["vus"].get(genre)
    for cle, avis in courants.items():
        if vus is not None and cle not in vus:   # à l'activation, l'existant est réputé connu
            suite += 1
            ajouter(p, genre, cle, avis, suite, maintenant)
    p["vus"][genre] = sorted(courants)
    p["avis"] = [a for a in p["avis"] if a["genre"] != genre or a["cle"] in courants]
    return suite


def changer(p, demande):
    """Applique ce que la personne envoie ; ValueError si la demande n'a pas la forme attendue."""
    if not isinstance(demande, dict) or not demande or set(demande) - {"reglages", "visite", "lus"}:
        raise ValueError
    reglages = demande.get("reglages", {})
    if not isinstance(reglages, dict) or set(reglages) - set(p["reglages"]) or not all(isinstance(v, bool) for v in reglages.values()):
        raise ValueError
    if not isinstance(demande.get("visite", True), bool) or type(demande.get("lus", 0)) is not int:
        raise ValueError
    for genre, actif in reglages.items():
        if genre in GENRES and actif != p["reglages"][genre]:
            p["vus"].pop(genre, None)
            p["avis"] = [a for a in p["avis"] if a["genre"] != genre]
        if genre == "courriel" and not actif:
            for a in p["avis"]:
                a["envoyer"] = False
        p["reglages"][genre] = actif
    p["visite"] = demande.get("visite", p["visite"])
    p["lus"] = max(p["lus"], demande.get("lus", 0))


def lettre(avis):
    """Avis en attente → (sujet, texte)."""
    sujet = f"Hibou · {avis[0]['titre']}" if len(avis) == 1 else f"Hibou · {len(avis)} notifications"
    return sujet, "\n\n".join(f"{a['titre']}\n{a['detail']}\n{a['lien']}" for a in avis) + \
        f"\n\nTu as choisi de recevoir ces notifications par courriel. Pour changer : {ACCUEIL}/#notifications\n"


# ─── Ronde de chaque minute ─────────────────────────────────────────────────
def relever_equipes():
    n = {}
    for t in tout("/orgs/hibou/teams"):
        n[t["name"].lower()] = {str(u["id"]): {"login": u["login"], "courriel": u.get("email", "")} for u in tout(f"/teams/{t['id']}/members")}
    return n


def nouveaux_evenements():
    """[(nom du fichier, événement)] déposés par l'agent et pas encore lus."""
    r = []
    for f in sorted(EVENEMENTS.glob("*.json")):
        if f.name not in etat["evenements"]:
            try:
                e = json.loads(f.read_text())
                r.append((f.name, {k: str(e[k]) for k in ("qui", "titre", "detail", "lien")}))
            except (OSError, ValueError, KeyError):
                r.append((f.name, None))
    return r


def ronde():
    global equipes
    n = relever_equipes()
    if not any(n.values()):
        return   # réponse douteuse de Forgejo : personne n'est effacé
    with verrou:
        equipes = n
        membres = {i: c for e in n.values() for i, c in e.items()}
        partis = [i for i in etat["personnes"] if i not in membres]
        for i in partis:
            del etat["personnes"][i]
        for i, p in etat["personnes"].items():
            p.update(membres[i])
        voulus = {g for p in etat["personnes"].values() for g in GENRES if p["reglages"][g]}
    prs, pages = {}, {}
    if "pr" in voulus:
        depots = {p["repository"]["full_name"] for p in tout("/repos/issues/search?owner=hibou&type=pulls&state=open")}
        prs = a_relire([p | {"relu": ont_relu(tout(f"/repos/{d}/pulls/{p['number']}/reviews"))}
                        for d in sorted(depots) for p in tout(f"/repos/{d}/pulls?state=open")], n)
    if "page" in voulus:
        t = next((t for t in lire(f"/repos/{DOCS}/issues?state=open&type=issues&limit=50&q={urllib.parse.quote('Pages à revoir')}")
                  if t["title"] == "Pages à revoir"), None)
        pages = a_revoir(t["body"]) if t else {}
    lus, maintenant = nouveaux_evenements(), time.time()
    with verrou:
        s = etat["suite"]
        for i, p in etat["personnes"].items():
            # Case cochée pendant la lecture : traitée au prochain passage, sinon l'existant passerait pour nouveau.
            if "pr" in voulus:
                s = avancer(p, "pr", prs.get(i, {}), s, maintenant)
            if "page" in voulus:
                s = avancer(p, "page", pages.get(p["login"].lower(), {}), s, maintenant)
            for nom, e in lus:
                if e and e["qui"].lower() == p["login"].lower() and p["reglages"]["agent"]:
                    s += 1
                    ajouter(p, "agent", nom, e, s, maintenant)
            p["avis"] = [a for a in p["avis"] if a["quand"] > maintenant - 30 * JOUR]
        etat["suite"] = s
        presents = {f.name for f in EVENEMENTS.glob("*.json")}
        etat["evenements"] = sorted((set(etat["evenements"]) & presents) | {nom for nom, _ in lus})
        ecrire()
        attente = [(i, p["courriel"], [dict(a) for a in p["avis"] if a["envoyer"]]) for i, p in etat["personnes"].items()]
    envoyer(attente)


def envoyer(attente):
    if not RELAIS.exists():
        return
    import courriel   # amorces/courriel, posé à côté
    conf = json.loads(RELAIS.read_text())
    for i, adresse, avis in attente:
        if not avis:
            continue
        try:
            if not email.utils.parseaddr(adresse)[1]:
                raise ValueError("adresse vide")
            courriel.envoyer(conf, [adresse], *lettre(avis))
            faits = {a["id"] for a in avis}
        except Exception as x:   # relais ou adresse : on réessaie à chaque passage, pendant une journée
            print(f"Courriel remis à plus tard : {type(x).__name__}.", flush=True)
            faits = {a["id"] for a in avis if a["quand"] < time.time() - JOUR}
        with verrou:
            for a in etat["personnes"].get(i, {}).get("avis", []):
                if a["id"] in faits:
                    a["envoyer"] = False
            ecrire()


# ─── Page ───────────────────────────────────────────────────────────────────
def compte(autorisation):
    """Compte de la session, ou None. Seul un jeton de session (JWT signé par Forgejo) est admis."""
    genre, _, valeur = (autorisation or "").partition(" ")
    if genre.lower() != "bearer" or valeur.count(".") != 2:
        return None
    try:
        return lire("/user", autorisation)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return None
        raise


def vue(p, i):
    noms = sorted(n for n, m in equipes.items() if i in m)
    return {"login": p["login"], "courriel": p["courriel"], "equipes": noms, "reglages": p["reglages"], "relais": RELAIS.exists(), "visite": p["visite"],
            "liens": LIENS, "avis": [{k: a[k] for k in ("id", "titre", "detail", "lien", "quand")} | {"lu": a["id"] <= p["lus"]} for a in reversed(p["avis"])]}


def reponse(methode, autorisation, corps=b""):
    try:
        c = compte(autorisation)
    except (OSError, ValueError):
        return 503, {"erreur": "La forge ne répond pas. Réessaie dans une minute."}
    if not c:
        return 401, {"erreur": "Connecte-toi avec ton compte de la forge."}
    i = str(c["id"])
    with verrou:
        if not equipes:
            return 503, {"erreur": "Le service démarre. Réessaie dans une minute."}
        if not any(i in m for m in equipes.values()):
            return 403, {"erreur": "Ton compte n'est dans aucune équipe de Hibou."}
        p = etat["personnes"].get(i) or personne_neuve(c)
        if methode == "PUT":
            try:
                changer(p, json.loads(corps))
            except (ValueError, RecursionError):
                return 400, {"erreur": "Réglage inconnu."}
            etat["personnes"][i] = p
            ecrire()
        return 200, vue(p, i)


def amont_ok(valeur):
    """La demande vient de Caddy : en-tête X-Hibou-Amont égal au secret du site. Sans secret : refus."""
    try:
        secrets = [x for x in AMONT.read_text().split() if len(x) >= 32]   # deux le temps d'un renouvellement (nouveau, ancien)
    except OSError:
        return False
    return any([hmac.compare_digest((valeur or "").encode(), x.encode()) for x in secrets])


class R(http.server.BaseHTTPRequestHandler):
    timeout = 30

    def repondre(self, corps=b""):
        if not amont_ok(self.headers.get("X-Hibou-Amont")):
            code, r = 403, {"erreur": "Accès refusé."}
        elif self.path != "/moi/etat":
            code, r = 404, {"erreur": "Adresse inconnue."}
        else:
            code, r = reponse(self.command, self.headers.get("Authorization"), corps)
        b = json.dumps(r, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    do_GET = repondre

    def do_PUT(self):
        n = self.headers.get("Content-Length", "")
        # application/json : un autre site ne peut pas l'envoyer avec la session de la personne sans l'accord du navigateur (CORS).
        if not n.isdecimal() or int(n) > 4096 or self.headers.get_content_type() != "application/json":
            self.send_error(400)
            return
        self.repondre(self.rfile.read(int(n)))

    def log_message(self, *a):
        pass


def boucle():
    while True:
        try:
            ronde()
        except Exception as e:   # Forgejo en mise à jour, réponse inattendue : le passage suivant reprend, rien n'est perdu
            print(f"Passage remis à plus tard : {type(e).__name__}.", flush=True)
        time.sleep(60)


if __name__ == "__main__":
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # -I : courriel.py est à côté
    if ETAT.exists():
        etat.update(json.loads(ETAT.read_text()))
    threading.Thread(target=boucle, daemon=True).start()
    # Adresse de docker0 : joignable par Caddy (host.docker.internal), pas depuis le réseau.
    ip = sys.argv[1] if len(sys.argv) > 1 else re.search(r"inet ([0-9.]+)/", subprocess.run(["ip", "-4", "-o", "addr", "show", "docker0"], capture_output=True, text=True).stdout)[1]
    http.server.ThreadingHTTPServer((ip, 8096), R).serve_forever()
