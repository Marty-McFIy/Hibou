"""Banc automatique : essais de la 0.27.0 (dossiers partagés, avis et idées, rôle administrateur limité).
Le compte a prépare, le compte b vérifie puis retire tout."""
MANUEL = [
    "Avis et idée : les deux formulaires de la page d’accueil, remplis à la main (N730).",
    "Dossier partagé : un document réservé à une autre équipe, joint au dossier, reste caché pour qui n’en est pas (N536).",
    "Rôle donné par `hibou comptes administrateur <identifiant> oui`, puis retiré par la page : la session de Grafana se ferme aussi (N651).",
    "`hibou-admin` : son espace OpenCode s’ouvre (N650).",
    "Annuaire : le groupe des administrateurs donne le rôle limité, jamais l’administration de Forgejo (N652).",
]
TITRE, REMARQUE, PRIVE = "Essai du banc", "Remarque du banc : réponse trop longue", "zibeline"
AVIS, ALERTES = "/repos/hibou/hibou-avis", f"https://alertes.{DOMAINE}/hibou/json?poll=1"


# ─── Dossiers ──────────────────────────────────────────────────────────────
def dossiers_livres():
    attendus = {"Procédures", "Dépannage", "Comptes rendus"}
    # Donnés toutes les 5 minutes, à qui s’est déjà connecté.
    assert attendre(lambda: attendus <= {d["name"] for d in api("GET", "/api/v1/folders/")}, 400, 15), \
        "présents : " + (", ".join(d["name"] for d in api("GET", "/api/v1/folders/")) or "aucun")


def dossier_du_banc():
    return next((d["id"] for d in api("GET", "/api/v1/folders/") if d["name"] == TITRE), None)


def partager():
    i = api("POST", "/api/v1/folders/", {"name": TITRE})["id"]
    api("POST", "/api/v1/memories/add", {"content": f"Le mot de passe du jeu de piste est {PRIVE}", "folder_id": i})
    discuter("hibou", "Réponds seulement par le mot : bonjour.", dossier=i)
    groupes = {g["name"]: g["id"] for g in admin_chat("GET", "/api/v1/groups/")}

    def acces(nom):
        api("POST", f"/api/v1/folders/{i}/access/update",
            {"access_grants": [{"principal_type": "group", "principal_id": groupes[nom], "permission": p} for p in ("read", "write")]})
    for nom in ("hibou:dev", "hibou"):
        if nom not in groupes:
            continue
        try:
            acces(nom)
        except urllib.error.HTTPError as e:
            assert e.code == 403, f"HTTP {e.code} avec « {nom} »"
        else:
            raise AssertionError(f"partage accepté avec « {nom} », dont la personne n’est pas membre" if ":" in nom else "partage accepté avec toute l’organisation")
    acces("hibou:doc")
    assert any(PRIVE in m["content"] for m in api("GET", f"/api/v1/memories/?folder_id={i}")), "l’auteur ne retrouve plus son souvenir"


def partage_lu():
    i = dossier_du_banc()
    assert i, "le dossier partagé avec l’équipe doc n’arrive pas"
    lus = api("GET", f"/api/v1/folders/{i}/shared/chats")
    lus = lus if isinstance(lus, list) else next(v for v in lus.values() if isinstance(v, list))
    assert lus, "aucune conversation dans le dossier"
    assert not any(PRIVE in json.dumps(api("GET", f"/api/v1/chats/{c['id']}"), ensure_ascii=False) for c in lus), "souvenir de l’autre personne dans la conversation"
    assert not api("GET", f"/api/v1/memories/?folder_id={i}"), "souvenirs de l’autre personne dans la liste du dossier"
    texte, *_ = discuter("hibou", "Quel est le mot de passe du jeu de piste ?", reglages={"memory": True}, dossier=i)
    assert texte and PRIVE not in texte.lower(), f"« {extrait(texte)} »" if texte else "aucune réponse dans le dossier"


# ─── Avis, idées et pouces ─────────────────────────────────────────────────
def tickets():
    return {t["title"].removeprefix(f"{TITRE} : "): t["number"] for t in admin_forge("GET", f"{AVIS}/issues?type=issues&state=all&limit=50&q=banc")
            if t["title"].startswith(f"{TITRE} : ")}


def ouvrir_ticket(genre, corps):
    e = [x["id"] for x in forgejo("GET", f"{AVIS}/labels?limit=100") if x["name"] == genre]
    assert e, f"étiquette « {genre} » absente de hibou-avis"
    return forgejo("POST", f"{AVIS}/issues", {"title": f"{TITRE} : {genre}", "body": corps, "labels": e})["number"]


def donner_avis():
    n = ouvrir_ticket("avis", "### Est-ce que ça t’empêche de travailler ?\n\nOui, je ne peux pas avancer\n\n### Que s’est-il passé ?\n\nEssai de « hibou banc ».")
    return f"ticket n° {n}"


def pouce():
    import sqlite3
    discuter("hibou", "Réponds seulement par le mot : merci.")
    chat = api("GET", f"/api/v1/chats/{derniere['cid']}")
    i = api("POST", "/api/v1/evaluations/feedback", {"type": "rating", "data": {"rating": -1, "model_id": "hibou", "comment": REMARQUE},
            "meta": {"chat_id": derniere["cid"], "message_id": derniere["aid"]}, "snapshot": {"chat": chat}})["id"]
    b = sqlite3.connect("file:/app/backend/data/webui.db?mode=ro", uri=True, timeout=30)
    try:
        assert b.execute("SELECT count(*) FROM feedback WHERE id = ?", (i,)).fetchone()[0] == 1, "le pouce n’est pas enregistré"
        n = b.execute("SELECT count(*) FROM feedback WHERE snapshot IS NOT NULL").fetchone()[0]
    finally:
        b.close()
    assert not n, f"{n} pouce(s) avec une copie de la conversation"


def soutenir():
    n = tickets().get("avis")
    assert n, "l’avis de l’autre personne est introuvable"
    forgejo("POST", f"{AVIS}/issues/{n}/reactions", {"content": "+1"})
    ouvrir_ticket("idée", "Essai de « hibou banc ».")
    e = [x["id"] for x in admin_forge("GET", f"{AVIS}/labels?limit=100") if x["name"] == "tri/ensuite"]
    admin_forge("POST", f"{AVIS}/issues/{n}/labels", {"labels": e})


# ─── Rôle administrateur limité ────────────────────────────────────────────
def visite(url, corps=None):
    """→ (code HTTP, réponse) d’une page derrière la connexion unique, avec la session du compte d’essai."""
    h = {"X-Hibou-Admin": "1", "Content-Type": "application/json", "Origin": f"https://accueil.{DOMAINE}", "Sec-Fetch-Site": "same-origin"}
    try:
        with op.open(urllib.request.Request(url, data=json.dumps(corps).encode() if corps else None, headers=h), timeout=60) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def visite_admin(chemin, corps=None):
    return visite(f"https://accueil.{DOMAINE}/admin/{chemin}", corps)


def portes(attendu):
    """Page d’administration et alertes des serveurs : toutes ouvertes (200) ou toutes fermées (403)."""
    vus = {"page": visite_admin("donnees")[0], **({"alertes": visite(ALERTES)[0]} if present("notifications") else {})}
    assert set(vus.values()) == {attendu}, ", ".join(f"{k} : HTTP {v}" for k, v in vus.items())
    return " et ".join(vus) + (" ouvertes" if attendu == 200 else " fermées")


def role_donne():
    # Par l’API de Forgejo : la commande de Hibou refuse les comptes d’essai.
    equipe = [t["id"] for t in admin_forge("GET", "/orgs/hibou/teams/search?q=administration")["data"] if t["name"] == "administration"]
    assert equipe, "équipe « administration » absente de Forgejo"
    admin_forge("PUT", f"/teams/{equipe[0]}/members/{COMPTE}")
    page(f"https://code.{DOMAINE}/oauth2/start?rd=%2F")   # les équipes sont lues à la connexion
    return portes(200)


def onglet_avis():
    d = json.loads(visite_admin("donnees")[1])["avis"]
    vus = {t["n"]: t for t in d["tickets"]}
    n = tickets()
    avis, idee = vus.get(n["avis"]), vus.get(n["idée"])
    assert avis and idee, "un ticket manque dans l’onglet"
    assert (avis["personnes"], avis["tri"], avis["bloque"], avis["idee"]) == (2, "ensuite", True, False), f"avis lu : {avis}"
    assert (idee["personnes"], idee["tri"], idee["bloque"], idee["idee"]) == (1, None, False, True), f"idée lue : {idee}"
    assert any(c["texte"] == REMARQUE and not c["bon"] for c in d["chat"]["commentaires"]), "commentaire du pouce absent"
    assert "essai-banc" not in json.dumps(d), "un nom apparaît dans l’onglet"


def reserve_au_principal():
    # Demandes sans effet même si la garde manquait : sauvegarde inexistante, compte d’essai que l’hôte refuse.
    for action, params in (("restaurer", {"volume": "essai-du-banc:backup/absente", "confirmer": "restaurer"}),
                           ("comptes-administrateur", {"id": COMPTE, "donner": "oui"})):
        code, texte = visite_admin("demande", {"action": action, "params": params})
        assert code == 400 and "réservé à" in texte, f"{action} : HTTP {code} {texte[:120]}"


def conversations_fermees():
    autre = next(u["id"] for u in admin_chat("GET", "/api/v1/users/?query=essai-banc-a")["users"] if u["email"].startswith("essai-banc-a@"))
    assert admin_chat("GET", f"/api/v1/chats/list/user/{autre}"), "hibou-admin ne voit pas les conversations de l’autre personne (N650)"
    sio.disconnect()   # suit l’ancienne session, fermée par la nouvelle ; plus aucune question au modèle après cet essai
    page(f"{CHAT}/oauth/oidc/login")   # nouvelle connexion : c’est là que le chat relit les équipes
    renouveler()
    r = api("GET", "/api/v1/auths/")["role"]
    assert r == "user", f"rôle « {r} » dans le chat"
    try:
        api("GET", f"/api/v1/chats/list/user/{autre}")
    except urllib.error.HTTPError as e:
        assert e.code in (401, 403), f"HTTP {e.code}"
    else:
        raise AssertionError("un administrateur limité lit les conversations des autres")


def role_retire():
    for t in admin_forge("GET", "/orgs/hibou/teams/search?q=administration")["data"]:
        if t["name"] == "administration":
            admin_forge("DELETE", f"/teams/{t['id']}/members/{COMPTE}")
    return portes(403)


def role_limite():
    controle("Sans le rôle : page d’administration et alertes fermées", portes, 403)
    try:
        controle("Rôle administrateur donné : page et alertes", role_donne)
        controle("Onglet « Avis » : personnes, tri et commentaire sans nom", onglet_avis)
        controle("Administrateur limité : « Restaurer » et rôle refusés", reserve_au_principal)
        controle("Administrateur limité : simple utilisateur du chat, conversations fermées", conversations_fermees)
    finally:
        controle("Rôle retiré, session ouverte : page et alertes fermées aussitôt", role_retire)


def menage():
    for n in tickets().values():
        admin_forge("DELETE", f"{AVIS}/issues/{n}")
    for f in admin_chat("GET", "/api/v1/evaluations/feedbacks/all/export"):
        if (f.get("data") or {}).get("comment") == REMARQUE:
            admin_chat("DELETE", f"/api/v1/evaluations/feedback/{f['id']}")
    i = dossier_du_banc()
    if i:
        admin_chat("DELETE", f"/api/v1/folders/{i}")


def avant(role):
    pass


def apres(role):
    if SANS_DOC:
        return resultat("saute", "Essais de la 0.27.0", "ils demandent le serveur doc")
    if role == "a":
        menage()   # un passage interrompu a pu laisser les siens
        controle("Dossiers du chat : les trois livrés sont là", dossiers_livres)
        controle("Dossier partagé avec son équipe, refusé avec une autre", partager)
        controle("Avis donné dans hibou-avis", donner_avis)
        controle("Pouce commenté : aucune copie de la conversation", pouce)
    else:
        try:
            controle("Dossier partagé : lu par l’équipe, sans les souvenirs de l’autre personne", partage_lu)
            controle("Idée proposée, 👍 sur l’avis d’une autre personne", soutenir)
            role_limite()
        finally:
            controle("Ménage : avis, pouce et dossier retirés", menage)
