"""Banc automatique : ce dont les essais de chaque version ont besoin, en plus des fonctions de hibou_essai.py (déjà chargées).
Le compte administrateur arrive sur l’entrée standard (JSON), après le mot de passe du compte d’essai ; jamais affiché."""
ADMIN = json.loads(sys.stdin.readline())
_jeton = {"t": 0, "v": ""}
_ecrans = set()


class Reserve(Exception):
    """Pas un échec, mais à regarder."""


def garder(titre):
    """Essai raté : la demande et les réponses entières restent dans le journal du passage (dossier « journaux ») ; le ménage efface la conversation."""
    if "texte" not in derniere:
        return
    texte, brut = derniere.pop("texte"), bruts.get(derniere["aid"]) or ""   # dites une seule fois
    print("# " + "\n# ".join([f"Raté, {titre}. Demande : {derniere['demande']}", f"Annoncé : {statuts.get(derniere['aid'])} ; outils : {derniere['outils']}",
                              *(["Écrit par le modèle, avant les filtres :", *brut.splitlines()] if brut.strip() != texte.strip() else []),
                              "Réponse affichée :", *texte.splitlines()]), flush=True)


def controle(libelle, fonction, *a):
    """Lance un essai et note son résultat ; un essai raté n’arrête jamais les suivants. Texte rendu : détail du compte rendu."""
    derniere.pop("texte", None)
    try:
        etat, detail = "ok", fonction(*a) or ""
    except Saute as e:
        etat, detail = "saute", e
    except Reserve as e:
        etat, detail = "attention", e
    except AssertionError as e:
        etat, detail = "echec", e
        garder(libelle)
    except urllib.error.HTTPError as e:
        etat, detail = "echec", f"HTTP {e.code} {e.read()[:150].decode(errors='replace')}"
    except Exception as e:  # noqa: BLE001 : chaque essai est indépendant
        etat, detail = "echec", f"{e.__class__.__name__}: {str(e)[:150]}"
    resultat(etat, libelle, " ".join(str(detail).split()))


def taux(fonction, *a, fois=5, seuil=4):
    """Essai qui dépend d’une réponse libre du modèle : joué plusieurs fois, bon à partir de seuil réussites. À passer à controle.
    Seul un assert raté compte comme un passage raté ; une erreur du chat arrête l’essai."""
    def essai():
        rates, detail = [], ""
        for _ in range(fois):
            derniere.pop("texte", None)
            try:
                detail = fonction(*a) or detail
            except AssertionError as e:
                rates.append(str(e))
                garder(fonction.__name__)
        bilan = f"{fois - len(rates)} fois sur {fois}" + (f", {detail}" if detail else "") + (f" ; ratés : {' | '.join(rates[-3:])}" if rates else "")
        assert fois - len(rates) >= seuil, f"{bilan} ; il en faut {seuil}"
        return bilan
    return essai


def mesure(nom, valeur):
    """Relevée avant et après la mise à jour, comparée dans le compte rendu."""
    print(f"M\t{nom}\t{valeur}", flush=True)


def ecran(nom, url, question="", attendu="", fichier="", contenu=""):
    """Page à photographier à l’étape « captures », avec le compte a. question : posée d’abord dans la page du chat, fichier joint, pour ce qui
    ne marche que dans un vrai navigateur ; « attendu » est cherché dans la réponse, espaces mises à part.
    Une seule page par nom."""
    if nom in _ecrans:
        return
    _ecrans.add(nom)
    print("\t".join(("C", nom, url, question, attendu, fichier, base64.b64encode(contenu.encode()).decode())).rstrip("\t"), flush=True)


def admin_forge(m, p, corps=None):
    return api(m, p, corps, base=f"{FORGE}/api/v1", auth="Basic " + base64.b64encode(f"{ADMIN['nom']}:{ADMIN['mdp']}".encode()).decode(), delai=60)


def admin_chat(m, p, corps=None):
    if time.time() - _jeton["t"] > 600:
        _jeton["v"] = api("POST", "/api/v1/auths/signin", {"email": ADMIN["mail"], "password": ADMIN["mdp"]}, auth="aucun")["token"]
        _jeton["t"] = time.time()
    return api(m, p, corps, auth=f"Bearer {_jeton['v']}")


def attendre(fonction, delai, pas=5):
    """→ premier résultat vrai de la fonction, None au bout du délai."""
    t = time.time()
    while True:
        r = fonction()
        if r or time.time() - t > delai:
            return r
        time.sleep(pas)


def accepter(n):
    """Accord et fusion d’une pull request de hibou-docs par l’administrateur."""
    r = "/repos/hibou/hibou-docs"
    admin_forge("POST", f"{r}/pulls/{n}/reviews", {"event": "APPROVED", "body": "Essai du banc."})

    def fusion():   # Forgejo calcule d’abord si la fusion est possible
        try:
            admin_forge("POST", f"{r}/pulls/{n}/merge", {"Do": "squash", "delete_branch_after_merge": True})
        except urllib.error.HTTPError as e:
            if e.code != 405:
                raise
        return admin_forge("GET", f"{r}/pulls/{n}")["merged"]
    assert attendre(fusion, 60), f"pull request n° {n} non fusionnée"
    return f"pull request n° {n}"


def fusionner(titre, fichiers):
    """Change hibou-docs comme une personne : branche et pull request du compte d’essai, accord et fusion de l’administrateur.
    fichiers : {chemin: texte, ou None pour retirer la page}."""
    r, branche = "/repos/hibou/hibou-docs", f"essai/banc-{uuid.uuid4().hex[:8]}"
    forgejo("POST", f"{r}/branches", {"new_branch_name": branche, "old_branch_name": "main"})
    change = False   # pages déjà dans cet état, après un passage interrompu : rien à fusionner, Forgejo refuserait
    for chemin, texte in fichiers.items():
        try:
            f = forgejo("GET", f"{r}/contents/{chemin}?ref={branche}")
            sha, ancien = f["sha"], base64.b64decode(f["content"]).decode()
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            sha = ancien = None
        if texte == ancien:
            continue
        change = True
        corps = {"branch": branche, "message": titre, **({"sha": sha} if sha else {})}
        if texte is not None:
            forgejo("PUT" if sha else "POST", f"{r}/contents/{chemin}", {**corps, "content": base64.b64encode(texte.encode()).decode()})
        else:
            forgejo("DELETE", f"{r}/contents/{chemin}", corps)
    if not change:
        forgejo("DELETE", f"{r}/branches/{branche}")
        return "déjà en place"
    n = forgejo("POST", f"{r}/pulls", {"head": branche, "base": "main", "title": titre, "body": "Ouverte par « hibou banc ». Rien à faire."})["number"]
    return accepter(n)
