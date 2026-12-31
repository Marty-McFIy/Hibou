"""Hibou : page d'administration (0.20.0, #62), service hibou-admin sur forge (docker0:8094, derrière Caddy).

Caddy ne laisse passer que les administrateurs (équipes Owners et administration, connexion unique) et ajoute X-Auth-Request-User.
Le rôle est relu dans Forgejo à chaque demande : retiré, il ne sert plus, même session ouverte (N651). Le compte administrateur de
Hibou (fichier « principal ») est le seul sans restriction : lui seul donne ou retire le rôle et voit les clés.
Une demande valable (liste fermée d'actions.py) est signée avec la clé de la page (ssh-keygen -Y sign, espace « hibou-admin »)
et déposée dans la file. L'hôte Proxmox vient la chercher (connexion sortante de l'hôte, jamais l'inverse), vérifie la
signature avec la clé publique qu'il a retenue, revérifie la demande, l'exécute et rend son compte rendu, affiché ici.
Ligne de commande (root, appelée par l'hôte en SSH) : page.py prendre | page.py rendre <id> <statut> (compte rendu sur stdin)
| page.py compte <nom> | page.py tout-puissants | page.py outils-en-attente.
"""
import hmac, html, http.server, json, os, re, sqlite3, subprocess, sys, time, urllib.parse, uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import actions  # noqa: E402
import depart

D = os.environ.get("HIBOU_ADMIN_DOSSIER", "/srv/hibou/admin")
AMONT = os.environ.get("HIBOU_AMONT_FICHIER", "/srv/hibou/amont.secret")
BILANS, BILAN = os.environ.get("HIBOU_BILAN_DOSSIER", "/srv/hibou/bilans"), re.compile(r"20\d\d-\d\d\.pdf")


def amont_ok(valeur, fichier=None):
    """Vrai si la demande vient de Caddy : en-tête X-Hibou-Amont égal au secret du site (temps constant). Sans secret : refus."""
    try:   # une ligne ; deux le temps d’un renouvellement (nouveau, ancien)
        secrets = [l.strip() for l in open(fichier or AMONT) if len(l.strip()) >= 32]
    except OSError:
        return False
    v = (valeur or "").encode()
    return any([hmac.compare_digest(v, x.encode()) for x in secrets])


def administrateur(groupes):
    """Groupes transmis par oauth2-proxy (via Caddy) : Owners ou administration exigé, en plus du filtrage de Caddy et de role()."""
    return bool({"hibou:owners", "hibou:administration"} & {g.strip() for g in (groupes or "").split(",")})
AUDIT = "/srv/hibou/audit/entree.jsonl"


def journal(qui, action, objet):
    try:
        with open(AUDIT, "a") as f:
            f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "source": "admin", "qui": qui, "action": action,
                                "objet": objet[:120], "adresse": ""}, ensure_ascii=False) + "\n")
    except OSError:
        pass


FORGEJO = os.environ.get("HIBOU_FORGEJO_DB", "/srv/forgejo/data/gitea/gitea.db")
SERVICE = re.compile(r"(hibou|essai)-")


def principal():
    """Compte administrateur de Hibou (HIBOU_ADMIN_NOM), le seul sans restriction."""
    try:
        return open(os.path.join(D, "principal")).read().strip().lower()
    except OSError:
        return ""


def comptes_forgejo():
    """{nom: {courriel, actif, annuaire, site, equipes}} : personnes de Forgejo, état du moment. Base illisible : {} (personne)."""
    try:
        f = sqlite3.connect(f"file:{FORGEJO}?mode=ro", uri=True, timeout=10)
        try:
            out = {n: {"courriel": (e or "").lower(), "actif": bool(a) and not b, "annuaire": s != 0, "site": bool(ad), "equipes": set()}
                   for n, e, a, b, s, ad in f.execute(
                       "SELECT lower_name, email, is_active, prohibit_login, login_source, is_admin FROM user WHERE type = 0")}
            for n, t in f.execute("SELECT u.lower_name, team.lower_name FROM team_user tu JOIN team ON team.id = tu.team_id "
                                  "JOIN user org ON org.id = tu.org_id JOIN user u ON u.id = tu.uid WHERE org.lower_name = 'hibou'"):
                if n in out:
                    out[n]["equipes"].add(t)
            return out
        finally:
            f.close()
    except sqlite3.Error:
        return {}


def role(nom, comptes=None):
    """→ "principal", "admin" ou None, d'après les équipes de Forgejo au moment de la demande."""
    nom = (nom or "").lower()
    if nom and nom == principal():
        return "principal"
    c = (comptes_forgejo() if comptes is None else comptes).get(nom)
    return "admin" if c and c["actif"] and c["equipes"] & {"owners", "administration"} else None


def etat_compte(nom):
    """Pour l'hôte : « absent », « bloque », « annuaire » ou « local », suivi de « admin » si le compte a le rôle."""
    cs = comptes_forgejo()
    c = cs.get(nom.lower())
    if not c:
        return "absent"
    return ("bloque" if not c["actif"] else "annuaire" if c["annuaire"] else "local") + (" admin" if role(nom, cs) else "")


def tout_puissants():
    """Autres comptes que le principal, propriétaires de l'organisation ou administrateurs de Forgejo."""
    p = principal()
    return sorted(n for n, c in comptes_forgejo().items() if n != p and c["actif"] and (c["site"] or "owners" in c["equipes"]))


def outils_en_attente():
    """[(dépôt, numéro)] : pull requests « mise à jour des outils » de Hibou que personne n'a encore fusionnées (N983)."""
    f = sqlite3.connect(f"file:{FORGEJO}?mode=ro", uri=True, timeout=10)
    try:
        return f.execute('SELECT r.lower_name, i."index" FROM pull_request p JOIN issue i ON i.id = p.issue_id JOIN repository r ON r.id = p.base_repo_id '
                         "JOIN user o ON o.id = r.owner_id WHERE o.lower_name = 'hibou' AND NOT i.is_closed AND p.head_branch LIKE 'hibou/outils-%' ORDER BY 1, 2").fetchall()
    finally:
        f.close()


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
    # Personnes retirées par « hibou comptes retirer » : montrées retirées, sans équipe ni clé utilisable.
    try:
        retires = {l.strip() for l in open(RETIRES, encoding="utf-8") if l.strip()}
    except OSError:
        retires = set()
    for n in retires:
        if n in out:
            out[n] = ("retiré (connexion bloquée)", out[n][1])
    return out


OPENCODE = os.environ.get("HIBOU_OPENCODE", "/srv/hibou/opencode")
RETIRES = os.environ.get("HIBOU_RETIRES_FICHIER", "/srv/hibou/retires.txt")


def cle_opencode(f):
    try:
        k = json.load(open(f))["providers"]["hibou"]["settings"]["apiKey"]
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
    return params.get("role") if action in ("mettre-a-jour", "mettre-a-jour-programmee") and params.get("role") in ("doc", "dev") else "forge"


def deposer(qui, action, params, prevenir=False, libelle=""):
    if action == "mettre-a-jour-programmee":
        # Une seule demande : l'hôte de forge la lance à l'heure (« mettre-a-jour tout » fait les serveurs l'un après l'autre).
        i = deposer1(qui, action, params)
        if prevenir:
            # Heure dite telle que la personne l'a vue (son fuseau) : les VM tournent en UTC (N157).
            h = libelle if re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}", libelle or "") else \
                time.strftime("%d/%m/%Y %H:%M UTC", time.gmtime(int(params["quand"])))
            m = f"Mise à jour de Hibou le {h} : le chat sera coupé quelques minutes."
            j = deposer1(qui, "maintenance-annoncer", {"message": m}, 1)
            v = chemin("vues", i); d = json.load(open(v)); d["annonce"] = j; json.dump(d, open(v, "w"))
        return i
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
        json.dump({"id": i, "action": action, "params": vue, "qui": qui, "t": int(time.time()),
                   "statut": "programmée" if action == "mettre-a-jour-programmee" else "en attente"}, f)
    journal(qui, f"admin {action}", " ".join(f"{k}={v}" for k, v in vue.items()))
    return i


def prendre(roles=None):
    """Plus ancienne demande en attente pour cet hôte → stdout (JSON), retirée de la file (son mot de passe ne reste pas
    sur forge). roles : VM présentes sur l'hôte qui tire (« forge,doc ») ; absent : toutes (hôte d'avant la 0.22.0)."""
    # #82 : l'hôte est passé (même sans rien prendre) : la page sait que les demandes seront traitées.
    with open(os.path.join(D, "hote-vu"), "w") as f:
        f.write(str(int(time.time())))
    for n in sorted(os.listdir(os.path.join(D, "file"))):
        p = os.path.join(D, "file", n)
        t = open(p).read()
        try:   # programmée : reste dans la file (annulable) jusqu'à son heure
            q = json.loads(json.loads(t)["demande"]).get("params", {}).get("quand")
            if q and int(q) > time.time():
                continue
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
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


def recevoir_sauvegardes(texte):
    """Sauvegardes de forge vues par l'hôte (N533) → sauvegardes.json. Entrée mal formée : liste d'avant gardée."""
    try:
        l = [{"vol": str(x["vol"]), "t": int(x["t"]), "taille": int(x["taille"]), "note": str(x["note"])[:120]} for x in json.loads(texte)]
    except (ValueError, KeyError, TypeError):
        return 1
    p = os.path.join(D, "sauvegardes.json")
    with open(p + ".tmp", "w") as f:
        json.dump(l, f)
    os.replace(p + ".tmp", p)
    return 0


def liste_sauvegardes():
    """→ liste, ou None si l'hôte n'en a jamais envoyé."""
    try:
        return json.load(open(os.path.join(D, "sauvegardes.json")))
    except (OSError, ValueError):
        return None


def rendre(i, statut, action=""):
    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}", i) or statut not in ("réussi", "échec", "refusé"):
        return 1
    v = chemin("vues", i)
    # Vue absente après une restauration : forge est revenue avant la demande.
    d = json.load(open(v)) if os.path.exists(v) else {"id": i, "t": int(time.time()), "qui": "hôte", "action": action if action in actions.ACTIONS else "", "params": {}}
    d.update(statut=statut, fin=int(time.time()), compte_rendu=sys.stdin.read()[-30000:])
    json.dump(d, open(v, "w"))
    journal("hôte", f"admin {d.get('action', '?')} : {statut}", i)
    return 0


def annuler(qui, i):
    """Annule une mise à jour programmée encore dans la file ; retire le bandeau annoncé. → message d'erreur ou None."""
    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}", str(i)):
        return "demande inconnue"
    try:
        os.remove(chemin("file", i))
    except OSError:
        return "déjà partie ou inconnue"
    v = chemin("vues", i)
    d = json.load(open(v)) if os.path.exists(v) else {"id": i}
    d.update(statut="annulée", fin=int(time.time()), compte_rendu=f"Annulée par {qui} avant le départ.")
    json.dump(d, open(v, "w"))
    journal(qui, "admin annulation", i)
    if d.get("annonce"):
        deposer1(qui, "maintenance-retirer", {})
    return None


def historique(n=40):
    vs = []
    for f in sorted(os.listdir(os.path.join(D, "vues")), reverse=True)[:n]:
        try:
            vs.append(json.load(open(os.path.join(D, "vues", f))))
        except (OSError, ValueError):
            pass
    return vs


PROPOSITIONS = "/srv/hibou/nuit/propositions"


def propositions():
    """Propositions de Hibou · Infra encore à valider (fichiers JSON écrits sur forge par preparer.py)."""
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


def appliques_seuls(jours=7):
    """0.25.0 (#71) : changements appliqués seuls la nuit (règle d'autonomie), encore en place."""
    import datetime
    limite = (datetime.date.today() - datetime.timedelta(days=jours)).strftime("%Y%m%d")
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
        if p.get("seul") and p.get("etat") == "appliquée" and f[:8] >= limite and re.fullmatch(r"[0-9]{8}-[0-9]{1,4}", str(p.get("id"))):
            out.append(p)
    return out


# ─── 0.25.0 (#83) : données de la page, lues dans ce qui existe déjà ; une donnée absente vaut None (« inconnu »). ───
AUDIT_DOSSIER = os.path.dirname(AUDIT)
BUNDLE_FORGE = os.path.dirname(CONFIG)
_cache = {}


def prometheus(expr):
    """→ [(étiquettes, valeur)] ou None si la supervision ne répond pas (Prometheus du réseau Docker de forge)."""
    import urllib.request
    try:
        if "ip" not in _cache or time.time() - _cache.get("ip_t", 0) > 300:
            ip = subprocess.run(["docker", "inspect", "hibou-forge-prometheus-1", "--format",
                                 "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}"], capture_output=True, text=True, timeout=10).stdout.split()
            _cache["ip"], _cache["ip_t"] = (ip[0] if ip else ""), time.time()
        if not _cache["ip"]:
            return None
        u = f"http://{_cache['ip']}:9090/api/v1/query?" + urllib.parse.urlencode({"query": expr})
        r = json.load(urllib.request.urlopen(u, timeout=5))
        return [(x["metric"], float(x["value"][1])) for x in r["data"]["result"]]
    except Exception:   # noqa: BLE001
        return None


def prometheus_serie(expr):
    """Vecteur de séries (expr[7d:5m]) → [(étiquettes, [(t, v)…])] ou None."""
    import urllib.request
    if prometheus("vector(1)") is None:
        return None
    try:
        u = f"http://{_cache['ip']}:9090/api/v1/query?" + urllib.parse.urlencode({"query": expr})
        r = json.load(urllib.request.urlopen(u, timeout=10))
        return [(x["metric"], [(float(t), float(v)) for t, v in x["values"]]) for x in r["data"]["result"]]
    except Exception:   # noqa: BLE001
        return None


def compte(points, debut):
    """Compteur sur une fenêtre → nombre d'événements : hausses, remises à zéro (redémarrage) comprises ; une série née
    dans la fenêtre compte sa première valeur (le compteur naît à la première requête). Fonction pure."""
    if not points:
        return 0
    n = points[0][1] if points[0][0] > debut + 600 else 0
    for (_, a), (_, b) in zip(points, points[1:]):
        n += b - a if b >= a else b
    return n


def pistes():
    """Alertes en cours ou d'hier, avec la cause proposée par hibou-piste (N837)."""
    try:
        l = json.load(open(os.path.join(D, "pistes.json"), encoding="utf-8"))
        return [p for p in l if p["en_cours"] or time.time() - p["t"] < 86400][:10]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def bilans():
    """Mois dont le bilan est prêt, le plus récent d'abord (N839)."""
    try:
        return sorted((f[:-4] for f in os.listdir(BILANS) if BILAN.fullmatch(f)), reverse=True)[:12]
    except OSError:
        return []


def reglage(nom, texte=None):
    try:
        texte = texte if texte is not None else open(CONFIG).read()
        m = re.search(rf"^{nom}=(.*)$", texte, re.M)
        return m.group(1).replace("\\", "").strip("'\"") if m else ""
    except OSError:
        return ""


def outil_de(source, action):
    """Ligne du journal d'audit → outil (Chat, Code, Forge, Supervision) ou None. Jamais le contenu. Fonction pure."""
    if source == "chat" or (source == "connexion" and "Open WebUI" in action):
        return "Chat"
    if source == "connexion" and "OpenCode" in action:
        return "Code"
    if source == "connexion" and "Forgejo" in action:
        return "Forge"
    if source == "connexion" and "Grafana" in action:
        return "Supervision"
    return None


def activites(lignes):
    """Dernière activité par personne : {qui: (date ISO, outil)}. Fonction pure sur les lignes JSON du journal."""
    out = {}
    for l in lignes:
        try:
            d = json.loads(l)
        except ValueError:
            continue
        o = outil_de(d.get("source"), d.get("action", ""))
        if o and d.get("qui") and d.get("t", "") >= out.get(d["qui"], ("", ""))[0]:
            out[d["qui"]] = (d["t"], o)
    return out


def lignes_audit(mois=2):
    fs = sorted(f for f in os.listdir(AUDIT_DOSSIER) if re.fullmatch(r"[0-9]{4}-[0-9]{2}\.jsonl", f))[-mois:] if os.path.isdir(AUDIT_DOSSIER) else []
    for f in fs:
        try:
            yield from open(os.path.join(AUDIT_DOSSIER, f), encoding="utf-8")
        except OSError:
            pass


ACCES_SOURCES = {"connexion", "admin", "droits"}


def journal_acces(lignes, n=12):
    """Derniers accès et gestes d'administration : qui, quoi, quand ; jamais de contenu. Fonction pure."""
    out = []
    for l in lignes:
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if d.get("source") in ACCES_SOURCES:
            quoi = d.get("action", "")
            if d.get("action") == "admin clé affichée":
                quoi = f"a affiché la clé de {d.get('objet', '')}"
            out.append({"t": d.get("t", ""), "qui": d.get("qui", ""), "quoi": quoi[:80]})
    return sorted(out, key=lambda x: x["t"], reverse=True)[:n]


def usage_7j(series, serveurs_vus):
    """Requêtes aux modèles sur 7 jours, par usage : {"Chat": n, "Hibou · Code": n, "Complétion dans l’éditeur": n}.
    None si aucun serveur de modèles n'est mesuré. Chat, OpenCode, éditeur et relecteur comptent tous. Fonction pure."""
    if not serveurs_vus or series is None:
        return None
    u = {"Chat": 0, "Hibou · Code": 0, "Complétion dans l’éditeur": 0}
    for m, v in series:
        k = "Complétion dans l’éditeur" if m.get("modele") == "fim" else "Hibou · Code" if m.get("serveur") == "dev" else "Chat"
        u[k] += round(v)
    return u


def regles_autonomie():
    """(catalogue [{action, libelle, risque, mode}], erreur). Mode actuel d'après la règle générale de l'action."""
    try:
        sys.path.insert(0, "/usr/local/lib/hibou")
        import typees
        base = typees.BASE
    except Exception:   # noqa: BLE001
        return [], "Hibou · Infra n’est pas installé sur forge."
    regles, err = [], None
    try:
        import base64, urllib.request
        jeton = re.search(r"^JETON=(.*)$", open("/srv/hibou/nuit/forge.env").read(), re.M).group(1)
        r = urllib.request.Request("http://127.0.0.1:3000/api/v1/repos/hibou-administration/hibou-nuit/contents/autonomie.json?ref=main",
                                   headers={"Authorization": f"token {jeton}"})
        regles = json.loads(base64.b64decode(json.load(urllib.request.urlopen(r, timeout=5))["content"])).get("regles", [])
    except Exception:   # noqa: BLE001
        err = "Règles illisibles (dépôt hibou-nuit) : affichées « inconnu »."
    out = []
    for a, d in base.items():
        m = next((r.get("mode") for r in regles if r.get("action") == a and r.get("equipement", "*") == "*"), "attendre")
        out.append({"action": a, "libelle": d["libelle"], "risque": d["risque"], "mode": None if err else m,
                    "seul_interdit": d["risque"] == "élevé"})
    return out, err


FORGEJO_DB = os.environ.get("HIBOU_FORGEJO_DB", "/srv/forgejo/data/gitea/gitea.db")
WEBUI_DB = os.environ.get("HIBOU_WEBUI_DB", "/var/lib/docker/volumes/hibou-forge_open-webui/_data/webui.db")
BLOQUE = "Oui, je ne peux pas avancer"   # réponse du formulaire avis.yaml


def lire_base(fichier, requete, *valeurs):
    """Lignes d'une base SQLite ouverte en lecture seule ; None si elle est absente ou illisible."""
    import sqlite3
    try:
        b = sqlite3.connect(f"file:{fichier}?mode=ro", uri=True, timeout=5)
        try:
            return b.execute(requete, valeurs).fetchall()
        finally:
            b.close()
    except sqlite3.Error:
        return None


def avis():
    """N732 : avis et idées ouverts (dépôt hibou-avis) et notes du chat sur 30 jours, commentaires sans nom ni conversation."""
    # Personnes : l'auteur, plus chaque réaction 👍 d'une autre personne sur le ticket lui-même.
    t = lire_base(FORGEJO_DB, """
        SELECT i."index", i.name, i.created_unix, instr(i.content, ?) > 0,
               1 + (SELECT count(DISTINCT r.user_id) FROM reaction r WHERE r.issue_id = i.id AND r.comment_id = 0 AND r.type = '+1' AND r.user_id <> i.poster_id),
               (SELECT group_concat(l.name, '|') FROM issue_label il JOIN label l ON l.id = il.label_id WHERE il.issue_id = i.id)
        FROM issue i JOIN repository d ON d.id = i.repo_id
        WHERE d.owner_name = 'hibou' AND d.lower_name = 'hibou-avis' AND i.is_pull = 0 AND i.is_closed = 0""", BLOQUE)
    tickets = None
    if t is not None:
        tickets = []
        for n, titre, cree, bloque, personnes, etiquettes in t:
            e = (etiquettes or "").split("|")
            tickets.append({"n": n, "titre": titre, "t": cree, "bloque": bool(bloque), "personnes": personnes, "idee": "idée" in e,
                            "tri": next((x[4:] for x in e if x.startswith("tri/")), None)})
        tickets.sort(key=lambda x: (not x["bloque"], -x["personnes"], x["t"]))
    notes = lire_base(WEBUI_DB, "SELECT data, updated_at FROM feedback WHERE type = 'rating' AND created_at >= ? ORDER BY updated_at DESC",
                      int(time.time()) - 30 * 86400)
    chat = None
    if notes is not None:
        chat = {"bon": 0, "mauvais": 0, "commentaires": []}
        for data, quand in notes:
            try:
                d = json.loads(data)
                sens = "bon" if int(d["rating"]) > 0 else "mauvais"
            except (ValueError, KeyError, TypeError):
                continue
            chat[sens] += 1
            texte = str(d.get("comment") or "").strip()
            if texte and len(chat["commentaires"]) < 20:
                chat["commentaires"].append({"t": quand, "bon": sens == "bon", "texte": texte[:500]})
    return {"tickets": tickets, "chat": chat, "forge": f"https://forge.{reglage('HIBOU_DOMAINE') or 'hibou.lan'}/hibou/hibou-avis/issues"}


def composants_connus():
    try:
        t = open(os.path.join(BUNDLE_FORGE, "hibou"), encoding="utf-8").read()
        return [{"id": m.group(1), "libelle": m.group(2)} for m in re.finditer(r'^  \[([a-z-]+)\]="([^"]*)"', t[t.index("LIBELLES_COMPOSANTS"):t.index("LIBELLES_COMPOSANTS") + 4000], re.M)]
    except (OSError, ValueError):
        return []


def version_bundle():
    try:
        return re.search(r'^VERSION_HIBOU="([^"]+)"', open(os.path.join(BUNDLE_FORGE, "hibou"), encoding="utf-8").read(), re.M).group(1)
    except (OSError, AttributeError):
        return None


def a_activer(lire, sauvegardes, secrets, personnes, fiche, hote_vu, maintenant):
    """Protections encore coupées → [{titre, detail, commande ou page}], la plus utile d'abord. `lire` : réglage de config.env par son
    nom ; `fiche` : dates des fiches de secours, None si la supervision se tait. Inconnu : on ne dit rien. Fonction pure."""
    composants, r = lire("HIBOU_COMPOSANTS").split(","), []

    def dire(titre, detail, commande="", page=""):
        r.append({"titre": titre, "detail": detail, "commande": commande, "page": page})
    if composants != [""] and "sauvegarde" not in composants:
        dire("Sauvegarde de chaque nuit", "Sans elle, un disque perdu emporte les dépôts, le chat et les comptes.", page="serveurs")
    if not lire("HIBOU_PBS_SERVEUR") and not sauvegardes.get("hors_cluster"):
        dire("Copie hors du cluster", "Les sauvegardes sont au même endroit que forge : un incendie ou un rançongiciel les prend ensemble.", "hibou hors-cluster")
    if not hote_vu:
        dire("Actions depuis cette page", "Aucun hôte Proxmox ne vient chercher les demandes : les boutons restent sans effet.", "hibou admin-web activer")
    if composants != [""] and "notifications" not in composants:
        dire("Alertes", "Un disque plein ou un service arrêté ne prévient personne.", page="serveurs")
    if fiche is not None and maintenant - max(fiche, default=0) > 365 * 86400:
        dire("Fiche de secours", "La dernière a plus d’un an : refais-la et remplace celle qui est imprimée." if fiche else
             "Deux pages à imprimer, pour le jour où forge ne répond plus et cette page non plus.", "hibou fiche-secours")
    if secrets.get("jours") == 0:
        dire("Renouvellement automatique des secrets", "Une clé interne copiée un jour reste valable tant que rien ne la change.", page="serveurs")
    if len(personnes) > 1 and not any(p["role"] == "admin" for p in personnes):
        dire("Second administrateur", "Le jour où tu es absent, personne d’autre ne peut ouvrir cette page.", page="personnes")
    return r


def completion():
    """#90 : modèle de complétion gardé au dernier contrôle de dev, et ses délais ; None si jamais contrôlé."""
    c = prometheus("hibou_completion_7b")
    if not c:
        return None
    p = {m.get("modele"): v for m, v in prometheus("hibou_completion_p90_secondes") or []}
    return {"modele": "7B" if c[0][1] == 1 else "3B", "p90_7b": p.get("7b"), "p90_3b": p.get("3b")}


def en_file(nom):
    """Réponses en cours ou en attente : la série n'existe qu'après la première demande ; 0 si le serveur de file répond."""
    if not prometheus("hibou_llm_contexte_max"):
        return None
    return int(sum(v for _, v in prometheus(nom) or []))


def par_machine(series, cle="machine"):
    return {m.get(cle): v for m, v in series or []}


def liste_personnes(cs, ks, act, p):
    """Personnes de la page : celles qui ont une clé, puis les autres comptes actifs de Forgejo (N651). Fonction pure."""
    out = [{"nom": n, "equipes": e, "fin": k[-4:], "activite": act.get(n), "role": "principal" if n == p else role(n, cs)}
           for n, (e, k) in ks.items()]
    return out + [{"nom": n, "equipes": ", ".join(sorted(c["equipes"] & {"doc", "dev"})) or "aucune", "fin": "", "activite": act.get(n),
                   "role": role(n, cs)} for n, c in sorted(cs.items()) if n not in ks and c["actif"] and n != p and not SERVICE.match(n)]


def donnees(moi="admin"):
    roles = ["forge"] + [r for r in roles_deployes() if r != "forge"]
    ips = {r: reglage(f"HIBOU_IP_{r.upper()}") for r in roles}
    up = prometheus('up{job="noeuds"}')
    version = prometheus("hibou_version_installee")
    serveurs = []
    for r in roles:
        u = next((v for m, v in up or [] if m.get("instance", "").split(":")[0] == ips[r]), None)
        ver = next((m.get("version") for m, v in version or [] if m.get("machine") == r), None)
        serveurs.append({"role": r, "en_marche": None if u is None else u == 1, "version": ver})
    cartes = []
    tot, uti = prometheus("nvidia_smi_memory_total_bytes"), prometheus("nvidia_smi_memory_used_bytes")
    charge = prometheus("hibou_llm_charge")
    for r in roles[1:]:
        t = sum(v for m, v in tot or [] if m.get("instance", "").split(":")[0] == ips[r])
        n = sum(v for m, v in uti or [] if m.get("instance", "").split(":")[0] == ips[r])
        ch = [v for m, v in charge or [] if m.get("serveur") == r and m.get("modele") not in ("qwen3-embedding", "qwen3-reranker")]
        cartes.append({"role": r, "pourcent": round(100 * n / t) if tot is not None and t else None,
                       "charge": None if charge is None else any(v == 1 for v in ch)})
    sv = prometheus("hibou_sauvegarde_derniere_reussite_timestamp")
    er = prometheus("hibou_essai_restauration_derniere_reussite_timestamp")
    sauvegardes = {"forge": max([v for m, v in sv or [] if m.get("type") == "forgejo"], default=None),
                   "hors_cluster": max([v for m, v in sv or [] if m.get("type") == "hors-cluster"], default=None),
                   "restauration": max([v for _, v in er or []], default=None),
                   "restauration_echec": any(v == 0 for _, v in prometheus("hibou_essai_restauration_reussi") or []),
                   "hors_cluster_echec": any(v == 0 for _, v in prometheus("hibou_essai_reprise_reussi") or [])}
    dispo, taille = prometheus('node_filesystem_avail_bytes{mountpoint="/"}'), prometheus('node_filesystem_size_bytes{mountpoint="/"}')
    disques = []
    for r in roles:
        a = next((v for m, v in dispo or [] if m.get("instance", "").split(":")[0] == ips[r]), None)
        t = next((v for m, v in taille or [] if m.get("instance", "").split(":")[0] == ips[r]), None)
        disques.append({"role": r, "pourcent": round(100 * (1 - a / t)) if a is not None and t else None})
    ctl = prometheus('hibou_controles{type="diagnostic"}')
    controles = None
    if ctl:
        controles = {e: int(max([v for m, v in ctl if m.get("etat") == e], default=0)) for e in ("ok", "attention", "echec")}
    lignes = list(lignes_audit())
    act = activites(lignes)
    personnes = liste_personnes(comptes_forgejo(), cles(), act, principal())
    regles, err_regles = regles_autonomie()
    h = historique(60)
    fiche = prometheus("hibou_fiche_secours_timestamp")
    try:
        vu = int(open(os.path.join(D, "hote-vu")).read())
    except (OSError, ValueError):
        vu = 0
    secrets = {"jours": max([int(v) for _, v in prometheus("hibou_secrets_auto_jours") or []], default=None),
               "t": max([v for _, v in prometheus("hibou_secrets_renouveles_timestamp") or []], default=0)}
    return {"moi": moi, "maintenant": int(time.time()), "version": version_bundle(), "serveurs": serveurs, "cartes": cartes,
            "llm_en_cours": en_file("hibou_llm_en_cours"), "llm_en_attente": en_file("hibou_llm_en_attente"),
            "sauvegardes": sauvegardes, "liste_sauvegardes": liste_sauvegardes(),
            "secrets": secrets,
            "a_activer": a_activer(reglage, sauvegardes, secrets, personnes, None if fiche is None else [v for _, v in fiche], vu, time.time()),
            "disques": disques,
            "usage": usage_7j(None if (rs := prometheus_serie("hibou_llm_requetes_total[7d:5m]")) is None else
                              [(m, compte(p, time.time() - 7 * 86400)) for m, p in rs], prometheus("hibou_llm_contexte_max")),
            "controles": controles, "personnes": personnes, "regles": regles, "erreur_regles": err_regles,
            "propositions": propositions(), "appliques": appliques_seuls(), "arret": os.path.exists(os.path.join(os.path.dirname(PROPOSITIONS), "ARRET")),
            "completion": completion(), "avis": avis(), "pistes": pistes(), "bilans": bilans(),
            "composants": composants_connus(), "composants_actifs": reglage("HIBOU_COMPOSANTS").split(","),
            "acces": journal_acces(lignes), "demandes": h, "hote_vu": vu}


with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "page.html"), encoding="utf-8") as _f:
    PAGE = _f.read()   # habillage : jetons et composants de la charte (/charte.css)
# Toutes les actions de la liste fermée ont leur bouton dans la page (vérifié plus bas).
ACTIONS_PAGE = {"comptes-ajouter", "comptes-importer", "comptes-equipes", "comptes-priorite", "comptes-nouvelle-cle", "comptes-retirer", "comptes-confier",
                "comptes-administrateur", "composants", "mettre-a-jour", "mettre-a-jour-programmee", "diagnostic", "essai", "essai-restauration", "bench", "renouveler-secrets",
                "secrets-auto", "sauvegarder", "restaurer",
                "maintenance-annoncer", "maintenance-retirer", "nuit-appliquer", "nuit-refuser", "nuit-annuler", "nuit-arreter",
                "nuit-reprendre", "nuit-autonomie"}


def page(qui):
    return PAGE.replace("@QUI@", html.escape(qui))


_t = "/tmp/hibou-acces-essai.txt"
open(_t, "w").write("x\nClés d’API personnelles (en-tête) :\n  https://a   https://b\n  alice                doc,dev   " + "A1" * 20 + "\n\nautre\n")
ACCES, _a, OPENCODE, _o = _t, ACCES, "/nonexistent", OPENCODE
assert cles() == {"alice": ("doc,dev", "A1" * 20)}
ACCES, OPENCODE = _a, _o; os.remove(_t)
assert role_de("mettre-a-jour", {"role": "dev"}) == "dev" and role_de("diagnostic", {}) == "forge"
assert role_de("mettre-a-jour", {"role": "forge"}) == "forge"
assert ACTIONS_PAGE == set(actions.ACTIONS), "chaque action de la liste fermée a son bouton"
assert outil_de("connexion", "accès à OpenCode") == "Code" and outil_de("chat", "x") == "Chat" and outil_de("admin", "x") is None
_l = ['{"t":"2026-12-01T10:00:00","source":"chat","qui":"alice","action":"question","objet":"secret"}',
      '{"t":"2026-12-02T10:00:00","source":"connexion","qui":"alice","action":"accès à OpenCode"}', "illisible",
      '{"t":"2026-12-03T10:00:00","source":"admin","qui":"jeremy","action":"admin clé affichée","objet":"alice"}']
assert activites(_l) == {"alice": ("2026-12-02T10:00:00", "Code")}
assert journal_acces(_l)[0] == {"t": "2026-12-03T10:00:00", "qui": "jeremy", "quoi": "a affiché la clé de alice"}
assert all("secret" not in json.dumps(x) for x in journal_acces(_l))
assert compte([], 0) == 0 and compte([(5000, 1), (5300, 3), (5600, 1)], 0) == 4 and compte([(100, 7), (400, 9)], 0) == 2
assert usage_7j([], []) is None and usage_7j(None, [1]) is None and usage_7j([], [1]) == {"Chat": 0, "Hibou · Code": 0, "Complétion dans l’éditeur": 0}
assert usage_7j([({"serveur": "dev", "modele": "fim"}, 3.4), ({"serveur": "dev", "modele": "q"}, 4), ({"serveur": "doc", "modele": "q"}, 2)], [1]) == {"Chat": 2, "Hibou · Code": 4, "Complétion dans l’éditeur": 3}
_c = {"alice": {"courriel": "a@x", "actif": True, "annuaire": False, "site": False, "equipes": {"doc", "administration"}},
      "bob": {"courriel": "b@x", "actif": True, "annuaire": True, "site": False, "equipes": {"dev"}},
      "carl": {"courriel": "c@x", "actif": False, "annuaire": False, "site": False, "equipes": {"administration"}},
      "hibou-dev": {"courriel": "d@x", "actif": True, "annuaire": False, "site": False, "equipes": {"dev"}}}
assert (role("Alice", _c), role("bob", _c), role("carl", _c), role("inconnu", _c), role("", _c), role("alice", {})) == ("admin", None, None, None, None, None)
assert [(p["nom"], p["role"], p["fin"]) for p in liste_personnes(_c, {"alice": ("doc", "K" * 20), "chef": ("dev", "J" * 20)}, {}, "chef")] == \
    [("alice", "admin", "KKKK"), ("chef", "principal", "JJJJ"), ("bob", None, "")]
_s = {"HIBOU_COMPOSANTS": "chat,sauvegarde,notifications", "HIBOU_PBS_SERVEUR": "x"}
_p = [{"role": "principal"}, {"role": "admin"}]
_aa = lambda s, *r: [x["titre"] for x in a_activer(lambda n: s.get(n, ""), *r)]   # noqa: E731
assert _aa(_s, {}, {"jours": 90}, _p, [9e8], 1, 9e8 + 5) == [] == _aa({}, {"hors_cluster": 5}, {"jours": None}, _p[:1], None, 1, 9e8), "tout activé, ou inconnu : rien"
assert _aa({"HIBOU_COMPOSANTS": "chat"}, {}, {"jours": 0}, [_p[0], {"role": None}], [], 0, 9e8) == ["Sauvegarde de chaque nuit", "Copie hors du cluster",
    "Actions depuis cette page", "Alertes", "Fiche de secours", "Renouvellement automatique des secrets", "Second administrateur"]
assert "plus d’un an" in a_activer(_s.get, {}, {}, _p, [9e8 - 4e7], 1, 9e8)[0]["detail"]
assert actions.RESERVEES <= set(actions.ACTIONS)
assert "&lt;b&gt;" in page("<b>") and "@QUI@" not in page("x"), "nom affiché tel quel"
assert not re.search(r"https?://|#[0-9A-Fa-f]{6}\b", PAGE), "ni ressource extérieure, ni couleur en dur"
assert all(f'"{a}"' in PAGE[PAGE.index("const V="):] for a in ACTIONS_PAGE), "chaque action a son bouton dans page.html"
import sqlite3 as _s
import tempfile as _t
with _t.TemporaryDirectory() as _d:
    _b = _s.connect(_d + "/f.db")
    _b.executescript("""CREATE TABLE repository (id, owner_name, lower_name); INSERT INTO repository VALUES (1, 'hibou', 'hibou-avis'), (2, 'hibou', 'autre');
        CREATE TABLE issue (id, repo_id, "index", name, content, poster_id, is_pull, is_closed, created_unix);
        INSERT INTO issue VALUES (1, 1, 1, 'Export', '', 7, 0, 0, 10), (2, 1, 2, 'Connexion', 'x Oui, je ne peux pas avancer', 7, 0, 0, 20),
            (3, 1, 3, 'fini', '', 7, 0, 1, 30), (4, 2, 1, 'ailleurs', '', 7, 0, 0, 40), (5, 1, 4, 'Seul', '', 7, 0, 0, 5);
        CREATE TABLE reaction (issue_id, comment_id, type, user_id);
        INSERT INTO reaction VALUES (1, 0, '+1', 7), (1, 0, '+1', 8), (1, 0, 'heart', 9), (1, 5, '+1', 10);
        CREATE TABLE label (id, name); INSERT INTO label VALUES (1, 'idée'), (2, 'tri/ensuite');
        CREATE TABLE issue_label (issue_id, label_id); INSERT INTO issue_label VALUES (1, 1), (1, 2);""")
    _b.commit(); _b.close()
    _b = _s.connect(_d + "/w.db")
    _b.execute("CREATE TABLE feedback (type, data, user_id, created_at, updated_at)")
    _b.executemany("INSERT INTO feedback VALUES ('rating', ?, 'alice', ?, ?)", [(json.dumps(x), q, q) for x, q in (
        ({"rating": 1}, time.time()), ({"rating": -1, "comment": " trop long "}, time.time()), ({"rating": 1, "comment": "vieux"}, 0), ({}, time.time()))])
    _b.commit(); _b.close()
    _g = FORGEJO_DB, WEBUI_DB
    FORGEJO_DB, WEBUI_DB = _d + "/f.db", _d + "/w.db"
    _v = avis()
    assert [(x["n"], x["personnes"], x["bloque"], x["idee"], x["tri"]) for x in _v["tickets"]] == \
        [(2, 1, True, False, None), (1, 2, False, True, "ensuite"), (4, 1, False, False, None)], _v
    assert (_v["chat"]["bon"], _v["chat"]["mauvais"], [c["texte"] for c in _v["chat"]["commentaires"]]) == (1, 1, ["trop long"]) and "alice" not in str(_v)
    FORGEJO_DB, WEBUI_DB = _d + "/absent.db", _d + "/absent.db"
    assert avis()["tickets"] is None and avis()["chat"] is None
    FORGEJO_DB, WEBUI_DB = _g
with _t.NamedTemporaryFile("w", delete=False) as _f:
    _f.write("s" * 40)
assert amont_ok("s" * 40, _f.name) and not amont_ok("s" * 39, _f.name) and not amont_ok("", _f.name) and not amont_ok(None, _f.name)
assert not amont_ok("s" * 40, _f.name + ".absent"), "sans secret configuré : refus"
os.unlink(_f.name)
assert administrateur("hibou:dev, hibou:owners") and administrateur("hibou:administration") and not administrateur("hibou:dev") and not administrateur(None) and not administrateur("hibou:owners2")


class R(http.server.BaseHTTPRequestHandler):
    def qui(self):
        # Demande acceptée seulement si elle vient de Caddy et d'un administrateur.
        if not amont_ok(self.headers.get("X-Hibou-Amont")) or not administrateur(self.headers.get("X-Auth-Request-Groups")):
            return ""
        return self.headers.get("X-Auth-Request-Preferred-Username") or self.headers.get("X-Auth-Request-User") or ""

    def envoyer(self, code, corps, type_="application/json"):
        b = corps if isinstance(corps, bytes) else corps.encode() if isinstance(corps, str) else json.dumps(corps, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{type_}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; font-src 'self' data:; img-src 'self' data:")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        p = self.path.split("?")[0].rstrip("/")
        if p == "/verifier":   # alertes des serveurs : Caddy demande si le courriel connecté est celui d'un administrateur
            cs, m = comptes_forgejo(), (self.headers.get("X-Auth-Request-Email") or "").lower()
            return self.envoyer(200 if amont_ok(self.headers.get("X-Hibou-Amont")) and m and any(c["courriel"] == m and role(n, cs) for n, c in cs.items()) else 403, {})
        moi = role(self.qui())
        if not moi:
            return self.envoyer(403, "Accès réservé aux administrateurs de Hibou.", "text/plain")
        if p.endswith("/cles") or p.endswith("/cle"):
            if self.headers.get("X-Hibou-Admin") != "1":
                return self.envoyer(403, {"erreur": "en-tête manquant"})
            c = cles()
            if p.endswith("/cles"):   # masquées : les 4 derniers caractères seulement
                return self.envoyer(200, [{"nom": n, "equipes": e, "fin": k[-4:]} for n, (e, k) in c.items()])
            if moi != "principal":   # une clé sert à agir au nom de la personne
                return self.envoyer(403, {"erreur": f"réservé à {principal()}"})
            nom = urllib.parse.unquote(self.path.partition("nom=")[2].split("&")[0])
            if nom not in c:
                return self.envoyer(404, {"erreur": "personne inconnue"})
            journal(self.qui(), "admin clé affichée", nom)   # qui a vu la clé de qui ; jamais la clé
            return self.envoyer(200, {"nom": nom, "cle": c[nom][1]})
        if p.endswith("/hote"):   # dernier passage de l'hôte qui exécute les demandes (#82)
            try:
                vu = int(open(os.path.join(D, "hote-vu")).read())
            except (OSError, ValueError):
                vu = 0
            return self.envoyer(200, {"vu": vu, "maintenant": int(time.time())})
        if "/bilans/" in p:   # lien de téléchargement : pas d'en-tête possible, rien de nominatif dedans
            nom = p.rsplit("/", 1)[1]
            try:
                return self.envoyer(200, open(os.path.join(BILANS, nom), "rb").read(), "application/pdf") if BILAN.fullmatch(nom) else self.envoyer(404, {})
            except OSError:
                return self.envoyer(404, {"erreur": "bilan absent"})
        if p.endswith("/depart"):   # ce qui repose sur une personne, lu à l'ouverture de sa fiche (N833)
            nom = urllib.parse.unquote(self.path.partition("nom=")[2].split("&")[0]).lower()
            if self.headers.get("X-Hibou-Admin") != "1" or not depart.NOM.fullmatch(nom):
                return self.envoyer(403, {"erreur": "refusé"})
            return self.envoyer(200, depart.phrases(depart.lister(nom)))
        if p.endswith("/donnees"):
            if self.headers.get("X-Hibou-Admin") != "1":
                return self.envoyer(403, {"erreur": "en-tête manquant"})
            return self.envoyer(200, donnees(moi))
        if p.endswith("/etat"):
            if self.headers.get("X-Hibou-Admin") != "1":
                return self.envoyer(403, {"erreur": "en-tête manquant"})
            return self.envoyer(200, historique())
        return self.envoyer(200, page(self.qui()), "text/html")

    def do_POST(self):
        # X-Hibou-Admin : un formulaire d'un autre site ne peut pas l'ajouter (protection contre les requêtes forgées).
        fin = self.path.rstrip("/").rsplit("/", 1)[-1]
        moi = role(self.qui())
        if not moi or self.headers.get("X-Hibou-Admin") != "1" or fin not in ("demande", "annuler"):
            return self.envoyer(403, {"erreur": "refusé"})
        try:
            d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 300000)))
            a, p = d.get("action"), d.get("params") or {}
        except (ValueError, AttributeError):
            return self.envoyer(400, {"erreur": "demande illisible"})
        if fin == "annuler":
            e = annuler(self.qui(), d.get("id"))
            return self.envoyer(400 if e else 200, {"erreur": e} if e else {"ok": True})
        raison = actions.verifier(a, p)
        if not raison and moi != "principal" and (a in actions.RESERVEES or a == "comptes-retirer" and role(p["id"]) or a.startswith("comptes-") and p.get("id") == principal()):
            raison = f"réservé à {principal()}"
        if raison:
            journal(self.qui(), "admin refusé", f"{a} : {raison}")
            return self.envoyer(400, {"erreur": raison})
        if a == "mettre-a-jour-programmee" and not 0 < int(p["quand"]) - time.time() <= actions.PROGRAMMATION_MAX:
            return self.envoyer(400, {"erreur": "heure passée ou à plus de 7 jours"})
        return self.envoyer(200, {"id": deposer(self.qui(), a, p, d.get("prevenir") is True, str(d.get("libelle") or "")[:40])})

    def log_message(self, *a):
        pass


if __name__ == "__main__" and os.environ.get("HIBOU_AUTOTEST") != "1":
    for x in ("file", "vues"):
        os.makedirs(os.path.join(D, x), mode=0o700, exist_ok=True)
    if sys.argv[1:2] == ["prendre"]:
        sys.exit(prendre(sys.argv[2].split(",") if len(sys.argv) > 2 else None))
    if sys.argv[1:2] == ["rendre"]:
        sys.exit(rendre(sys.argv[2], sys.argv[3], *sys.argv[4:5]))
    if sys.argv[1:2] == ["sauvegardes"]:
        sys.exit(recevoir_sauvegardes(sys.stdin.read()))
    if sys.argv[1:2] == ["compte"]:
        print(etat_compte(sys.argv[2])); sys.exit(0)
    if sys.argv[1:2] == ["tout-puissants"]:
        print("\n".join(tout_puissants())); sys.exit(0)
    if sys.argv[1:2] == ["outils-en-attente"]:
        print("".join(f"{d} {n}\n" for d, n in outils_en_attente()), end=""); sys.exit(0)
    ip = subprocess.run(["ip", "-4", "-o", "addr", "show", "docker0"], capture_output=True, text=True).stdout
    m = re.search(r"inet ([0-9.]+)/", ip)
    http.server.ThreadingHTTPServer((m.group(1) if m else "127.0.0.1", 8094), R).serve_forever()
