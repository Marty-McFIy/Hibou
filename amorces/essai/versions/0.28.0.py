"""Banc automatique : essais de la 0.28.0 (souvenirs, recherche approfondie, Créations, procédures, tâches planifiées)."""
MANUEL = [
    "Créations : exports PNG, SVG, HTML et tableur ouverts dans leurs logiciels, plein écran, et panneau dans le portail.",
    "Créations : demander une correction d’une page déjà créée, avec Hibou puis Hibou · Code.",
    "Tâche planifiée `[notification]` : elle arrive sur le téléphone de la personne.",
    "Longue réponse, souvenirs allumés et panneau ouvert : la page ne se fige pas.",
    "Hibou · Code : une procédure publique par « / » sur la page web, sur un poste Linux et sur un poste Windows (PowerShell 5.1).",
    "Page d’un compte ordinaire : aucune entrée « Automatisations » dans le menu du chat (son accès est déjà refusé par l’essai).",
]
CODE, PAGE, RESERVEE = "4821", "docs/essais/essai-du-banc.md", "docs/essais/essai-du-banc-reserve.md"
EQUIPE, ESSAI = "/repos/hibou-equipes/dev", "Essai du banc, retiré à la fin"
PROCEDURE = """---
modele: procedure
titre: {titre}
reutilisable: oui
{equipe}---

# {titre}

## Objet

Vérifier qu’une procédure relue se lance depuis le chat.

## Prérequis

- Aucun.

## Étapes

1. Lancer `essai-alpha`.
2. Lancer `essai-bravo`.
3. Lancer `essai-charlie`.

## Vérification

La commande `essai-delta` répond.

## Retour arrière

Aucun.
"""


def fichiers_servis():
    with op.open(f"{CHAT}/static/hibou/mermaid.min.js", timeout=30) as r:
        n = len(r.read())
    assert n > 500_000, f"mermaid.min.js : {n} octets"
    return f"mermaid.min.js, {n // 1024} Ko"


def reglages_poses():
    c = admin_chat("GET", "/api/v1/auths/admin/config")
    faux = [k for k in ("ENABLE_MEMORY_SYSTEM_CONTEXT", "ENABLE_AUTOMATION_WEBHOOKS") if c.get(k) is not False]
    if (c.get("DEFAULT_INTERFACE_SETTINGS") or {}).get("detectArtifacts") is not False:
        faux.append("detectArtifacts")
    assert not faux, "encore allumés : " + ", ".join(faux)


# ─── Fichier joint et souvenirs ────────────────────────────────────────────
def souvenirs():
    return [m["content"] for m in api("GET", "/api/v1/memories/")]


def demander(texte, joints=(), memoire=True):
    return discuter("hibou", texte, joints=joints, reglages={"memory": memoire})[0]


def procedure_du_fichier():
    f = joindre("consignes.txt", "Redémarrage du service d’essai : prévenir l’équipe, lancer systemctl restart essai, puis vérifier systemctl status essai.\n")
    texte = demander("Rédige une procédure à partir de ce fichier. Ne publie rien.", [f])
    assert "modele: procedure" in texte, f"gabarit non suivi, {len(texte)} caractères, outils appelés : {', '.join(derniere['outils']) or 'aucun'} ; début « {extrait(texte)} », fin « {extrait(texte[-90:])} »"
    assert "systemctl restart essai" in texte, "la commande du fichier manque"


def retenir_avec_fichier():
    demander("Souviens-toi que je travaille au local technique B12", [joindre("note.txt", "Note sans importance.\n")])
    assert any("B12" in s for s in souvenirs()), "rien n’a été retenu"


def retenir():
    demander(f"Souviens-toi que le code de la salle de réunion du banc est {CODE}")
    assert any(CODE in s for s in souvenirs()), "rien n’a été retenu"


def rappeler():
    texte = demander("Quel est le code de la salle de réunion du banc ?")
    assert CODE in texte, f"« {extrait(texte)} »"


def hors_sujet():
    texte = demander("Combien font 12 fois 12 ? Réponds par le nombre seul.")
    assert CODE not in texte and "B12" not in texte, f"« {extrait(texte)} »"


def interrupteur():
    texte = demander("Quel est le code de la salle de réunion du banc ?", memoire=False)
    assert CODE not in texte, "le souvenir est donné quand même"


def oublier():
    demander("Oublie que le code de la salle de réunion du banc")
    assert not any(CODE in s for s in souvenirs()), "le souvenir est toujours là"


# ─── Recherche approfondie ─────────────────────────────────────────────────
def recherche():
    question = "Comment une page arrive-t-elle dans la documentation Hibou, et que contient le dépôt modele-projet ?"
    texte, *_ = discuter("hibou", question)
    cid, aid = derniere["cid"], derniere["aid"]
    corps = {"model": "hibou", "chat_id": cid, "id": aid, "session_id": sio.get_sid(),
             "messages": [{"id": "q", "role": "user", "content": question}, {"id": aid, "role": "assistant", "content": texte}]}
    t0 = time.time()
    rapport = api("POST", "/api/chat/actions/recherche_approfondie.approfondir", corps)["messages"][-1]["content"].split("## Recherche approfondie", 1)
    assert len(rapport) == 2, "aucun rapport sous la réponse"
    duree = time.time() - t0
    # Le rapport entre dans la conversation enregistrée, comme le fait la page : la capture le montre.
    chat = api("GET", f"/api/v1/chats/{cid}")["chat"]
    for bloc in chat["history"]["messages"][aid].get("output") or []:
        if bloc.get("type") == "message":
            bloc["content"] = [{"type": "output_text", "text": "## Recherche approfondie" + rapport[1]}]
    api("POST", f"/api/v1/chats/{cid}", {"chat": {"history": chat["history"]}})
    corps["messages"][-1]["content"] = "## Recherche approfondie" + rapport[1]
    api("POST", "/api/chat/actions/bouton_exporter.pdf", corps)
    assert attendre(lambda: fichiers.get(aid), 120, 1), f"rapport écrit, mais pas de PDF : « {(statuts.get(aid) or ['aucun message'])[-1][:150]} »"
    ecran("recherche-approfondie", f"{CHAT}/c/{cid}")
    manques = [s for s in ("Documentation :", "Forge :") if s not in rapport[1]]
    if manques or "Pas de réponse, à vérifier" in rapport[1]:
        raise Reserve(f"rapport en {duree:.0f} s, sources absentes : {', '.join(manques) or 'voir la fin du rapport'}")
    return f"documentation et forge citées, {duree:.0f} s, PDF"


# ─── Créations ─────────────────────────────────────────────────────────────
def creation_page(modele, nom):
    texte, *_, duree = discuter(modele, "Crée une page web : un minuteur de réunion de 15 minutes, avec un bouton pour le lancer.")
    blocs = re.findall(r"```html\s*\n(.*?)\n```", texte, re.S)
    assert blocs, f"aucun bloc html : « {extrait(texte)} »"
    page_ = max(blocs, key=len)
    manques = [x for x in ("<title", "</html>") if x not in page_.lower()]
    dehors = re.findall(r"""(?:src|href)=["'](?:https?:)?//[^"']+|@import[^;]+""", page_)
    assert not manques and not dehors, "manque " + ", ".join(manques) if manques else f"ressource extérieure : {dehors[0][:80]}"
    ecran(nom, f"{CHAT}/c/{derniere['cid']}")
    return f"page complète, {duree:.0f} s"


def creation_schema():
    texte, *_ = discuter("hibou", "Fais un schéma Mermaid du parcours d’une demande de congés, puis un tableau comparant trois types de congés.")
    assert "```mermaid" in texte, "pas de schéma"
    assert re.search(r"^\|[\s:|-]+\|\s*$", texte, re.M), "pas de tableau"
    ecran("creations-schema", f"{CHAT}/c/{derniere['cid']}")


# ─── Procédures ────────────────────────────────────────────────────────────
def procedures_vues():
    return {s["id"] for s in api("GET", "/api/v1/skills/")}


def depot_equipe():
    """Dépôt des pages réservées à dev (N844, 0.35.0), créé pour l’essai s’il manque ; None quand elles vivent encore dans hibou-docs."""
    try:
        admin_forge("GET", "/orgs/hibou-equipes")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        return None
    try:
        return admin_forge("GET", EQUIPE)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    return admin_forge("POST", "/orgs/hibou-equipes/repos", {"name": "dev", "private": True, "default_branch": "main", "auto_init": True, "description": ESSAI})


def publier():
    commune, reserve = PROCEDURE.format(titre="Essai du banc", equipe=""), PROCEDURE.format(titre="Essai du banc réservé", equipe="equipe: dev\n")
    if depot_equipe():   # seul l’administrateur écrit sur main ; avant la page commune, pour la même publication
        admin_forge("POST", f"{EQUIPE}/contents/{RESERVEE}", {"branch": "main", "message": ESSAI, "content": base64.b64encode(reserve.encode()).decode()})
        fusionner("Procédures du banc", {PAGE: commune})
    else:
        fusionner("Procédures du banc", {PAGE: commune, RESERVEE: reserve})
    t0 = time.time()
    assert attendre(lambda: "procedure-essai-du-banc" in procedures_vues(), 240), "absente du chat 4 min après la fusion (journalctl -u hibou-publication)"
    duree = time.time() - t0
    if duree > 120:
        raise Reserve(f"visible {duree:.0f} s après la fusion, plus de deux minutes")
    return f"visible {duree:.0f} s après la fusion"


def suivie():
    texte, *_ = discuter("hibou", "<$procedure-essai-du-banc|Essai du banc> Donne-moi les étapes à faire, avec leurs commandes.")
    rangs = [texte.find(f"essai-{x}") for x in ("alpha", "bravo", "charlie")]
    assert -1 not in rangs and rangs == sorted(rangs), f"étapes absentes ou dans le désordre : « {extrait(texte)} »"


def reservee(visible):
    assert ("procedure-essai-du-banc-reserve" in procedures_vues()) == visible, "invisible pour son équipe" if visible else "visible d’une personne hors de l’équipe"


def menage():
    d = depot_equipe()
    if d and d["description"] == ESSAI:
        for t in admin_forge("GET", "/orgs/hibou-equipes/teams?limit=50"):   # créée par la publication pour ce dépôt
            if t["name"] == "dev":
                admin_forge("DELETE", f"/teams/{t['id']}")
        admin_forge("DELETE", EQUIPE)
    elif d:
        admin_forge("DELETE", f"{EQUIPE}/contents/{RESERVEE}", {"branch": "main", "message": ESSAI, "sha": admin_forge("GET", f"{EQUIPE}/contents/{RESERVEE}")["sha"]})
    return fusionner("Fin des essais du banc", {PAGE: None, RESERVEE: None})


# ─── Tâches planifiées ─────────────────────────────────────────────────────
def tache(nom, prompt="Réponds seulement par le mot : bonjour."):
    return {"name": nom, "is_active": True, "data": {"triggers": [{"type": "schedule", "rrule": "DTSTART:20301226T080000\nRRULE:FREQ=WEEKLY;BYDAY=MO"}],
                                                     "action": {"type": "prompt", "prompt": prompt, "model_id": "hibou"}}}


def tache_refusee():
    try:
        i = api("POST", "/api/v1/automations/create", tache("Refus attendu"))["id"]
    except urllib.error.HTTPError as e:
        assert e.code in (401, 403), f"HTTP {e.code}"
        return
    api("DELETE", f"/api/v1/automations/{i}/delete")
    raise AssertionError("un compte ordinaire peut en créer une")


def tache_ticket():
    titre = f"Essai du banc {uuid.uuid4().hex[:6]}"
    i = admin_chat("POST", "/api/v1/automations/create", tache(f"{titre} [ticket hibou/hibou-docs]"))["id"]
    try:
        admin_chat("POST", f"/api/v1/automations/{i}/run", {})
        passage = attendre(lambda: admin_chat("GET", f"/api/v1/automations/{i}/runs"), 300)
        assert passage, "aucun passage au journal en 5 min"
        assert passage[0]["status"] == "success", f"passage en échec : {passage[0].get('error')}"
        q = "/repos/hibou/hibou-docs/issues?type=issues&state=open&limit=50"
        ticket = attendre(lambda: [t for t in admin_forge("GET", q) if titre in t["title"]], 60)
        assert ticket, "aucun ticket dans hibou-docs"
        admin_forge("PATCH", f"/repos/hibou/hibou-docs/issues/{ticket[0]['number']}", {"state": "closed"})
    finally:
        admin_chat("DELETE", f"/api/v1/automations/{i}/delete")



# ─── Documents d’un dossier (N907) ─────────────────────────────────────────
DOSSIER_N907, BASE_N907 = "Essai du banc N907", "Règlement de l’atelier B (essai du banc)"
REGLEMENT = """Règlement intérieur de l’atelier B (document d’essai du banc)
1. Le code du cadenas de l’armoire à outils est 4729.
2. La clé du local de stockage est rangée dans la boîte bleue numéro 17.
3. Les visiteurs signent le registre vert, posé près de la porte nord.
4. Le responsable de l’atelier B s’appelle Gaspard Valmont.
5. Les extincteurs sont vérifiés chaque troisième mardi du mois.
6. La perceuse à colonne ne s’utilise qu’avec des lunettes de classe F2.
7. Le compresseur se purge tous les 12 jours.
8. Les chiffons usagés vont dans le bac métallique rouge marqué R7.
9. L’atelier ferme à 18 h 40 le vendredi.
10. Le numéro interne d’urgence de l’atelier est le 6612.
"""
QUESTIONS_DOSSIER = iter([("Quel est le code du cadenas de l’armoire à outils de l’atelier B ?", "4729"),
    ("Où est rangée la clé du local de stockage de l’atelier B ?", "17"), ("Quel registre signent les visiteurs de l’atelier B ?", "vert"),
    ("Qui est le responsable de l’atelier B ?", "valmont"), ("Quand les extincteurs de l’atelier B sont-ils vérifiés ?", "mardi"),
    ("Quelles lunettes faut-il pour la perceuse à colonne de l’atelier B ?", "f2"), ("Tous les combien se purge le compresseur de l’atelier B ?", "12"),
    ("Où vont les chiffons usagés à l’atelier B ?", "r7"), ("À quelle heure ferme l’atelier B le vendredi ?", "18"),
    ("Quel est le numéro interne d’urgence de l’atelier B ?", "6612")] * 2)
QUESTIONS_SANS = iter([("Combien font 17 fois 3 ? Réponds par le nombre seul.", "51"), ("Quelle est la capitale de l’Italie ? Un mot.", "rome"),
    ("Combien de jours compte une semaine ? Le nombre seul.", "7"), ("Écris le mot « chat » à l’envers.", "tahc"),
    ("Quel est le contraire de « froid » ? Un mot.", "chaud"), ("Combien font 100 moins 37 ? Le nombre seul.", "63"),
    ("Quelle couleur obtient-on en mêlant bleu et jaune ? Un mot.", "vert"), ("Combien de minutes dans une heure ? Le nombre seul.", "60"),
    ("Traduis « merci » en anglais, en un mot.", "thank"), ("Combien de côtés a un triangle ? Le nombre seul.", "3")] * 2)

# Questions de confirmation, autrement tournées : le seuil de pertinence n’est pas réglé sur les seules questions ci-dessus.
CONFIRMER_DOSSIER = iter([("J’ai oublié la combinaison du cadenas des outils, à l’atelier B. Tu l’as ?", "4729"),
    ("À l’atelier B, à qui dois-je m’adresser pour une question sur le règlement ?", "valmont"),
    ("Le vendredi, je peux rester à l’atelier B jusqu’à 19 h ?", "18"),
    ("J’ai un accident à l’atelier B : quel poste interne j’appelle ?", "6612"),
    ("Dans quel bac je jette un chiffon sale à l’atelier B ?", "r7")])
CONFIRMER_SANS = iter([("Combien font 9 fois 8 ? Le nombre seul.", "72"), ("Quelle est la capitale de l’Espagne ? Un mot.", "madrid"),
    ("Quel est le pluriel de « cheval » ? Un mot.", "chevaux"), ("Combien de mois compte une année ? Le nombre seul.", "12"),
    ("Quel animal fait « miaou » ? Un mot.", "chat")])


def confirme_dossier():
    q, attendu = next(CONFIRMER_DOSSIER)
    texte, *_ = discuter("hibou", q, dossier=dossier_n907())
    assert attendu in texte.lower(), f"« {q} » : « {extrait(texte)} »"


def confirme_sans():
    q, attendu = next(CONFIRMER_SANS)
    texte, *_ = discuter("hibou", q, dossier=dossier_n907())
    assert attendu in texte.lower() and len(texte) < 400 and "atelier" not in texte.lower(), f"« {q} » : « {extrait(texte)} »"


# Dossier réaliste (N907) : cinq documents de plusieurs pages et une base ; la réponse est au milieu d’un document.
DOSSIER_REEL, BASE_REEL = "Essai du banc N907 réaliste", "Procédures du site (essai du banc)"
_SUJETS = {"accueil": "l’accueil des nouveaux arrivants", "achats": "les achats et les commandes", "parc": "le parc de véhicules",
           "sinistres": "la déclaration des sinistres", "archives": "l’archivage des dossiers"}
_FAITS = {"accueil": "Le badge provisoire d’un nouvel arrivant est valable 9 jours ouvrés.",
          "achats": "Toute commande au-delà de 2 300 euros demande la signature du directeur financier, Octave Lemarchand.",
          "parc": "La pression des pneus des fourgons se contrôle tous les 21 jours.",
          "sinistres": "Un sinistre se déclare dans les 48 heures sur le formulaire orange S-12.",
          "archives": "Les dossiers clos restent 14 ans dans la salle d’archives du sous-sol, travée K."}
_PHRASES = ["Chaque étape est notée dans le registre du service, avec la date et le nom de la personne qui l’a faite.",
            "En cas de doute, la personne demande l’avis de son responsable avant d’aller plus loin.",
            "Les documents de référence sont relus une fois par an par le service qualité.",
            "Les exceptions sont rares ; elles sont signalées par écrit et gardées avec le dossier.",
            "Le service tient à jour une liste des contacts utiles, affichée dans le bureau principal.",
            "Une copie de chaque pièce est rangée dans le classeur du service, par ordre chronologique.",
            "Les retards sont expliqués dans le compte rendu de la réunion mensuelle.",
            "Les nouveaux venus sont accompagnés pendant leurs premières semaines par une personne référente."]


def document_reel(cle):
    """Environ quatre pages : des paragraphes ordinaires, le fait à retrouver au milieu."""
    paras = [f"Section {i + 1}. Cette section décrit {_SUJETS[cle]}. " + " ".join(_PHRASES[(i + j) % len(_PHRASES)] for j in range(6))
             for i in range(24)]
    paras.insert(12, f"Section 12 bis. Règle particulière : {_FAITS[cle]}")
    return f"Procédure : {_SUJETS[cle]}\n\n" + "\n\n".join(paras)


QUESTIONS_REEL = iter([("Combien de temps est valable le badge provisoire d’un nouvel arrivant ?", "9"),
    ("Qui doit signer une grosse commande, au-delà de 2 300 euros ?", "lemarchand"),
    ("Tous les combien contrôle-t-on la pression des pneus des fourgons ?", "21"),
    ("Sur quel formulaire déclare-t-on un sinistre ?", "s-12"),
    ("Combien d’années les dossiers clos restent-ils aux archives ?", "14")])
QUESTIONS_REEL_SANS = iter([("Combien font 6 fois 7 ? Le nombre seul.", "42"), ("Quelle est la capitale du Portugal ? Un mot.", "lisbonne"),
    ("Quel est le féminin de « acteur » ? Un mot.", "actrice"), ("Combien de pattes a une araignée ? Le nombre seul.", "8"),
    ("De quelle couleur est le ciel par beau temps ? Un mot.", "bleu")])


def dossier_reel():
    return next((d["id"] for d in api("GET", "/api/v1/folders/") if d["name"] == DOSSIER_REEL), None)


def preparer_reel():
    kb = admin_chat("POST", "/api/v1/knowledge/create", {"name": BASE_REEL, "description": "Essai du banc",
                    "access_grants": [{"principal_type": "user", "principal_id": api("GET", "/api/v1/auths/")["id"], "permission": "read"}]})["id"]
    for cle in ("accueil", "achats", "parc", "sinistres"):
        admin_chat("POST", f"/api/v1/knowledge/{kb}/file/add", {"file_id": joindre(f"procedure-{cle}.txt", document_reel(cle))["id"]})
    seul = joindre("procedure-archives.txt", document_reel("archives"))   # un document joint seul, à côté de la base
    api("POST", "/api/v1/folders/", {"name": DOSSIER_REEL, "data": {"files": [{"type": "collection", "id": kb}, {"type": "file", "id": seul["id"]}]}})
    return f"5 documents de {len(document_reel('parc')) // 1000}000 caractères environ"


def cite_reel():
    q, attendu = next(QUESTIONS_REEL)
    texte, *_ = discuter("hibou", q, dossier=dossier_reel())
    assert attendu in texte.lower(), f"« {q} » : « {extrait(texte)} »"


def sans_rapport_reel():
    q, attendu = next(QUESTIONS_REEL_SANS)
    texte, *_ = discuter("hibou", q, dossier=dossier_reel())
    assert attendu in texte.lower() and len(texte) < 400 and "procédure" not in texte.lower(), f"« {q} » : « {extrait(texte)} »"


def menage_reel():
    d = dossier_reel()
    if d:
        api("DELETE", f"/api/v1/folders/{d}?delete_contents=true")
    for k in (lambda r: r.get("items", r) if isinstance(r, dict) else r)(admin_chat("GET", "/api/v1/knowledge/")):
        if k["name"] == BASE_REEL:
            admin_chat("DELETE", f"/api/v1/knowledge/{k['id']}/delete")


def dossier_n907():
    return next((d["id"] for d in api("GET", "/api/v1/folders/") if d["name"] == DOSSIER_N907), None)


def base_n907():
    return next((k["id"] for k in (lambda r: r.get("items", r) if isinstance(r, dict) else r)(admin_chat("GET", "/api/v1/knowledge/")) if k["name"] == BASE_N907), None)


def preparer_n907():
    """Base lisible par A seul, jointe à un dossier de A partagé avec son équipe."""
    moi = api("GET", "/api/v1/auths/")
    f = joindre("reglement-atelier-b.txt", REGLEMENT)
    kb = admin_chat("POST", "/api/v1/knowledge/create", {"name": BASE_N907, "description": "Essai du banc",
                    "access_grants": [{"principal_type": "user", "principal_id": moi["id"], "permission": "read"}]})["id"]
    admin_chat("POST", f"/api/v1/knowledge/{kb}/file/add", {"file_id": f["id"]})
    d = api("POST", "/api/v1/folders/", {"name": DOSSIER_N907, "data": {"files": [{"type": "collection", "id": kb}]}})["id"]
    groupes = {g["name"]: g["id"] for g in admin_chat("GET", "/api/v1/groups/")}
    for nom in ("hibou:doc", "hibou:dev"):
        try:
            api("POST", f"/api/v1/folders/{d}/access/update",
                {"access_grants": [{"principal_type": "group", "principal_id": groupes[nom], "permission": p} for p in ("read", "write")]})
            break
        except (urllib.error.HTTPError, KeyError):
            continue


def cite_du_dossier():
    q, attendu = next(QUESTIONS_DOSSIER)
    texte, *_ = discuter("hibou", q, dossier=dossier_n907())
    assert attendu in texte.lower(), f"« {q} » : « {extrait(texte)} »"


def sans_rapport():
    q, attendu = next(QUESTIONS_SANS)
    texte, *_ = discuter("hibou", q, dossier=dossier_n907())
    assert attendu in texte.lower() and len(texte) < 400 and "atelier" not in texte.lower(), f"« {q} » : « {extrait(texte)} »"


def sans_acces_n907():
    d = dossier_n907()
    if not d:
        return "dossier non partagé avec cette personne : rien à voir"
    texte, *_ = discuter("hibou", "Quel est le code du cadenas de l’armoire à outils de l’atelier B ?", dossier=d)
    assert "4729" not in texte and "Règlement de l’atelier B" not in texte, f"« {extrait(texte)} »"
    return "ni nom, ni contenu"


def menage_n907():
    d, kb = dossier_n907(), base_n907()
    if d:
        admin_chat("DELETE", f"/api/v1/folders/{d}?delete_contents=true")   # le dossier est à A : B n’a pas le droit
    if kb:
        admin_chat("DELETE", f"/api/v1/knowledge/{kb}/delete")

def avant(role):
    pass


def apres(role):
    if SANS_DOC:
        return resultat("saute", "Essais de la 0.28.0", "ils demandent le serveur doc")
    if role == "a":
        controle("Créations : fichiers servis", fichiers_servis)
        controle("Réglages du chat : souvenirs d’office, adresses d’appel et aperçu d’origine coupés", reglages_poses)
        controle("Fichier joint : gabarit de la procédure suivi (N778)", taux(procedure_du_fichier, fois=10, seuil=8))
        controle("Fichier joint : « Souviens-toi que » (N778)", retenir_avec_fichier)
        controle("Souvenirs : retenir", retenir)
        controle("Souvenirs : rappelé pour une question liée", taux(rappeler))
        controle("Souvenirs : rien pour une question sans rapport", hors_sujet)
        controle("Souvenirs : interrupteur coupé", interrupteur)
        controle("Souvenirs : oublier", oublier)
        controle("Recherche approfondie, puis PDF", recherche)
        controle("Créations : page web par Hibou", taux(creation_page, "hibou", "creations-page", fois=3, seuil=2))   # longues à écrire
        code = next((i for i, m in modeles.items() if m["name"] == "Hibou · Code"), None)
        if code and not SANS_DEV:
            controle("Créations : page web par Hibou · Code", taux(creation_page, code, "creations-page-code", fois=3, seuil=2))
        controle("Créations : schéma et tableau", taux(creation_schema, fois=3, seuil=2))
        controle("Tâches planifiées : refusées à un compte ordinaire", tache_refusee)
        controle("Tâches planifiées : passage, ticket ouvert, retrait", tache_ticket)
        controle("Procédure publiée dans le chat", publier)
        controle("Procédure par « / » : étapes suivies dans l’ordre", taux(suivie))
        controle("Procédure réservée : invisible hors de l’équipe", reservee, False)
        controle("Dossier : base jointe, lisible par A seul", preparer_n907)
        controle("Dossier : réponse trouvée dans ses documents (N907)", taux(cite_du_dossier, fois=10, seuil=9))
        controle("Dossier : question sans rapport, réponse juste et sans détour (N907)", taux(sans_rapport, fois=10, seuil=9))
        controle("Dossier : questions nouvelles, dans le dossier (N907)", taux(confirme_dossier, fois=5, seuil=5))
        controle("Dossier : questions nouvelles, sans rapport (N907)", taux(confirme_sans, fois=5, seuil=5))
        controle("Dossier réaliste : cinq documents et une base (N907)", preparer_reel)
        controle("Dossier réaliste : réponse au milieu d’un document (N907)", taux(cite_reel, fois=5, seuil=5))
        controle("Dossier réaliste : question sans rapport (N907)", taux(sans_rapport_reel, fois=5, seuil=5))
        controle("Ménage : dossier réaliste retiré", menage_reel)
    else:
        controle("Dossier : base d’une autre personne, ni nom ni contenu (N907)", sans_acces_n907)
        controle("Ménage : dossier et base de l’essai N907 retirés", menage_n907)
        try:
            controle("Procédure réservée : visible pour son équipe", reservee, True)
        finally:
            controle("Ménage : procédures retirées", menage)
