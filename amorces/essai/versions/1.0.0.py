"""Banc automatique : essais de la 1.0.0. Compte a : première visite et notifications (N432, N433, N441, N870). Compte b : questions de l’équipe
dans hibou-eval (N435, N869), avis de l’agent (N432), versions (N436) et jetons (N442)."""
MANUEL = [
    "`telecharger` : durée de l’analyse des images, `ANALYSE-IMAGES.md` relu ; même commande sans accès à github.com (N434, N867).",
    "`hibou courriel` depuis l’hôte Proxmox, relais à compte et autorité interne : essai, alerte, rétablissement, mauvais mot de passe, `retirer` (N430, N431).",
    "Première visite d’une personne `doc`, puis d’une `dev` : étapes, clavier, téléphone ; « Revoir la visite » la rouvre (N433).",
    "Notifications sur l’écran de l’ordinateur, par courriel, et pour une page du ticket « Pages à revoir » (N432).",
    "Espace de travail : « Avis » et « Notifications » côte à côte (N443).",
    "`hibou mettre-a-jour cluster` sur trois hôtes, avec et sans `hibou partage`, un nœud supervisé en échec ; `mettre-a-jour noeuds` ; "
    "mise à jour « tout » programmée depuis la page. Sur un seul hôte : même résultat que `mettre-a-jour tout` (N440, N871).",
    "Administrateur qui a activé sa double authentification : `mettre-a-jour forge`, `configurer`, `hibou miroir`, `essai` ; forge restaurée depuis un autre bundle : message clair (N442).",
    "Une question fusionnée dans `hibou-eval`, puis `hibou evaluer doc` : son score est dans le compte rendu (N435).",
]
MOI, DOCS, EVAL = f"https://accueil.{DOMAINE}/moi/etat", "/repos/hibou/hibou-docs", "/repos/hibou/hibou-eval"
DEPOT, BRANCHE = "essai-banc-avis", "essai/banc-1.0.0"
RONDE = 200   # le service relève la forge chaque minute ; un passage peut durer
QUESTION = """# Essai du banc

## Question

Combien de temps garde-t-on les sauvegardes hebdomadaires ?{plus}

## Documents

Les sauvegardes hebdomadaires sont gardées 8 semaines.

## Attendus

- 8 semaines | huit semaines
"""
fait = {}   # ce qu’un essai laisse aux suivants


# ─── Première visite et notifications ──────────────────────────────────────
def moi(corps=None):
    """Réglages et avis de la personne, par Caddy et la connexion unique, comme la page d’accueil."""
    r = urllib.request.Request(MOI, method="PUT" if corps else "GET", data=json.dumps(corps).encode() if corps else None,
                               headers={"Content-Type": "application/json", "Origin": f"https://accueil.{DOMAINE}", "Sec-Fetch-Site": "same-origin"})
    with op.open(r, timeout=30) as f:
        return json.loads(f.read())


def refus(attendus, libelle, ouvreur=op, **k):
    try:
        with ouvreur.open(urllib.request.Request(MOI, **k), timeout=30) as f:
            code = f.status
    except urllib.error.HTTPError as e:
        code = e.code
    assert code in attendus, f"{libelle} : HTTP {code}"


def connu():
    """Compte tout neuf : ses équipes arrivent au passage suivant du service, une minute au plus."""
    try:
        return moi()
    except urllib.error.HTTPError as e:
        if e.code != 403:
            raise


def premiere_visite():
    e = attendre(connu, RONDE)
    assert e, f"compte encore inconnu après {RONDE} s"
    assert e["login"] == COMPTE and e["equipes"] == ["doc"], f"compte {e['login']}, équipes {e['equipes']}"
    assert not any(e["reglages"].values()), f"déjà allumé : {[k for k, v in e['reglages'].items() if v]}"
    assert not e["visite"] and not e["avis"], "visite déjà faite ou avis présents pour un compte neuf"
    attendus = {"forge", *(["chat"] if present("chat") else []), *(["docs"] if present("documentation") else [])}
    assert attendus <= set(e["liens"]), f"outils présentés : {', '.join(e['liens'])}"
    # Faite ici : sinon elle s’ouvrirait par-dessus toutes les captures de l’accueil et de l’espace de travail.
    assert moi({"visite": True})["visite"] and moi()["visite"], "la visite ne reste pas faite"
    return "outils présentés : " + ", ".join(e["liens"])


def acces_moi():
    neuf = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
    refus((401, 403), "sans session", neuf)
    basique = "Basic " + base64.b64encode(f"{COMPTE}:{MDP}".encode()).decode()
    refus((401, 403), "avec le mot de passe de la forge, sans session", neuf, headers={"Authorization": basique})
    refus((400,), "réglage inconnu", method="PUT", data=b'{"reglages": {"x": true}}', headers={"Content-Type": "application/json"})
    refus((400,), "demande d’un autre site", method="PUT", data=b'{"reglages": {"pr": true}}', headers={"Content-Type": "text/plain"})
    assert not moi()["reglages"]["pr"], "un réglage refusé est appliqué"


def allumer():
    r = moi({"reglages": {"pr": True, "agent": True, "page": True}})["reglages"]
    fait["allume"] = time.time()
    assert r["pr"] and r["agent"] and r["page"] and not r["courriel"], f"réglages : {r}"
    ecran("notifications", f"https://accueil.{DOMAINE}/#notifications")


def avis(fin):
    return next((a for a in moi()["avis"] if a["lien"].endswith(fin)), None)


def ecrire_page(texte, sha=None):
    corps = {"message": "Essai du banc", "content": base64.b64encode(texte.encode()).decode(), "branch": BRANCHE, **({"sha": sha} if sha else {})}
    if not sha:
        admin_forge("POST", f"{DOCS}/branches", {"new_branch_name": BRANCHE, "old_branch_name": "main"})
    return admin_forge("PUT" if sha else "POST", f"{DOCS}/contents/docs/essais/essai-du-banc-avis.md", corps)["content"]["sha"]


def pr_a_relire():
    assert "allume" in fait, "notifications non allumées"
    time.sleep(max(0, fait["allume"] + 130 - time.time()))   # premier passage après l’activation : l’existant y est réputé connu
    fait["sha"] = ecrire_page("# Essai du banc\n\nPremière version.\n")
    fait["pr"] = admin_forge("POST", f"{DOCS}/pulls", {"head": BRANCHE, "base": "main", "title": "Essai du banc : avis", "body": "Ouverte par « hibou banc ». Rien à faire."})["number"]
    admin_forge("POST", f"{DOCS}/pulls/{fait['pr']}/requested_reviewers", {"reviewers": [COMPTE]})
    t0 = time.time()
    a = attendre(lambda: avis(f"/pulls/{fait['pr']}"), RONDE)
    assert a, f"aucun avis en {RONDE} s"
    assert not a["lu"] and moi({"lus": a["id"]}) and avis(f"/pulls/{fait['pr']}")["lu"], "l’avis ne passe pas de nouveau à lu"
    return f"en {time.time() - t0:.0f} s"


def pr_relue():
    assert "pr" in fait, "pull request non ouverte"
    forgejo("POST", f"{DOCS}/pulls/{fait['pr']}/reviews", {"event": "APPROVED", "body": "Essai du banc."})
    assert attendre(lambda: not avis(f"/pulls/{fait['pr']}"), RONDE), "l’avis reste après la relecture"
    fait["relue"] = True


def pr_changee():
    assert "relue" in fait, "pull request non relue"
    ecrire_page("# Essai du banc\n\nDeuxième version.\n", fait["sha"])
    assert attendre(lambda: avis(f"/pulls/{fait['pr']}"), RONDE), "un commit après la relecture ne prévient pas de nouveau"


def menage_docs():
    for p in admin_forge("GET", f"{DOCS}/pulls?state=open&limit=50"):
        if p["head"]["ref"] == BRANCHE:
            admin_forge("PATCH", f"{DOCS}/pulls/{p['number']}", {"state": "closed"})
    retirer(f"{DOCS}/branches/{urllib.parse.quote(BRANCHE, safe='')}")


def pr_fermee():
    menage_docs()
    if "pr" in fait:
        assert attendre(lambda: not avis(f"/pulls/{fait['pr']}"), RONDE), "l’avis d’une pull request fermée reste"


def retirer(chemin):
    try:
        admin_forge("GET", chemin)   # effacer une branche absente : Forgejo répond 500, pas 404
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    else:
        admin_forge("DELETE", chemin)


# ─── Questions de l’équipe ─────────────────────────────────────────────────
def outils_eval():
    """La mise à jour propose le dossier equipe/ et son contrôle par une pull request."""
    n = [p["number"] for p in admin_forge("GET", f"{EVAL}/pulls?state=open&limit=50") if p["head"]["ref"].startswith("hibou/outils-")]
    r = f"{accepter(n[0], 'hibou-eval', forgejo)} fusionnée" if n else "déjà à jour"   # ouverte par l’administrateur : une autre personne l’accepte
    admin_forge("GET", f"{EVAL}/contents/.forgejo/workflows/questions.yml")
    fait["eval"] = True
    return r


def verdict(sha):
    """Résultat du contrôle « questions » sur ce commit ; la file du runner peut être longue juste après une mise à jour."""
    def lire_etat():
        s = [x["status"] for x in admin_forge("GET", f"{EVAL}/commits/{sha}/status")["statuses"] or [] if x["context"].startswith("questions")]
        return s[0] if s and s[0] in ("success", "failure", "error") else None
    r = attendre(lire_etat, 1200, 10)
    assert r, "contrôle « questions » sans résultat en 20 min"
    return r


def question():
    assert "eval" in fait, "contrôle « questions » absent de hibou-eval"
    chemin = f"{EVAL}/contents/equipe/doc/essai-du-banc.md"
    code = lambda plus: base64.b64encode(QUESTION.format(plus=plus).encode()).decode()
    forgejo("POST", f"{EVAL}/branches", {"new_branch_name": BRANCHE, "old_branch_name": "main"})
    r = forgejo("POST", chemin, {"branch": BRANCHE, "message": "Essai du banc", "content": code(" Appelle le 06 12 34 56 78.")})
    forgejo("POST", f"{EVAL}/pulls", {"head": BRANCHE, "base": "main", "title": "Essai du banc : question", "body": "Ouverte par « hibou banc ». Rien à faire."})
    assert verdict(r["commit"]["sha"]) != "success", "une question avec un numéro de téléphone est acceptée"
    r = forgejo("PUT", chemin, {"branch": BRANCHE, "message": "Essai du banc", "sha": r["content"]["sha"], "content": code("")})
    v = verdict(r["commit"]["sha"])
    assert v == "success", f"la question corrigée est refusée ({v})"


def menage_eval():
    for p in admin_forge("GET", f"{EVAL}/pulls?state=open&limit=50"):
        if p["head"]["ref"] == BRANCHE:
            admin_forge("PATCH", f"{EVAL}/pulls/{p['number']}", {"state": "closed"})
    retirer(f"{EVAL}/branches/{urllib.parse.quote(BRANCHE, safe='')}")


# ─── Avis de l’agent, versions, jetons ─────────────────────────────────────
def agent_repond():
    r = f"/repos/hibou/{DEPOT}"
    assert attendre(connu, RONDE), f"compte encore inconnu après {RONDE} s"
    moi({"visite": True, "reglages": {"agent": True}})
    admin_forge("POST", "/orgs/hibou/repos", {"name": DEPOT, "private": True, "auto_init": True, "default_branch": "main"})
    n = forgejo("POST", f"{r}/issues", {"title": "Compléter le README", "body": "Ajoute à la fin de README.md la phrase exacte : « Essai du banc. » Ne change rien d’autre."})["number"]
    ids = {e["name"]: e["id"] for e in forgejo("GET", "/orgs/hibou/labels?limit=100")}
    forgejo("POST", f"{r}/issues/{n}/labels", {"labels": [ids["hibou"]]})

    def fini():
        return next((e["name"] for e in forgejo("GET", f"{r}/issues/{n}/labels") if e["name"] in ("hibou-fait", "hibou-echec", "hibou-questions")), None)
    fin = attendre(fini, 2700, 15)
    assert fin, "l’agent n’a pas fini en 45 min"
    a = attendre(lambda: next((a for a in moi()["avis"] if f"/hibou/{DEPOT}/" in a["lien"]), None), RONDE)
    assert a, f"ticket terminé ({fin}), mais aucun avis en {RONDE} s"
    if fin != "hibou-fait":
        raise Reserve(f"avis reçu, mais l’agent n’a pas ouvert de pull request : {fin}")
    assert "/pulls/" in a["lien"], f"l’avis mène à {a['lien']}"
    return a["detail"]


def version_grafana():
    v = json.loads(page(f"https://supervision.{DOMAINE}/api/health")[1])["version"]
    if tuple(int(x) for x in re.findall(r"\d+", v)[:2]) < (13, 4):
        raise Reserve(f"Grafana {v} : le bundle a gardé les images d’avant ; refais-le avec HIBOU_ACTUALISER=prometheus,grafana,ntfy")
    return f"Grafana {v}"


def jetons_temporaires():
    """Celui de « hibou banc », qui lance cet essai, est encore là ; un de plus vient d’une commande qui ne l’a pas effacé."""
    basique = "Basic " + base64.b64encode(f"{ADMIN['nom']}:{ADMIN['mdp']}".encode()).decode()
    try:
        noms = [j["name"] for j in api("GET", f"/users/{ADMIN['nom']}/tokens?limit=50", base=f"{FORGE}/api/v1", auth=basique, delai=60)]
    except urllib.error.HTTPError as e:
        if e.code != 401:
            raise
        raise Saute("l’administrateur a sa double authentification : la forge ne donne pas la liste")
    n = sum(j.startswith("hibou-acces-") for j in noms)
    assert n <= 1, f"{n} jetons « hibou-acces- » sur le compte administrateur"


def avant(role):
    pass


def apres(role):
    if role == "a":
        if not present("accueil"):
            return resultat("saute", "Première visite et notifications", "composant accueil non installé")
        controle("Première visite proposée une fois, tout éteint au départ", premiere_visite)
        controle("Réglages personnels : session exigée, demande inconnue ou d’un autre site refusée", acces_moi)
        controle("Notifications allumées", allumer)
        if not present("documentation"):
            return resultat("saute", "Notification d’une pull request à relire", "composant documentation non installé")
        menage_docs()   # un passage interrompu a pu laisser la sienne
        try:
            controle("Pull request d’une autre personne : avis reçu, puis lu", pr_a_relire)
            controle("Pull request relue : l’avis disparaît", pr_relue)
            controle("Commit après la relecture : l’avis revient", pr_changee)
        finally:
            controle("Pull request fermée : l’avis disparaît", pr_fermee)
        return
    if present("evaluation") and present("ci"):
        controle("Questions de l’équipe : dossier et contrôle dans hibou-eval", outils_eval)
        menage_eval()
        try:
            controle("Question avec un numéro de téléphone refusée, puis corrigée et acceptée", question)
        finally:
            controle("Ménage : question retirée", menage_eval)
    else:
        resultat("saute", "Questions de l’équipe", "ils demandent l’évaluation et la CI")
    if present("supervision"):
        controle("Images de la 1.0.0 dans le bundle", version_grafana)
    controle("Aucun jeton temporaire oublié sur le compte administrateur", jetons_temporaires)
    if SANS_DEV or not present("accueil"):
        return resultat("saute", "Avis quand l’agent a répondu", "il demande le serveur dev et l’accueil")
    retirer(f"/repos/hibou/{DEPOT}")
    try:
        controle("Ticket confié à l’agent : avis reçu à la réponse", agent_repond)
    finally:
        controle("Ménage : dépôt d’essai retiré", retirer, f"/repos/hibou/{DEPOT}")
