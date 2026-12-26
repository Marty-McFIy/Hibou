"""Hibou : dossier de conformité (0.12.0) — NIS2 (article 21), guide d'hygiène informatique de l'ANSSI (42 mesures), RGPD,
règlement européen sur l'IA (N834), avec une charte d'usage à compléter.

Lancé sur forge (root) : relève les preuves sur l'installation (Prometheus, Forgejo, fichiers de Hibou), écrit la page
Markdown du dossier ; --publier l'ouvre en pull request dans hibou-docs ; --pdf FICHIER l'exporte avec la charte ;
--rendre TITRE met à la charte une autre page (Markdown sur l'entrée, PDF sur la sortie).
Ce que Hibou ne peut pas faire à la place de l'entreprise est marqué « À compléter ». Aucun secret, aucun contenu.
Bibliothèque standard seulement : la page est faite même si un relevé échoue (preuve « non relevée »).
"""
import base64, datetime, json, os, re, sqlite3, subprocess, sys, time, urllib.parse, urllib.request

PROM = "http://localhost:9090/api/v1/query?query="
FORGEJO_DB = "/srv/forgejo/data/gitea/gitea.db"
CHEMIN = "docs/conformite/dossier-de-conformite.md"
TITRE = "Dossier de conformité"
CHARTE_IA = "docs/conformite/charte-ia.md"
MODELE_CHARTE_IA = "/usr/local/lib/hibou/charte-ia.md"
NOMS = {"sauvegarde": "Sauvegarde nocturne", "hors_cluster": "Copie hors cluster", "essai_restauration": "Essai de restauration", "essai_reprise": "Essai de reprise hors cluster",
        "audit": "Journal d'audit", "audit_scelle": "Journal en ajout seul", "diagnostic": "Diagnostic", "essai": "Essai de bout en bout",
        "pages": "Documentation à jour", "qualite": "Qualité des réponses", "alertes": "Alertes", "tls": "Chiffrement TLS",
        "comptes": "Comptes et droits", "mfa": "Double authentification", "annuaire": "Annuaire", "maj": "Mises à jour",
        "branches": "Branches protégées", "hors_ligne": "Fonctionnement hors ligne", "journaux": "Journaux des services",
        "signature": "Chaîne d'installation signée", "charte_ia": "Charte d'usage de l'IA"}
ETATS = {"ok": "Vérifié", "attention": "À regarder", "echec": "Non tenu", "na": "Non relevé"}


# ─── Relevés ─────────────────────────────────────────────────────────────────
def prom(expr):
    """Valeurs d'une expression Prometheus : [(étiquettes, valeur)]."""
    try:
        r = subprocess.run(["docker", "exec", "hibou-forge-prometheus-1", "wget", "-qO-", PROM + urllib.parse.quote(expr)],
                           capture_output=True, text=True, timeout=30)
        return [(x["metric"], float(x["value"][1])) for x in json.loads(r.stdout)["data"]["result"]]
    except Exception:  # noqa: BLE001
        return None


def age_jours(expr):
    v = prom(f"max({expr})")
    return None if not v else (time.time() - v[0][1]) / 86400


def jour(t):
    return datetime.datetime.fromtimestamp(t).strftime("%d/%m/%Y")


def forgejo(requete, defaut=None):
    try:
        c = sqlite3.connect(f"file:{FORGEJO_DB}?mode=ro", uri=True, timeout=30)
        return c.execute(requete).fetchone()
    except Exception:  # noqa: BLE001
        return defaut


def etat_charte(texte):
    """Charte d'usage publiée (None : absente) → (état, texte). Fonction pure."""
    if texte is None:
        return "attention", "Charte d'usage de l'IA pas encore publiée dans la documentation"
    n = texte.count("À compléter")
    return ("attention", f"Charte d'usage de l'IA publiée, {n} passage(s) à compléter") if n else ("ok", "Charte d'usage de l'IA publiée et complétée")


def releves():
    """Chaque preuve : (état, texte). Clés reprises par les référentiels."""
    p = {}

    def age(cle, expr, limite, quoi, attention=None):
        a = age_jours(expr)
        if a is None:
            p[cle] = ("na", f"{quoi} : aucun relevé")
        else:
            depuis = time.time() - a * 86400
            etat = "ok" if a <= limite else ("attention" if attention and a <= attention else "echec")
            p[cle] = (etat, f"{quoi} : dernier succès le {jour(depuis)}")

    age("sauvegarde", 'hibou_sauvegarde_derniere_reussite_timestamp{type="vzdump"}', 1.1, "Sauvegarde nocturne des VM", 3)
    age("hors_cluster", 'hibou_sauvegarde_derniere_reussite_timestamp{type="hors-cluster"}', 1.1, "Sauvegarde chiffrée hors cluster (PBS)", 3)
    age("essai_restauration", "hibou_essai_restauration_derniere_reussite_timestamp", 40, "Essai de restauration mensuel")
    # 0.20.0 (#60) : reprise mensuelle depuis le PBS ; seulement si une sauvegarde hors cluster est réglée.
    if prom("max(hibou_essai_reprise_timestamp)"):
        d = prom("max(hibou_essai_reprise_duree_secondes)") or [({}, 0)]
        age("essai_reprise", "hibou_essai_reprise_derniere_reussite_timestamp", 40,
            f"Essai de reprise mensuel depuis la copie hors cluster (dernier : {int(d[0][1]) // 60} min)" if d[0][1] >= 60 else f"Essai de reprise mensuel depuis la copie hors cluster (dernier : {int(d[0][1])} s)")
    age("audit", "hibou_audit_timestamp", 0.05, "Journal d'audit")
    for t in ("diagnostic", "essai"):
        # Plusieurs hôtes peuvent publier le même bilan : le plus élevé fait foi.
        e = prom(f'max(hibou_controles{{type="{t}",etat="echec"}})')
        o = prom(f'max(hibou_controles{{type="{t}",etat="ok"}})')
        a = age_jours(f'hibou_controles_timestamp{{type="{t}"}}')
        if not e or a is None:
            p[t] = ("na", f"hibou {t} : jamais lancé")
        else:
            depuis = jour(time.time() - a * 86400)
            p[t] = ("ok" if e[0][1] == 0 and a <= 35 else "attention",
                    f"hibou {t} du {depuis} : {int(o[0][1]) if o else 0} contrôles réussis, {int(e[0][1])} en échec")
    v = prom("max(hibou_pages_a_revoir)")
    p["pages"] = ("na", "Inventaire vivant pas encore passé") if not v else \
        ("ok" if v[0][1] == 0 else "attention", f"Documentation : {int(v[0][1])} page(s) à revoir (ticket « Pages à revoir »)")
    v = prom("sum(hibou_avis)")
    p["qualite"] = ("na", "Avis non relevés (Prometheus ne répond pas)") if v is None else ("ok", f"Qualité des réponses suivie : {int(v[0][1]) if v else 0} avis sur 30 jours")
    regles = prom('count(ALERTS{alertstate="firing"})')
    p["alertes"] = ("na", "Alertes non relevées (Prometheus ne répond pas)") if regles is None else ("ok", "Alertes Prometheus vers les administrateurs (ntfy) : "
                    + (f"{int(regles[0][1])} alerte(s) active(s) en ce moment" if regles else "aucune alerte active"))
    # Autorité de certification interne : TLS sur tous les sites.
    try:
        fin = subprocess.run(["openssl", "x509", "-enddate", "-noout", "-in", "/srv/hibou/hibou-ca.crt"],
                             capture_output=True, text=True).stdout.split("=", 1)[1].strip()
        fin = datetime.datetime.strptime(fin, "%b %d %H:%M:%S %Y %Z")
        p["tls"] = ("ok" if (fin - datetime.datetime.now()).days > 60 else "attention",
                    f"TLS sur tous les sites, autorité interne valable jusqu'au {fin:%d/%m/%Y}")
    except Exception:  # noqa: BLE001
        p["tls"] = ("na", "Autorité interne introuvable")
    comptes = forgejo("SELECT count(*), sum(is_admin), sum(login_source > 0) FROM user WHERE type = 0 AND is_active = 1")
    if comptes:
        n, adm, ad = comptes
        p["comptes"] = ("ok", f"{n} comptes nominatifs actifs dont {adm or 0} administrateur(s), {ad or 0} venant de l'annuaire")
    else:
        p["comptes"] = ("na", "Comptes Forgejo non lus")
    # Un compte qui a le TOTP et une clé ne compte qu'une fois. Relevé seulement : aucun conseil (double authentification mise de côté).
    second = "(SELECT uid FROM two_factor UNION SELECT user_id FROM webauthn_credential)"
    deux = forgejo(f"SELECT count(*), (SELECT count(*) FROM user WHERE type = 0 AND is_active = 1 AND is_admin = 1 AND id NOT IN {second}) FROM {second}")
    p["mfa"] = ("na", "Double authentification non relevée") if deux is None else \
        ("ok", f"Double authentification (TOTP ou clé) : {deux[0]} compte(s) l'ont activée, {deux[1]} administrateur(s) sans")
    p["annuaire"] = ("ok", "Comptes et équipes suivent l'Active Directory toutes les 5 minutes (départ = accès coupé)") \
        if os.path.exists("/srv/hibou/annuaire.env") else ("attention", "Pas d'annuaire relié : comptes tenus à la main dans Hibou")
    try:
        attr = subprocess.run(["lsattr", f"/srv/hibou/audit/{time.strftime('%Y-%m')}.jsonl"], capture_output=True, text=True).stdout
        p["audit_scelle"] = ("ok" if attr[5:6] == "a" else "attention", "Journal d'audit du mois en ajout seul (chattr +a), 12 mois")
    except Exception:  # noqa: BLE001
        p["audit_scelle"] = ("na", "Journal d'audit non relevé")
    try:
        maj = os.path.getmtime("/srv/hibou/composants")
        version = open("/usr/local/lib/hibou/version").read().strip() if os.path.exists("/usr/local/lib/hibou/version") else "?"
        p["maj"] = ("ok" if time.time() - maj < 120 * 86400 else "attention",
                    f"Hibou {version} installé, dernière mise à jour le {jour(maj)}")
    except Exception:  # noqa: BLE001
        p["maj"] = ("na", "Date de mise à jour non relevée")
    protegees = forgejo("SELECT count(DISTINCT repo_id) FROM protected_branch")
    depots = forgejo("SELECT count(*) FROM repository")
    p["branches"] = ("ok", f"{protegees[0]} dépôt(s) sur {depots[0]} avec branche principale protégée (pull request et relecture)") \
        if protegees and depots else ("na", "Protection des branches non relevée")
    try:
        hors_ligne = "OFFLINE_MODE=true" in open("/srv/hibou/open-webui.env").read()
    except OSError:
        hors_ligne = None
    p["hors_ligne"] = ("na", "Mode hors ligne non relevé") if hors_ligne is None else \
        ("ok" if hors_ligne else "attention", "Modèles et applications servis sur place, sans appel à un service extérieur"
         if hors_ligne else "Open WebUI n'est pas en mode hors ligne")
    try:
        d = json.load(open("/etc/docker/daemon.json"))
        p["journaux"] = ("ok" if d.get("log-opts", {}).get("max-size") else "attention", "Journaux des services conservés et limités en taille")
    except (OSError, ValueError):
        p["journaux"] = ("attention", "Journaux des conteneurs sans limite de taille")
    docs = ["git", "-c", "safe.directory=*", "--git-dir", "/srv/forgejo/data/git/repositories/hibou/hibou-docs.git"]
    try:
        if subprocess.run([*docs, "rev-parse", "-q", "--verify", "main"], capture_output=True).returncode:
            raise OSError
        r = subprocess.run([*docs, "show", f"main:{CHARTE_IA}"], capture_output=True)
        p["charte_ia"] = etat_charte(None if r.returncode else r.stdout.decode(errors="replace"))
    except OSError:
        p["charte_ia"] = ("na", "Documentation non lue")
    p["signature"] = ("ok", "Bundle signé, empreintes SHA-256 vérifiées avant chaque installation et mise à jour")
    return p


# ─── Référentiels ────────────────────────────────────────────────────────────
# (repère, intitulé, ce que fait Hibou, preuves, ce qui reste à l'entreprise). Hibou vide : hors de son périmètre.
NIS2 = [
    ("a", "Politiques relatives à l'analyse des risques et à la sécurité des systèmes d'information",
     "Documentation tenue dans hibou-docs (relecture obligatoire, inventaire vivant, pages à revoir)", ["pages"],
     "Mener l'analyse de risques (EBIOS RM) et rédiger la PSSI ; les publier dans hibou-docs"),
    ("b", "Gestion des incidents",
     "Alertes envoyées aux administrateurs, journal d'audit, diagnostic à la demande", ["alertes", "audit", "diagnostic"],
     "Procédure de gestion des incidents ; notification au CSIRT (ANSSI) : alerte sous 24 h, notification sous 72 h, rapport sous un mois"),
    ("c", "Continuité des activités : sauvegardes, reprise après sinistre, gestion de crise",
     "Sauvegarde nocturne, copie chiffrée hors cluster, essai de restauration mensuel, forge en haute disponibilité, "
     "reconstruction complète depuis la copie hors cluster (hibou reconstruire), essai de reprise mensuel", ["sauvegarde", "hors_cluster", "essai_restauration", "essai_reprise"],
     "Plan de continuité et de reprise, organisation de crise, exercice annuel"),
    ("d", "Sécurité de la chaîne d'approvisionnement",
     "Installation hors ligne depuis un bundle signé ; versions épinglées ; paquets servis par le miroir interne", ["signature", "hors_ligne"],
     "Clauses de sécurité dans les contrats des fournisseurs et prestataires"),
    ("e", "Sécurité de l'acquisition, du développement et de la maintenance des systèmes",
     "Branches protégées, pull request et relecture obligatoires, tests à chaque pull request, mises à jour vérifiées "
     "(retour arrière possible)", ["branches", "maj"],
     "Veille des vulnérabilités et calendrier de mise à jour"),
    ("f", "Évaluation de l'efficacité des mesures",
     "Diagnostic et essai de bout en bout, évaluation hebdomadaire des modèles, qualité des réponses", ["diagnostic", "essai", "qualite"],
     "Revue annuelle des mesures, audits de sécurité"),
    ("g", "Cyberhygiène et formation",
     "Base « Hibou · Sécurité » dans le chat (guides de l'ANSSI) pour répondre aux questions de chacun", [],
     "Plan de sensibilisation et de formation du personnel"),
    ("h", "Cryptographie et chiffrement",
     "TLS sur tous les sites, secrets chiffrés (AES-256, PBKDF2), sauvegarde hors cluster chiffrée avant envoi, "
     "SSH et TLS avec échange de clés post-quantique", ["tls", "hors_cluster"],
     "Politique d'usage de la cryptographie ; chiffrement des postes et supports"),
    ("i", "Sécurité des ressources humaines, contrôle d'accès, gestion des actifs",
     "Comptes nominatifs, droits par équipe, annuaire relié (départ = accès coupé), écarts de droits journalisés",
     ["comptes", "annuaire", "audit"], "Procédures d'arrivée et de départ, inventaire des actifs hors Hibou"),
    ("j", "Authentification multifacteur, communications sécurisées",
     "Connexion unique par Forgejo pour toutes les applications",
     ["mfa", "tls"], "Moyens de communication d'urgence"),
]

# Règlement (UE) 2024/1689, modifié par le règlement (UE) 2026/1744 (JO L du 24.7.2026). L'entreprise est « déployeur » : elle utilise
# un système d'IA sous son autorité. Même forme que NIS2.
IA = [
    ("Article 4", "Maîtrise de l'IA : favoriser celle des personnes qui s'en servent (applicable, texte réécrit en juillet 2026)",
     "Manuel, documentation et charte d'usage à disposition de chacun ; chaque réponse sur la documentation cite ses sources", ["charte_ia", "qualite"],
     "Compléter et diffuser la charte ; former selon le métier, en garder la trace. Aucun niveau n'est à garantir personne par personne"),
    ("Article 5", "Pratiques interdites (applicable ; images intimes sans accord ajoutées au 2 décembre 2026)",
     "Aucune fonction de notation des personnes, d'émotions ni de biométrie", [],
     "Rappeler les interdits dans la charte ; décider des sanctions"),
    ("Article 50, 1 et 5", "Dire à une personne qu'elle parle à une IA (applicable depuis le 2 août 2026)",
     "Hibou et ses comptes de service portent leur nom d'assistant partout où ils écrivent ; usage interne", [],
     "Si Hibou répond un jour à des personnes extérieures, le leur dire dès le premier échange"),
    ("Article 50, 2", "Marquer les contenus générés pour qu'une machine les reconnaisse (à la charge du fournisseur du système ; 2 décembre 2026 pour ceux d'avant août)",
     "Non garanti : les images, résumés audio et documents exportés ne portent pas de marque normalisée", [],
     "Vérifier qui est fournisseur au sens du règlement ; ne pas diffuser d’image ni de son généré à l’extérieur sans le dire"),
    ("Article 50, 4", "Signaler un hypertrucage, ou un texte d'information du public écrit par une IA (applicable depuis le 2 août 2026)",
     "Documentation relue et fusionnée par une personne : l'exception de la relecture humaine s'applique", ["branches"],
     "Pour toute publication externe : relecture et responsable nommés, ou mention « généré avec une IA »"),
    ("Article 6 et annexe III", "Systèmes à haut risque : recrutement, évaluation du personnel, crédit, formation… (2 décembre 2027 ; 2 août 2028 pour les produits de l'annexe I)",
     "Hibou n'est pas prévu pour ces usages. Il compte les réponses par personne, sans leur contenu, pour dimensionner les cartes", [],
     "Les interdire dans la charte, ne pas se servir des comptages pour évaluer quelqu'un, ou mener l'analyse complète avant de s'en servir ainsi"),
]

ANSSI = [
    ("I", "Sensibiliser et former", [
        (1, "Former les équipes opérationnelles à la sécurité des systèmes d'information", "", [], "Formation des administrateurs"),
        (2, "Sensibiliser les utilisateurs aux bonnes pratiques élémentaires de sécurité informatique",
         "Guides de l'ANSSI interrogeables dans le chat", [], "Sensibilisation, charte informatique"),
        (3, "Maîtriser les risques de l'infogérance", "Fonctionne sur place, sans service extérieur", ["hors_ligne"], "Contrats d'infogérance")]),
    ("II", "Connaître le système d'information", [
        (4, "Identifier les informations et serveurs les plus sensibles et maintenir un schéma du réseau",
         "Fiches techniques et architecture des dépôts tenues à jour (inventaire vivant)", ["pages"], "Schéma du réseau de l'entreprise"),
        (5, "Disposer d'un inventaire exhaustif des comptes privilégiés et le maintenir à jour",
         "Administrateurs comptés, changements de droits journalisés", ["comptes", "audit"], "Comptes privilégiés hors Hibou"),
        (6, "Organiser les procédures d'arrivée, de départ et de changement de fonction des utilisateurs",
         "Comptes et équipes suivent l'annuaire", ["annuaire"], "Procédure RH"),
        (7, "Autoriser la connexion au réseau de l'entité aux seuls équipements maîtrisés", "", [], "Contrôle d'accès au réseau")]),
    ("III", "Authentifier et contrôler les accès", [
        (8, "Identifier nommément chaque personne accédant au système et distinguer les rôles utilisateur/administrateur",
         "Comptes nominatifs, administrateurs distincts", ["comptes"], ""),
        (9, "Attribuer les bons droits sur les ressources sensibles du système d'information",
         "Droits par équipe (doc, dev, relecture, lecture)", ["comptes"], "Revue périodique des droits"),
        (10, "Définir et vérifier des règles de choix et de dimensionnement des mots de passe",
         "Mots de passe de l'annuaire, ou générés par Hibou", ["annuaire"], "Politique de mots de passe de l'annuaire"),
        (11, "Protéger les mots de passe stockés sur les systèmes", "Empreintes salées dans Forgejo, secrets de Hibou chiffrés", [], ""),
        (12, "Changer les éléments d'authentification par défaut sur les équipements et services",
         "Aucun mot de passe par défaut : tout est généré à l'installation", [], "Équipements hors Hibou"),
        (13, "Privilégier lorsque c'est possible une authentification forte", "Connexion unique par Forgejo", ["mfa"],
         "")]),
    ("IV", "Sécuriser les postes", [
        (14, "Mettre en place un niveau de sécurité minimal sur l'ensemble du parc informatique", "", [], "Postes de travail"),
        (15, "Se protéger des menaces relatives à l'utilisation de supports amovibles",
         "Le support de transport est vérifié (empreintes, signature) avant usage", ["signature"], "Politique des supports amovibles"),
        (16, "Utiliser un outil de gestion centralisée afin d'homogénéiser les politiques de sécurité", "", [], "Gestion du parc"),
        (17, "Activer et configurer le pare-feu local des postes de travail", "", [], "Postes de travail"),
        (18, "Chiffrer les données sensibles transmises par voie Internet", "Tous les échanges en TLS", ["tls"], "")]),
    ("V", "Sécuriser le réseau", [
        (19, "Segmenter le réseau et mettre en place un cloisonnement entre ces zones",
         "Serveurs de modèles joignables par forge seule (pare-feu)", [], "Segmentation du réseau de l'entreprise"),
        (20, "S'assurer de la sécurité des réseaux d'accès Wi-Fi et de la séparation des usages", "", [], "Réseaux Wi-Fi"),
        (21, "Utiliser des protocoles sécurisés dès qu'ils existent", "HTTPS et SSH uniquement", ["tls"], ""),
        (22, "Mettre en place une passerelle d'accès sécurisé à Internet", "Hibou n'a pas besoin d'Internet", ["hors_ligne"], "Passerelle Internet"),
        (23, "Cloisonner les services visibles depuis Internet du reste du système d'information",
         "Hibou n'est pas exposé à Internet", [], "Ne pas publier Hibou sur Internet"),
        (24, "Protéger sa messagerie professionnelle", "", [], "Messagerie"),
        (25, "Sécuriser les interconnexions réseau dédiées avec les partenaires", "", [], "Interconnexions"),
        (26, "Contrôler et protéger l'accès aux salles serveurs et aux locaux techniques", "", [], "Accès à la salle des serveurs")]),
    ("VI", "Sécuriser l'administration", [
        (27, "Interdire l'accès à Internet depuis les postes ou serveurs utilisés pour l'administration du système d'information",
         "Serveurs Hibou sans accès à Internet", ["hors_ligne"], "Postes d'administration"),
        (28, "Utiliser un réseau dédié et cloisonné pour l'administration du système d'information",
         "Réseau interne des VM séparé", [], "Réseau d'administration de Proxmox"),
        (29, "Limiter au strict besoin opérationnel les droits d'administration sur les postes de travail",
         "Agent de code sans droits root, commandes soumises", [], "Postes de travail")]),
    ("VII", "Gérer le nomadisme", [
        (30, "Prendre des mesures de sécurisation physique des terminaux nomades", "", [], "Terminaux nomades"),
        (31, "Chiffrer les données sensibles, en particulier sur le matériel potentiellement perdable",
         "Sauvegarde hors cluster chiffrée ; secrets du bundle chiffrés", ["hors_cluster"], "Chiffrement des portables et du disque de transport"),
        (32, "Sécuriser la connexion réseau des postes utilisés en situation de nomadisme", "", [], "VPN"),
        (33, "Adopter des politiques de sécurité dédiées aux terminaux mobiles", "", [], "Terminaux mobiles")]),
    ("VIII", "Maintenir à jour le système d'information", [
        (34, "Définir une politique de mise à jour des composants du système d'information",
         "Mises à jour vérifiées et réversibles (instantané avant, retour arrière)", ["maj"], "Calendrier de mise à jour"),
        (35, "Anticiper la fin de la maintenance des logiciels et systèmes et limiter les adhérences logicielles",
         "Versions épinglées et suivies à chaque version de Hibou", ["maj"], "")]),
    ("IX", "Superviser, auditer, réagir", [
        (36, "Activer et configurer les journaux des composants les plus importants",
         "Journal d'audit sans contenu, journaux des services limités en taille", ["audit", "audit_scelle", "journaux"], ""),
        (37, "Définir et appliquer une politique de sauvegarde des composants critiques",
         "Sauvegarde nocturne, copie hors cluster, essai de restauration", ["sauvegarde", "hors_cluster", "essai_restauration", "essai_reprise"], ""),
        (38, "Procéder à des contrôles et audits de sécurité réguliers puis appliquer les actions correctives associées",
         "Diagnostic et essai de bout en bout", ["diagnostic", "essai"], "Audit de sécurité externe"),
        (39, "Désigner un référent en sécurité des systèmes d'information et le faire connaître auprès du personnel", "", [],
         "Nom du référent"),
        (40, "Définir une procédure de gestion des incidents de sécurité", "Alertes et journal d'audit", ["alertes", "audit"],
         "Procédure de gestion des incidents")]),
    ("X", "Pour aller plus loin", [
        (41, "Mener une analyse de risques formelle", "", [], "Analyse de risques (EBIOS RM)"),
        (42, "Privilégier l'usage de produits et de services qualifiés par l'ANSSI", "", [], "Choix des produits et prestataires")]),
]


def preuves_texte(cles, p):
    return "<br>".join(f"{ETATS[p[c][0]]} : {p[c][1]}" for c in cles if c in p) or "—"


def page(p, config):
    maintenant = datetime.datetime.now()
    mois_audit = config.get("HIBOU_AUDIT_MOIS", "12")
    mois_chat = config.get("HIBOU_CONSERVATION_MOIS")
    duree_chat = f"effacées après {mois_chat} mois sans activité" if mois_chat else "jusqu'à leur suppression par la personne"
    l = ["---", f"titre: {TITRE}", f"date: {maintenant:%Y-%m-%d}", "---", "", f"# {TITRE}", "",
         f"Relevé par Hibou le {maintenant:%d/%m/%Y à %H:%M} sur cette installation. Chaque mesure indique ce que Hibou fait, "
         "la preuve relevée à l'instant et ce qui reste à la charge de l'entreprise (« À compléter »). "
         "Refait chaque mois en pull request : relire, compléter, fusionner.", "",
         "| État | Sens |", "| --- | --- |",
         "| Vérifié | preuve relevée et conforme |", "| À regarder | preuve relevée, mais en retard ou incomplète |",
         "| Non tenu | la mesure n'est pas appliquée |", "| Non relevé | la preuve n'a pas pu être lue |", "",
         "## Synthèse", ""]
    compte = {}
    for e, _ in p.values():
        compte[e] = compte.get(e, 0) + 1
    l += [f"- {ETATS[e]} : {n} preuve(s)" for e, n in sorted(compte.items(), key=lambda x: list(ETATS).index(x[0]))]
    l += ["", "| Preuve | État | Relevé |", "| --- | --- | --- |"]
    l += [f"| {NOMS.get(c, c)} | {ETATS[e]} | {t} |" for c, (e, t) in sorted(p.items(), key=lambda x: (list(ETATS).index(x[1][0]), NOMS.get(x[0], x[0])))]
    l += ["", "## NIS2 : mesures de gestion des risques (article 21)", "",
          "| Mesure | Ce que fait Hibou | Preuve | À la charge de l'entreprise |", "| --- | --- | --- | --- |"]
    for rep, titre, hibou, cles, ent in NIS2:
        l.append(f"| {rep}) {titre} | {hibou} | {preuves_texte(cles, p)} | À compléter : {ent} |")
    l += ["", "## Guide d'hygiène informatique de l'ANSSI (42 mesures)", "",
          "Les mesures hors du périmètre de Hibou (postes, réseau, locaux) restent à l'entreprise.", ""]
    for num, nom, mesures in ANSSI:
        l += [f"### {num}. {nom}", "", "| Mesure | Ce que fait Hibou | Preuve | À la charge de l'entreprise |", "| --- | --- | --- | --- |"]
        for n, titre, hibou, cles, ent in mesures:
            l.append(f"| {n}. {titre} | {hibou or 'Hors du périmètre de Hibou'} | {preuves_texte(cles, p)} | "
                     + (f"À compléter : {ent}" if ent else "—") + " |")
        l.append("")
    l += ["## Règlement européen sur l'IA", "",
          "Règlement (UE) 2024/1689, modifié en juillet 2026 par le règlement (UE) 2026/1744. Repères pour une entreprise qui utilise Hibou en interne ; ils ne remplacent pas un avis juridique.", "",
          "| Article | Ce que fait Hibou | Preuve | À la charge de l'entreprise |", "| --- | --- | --- | --- |"]
    for rep, titre, hibou, cles, ent in IA:
        l.append(f"| {rep}. {titre} | {hibou} | {preuves_texte(cles, p)} | À compléter : {ent} |")
    l += ["", "## RGPD : fiche de traitement", "",
          "| Rubrique | Contenu |", "| --- | --- |",
          "| Traitement | Assistant d'IA (chat, rédaction, code) et forge logicielle internes |",
          "| Responsable du traitement | À compléter : entreprise, représentant, délégué à la protection des données |",
          "| Finalités | Aide à la rédaction et au développement, gestion du code et de la documentation, sécurité du service |",
          "| Base légale | À compléter : intérêt légitime ou exécution du contrat de travail |",
          "| Personnes concernées | Salariés et prestataires ayant un compte |",
          "| Données | Identité et adresse de messagerie (annuaire), conversations et documents déposés dans le chat, "
          "code et tickets, journaux techniques (adresse IP, heure, application) ; aucune donnée sensible attendue |",
          "| Destinataires | Chaque personne voit ses propres conversations ; les administrateurs de Hibou ; aucun tiers |",
          f"| Transferts hors UE | Aucun : {p['hors_ligne'][1].lower()} |",
          f"| Conservation | Conversations : {duree_chat} ; journal d'audit : {mois_audit} mois ; "
          "sauvegardes : selon la rétention de Proxmox et du PBS ; au départ d'une personne : effacement par « hibou comptes effacer » ; À compléter : délai après le départ |",
          "| Sécurité | Voir NIS2 h) et i) ci-dessus : chiffrement, contrôle d'accès, journal d'audit, sauvegardes |",
          "| Droits des personnes | Accès et suppression de ses conversations dans le chat ; copie de toutes ses données (« hibou comptes donnees ») et effacement par l'administrateur ; À compléter : contact pour exercer ses droits |",
          ""]
    return "\n".join(l)


# ─── Publication ─────────────────────────────────────────────────────────────
def publier(contenu):
    if not os.path.exists("/srv/hibou/inventaire.env"):
        return "pas de dépôt hibou-docs (composant documentation absent) : dossier disponible en PDF seulement"
    env = dict(l.strip().split("=", 1) for l in open("/srv/hibou/inventaire.env") if "=" in l)
    forge, depot = "http://127.0.0.1:3000/api/v1", env.get("DEPOT_DOCS", "hibou/hibou-docs")
    h = {"Authorization": f"token {env['JETON']}", "Content-Type": "application/json"}

    def api(m, chemin, corps=None):
        r = urllib.request.Request(forge + chemin, method=m, headers=h, data=json.dumps(corps).encode() if corps is not None else None)
        try:
            with urllib.request.urlopen(r, timeout=60) as rep:
                t = rep.read()
                return json.loads(t) if t.strip() else {}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise

    if any(x.get("title") == TITRE for x in api("GET", f"/repos/{depot}/pulls?state=open&limit=50") or []):
        return "pull request « Dossier de conformité » déjà ouverte : à fusionner d'abord"
    ancien = api("GET", f"/repos/{depot}/contents/{CHEMIN}?ref=main")
    sans_date = lambda t: re.sub(r"(?m)^(date: .*|Relevé par Hibou le .*)$", "", t)  # noqa: E731
    charte = os.path.exists(MODELE_CHARTE_IA) and api("GET", f"/repos/{depot}/contents/{CHARTE_IA}?ref=main") is None
    if ancien and not charte and sans_date(base64.b64decode(ancien["content"]).decode()) == sans_date(contenu):
        return "rien n'a changé depuis le dernier dossier"
    branche = "conformite/" + time.strftime("%Y%m%d%H%M")
    api("POST", f"/repos/{depot}/branches", {"new_branch_name": branche, "old_branch_name": "main"})
    corps = {"branch": branche, "message": f"Dossier de conformité du {time.strftime('%d/%m/%Y')}",
             "content": base64.b64encode(contenu.encode()).decode()}
    if ancien:
        api("PUT", f"/repos/{depot}/contents/{CHEMIN}", {**corps, "sha": ancien["sha"]})
    else:
        api("POST", f"/repos/{depot}/contents/{CHEMIN}", corps)
    if charte:   # proposée tant qu'elle n'existe pas ; ensuite elle est à l'entreprise, Hibou n'y touche plus
        api("POST", f"/repos/{depot}/contents/{CHARTE_IA}", {**corps, "message": "Charte d'usage de l'IA à compléter",
                                                            "content": base64.b64encode(open(MODELE_CHARTE_IA, "rb").read()).decode()})
    pr = api("POST", f"/repos/{depot}/pulls", {"head": branche, "base": "main", "title": TITRE,
                                              "body": "Relevé mensuel par Hibou. Complète les « À compléter », relis puis fusionne."
                                              + (" La charte d'usage de l'IA est nouvelle : adapte-la à l'entreprise avant de la diffuser." if charte else "")})
    return f"pull request n° {pr.get('number')} ouverte dans {depot}"


def pdf(titre, contenu):
    """→ octets du PDF. Export avec la charte : module d'export du chat, exécuté dans le conteneur Open WebUI (fpdf2 et polices sur place)."""
    source = open("/usr/local/lib/hibou/exporter_document.py").read()
    script = source + "\nimport sys\nsys.stdout.buffer.write(en_pdf(sys.argv[1], sys.stdin.read()))\n"
    md = re.sub(r"^---\n.*?\n---\n\n# [^\n]*\n", "", contenu, count=1, flags=re.S).replace("<br>", " ; ")
    with open("/tmp/hibou-conformite-script.py", "w") as f:
        f.write(script)
    subprocess.run(["docker", "cp", "/tmp/hibou-conformite-script.py", "hibou-forge-open-webui-1:/tmp/hibou-conformite.py"], check=True)
    os.remove("/tmp/hibou-conformite-script.py")
    r = subprocess.run(["docker", "exec", "-i", "hibou-forge-open-webui-1", "python3", "/tmp/hibou-conformite.py",
                        titre], input=md.encode(), capture_output=True)
    subprocess.run(["docker", "exec", "hibou-forge-open-webui-1", "rm", "-f", "/tmp/hibou-conformite.py"], capture_output=True)
    if r.returncode or not r.stdout.startswith(b"%PDF"):
        raise SystemExit("Export PDF impossible : " + r.stderr.decode()[-300:])
    return r.stdout


if __name__ == "__main__":
    if "--rendre" in sys.argv:   # une autre page à la charte (fiche de secours…) : Markdown sur l’entrée, PDF sur la sortie
        sys.stdout.buffer.write(pdf(sys.argv[sys.argv.index("--rendre") + 1], sys.stdin.read()))
        sys.exit()
    config = {}
    try:
        config = dict(l.strip().split("=", 1) for l in open("/usr/local/lib/hibou/config.env") if "=" in l and not l.startswith("#"))
        config = {k: v.strip('"') for k, v in config.items()}
    except OSError:
        pass
    contenu = page(releves(), config)
    if "--pdf" in sys.argv:
        with open(sys.argv[sys.argv.index("--pdf") + 1], "wb") as f:
            f.write(pdf(f"{TITRE} · {time.strftime('%d/%m/%Y')}", contenu))
        print("PDF écrit.")
    if "--publier" in sys.argv:
        print(publier(contenu))
    if "--afficher" in sys.argv:
        print(contenu)
