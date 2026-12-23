"""Hibou : page d'administration (0.20.0, #62), service hibou-admin sur forge (docker0:8094, derrière Caddy).

Caddy ne laisse passer que les administrateurs (groupe hibou:owners, connexion unique) et ajoute X-Auth-Request-User.
Une demande valable (liste fermée d'actions.py) est signée avec la clé de la page (ssh-keygen -Y sign, espace « hibou-admin »)
et déposée dans la file. L'hôte Proxmox vient la chercher (connexion sortante de l'hôte, jamais l'inverse), vérifie la
signature avec la clé publique qu'il a retenue, revérifie la demande, l'exécute et rend son compte rendu, affiché ici.
Ligne de commande (root, appelée par l'hôte en SSH) : page.py prendre | page.py rendre <id> <statut> (compte rendu sur stdin).
"""
import html, http.server, json, os, re, subprocess, sys, time, urllib.parse, urllib.request, uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import actions  # noqa: E402

D = os.environ.get("HIBOU_ADMIN_DOSSIER", "/srv/hibou/admin")
AUDIT = "/srv/hibou/audit/entree.jsonl"


def journal(qui, action, objet):
    try:
        with open(AUDIT, "a") as f:
            f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "source": "admin", "qui": qui, "action": action,
                                "objet": objet[:120], "adresse": ""}, ensure_ascii=False) + "\n")
    except OSError:
        pass


with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "page.html"), encoding="utf-8") as _f:
    PAGE = _f.read()
ACCES = os.environ.get("HIBOU_ACCES", "/root/hibou-acces.txt")


def cles():
    """0.24.0 : clés d'API personnelles, lues dans hibou-acces.txt (forge, root seul). → {nom: (équipes, clé)}."""
    out, dedans = {}, False
    try:
        lignes = open(ACCES, encoding="utf-8").read().splitlines()
    except OSError:
        return out
    for l in lignes:
        if l.startswith("Clés d’API personnelles"):
            dedans = True
            continue
        if dedans:
            if not l.strip():
                break
            m = re.fullmatch(r"\s+([a-z][a-z0-9-]{1,30})\s+([a-z,]+)\s+([A-Za-z0-9]{20,128})\s*", l)
            if m:
                out[m.group(1)] = (m.group(2), m.group(3))
    # Comptes créés dans Forgejo ou venus de l'annuaire : pas dans hibou-acces.txt ; leur clé est celle de leur instance
    # OpenCode (souvent la clé commune). Plus la clé commune elle-même.
    commune = cle_opencode(OPENCODE + ".json")
    try:
        noms = sorted(f[:-5] for f in os.listdir(OPENCODE) if f.endswith(".json"))
    except OSError:
        noms = []
    for n in noms:
        k = cle_opencode(os.path.join(OPENCODE, n + ".json"))
        if k and n not in out and re.fullmatch(r"[a-z][a-z0-9._-]{1,63}", n):
            out[n] = ("dev (clé commune)" if k == commune else "dev", k)
    if commune:
        out["(clé commune)"] = ("OpenCode, comptes sans clé à eux", commune)
    return out


OPENCODE = os.environ.get("HIBOU_OPENCODE", "/srv/hibou/opencode")


def cle_opencode(f):
    try:
        k = json.load(open(f))["provider"]["hibou"]["options"]["apiKey"]
        return k if isinstance(k, str) and re.fullmatch(r"[A-Za-z0-9]{20,128}", k) else ""
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def chemin(etat, i):
    return os.path.join(D, etat, f"{i}.json")


CONFIG = "/home/hibou/hibou-bundle/config.env"


def roles_deployes():
    """forge, puis doc et dev s'ils sont déployés (HIBOU_ROLES du bundle copié sur forge)."""
    try:
        m = re.search(r"^HIBOU_ROLES=(.*)$", open(CONFIG).read(), re.M)
        r = [x for x in re.split(r"[^a-z]+", m.group(1)) if x in ("doc", "dev")] if m else ["doc", "dev"]
    except OSError:
        r = ["doc", "dev"]
    return r + ["forge"]


def role_de(action, params):
    """Hôte qui exécute : celui de la VM mise à jour ; pour tout le reste, celui de forge."""
    return params.get("role") if action == "mettre-a-jour" and params.get("role") in ("doc", "dev") else "forge"


def deposer(qui, action, params):
    # « Mettre à jour tout » : une demande signée par serveur, tirée chacune par l'hôte de sa VM (trois hôtes en
    # production, un seul sur un petit site : il les fait l'une après l'autre, forge en dernier).
    if action == "mettre-a-jour" and params.get("role") == "tout":
        return [deposer1(qui, action, {"role": r}, k) for k, r in enumerate(roles_deployes())][0]
    return deposer1(qui, action, params)


def deposer1(qui, action, params, k=0):
    i = time.strftime("%Y%m%d-%H%M%S-") + f"{k:x}" + uuid.uuid4().hex[:5]
    demande = json.dumps({"id": i, "action": action, "params": params, "qui": qui, "t": int(time.time())}, ensure_ascii=False, sort_keys=True)
    sig = subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", os.path.join(D, "cle"), "-n", "hibou-admin"],
                         input=demande, capture_output=True, text=True, check=True).stdout
    with open(chemin("file", i), "w") as f:
        json.dump({"demande": demande, "signature": sig}, f)
    os.chmod(chemin("file", i), 0o600)
    # Ce que la page affiche : jamais le mot de passe ni le contenu du CSV.
    vue = {k: ("•••" if k in ("mdp", "csv") else v) for k, v in params.items()}
    with open(chemin("vues", i), "w") as f:
        json.dump({"id": i, "action": action, "params": vue, "qui": qui, "t": int(time.time()), "statut": "en attente"}, f)
    journal(qui, f"admin {action}", " ".join(f"{k}={v}" for k, v in vue.items()))
    return i


def prendre(roles=None):
    """Plus ancienne demande en attente pour cet hôte → stdout (JSON), retirée de la file (son mot de passe ne reste pas
    sur forge). roles : VM présentes sur l'hôte qui tire (« forge,doc ») ; absent : toutes (hôte d'avant la 0.22.0)."""
    for n in sorted(os.listdir(os.path.join(D, "file"))):
        p = os.path.join(D, "file", n)
        t = open(p).read()
        if roles is not None:
            try:
                d = json.loads(json.loads(t)["demande"])
                if role_de(d.get("action"), d.get("params") or {}) not in roles:
                    continue
            except (ValueError, KeyError, TypeError):
                pass   # illisible : le premier hôte la prend et la refuse
        os.remove(p)
        v = chemin("vues", n[:-5])
        if os.path.exists(v):
            d = json.load(open(v)); d["statut"] = "en cours"; json.dump(d, open(v, "w"))
        print(t)
        return 0
    return 0


def rendre(i, statut):
    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}", i) or statut not in ("réussi", "échec", "refusé"):
        return 1
    v = chemin("vues", i)
    d = json.load(open(v)) if os.path.exists(v) else {"id": i}
    d.update(statut=statut, fin=int(time.time()), compte_rendu=sys.stdin.read()[-30000:])
    json.dump(d, open(v, "w"))
    journal("hôte", f"admin {d.get('action', '?')} : {statut}", i)
    return 0


def historique(n=40):
    vs = []
    for f in sorted(os.listdir(os.path.join(D, "vues")), reverse=True)[:n]:
        try:
            vs.append(json.load(open(os.path.join(D, "vues", f))))
        except (OSError, ValueError):
            pass
    return vs


# ─── Mesures de la vue d'ensemble : Prometheus, sur la même VM. Des nombres seulement, jamais de contenu. ───
REQUETES = {
    "marche": 'max by (machine) (up{machine=~"forge|doc|dev"})',
    "memoire": '100 * sum by (machine) (nvidia_smi_memory_used_bytes{machine=~"doc|dev"}) / sum by (machine) (nvidia_smi_memory_total_bytes)',
    "disque": 'max by (machine) (100 * (1 - node_filesystem_avail_bytes{machine=~"forge|doc|dev",fstype!~"tmpfs|overlay|squashfs"} / node_filesystem_size_bytes))',
    "en_cours": "sum(hibou_llm_en_cours)", "en_attente": "sum(hibou_llm_en_attente)",
    "sauvegarde": "max by (type) (hibou_sauvegarde_derniere_reussite_timestamp)",
    "restauration": "max(hibou_essai_restauration_derniere_reussite_timestamp)",
    "reponses": "sum by (serveur) (increase(hibou_llm_requetes_total[7d]))"}


def mesures(base=os.environ.get("HIBOU_ADMIN_PROM", "")):
    """→ {nom: {étiquette: valeur}, "alertes": […]} ; None si la supervision est absente ou ne répond pas."""
    try:
        if not base:
            ip = subprocess.run(["docker", "inspect", "hibou-forge-prometheus-1", "--format", "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}"],
                                capture_output=True, text=True, timeout=5).stdout.split()
            base = f"http://{ip[0]}:9090"
        lire = lambda c: json.load(urllib.request.urlopen(f"{base}/api/v1/{c}", timeout=4))["data"]
        out = {}
        for nom, q in REQUETES.items():
            points = lire("query?" + urllib.parse.urlencode({"query": q}))["result"]
            out[nom] = {next(iter(s["metric"].values()), ""): float(s["value"][1]) for s in points if s["value"][1] not in ("NaN", "+Inf", "-Inf")}
        out["alertes"] = [{"nom": a["labels"].get("alertname", ""), "resume": a["annotations"].get("resume", "")}
                          for a in lire("alerts")["alerts"] if a.get("state") == "firing"]
        return out
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
        return None


NOMS = {"id": "Identifiant", "courriel": "Courriel", "equipes": "Équipes", "mdp": "Mot de passe initial", "rang": "Priorité",
        "liste": "Composants", "message": "Message", "csv": "Une ligne par personne"}
AIDES = {"id": "En minuscules, sans accent : lettres, chiffres, tirets.", "rang": "0 passe en premier.", "mdp": "8 caractères au moins.", "liste": "Séparés par des virgules : chat,code,images."}
EXEMPLES = {"id": "alice", "courriel": "alice@exemple.fr", "csv": "identifiant;courriel;doc|dev|doc,dev[;mot de passe]"}
BOUTONS = {"comptes-ajouter": "Ajouter", "comptes-importer": "Importer", "comptes-equipes": "Changer les équipes", "comptes-priorite": "Changer la priorité",
           "comptes-nouvelle-cle": "Nouvelle clé", "comptes-retirer": "Retirer cette personne", "composants": "Appliquer", "renouveler-secrets": "Renouveler les secrets",
           "mettre-a-jour": "Mettre à jour", "diagnostic": "Lancer", "essai": "Lancer", "bench": "Lancer", "maintenance-annoncer": "Annoncer",
           "maintenance-retirer": "Retirer l'annonce", "nuit-appliquer": "Appliquer", "nuit-refuser": "Refuser"}
# Ce qui coupe un service, touche une personne ou ne se défait pas demande un accord, avec sa conséquence.
CONSEQUENCES = {"mettre-a-jour": "Le service sera coupé pendant la mise à jour. En cas d’échec, la version précédente revient toute seule.",
                "composants": "Les composants absents de la liste seront arrêtés.",
                "renouveler-secrets": "Les mots de passe internes changent et les services redémarrent.",
                "bench": "Les réponses seront plus lentes pendant la mesure.",
                "comptes-nouvelle-cle": "L’ancienne clé cessera de marcher sur ses postes.",
                "comptes-retirer": "Son accès et sa clé seront supprimés.",
                "nuit-appliquer": "Le changement part sur l’équipement.", "nuit-refuser": "Hibou de nuit n’appliquera pas ce changement."}
# Une action appartient à un onglet : l'autotest vérifie qu'aucune ne manque.
ONGLETS = {"personnes": ["comptes-ajouter", "comptes-importer", "comptes-equipes", "comptes-priorite", "comptes-nouvelle-cle", "comptes-retirer"],
           "serveurs": ["mettre-a-jour", "composants", "renouveler-secrets", "diagnostic", "essai", "bench"],
           "infra": ["nuit-appliquer", "nuit-refuser"], "maintenance": ["maintenance-annoncer", "maintenance-retirer"]}
SERVEURS = {"forge": "Dépôts, comptes et accès", "doc": "Chat, documents et images", "dev": "Hibou · Code"}


def icone(nom, c=""):
    return f'<span class="hb-icone{c} hb-icone--{nom}" aria-hidden="true"></span>'


def champ(nom, oblig, valeur=""):
    req, v = " required" if oblig else "", html.escape(valeur, quote=True)
    if nom == "equipes":
        s = '<select class="hb-champ__saisie" name="equipes"><option value="doc">doc</option><option value="dev">dev</option><option value="doc,dev">doc et dev</option></select>'
    elif nom in ("csv", "message"):
        s = f'<textarea class="hb-champ__saisie" name="{nom}" rows="4"{" maxlength=300" if nom == "message" else ""}{req} placeholder="{EXEMPLES.get(nom, "")}">{v}</textarea>'
    else:
        t = {"mdp": "password", "courriel": "email", "rang": "number"}.get(nom, "text")
        s = f'<input class="hb-champ__saisie" name="{nom}" type="{t}" value="{v}"{req} autocomplete="{"new-password" if nom == "mdp" else "off"}" placeholder="{EXEMPLES.get(nom, "")}">'
    aide = f'<span class="hb-champ__aide">{AIDES[nom]}</span>' if nom in AIDES else ""
    return f'<label class="hb-champ"><span class="hb-champ__libelle">{NOMS[nom]}{"" if oblig else ", facultatif"}</span>{s}{aide}</label>'


def formulaire(a, bouton="", fixes=None, valeurs=None, libelle="", extra="", texte=""):
    """Une action de la liste fermée → son formulaire. fixes : paramètres déjà connus, envoyés sans être montrés."""
    lib, ob, fac = actions.ACTIONS[a]
    fixes, e = fixes or {}, html.escape
    caches = "".join(f'<input type="hidden" name="{k}" value="{e(v, quote=True)}">' for k, v in fixes.items())
    champs = "".join(champ(k, k in ob, (valeurs or {}).get(k, "")) for k in {**ob, **fac} if k not in fixes and k != "confirmer")
    q = f' data-question="{e(CONSEQUENCES[a], quote=True)}"' if a in CONSEQUENCES else ""
    return (f'<form class="formulaire" data-action="{a}" data-libelle="{e(libelle or lib, quote=True)}"{q}>{caches}{champs}{extra}'
            f'<button class="hb-bouton{bouton}">{texte or BOUTONS[a]}</button></form>')


PROPOSITIONS = "/srv/hibou/nuit/propositions"


def propositions():
    """Propositions de Hibou de nuit encore à valider (fichiers JSON écrits sur forge par preparer.py)."""
    out = []
    try:
        noms = sorted(os.listdir(PROPOSITIONS))
    except OSError:
        return out
    for f in noms:
        try:
            p = json.load(open(os.path.join(PROPOSITIONS, f)))
        except (OSError, ValueError):
            continue
        if p.get("etat") == "à valider" and re.fullmatch(r"[0-9]{8}-[0-9]{1,4}", str(p.get("id"))):
            out.append(p)
    return out


def changements():
    """Onglet Infra : les changements préparés, avec leur différence et leur retour arrière."""
    e, out = html.escape, []
    for k, p in enumerate(propositions()):
        lib = f'{p.get("libelle", "")} sur {p.get("equipement", "")}'
        out.append(f'<section><h2 class="t-intertitre">{e(lib)}</h2><p class="note">Ticket #{e(str(p.get("ticket")))}, {e(p.get("titre", ""))}. Risque {e(p.get("risque", ""))}.</p>'
                   f'<div class="hb-code"><pre tabindex="0">{e(p.get("difference", ""))}</pre></div>'
                   f'<details><summary>Retour en arrière prévu</summary><div class="hb-code"><pre tabindex="0">{e(chr(10).join(p.get("retour", [])))}</pre></div></details>'
                   f'<div class="actions">{formulaire("nuit-appliquer", "" if k else " hb-bouton--principal", {"id": p["id"]}, libelle="Appliquer : " + lib)}'
                   f'{formulaire("nuit-refuser", " hb-bouton--danger", {"id": p["id"]}, libelle="Refuser : " + lib)}</div></section>')
    return "".join(out) or '<p class="hb-vide">Rien à valider. Hibou de nuit n’a rien préparé, ou tout a été traité.</p>'


def composants_actuels():
    try:
        m = re.search(r"^HIBOU_COMPOSANTS=[\"']?([a-z,-]*)", open(CONFIG).read(), re.M)
        return m.group(1) if m else ""
    except OSError:
        return ""


def ligne(titre, detail, fin="", ic="", attr=""):
    return (f'<li class="hb-liste__ligne"{attr}>{icone(ic) if ic else ""}<span class="hb-liste__corps"><span class="hb-liste__titre">{titre}</span>'
            f'<span class="hb-liste__detail">{detail}</span></span>{fin}</li>')


def page(qui):
    n = len(propositions())
    onglets = "".join(f'<button class="hb-onglets__onglet" role="tab" id="o-{i}" aria-controls="v-{i}" aria-selected="false" tabindex="-1">{icone(ic, " hb-icone--sm")}{t}'
                      f'<span class="hb-compte" id="n-{i}">{c or ""}</span></button>' for i, t, ic, c in (
                          ("accueil", "Vue d’ensemble", "accueil", 0), ("personnes", "Personnes", "personnes", 0), ("serveurs", "Serveurs", "serveur", 0),
                          ("infra", "Infra", "infra", n), ("maintenance", "Maintenance", "maintenance", 0), ("demandes", "Demandes", "historique", 0)))
    serveurs = [r for r in SERVEURS if r in roles_deployes()]
    attente = '<li class="hb-liste__ligne"><span class="hb-liste__corps"><span class="hb-squelette" style="width: 60%"></span></span></li>' * 2
    maj = lambda r: formulaire("mettre-a-jour", " hb-bouton--discret", {"role": r}, libelle=f"Mettre à jour : {r}")
    heures = '<label class="hb-case"><input type="checkbox" name="confirmer" value="oui">Même en heures ouvrées</label>'
    valeurs = {
        "ONGLETS": onglets, "QUI": html.escape(qui), "ATTENTE": attente, "CHANGEMENTS": changements(),
        "A_VALIDER": json.dumps([f'{p.get("libelle", "")} sur {p.get("equipement", "")}' for p in propositions()], ensure_ascii=False).replace("<", "\\u003c"),
        "SERVEURS": "".join(ligne(r, SERVEURS[r], f'<span class="hb-etat" data-serveur="{r}"></span>' + maj(r)) for r in serveurs),
        "LIBELLES": json.dumps({a: v[0] for a, v in actions.ACTIONS.items()}, ensure_ascii=False),
        "ROLES": json.dumps({r: SERVEURS[r] for r in serveurs}, ensure_ascii=False),
        "TOUT": formulaire("mettre-a-jour", " hb-bouton--principal", {"role": "tout"}, libelle="Mettre à jour : tout", texte="Tout mettre à jour"),
        "CONTROLES": ligne("Diagnostic", "Vérifie tous les services.", formulaire("diagnostic"), "bouclier")
                     + ligne("Essai de bout en bout", "Pose de vraies questions à Hibou.", formulaire("essai"), "valider")
                     + ligne("Mesure des performances", "Charge les cartes pendant le test.", formulaire("bench", extra=heures), "eclair"),
        "COMPOSANTS": formulaire("composants", valeurs={"liste": composants_actuels()}), "SECRETS": formulaire("renouveler-secrets", " hb-bouton--danger"),
        "ANNONCER": formulaire("maintenance-annoncer", " hb-bouton--principal", valeurs={"message": "Ce soir de 20 h à 21 h : mise à jour de Hibou. Le chat sera coupé quelques minutes."}),
        "RETIRER": formulaire("maintenance-retirer", " hb-bouton--discret"),
        "AJOUTER": formulaire("comptes-ajouter", " hb-bouton--principal"), "IMPORTER": formulaire("comptes-importer"),
        "FICHE": formulaire("comptes-equipes", "", {"id": ""}) + formulaire("comptes-priorite", "", {"id": ""}),
        "NOUVELLE_CLE": formulaire("comptes-nouvelle-cle", "", {"id": ""}), "RETRAIT": formulaire("comptes-retirer", " hb-bouton--danger", {"id": ""})}
    return re.sub(r"@([A-Z_]+)@", lambda m: valeurs[m[1]], PAGE)   # une seule passe : un texte affiché n'est jamais relu comme une marque


_t = "/tmp/hibou-acces-essai.txt"
open(_t, "w").write("x\nClés d’API personnelles (en-tête) :\n  https://a   https://b\n  alice                doc,dev   " + "A1" * 20 + "\n\nautre\n")
ACCES, _a, OPENCODE, _o = _t, ACCES, "/nonexistent", OPENCODE
assert cles() == {"alice": ("doc,dev", "A1" * 20)}
ACCES, OPENCODE = _a, _o; os.remove(_t)
assert role_de("mettre-a-jour", {"role": "dev"}) == "dev" and role_de("diagnostic", {}) == "forge"
assert role_de("mettre-a-jour", {"role": "forge"}) == "forge"
assert sorted(a for l in ONGLETS.values() for a in l) == sorted(actions.ACTIONS), "chaque action dans un onglet"
assert set(BOUTONS) == set(actions.ACTIONS) and set(CONSEQUENCES) <= set(BOUTONS)
_h = page('<b>"@QUI@')
assert "&lt;b&gt;&quot;@QUI@" in _h and "<b>" not in _h, "nom affiché tel quel"
assert all(f'data-action="{a}"' in _h for a in actions.ACTIONS if not a.startswith("nuit-")), "chaque action a son formulaire"
assert mesures("http://127.0.0.1:9") is None


class R(http.server.BaseHTTPRequestHandler):
    def qui(self):
        return self.headers.get("X-Auth-Request-Preferred-Username") or self.headers.get("X-Auth-Request-User") or ""

    def envoyer(self, code, corps, type_="application/json"):
        b = corps.encode() if isinstance(corps, str) else json.dumps(corps, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{type_}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; font-src 'self' data:; img-src 'self' data:")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if not self.qui():
            return self.envoyer(403, {"erreur": "connexion requise"})
        p = self.path.split("?")[0].rstrip("/")
        if p.endswith("/cles") or p.endswith("/cle"):
            if self.headers.get("X-Hibou-Admin") != "1":
                return self.envoyer(403, {"erreur": "en-tête manquant"})
            c = cles()
            if p.endswith("/cles"):   # masquées : les 4 derniers caractères seulement
                return self.envoyer(200, [{"nom": n, "equipes": e, "fin": k[-4:]} for n, (e, k) in c.items()])
            nom = urllib.parse.unquote(self.path.partition("nom=")[2].split("&")[0])
            if nom not in c:
                return self.envoyer(404, {"erreur": "personne inconnue"})
            journal(self.qui(), "admin clé affichée", nom)   # qui a vu la clé de qui ; jamais la clé
            return self.envoyer(200, {"nom": nom, "cle": c[nom][1]})
        if p.endswith("/etat") or p.endswith("/mesures"):
            if self.headers.get("X-Hibou-Admin") != "1":
                return self.envoyer(403, {"erreur": "en-tête manquant"})
            return self.envoyer(200, historique() if p.endswith("/etat") else mesures())
        return self.envoyer(200, page(self.qui()), "text/html")

    def do_POST(self):
        # X-Hibou-Admin : un formulaire d'un autre site ne peut pas l'ajouter (protection contre les requêtes forgées).
        if not self.qui() or self.headers.get("X-Hibou-Admin") != "1" or not self.path.rstrip("/").endswith("/demande"):
            return self.envoyer(403, {"erreur": "refusé"})
        try:
            d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 300000)))
            a, p = d.get("action"), d.get("params") or {}
        except (ValueError, AttributeError):
            return self.envoyer(400, {"erreur": "demande illisible"})
        raison = actions.verifier(a, p)
        if raison:
            journal(self.qui(), "admin refusé", f"{a} : {raison}")
            return self.envoyer(400, {"erreur": raison})
        return self.envoyer(200, {"id": deposer(self.qui(), a, p)})

    def log_message(self, *a):
        pass


if __name__ == "__main__" and os.environ.get("HIBOU_AUTOTEST") != "1":
    for x in ("file", "vues"):
        os.makedirs(os.path.join(D, x), mode=0o700, exist_ok=True)
    if sys.argv[1:2] == ["prendre"]:
        sys.exit(prendre(sys.argv[2].split(",") if len(sys.argv) > 2 else None))
    if sys.argv[1:2] == ["rendre"]:
        sys.exit(rendre(sys.argv[2], sys.argv[3]))
    ip = subprocess.run(["ip", "-4", "-o", "addr", "show", "docker0"], capture_output=True, text=True).stdout
    m = re.search(r"inet ([0-9.]+)/", ip)
    http.server.ThreadingHTTPServer((m.group(1) if m else "127.0.0.1", 8094), R).serve_forever()
