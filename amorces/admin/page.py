"""Hibou : page d'administration (0.20.0, #62), service hibou-admin sur forge (docker0:8094, derrière Caddy).

Caddy ne laisse passer que les administrateurs (groupe hibou:owners, connexion unique) et ajoute X-Auth-Request-User.
Une demande valable (liste fermée d'actions.py) est signée avec la clé de la page (ssh-keygen -Y sign, espace « hibou-admin »)
et déposée dans la file. L'hôte Proxmox vient la chercher (connexion sortante de l'hôte, jamais l'inverse), vérifie la
signature avec la clé publique qu'il a retenue, revérifie la demande, l'exécute et rend son compte rendu, affiché ici.
Ligne de commande (root, appelée par l'hôte en SSH) : page.py prendre | page.py rendre <id> <statut> (compte rendu sur stdin).
"""
import html, http.server, json, os, re, subprocess, sys, time, urllib.parse, uuid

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


def rendre(i, statut):
    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}", i) or statut not in ("réussi", "échec", "refusé"):
        return 1
    v = chemin("vues", i)
    d = json.load(open(v)) if os.path.exists(v) else {"id": i}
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
        r = urllib.request.Request("http://127.0.0.1:3000/api/v1/repos/hibou/hibou-nuit/contents/autonomie.json?ref=main",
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


def donnees():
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
    personnes = [{"nom": n, "equipes": e, "fin": k[-4:], "activite": act.get(n)} for n, (e, k) in cles().items()]
    regles, err_regles = regles_autonomie()
    h = historique(60)
    try:
        vu = int(open(os.path.join(D, "hote-vu")).read())
    except (OSError, ValueError):
        vu = 0
    return {"maintenant": int(time.time()), "version": version_bundle(), "serveurs": serveurs, "cartes": cartes,
            "llm_en_cours": en_file("hibou_llm_en_cours"), "llm_en_attente": en_file("hibou_llm_en_attente"),
            "sauvegardes": sauvegardes, "disques": disques,
            "usage": usage_7j(None if (rs := prometheus_serie("hibou_llm_requetes_total[7d:5m]")) is None else
                              [(m, compte(p, time.time() - 7 * 86400)) for m, p in rs], prometheus("hibou_llm_contexte_max")),
            "controles": controles, "personnes": personnes, "regles": regles, "erreur_regles": err_regles,
            "propositions": propositions(), "appliques": appliques_seuls(), "arret": os.path.exists(os.path.join(os.path.dirname(PROPOSITIONS), "ARRET")),
            "completion": completion(),
            "composants": composants_connus(), "composants_actifs": reglage("HIBOU_COMPOSANTS").split(","),
            "acces": journal_acces(lignes), "demandes": h, "hote_vu": vu}


CSS = r""":root{color-scheme:dark;--fond:#0F1420;--fond2:#131A29;--surface:#171E2D;--haut:#1C2436;--filet:#2F3B52;--texte:#E9E4D8;--doux:#9AA3B5;--ambre:#F2B544;--ok:#5CC8B8;--danger:#F0876B}
*{box-sizing:border-box;min-width:0}[hidden]{display:none!important}
body{margin:0;background:var(--fond);color:var(--texte);font:16px/1.5 Inter,system-ui,sans-serif;overflow-x:clip}
h1,h2,h3,p{margin:0}h1,h2{font-family:Fraunces,Georgia,serif;font-weight:600}h1{font-size:2rem;line-height:1.1}h2{font-size:1.2rem}h3{font-size:1rem}
button,input,select,textarea{font:inherit;color:inherit}button{cursor:pointer}
:focus-visible{outline:2px solid var(--ambre);outline-offset:2px}
.barre{display:flex;align-items:center;gap:.7rem;padding:.7rem 2rem;background:var(--fond2);border-bottom:1px solid var(--filet)}
.barre svg{width:34px;height:34px;display:block}.barre b{font:600 1.25rem Fraunces,serif}.barre>span:last-child{margin-left:auto;color:var(--doux);font-size:.9rem}
nav{display:flex;gap:.3rem;overflow-x:auto;padding:.7rem 2rem 0;max-width:76rem;margin:auto;scrollbar-width:none}
nav button{flex:none;display:flex;align-items:center;gap:.5rem;min-height:44px;padding:.4rem .95rem;border:1px solid transparent;border-radius:10px;background:none;color:var(--doux);font-weight:500}
nav button:hover{color:var(--texte)}nav button[aria-selected=true]{background:var(--surface);border-color:var(--filet);color:var(--texte)}nav button[aria-selected=true] svg{color:var(--ambre)}
.i{width:20px;height:20px;flex:none;fill:none;stroke:currentColor;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}
.nb{background:var(--ambre);color:var(--fond);border-radius:99px;font-size:.8rem;font-weight:700;padding:0 .5rem}.nb:empty{display:none}
main{max-width:76rem;margin:auto;padding:1.6rem 2rem 4rem}
.titre{display:flex;flex-wrap:wrap;align-items:end;gap:.8rem;margin-bottom:1.2rem}.titre>div{flex:1 1 16rem}.titre p,.d{color:var(--doux)}.d{font-size:.92rem}
.c{background:var(--surface);border:1px solid var(--filet);border-radius:16px;padding:1.2rem 1.3rem}
.g{display:grid;gap:1rem;margin-bottom:1rem}.g2{grid-template-columns:minmax(0,1.5fr) minmax(0,1fr)}.g3{grid-template-columns:repeat(3,minmax(0,1fr))}
.phare{background:linear-gradient(135deg,#2B2618,#171E2D 60%);border-color:#4A3E22}
.b{display:inline-flex;align-items:center;justify-content:center;gap:.45rem;min-height:44px;padding:.4rem 1.1rem;border-radius:10px;border:1px solid var(--filet);background:none;font-weight:600}
.b:hover{border-color:var(--ambre)}.b.p{background:var(--ambre);color:var(--fond);border-color:var(--ambre)}.b.r{color:var(--danger);border-color:#6b4038}
.bs{display:flex;flex-wrap:wrap;gap:.6rem;margin-top:1rem}
.l{list-style:none;margin:.7rem 0 0;padding:0}.l li{display:flex;align-items:center;gap:.8rem;padding:.7rem 0;border-top:1px solid var(--filet)}.l li>div{flex:1}
.ic{flex:none;width:2.4rem;height:2.4rem;border-radius:10px;display:grid;place-items:center;background:#2B2618;color:var(--ambre)}
.e{font-size:.85rem;font-weight:600;border-radius:99px;padding:.12rem .7rem;background:var(--haut);white-space:nowrap}.e.ok{color:var(--ok);background:#12312E}.e.ko{color:var(--danger);background:#3A1E18}.e.a{color:var(--ambre);background:#2B2618}
.ligne{display:flex;align-items:center;gap:.7rem;justify-content:space-between}
table{width:100%;border-collapse:collapse}th{text-align:left;color:var(--doux);font-weight:500;font-size:.9rem;padding:.5rem .6rem}td{padding:.65rem .6rem;border-top:1px solid var(--filet)}tbody tr{cursor:pointer}tbody tr:hover{background:var(--haut)}
.nom{background:none;border:0;padding:.3rem 0;font-weight:600;text-align:left}
code,pre{font-family:"JetBrains Mono",ui-monospace,monospace;font-size:.88rem;overflow-wrap:anywhere}
pre{background:#0B0F18;border:1px solid var(--filet);border-radius:10px;padding:.8rem 1rem;margin:.8rem 0 0;white-space:pre-wrap;max-height:22rem;overflow:auto}
.cmd{display:flex;align-items:center;gap:.6rem;background:#0B0F18;border:1px solid var(--filet);border-radius:10px;padding:.4rem .4rem .4rem 1rem;margin-top:.7rem}.cmd code{flex:1}
input,select,textarea{width:100%;min-height:44px;background:#0B0F18;border:1px solid var(--filet);border-radius:10px;padding:.55rem .8rem}
label{display:block;font-size:.92rem;color:var(--doux);margin-top:.9rem}label input,label select,label textarea{color:var(--texte);margin-top:.3rem}
.ch{display:flex;align-items:center;gap:.6rem;margin:0;min-height:44px;color:var(--texte);font-size:1rem}.ch input{width:20px;min-height:20px;height:20px;margin:0;accent-color:var(--ambre)}
.chs{display:grid;grid-template-columns:repeat(auto-fill,minmax(13rem,1fr));margin-top:.5rem}
.bandeau{background:#4a3a12;border-radius:10px 10px 0 0;padding:.7rem 1rem;font-size:.95rem}.faux{border:1px solid var(--filet);border-radius:11px;margin-top:.9rem}.faux div+div{padding:2.2rem 1rem;text-align:center;color:var(--doux)}
details{border-top:1px solid var(--filet)}summary{display:flex;align-items:center;gap:.8rem;min-height:56px;cursor:pointer;list-style:none}summary>div{flex:1}summary::-webkit-details-marker{display:none}
dialog{margin:0 0 0 auto;height:100dvh;max-height:none;width:min(27rem,100vw);max-width:none;border:0;border-left:1px solid var(--filet);background:var(--fond2);color:var(--texte);padding:1.4rem 1.5rem;overflow:auto}dialog::backdrop{background:#05080fb3}
#conf{margin:auto;width:min(27rem,calc(100vw - 2rem));height:fit-content;border:1px solid var(--filet);border-radius:16px}
.sec{border-top:1px solid var(--filet);margin-top:1.3rem;padding-top:1.1rem}
.j{height:8px;border-radius:9px;background:#0B0F18;overflow:hidden;margin-top:.45rem}.j i{display:block;height:100%;background:var(--ok);border-radius:9px}.j i.h{background:var(--ambre)}
.jauge{margin-top:.9rem}.jauge .ligne span:last-child{color:var(--doux);white-space:nowrap}.l select{width:auto}
.prop{margin-top:1rem;padding-top:1rem;border-top:2px solid var(--filet)}.prop:first-of-type{border-top:0}pre .plus{color:var(--ok)}pre .moins{color:var(--danger)}.alerte .i{vertical-align:-4px;color:var(--ambre)}
.col{display:grid;gap:1rem;align-content:start}
.alerte{margin:0 0 1rem;padding:.8rem 1rem;border-radius:12px;border:1px solid #6b5420;background:#2B2618}
#mot{position:fixed;left:50%;bottom:1.5rem;transform:translateX(-50%);background:var(--texte);color:var(--fond);border-radius:10px;padding:.7rem 1.1rem;font-weight:600;width:max-content;max-width:92vw}
@media(max-width:820px){.g2,.g3{grid-template-columns:minmax(0,1fr)}}
@media(max-width:600px){.barre,nav,main{padding-left:1rem;padding-right:1rem}.barre>span:last-child span{display:none}h1{font-size:1.65rem}thead,.m{display:none}td{padding:.6rem .3rem}.l li{flex-wrap:wrap}}
"""
ICONES = {"reglages": '<path d="M4 7h10"/><path d="M18 7h2"/><path d="M4 17h2"/><path d="M10 17h10"/><path d="M16 5a2 2 0 1 0 0 4 2 2 0 0 0 0-4z"/><path d="M8 15a2 2 0 1 0 0 4 2 2 0 0 0 0-4z"/>',
  "message": '<path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"/>',
  "disque": '<path d="M6 4h12l2 10H4z"/><path d="M4 14h16v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/><path d="M8 17h.01"/><path d="M12 17h4"/>',
  "lune": '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',
  "alerte": '<path d="M12 4l9 16H3z"/><path d="M12 10v4"/><path d="M12 17h.01"/>',
  "historique": '<path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z"/><path d="M12 7v5l3 2"/>',
  "valider": '<path d="M5 12.5l4.5 4.5L19 7.5"/>', "plus": '<path d="M12 5v14"/><path d="M5 12h14"/>',
  "copier": '<path d="M10 8h9a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-9a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2z"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
  "oeil": '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><path d="M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z"/>',
  "verrou": '<path d="M7 11h10a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-6a2 2 0 0 1 2-2z"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/><path d="M12 15v2"/>',
  "rafraichir": '<path d="M20 12a8 8 0 1 1-2.3-5.7"/><path d="M20 4v5h-5"/>', "fermer": '<path d="M6 6l12 12"/><path d="M18 6L6 18"/>',
  "bouclier": '<path d="M12 3l7 3v5c0 4.5-3 8.3-7 10-4-1.7-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
  "eclair": '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>', "chevron-droit": '<path d="M9 6l6 6-6 6"/>'}
SYMBOLE = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" role="img" aria-label="Hibou"><path d="M18 34 L36 12 L52 30 H68 L84 12 L102 34 V74 A42 42 0 0 1 18 74 Z" fill="#E9E4D8"/>'
           '<circle cx="44" cy="60" r="17" fill="#0F1420"/><circle cx="76" cy="60" r="17" fill="#0F1420"/><circle cx="44" cy="60" r="10" fill="#F2B544"/><circle cx="76" cy="60" r="10" fill="#F2B544"/>'
           '<circle cx="44" cy="60" r="4.5" fill="#0F1420"/><circle cx="76" cy="60" r="4.5" fill="#0F1420"/><path d="M54 74 L66 74 L60 88 Z" fill="#2F3B52"/></svg>')
POLICES = "/srv/hibou/charte/caddy/polices.css"
# Toutes les actions de la liste fermée ont leur bouton dans la page (vérifié plus bas).
ACTIONS_PAGE = {"comptes-ajouter", "comptes-importer", "comptes-equipes", "comptes-priorite", "comptes-nouvelle-cle", "comptes-retirer",
                "composants", "mettre-a-jour", "mettre-a-jour-programmee", "diagnostic", "essai", "bench", "renouveler-secrets",
                "maintenance-annoncer", "maintenance-retirer", "nuit-appliquer", "nuit-refuser", "nuit-annuler", "nuit-arreter",
                "nuit-reprendre", "nuit-autonomie"}


def page(qui):
    try:
        polices = open(POLICES).read()
    except OSError:
        polices = ""
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hibou · Administration</title><style>{polices}
{CSS}</style></head><body>
<div class="barre">{SYMBOLE}<b>Administration</b><span><span>Connecté : </span>{html.escape(qui)}</span></div>
<nav role="tablist" aria-label="Administration"></nav><main><p class="d">Chargement…</p></main>
<dialog id="pan" aria-label="Détail"></dialog><dialog id="conf" aria-label="Confirmation"></dialog><div id="mot" role="status" hidden></div>
<script>{{
const IC={json.dumps(ICONES)};
{JS}
}}</script></body></html>"""


JS = r"""const i=n=>`<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${IC[n]||""}</svg>`,$=s=>document.querySelector(s);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`);
const T=[["accueil","Vue d’ensemble","reglages"],["personnes","Personnes","message"],["serveurs","Serveurs","disque"],["nuit","Infra","lune"],["maintenance","Maintenance","alerte"],["demandes","Demandes","historique"]];
const H={"X-Hibou-Admin":"1"};let D=null,cur="accueil";
const LIB={"comptes-ajouter":"Ajouter une personne","comptes-importer":"Ajouter plusieurs personnes","comptes-equipes":"Changer les équipes","comptes-priorite":"Changer la priorité","comptes-nouvelle-cle":"Nouvelle clé","comptes-retirer":"Retirer une personne","composants":"Composants installés","mettre-a-jour":"Mettre à jour","mettre-a-jour-programmee":"Mise à jour programmée","diagnostic":"Diagnostic","essai":"Essai de bout en bout","bench":"Mesure des performances","renouveler-secrets":"Renouveler les secrets","maintenance-annoncer":"Afficher le bandeau de maintenance","maintenance-retirer":"Retirer le bandeau","nuit-appliquer":"Appliquer un changement","nuit-refuser":"Refuser un changement","nuit-annuler":"Revenir en arrière","nuit-arreter":"Arrêt d’urgence de Hibou · Infra","nuit-reprendre":"Reprendre Hibou · Infra","nuit-autonomie":"Changer les règles d’autonomie"};
const inconnu='<span class="d">inconnu</span>';
const depuis=t=>{if(!t)return null;const s=D.maintenant-t;if(s<0)return"dans "+duree(-s);return s<90?"à l’instant":"il y a "+duree(s)};
const duree=s=>s<3600?Math.round(s/60)+" min":s<86400?Math.round(s/3600)+" h":Math.round(s/86400)+" jour"+(s>=172800?"s":"");
const quand=t=>new Date(t*1000).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"});
const iso=t=>t?depuis(Date.parse(t)/1000|0):null;
const pl=(n,m)=>n+" "+m+(n>1?"s":"");
const jauge=(n,v,t)=>`<div class="jauge"><div class="ligne"><span>${esc(n)}</span><span>${v==null?"inconnu":esc(t)}</span></div><div class="j"><i style="width:${v??0}%"${v>79?' class="h"':""}></i></div></div>`;
const cl={réussi:"ok",échec:"ko",refusé:"ko","en attente":"a","en cours":"a",programmée:"a",annulée:""};
const b=(t,a,c="",ico="")=>`<button class="b ${c}" data-a="${a}">${ico&&i(ico)}${t}</button>`;
// bouton de demande : action, paramètres (JSON), question de confirmation (vide : sans confirmation)
const dem=(t,act,par={},c="",ico="",q="")=>`<button class="b ${c}" data-d="${act}" data-par='${esc(JSON.stringify(par))}' data-q="${esc(q)}" data-t="${esc(t)}">${ico&&i(ico)}${t}</button>`;
const diff=t=>`<pre>${String(t??"").split("\n").map(l=>`<span class="${l[0]==="+"?"plus":l[0]==="-"?"moins":""}">${esc(l)}</span>`).join("\n")}</pre>`;
const absente=p=>String(p.difference||"").includes("n'existe pas dans la configuration lue")?`<p class="alerte" style="margin:.8rem 0 0">${i("alerte")} Interface absente de la configuration lue : vérifie le nom avant d’appliquer.</p>`:"";
const tete=(t,p,x="")=>`<div class="titre"><div><h1>${t}</h1><p>${p}</p></div>${x}</div>`;
const libd=d=>(LIB[d.action]||d.action||"(demande illisible)")+(d.params&&(d.params.role||d.params.id)?" : "+(d.params.role||d.params.id):"");
const dl=n=>D.demandes.slice(0,n).map(d=>`<li><div><b>${esc(libd(d))}</b><div class="d">${d.t?quand(d.t):""}</div></div><span class="e ${cl[d.statut]||""}">${esc(d.statut)}</span></li>`).join("")||'<li><div class="d">Aucune demande pour l’instant.</div></li>';
const attente=()=>{const ab=!D.hote_vu||D.maintenant-D.hote_vu>180,v=D.demandes.some(d=>d.statut==="en attente"&&D.maintenant-d.t>60);return ab&&v?`<p class="alerte">Des demandes restent en attente : ${D.hote_vu?"l’hôte Proxmox n’est pas passé depuis "+duree(D.maintenant-D.hote_vu):"aucun hôte Proxmox ne vient les chercher"}. Sur l’hôte : <code>hibou admin-web activer</code></p>`:""};
const V={
accueil:()=>{const tr=[],np=D.propositions.length,ech=D.demandes.filter(d=>d.statut==="échec"&&D.maintenant-(d.fin||d.t)<86400);
 if(np)tr.push(`<li><span class="ic">${i("lune")}</span><div><b>${pl(np,"changement")} à valider</b><div class="d">Préparé${np>1?"s":""} par Hibou · Infra</div></div>${b("Voir","nuit")}</li>`);
 if(ech.length)tr.push(`<li><span class="ic">${i("alerte")}</span><div><b>${pl(ech.length,"demande")} en échec depuis hier</b><div class="d">${esc(libd(ech[0]))}</div></div>${b("Voir","demandes")}</li>`);
 const vieux=D.sauvegardes.forge&&D.maintenant-D.sauvegardes.forge>129600;if(vieux)tr.push(`<li><span class="ic">${i("alerte")}</span><div><b>Sauvegarde de forge en retard</b><div class="d">Dernière réussie ${depuis(D.sauvegardes.forge)}</div></div>${b("Voir","serveurs")}</li>`);
 D.disques.filter(x=>x.pourcent>85).forEach(x=>tr.push(`<li><span class="ic">${i("disque")}</span><div><b>Disque de ${x.role} à ${x.pourcent} %</b><div class="d">À libérer ou agrandir</div></div>${b("Voir","serveurs")}</li>`));
 if(D.controles&&D.controles.echec)tr.push(`<li><span class="ic">${i("bouclier")}</span><div><b>${pl(D.controles.echec,"contrôle")} en échec</b><div class="d">Au dernier diagnostic</div></div>${b("Voir","demandes")}</li>`);
 const S=D.sauvegardes,sv=[["Dernière sauvegarde de forge",S.forge,93600,false],["Copie hors cluster",S.hors_cluster,93600,S.hors_cluster_echec],["Essai de restauration",S.restauration,3456000,S.restauration_echec]];
 const u=D.usage,mx=u?Math.max(1,...Object.values(u)):1;
 return tete("Bonjour","Ce qui demande ton attention, puis l’état de Hibou.")+attente()+`<div class="g g2"><section class="c phare"><h2>À traiter</h2><ul class="l">${tr.join("")||'<li><div class="d">Rien à traiter.</div></li>'}</ul></section>
<section class="c"><h2>Serveurs</h2><ul class="l">${D.serveurs.map(s=>`<li><div><b>${s.role}</b><div class="d">${{forge:"Dépôts, comptes et accès",doc:"Chat, documents et images",dev:"Hibou · Code"}[s.role]}</div></div>${s.en_marche==null?'<span class="e">inconnu</span>':s.en_marche?'<span class="e ok">En marche</span>':'<span class="e ko">Arrêté</span>'}</li>`).join("")}</ul></section></div>
<div class="g g3"><section class="c"><h2>Cartes et modèles</h2>${D.cartes.map(c=>jauge(c.role+(c.role==="dev"?" : Hibou · Code":" : Hibou"),c.pourcent,c.charge===false&&c.pourcent<5?"modèle en veille":c.pourcent+" % de mémoire")).join("")}<p class="d" style="margin-top:.9rem">${D.llm_en_cours==null?"Réponses en cours : inconnu.":pl(D.llm_en_cours,"réponse")+" en cours, "+D.llm_en_attente+" en attente."}</p></section>
<section class="c"><h2>Sauvegardes</h2><ul class="l">${sv.map(x=>`<li><div><b>${x[0]}</b><div class="d">${x[3]?"dernier essai "+(x[0]==="Copie hors cluster"?"de reprise ":"")+"en échec":x[1]?quand(x[1]):"jamais vue"}</div></div>${x[3]?'<span class="e ko">échec</span>':x[1]?`<span class="e ${D.maintenant-x[1]>x[2]?"a":"ok"}">${depuis(x[1])}</span>`:'<span class="e">inconnu</span>'}</li>`).join("")}</ul></section>
<section class="c"><h2>Utilisation sur 7 jours</h2>${u?Object.entries(u).map(([k,v])=>jauge(k,Math.round(100*v/mx),pl(v,"requête"))).join("").replace(/ class="h"/g,""):'<p class="d" style="margin-top:.9rem">inconnu (mesure absente)</p>'}<p class="d" style="margin-top:.9rem">Requêtes aux modèles. Des nombres seulement, jamais de contenu.</p></section></div>
<div class="g g2"><section class="c"><h2>Dernières demandes</h2><ul class="l">${dl(3)}</ul></section><section class="c"><h2>Raccourcis</h2><div class="bs">${b("Ajouter une personne","ajout","","plus")}${dem("Lancer un diagnostic","diagnostic",{},"","bouclier")}${b("Annoncer une maintenance","maintenance","","alerte")}</div></section></div>`},
personnes:()=>tete("Personnes","Clique sur une personne pour changer ses équipes, sa priorité ou sa clé.",b("Ajouter","ajout","p","plus"))+`<section class="c"><input id="q" type="search" placeholder="Chercher une personne" aria-label="Chercher une personne"><table style="margin-top:.7rem"><thead><tr><th>Personne</th><th>Équipes</th><th>Dernière activité</th><th class="m">Clé</th></tr></thead><tbody>${D.personnes.map((p,k)=>`<tr data-p="${k}"><td><button class="nom">${esc(p.nom)}</button></td><td>${esc(p.equipes)}${/^essai-/.test(p.nom)&&p.equipes.includes("dev")?' <span class="d">(compte d’essai : pas d’espace OpenCode)</span>':""}</td><td>${p.activite?esc(iso(p.activite[0]))+", "+esc(p.activite[1]):"jamais vue"}</td><td class="m"><code>••••${esc(p.fin)}</code></td></tr>`).join("")}</tbody></table><p class="d" style="margin-top:.8rem">Dernière activité : date et outil seulement, jamais le contenu des échanges.</p></section>`,
serveurs:()=>{const prog=D.demandes.filter(d=>d.statut==="programmée");
 return tete("Serveurs",D.version?"Bundle de forge : version "+esc(D.version)+".":"Version du bundle : inconnue.",dem("Mettre à jour tout","mettre-a-jour",{role:"tout"},"p","rafraichir","Les serveurs se mettent à jour l’un après l’autre, avec le bandeau de maintenance. En cas d’échec, retour automatique à la version précédente."))+attente()+`<div class="g g3">${D.serveurs.map(s=>`<section class="c"><div class="ligne"><h2>${s.role}</h2>${s.en_marche==null?'<span class="e">inconnu</span>':s.en_marche?'<span class="e ok">En marche</span>':'<span class="e ko">Arrêté</span>'}</div><p class="d">${{forge:"Dépôts, comptes et accès",doc:"Chat, documents et images",dev:"Hibou · Code"}[s.role]}</p><p style="margin-top:.8rem">Version ${s.version?"<b>"+esc(s.version)+"</b>":inconnu}</p>${s.role==="dev"&&D.completion?`<p class="d">Complétion ${D.completion.modele}${D.completion.modele==="3B"?" (7B non retenu au dernier contrôle)":""}, p90 ${(D.completion.modele==="7B"?D.completion.p90_7b:D.completion.p90_3b)??"inconnu"} s</p>`:""}<div class="bs">${dem("Mettre à jour","mettre-a-jour",{role:s.role},"","","Le service sera coupé pendant la mise à jour.")}</div></section>`).join("")}</div>
<div class="g g2"><div class="col"><section class="c"><h2>Contrôles</h2>${D.controles?`<p class="d">Dernier diagnostic : ${pl(D.controles.ok,"réussi")}, ${pl(D.controles.attention,"point")} d’attention, ${pl(D.controles.echec,"échec")}.</p>`:'<p class="d">Dernier diagnostic : inconnu.</p>'}<ul class="l">${[["Diagnostic","Vérifie tous les services","bouclier","diagnostic",{},""],["Essai de bout en bout","Pose de vraies questions à Hibou","valider","essai",{},""],["Mesure des performances","Charge les cartes pendant le test","eclair","bench",{confirmer:"oui"},"Les réponses seront plus lentes pendant la mesure."]].map(c=>`<li><span class="ic">${i(c[2])}</span><div><b>${c[0]}</b><div class="d">${c[1]}</div></div>${dem("Lancer",c[3],c[4],"","",c[5])}</li>`).join("")}</ul></section>
<section class="c"><h2>Espace disque</h2>${D.disques.map(x=>jauge(x.role,x.pourcent,x.pourcent+" %"+(x.pourcent>85?", à surveiller":""))).join("")}</section><section class="c"><h2>Programmer la mise à jour</h2><p class="d">Tout Hibou, sans personne devant l’écran. Annulable avant le départ.</p>
${prog.map(d=>`<div class="cmd" style="padding:.4rem .4rem .4rem 1rem"><span style="flex:1">${esc(libd(d))}, ${quand(d.params.quand)}</span><button class="b r" data-annuler="${esc(d.id)}">Annuler</button></div>`).join("")}
<label>Quand<select id="pq">${heures().map(h=>`<option value="${h[0]}">${h[1]}</option>`).join("")}</select></label><label class="ch" style="margin-top:.6rem"><input type="checkbox" id="pp" checked>Prévenir l’équipe dans le chat</label><div class="bs"><button class="b" data-prog>${i("historique")}Programmer</button></div></section></div>
<section class="c"><h2>Composants</h2><div class="chs" id="comp">${D.composants.map(c=>`<label class="ch"><input type="checkbox" value="${esc(c.id)}"${D.composants_actifs.includes(c.id)?" checked":""}>${esc(c.libelle.split(" : ")[0].split(" (")[0])}</label>`).join("")||'<p class="d">inconnu</p>'}</div><div class="bs"><button class="b" data-comp>Appliquer</button></div><div class="sec"><h3>Secrets</h3><p class="d">Remplace les mots de passe internes de Hibou.</p><div class="bs">${dem("Renouveler les secrets","renouveler-secrets",{},"r","verrou","Les services redémarrent pendant l’opération.")}</div></div></section></div>
<section class="c"><h2>Une demande reste en attente ?</h2><p class="d">L’hôte Proxmox doit être activé une fois pour venir chercher les demandes.</p><div class="cmd"><code>hibou admin-web activer</code><button class="b" data-copie="hibou admin-web activer">${i("copier")}Copier</button></div></section>`},
nuit:()=>tete("Hibou · Infra",D.arret?"À l’arrêt : plus aucune lecture ni action la nuit.":"Relis la différence, puis applique ou refuse.",D.arret?dem("Reprendre","nuit-reprendre",{},"p"):dem("Arrêt d’urgence","nuit-arreter",{},"r","alerte","Hibou · Infra s’arrête tout de suite, jusqu’à ce que tu le relances."))+`<div class="g"><section class="c"><div class="ligne"><h2>À valider</h2><span class="e a">${D.propositions.length}</span></div>${D.propositions.map(p=>`<div class="prop"><h3>${esc(p.libelle)} sur ${esc(p.equipement)}</h3><p class="d">Ticket #${esc(p.ticket)}, risque ${esc(p.risque)}, <code>${esc(p.id)}</code></p>${diff(p.difference)}${absente(p)}<details><summary>${i("chevron-droit")}<div>Retour en arrière prévu</div></summary><pre style="margin:0 0 .8rem">${esc((p.retour||[]).join("\n"))}</pre></details><div class="bs">${dem("Appliquer","nuit-appliquer",{id:p.id},"p","","« "+p.libelle+" » sera envoyé à "+p.equipement+".")}${dem("Refuser","nuit-refuser",{id:p.id},"r")}</div></div>`).join("")||'<p class="d" style="margin-top:.7rem">Rien à valider.</p>'}</section>
<section class="c"><div class="ligne"><h2>Appliqués seuls</h2><span class="d">7 derniers jours</span></div>${D.appliques.map(p=>`<div class="prop"><h3>${esc(p.libelle)} sur ${esc(p.equipement)}</h3><p class="d">Ticket #${esc(p.ticket)}, risque ${esc(p.risque)}, ${esc(p.resultat||"")}</p>${diff(p.difference)}<div class="bs">${dem("Revenir en arrière","nuit-annuler",{id:p.id},"r","","Le retour en arrière prévu sera envoyé à "+p.equipement+".")}</div></div>`).join("")||'<p class="d" style="margin-top:.7rem">Rien n’a été appliqué seul.</p>'}</section>
<section class="c"><h2>Ce qu’il peut faire seul</h2><p class="d">Pour chaque action : l’appliquer la nuit, ou attendre ton accord. Les règles par équipement du dépôt hibou-nuit restent.</p>${D.erreur_regles?`<p class="alerte" style="margin-top:.8rem">${esc(D.erreur_regles)}</p>`:""}<ul class="l" id="regles">${D.regles.map(a=>`<li><div><b>${esc(a.libelle)}</b><div class="d">risque ${esc(a.risque)}${a.seul_interdit?" : attend toujours ton accord, jamais appliqué seul par une règle générale":""}</div></div><select data-act="${esc(a.action)}" aria-label="${esc(a.libelle)}"${a.mode==null?" disabled":""}>${a.mode==null?"<option>inconnu</option>":""}<option value="attendre"${a.mode==="attendre"?" selected":""}>Attendre mon accord</option><option value="seul"${a.mode==="seul"&&!a.seul_interdit?" selected":""}${a.seul_interdit?" disabled":""}>Seul${a.seul_interdit?" (interdit : risque élevé)":""}</option></select></li>`).join("")}</ul><div class="bs"><button class="b p" data-regles>Enregistrer les règles</button></div></section></div>`,
maintenance:()=>tete("Maintenance","Un bandeau dans le chat et une notification à l’équipe.")+`<div class="g g2"><section class="c"><h2>Message</h2><label>Ce que l’équipe doit savoir<textarea id="msg" rows="3" maxlength="300">Ce soir de 20 h à 21 h : mise à jour de Hibou. Le chat sera coupé quelques minutes.</textarea></label><div class="bs"><button class="b p" data-band>Afficher le bandeau</button>${dem("Retirer le bandeau","maintenance-retirer")}</div></section><section class="c"><h2>Aperçu dans le chat</h2><div class="faux"><div class="bandeau" id="ap"></div><div>Comment puis-je t’aider ?</div></div></section></div>`,
demandes:()=>tete("Demandes","Exécutées dans l’ordre par l’hôte Proxmox. Clique pour lire le compte rendu.")+attente()+`<section class="c">${D.demandes.map((d,k)=>`<details${k?"":" open"}><summary><div><b>${esc(libd(d))}</b><div class="d">${d.t?quand(d.t):""}, par ${esc(d.qui)}${d.statut==="programmée"?", départ "+quand(d.params.quand):""}</div></div><span class="e ${cl[d.statut]||""}">${esc(d.statut)}</span></summary>${d.statut==="programmée"?`<div class="bs" style="margin:0 0 1rem"><button class="b r" data-annuler="${esc(d.id)}">Annuler</button></div>`:""}<pre style="margin:0 0 1rem">${esc(d.compte_rendu||(d.statut==="en attente"?"L’hôte Proxmox va venir chercher cette demande.":""))}</pre></details>`).join("")||'<p class="d">Aucune demande pour l’instant.</p>'}</section><section class="c" style="margin-top:1rem"><h2>Journal des accès</h2><p class="d">Qui a fait quoi, sans aucun contenu d’échange.</p><ul class="l">${D.acces.map(x=>`<li><div>${esc(x.qui)} : ${esc(x.quoi)}</div><span class="d">${esc(iso(x.t)||"")}</span></li>`).join("")||'<li><div class="d">Journal vide ou illisible.</div></li>'}</ul></section>`
};
function heures(){const o=[],n=new Date(),f=(d,h)=>{const x=new Date(d);x.setHours(h,0,0,0);return x};
 const c=[[f(n,22),"Ce soir à 22 h"],[f(+n+864e5,22),"Demain à 22 h"]];const s=new Date(n);s.setDate(n.getDate()+((6-n.getDay()+7)%7||7));c.push([f(s,8),"Samedi à 8 h"]);
 return c.filter(x=>x[0]-n>3e5).map(x=>[Math.floor(x[0]/1000),x[1]+" ("+x[0].toLocaleDateString("fr-FR")+")"])}
const aller=n=>{if(!V[n])n="accueil";cur=n;const att=D.demandes.filter(d=>d.statut==="en attente"||d.statut==="en cours").length;
 $("nav").innerHTML=T.map(t=>`<button role="tab" data-a="${t[0]}" aria-selected="${t[0]===n}">${i(t[2])}${t[1]}<span class="nb">${t[0]==="nuit"&&D.propositions.length?D.propositions.length:t[0]==="demandes"&&att?att:""}</span></button>`).join("");
 const ouverts=[...document.querySelectorAll("details[open] b")].map(x=>x.textContent);$("main").innerHTML=V[n]();if(n==="maintenance")$("#ap").textContent=$("#msg").value;history.replaceState(null,"","#"+n)};
let mt;const mot=t=>{$("#mot").textContent=t;$("#mot").hidden=false;clearTimeout(mt);mt=setTimeout(()=>$("#mot").hidden=true,2600)};
const fermer=`<button class="b" data-f aria-label="Fermer">${i("fermer")}</button>`;
const fiche=k=>{const p=D.personnes[k];$("#pan").innerHTML=`<div class="ligne"><h2>${esc(p.nom)}</h2>${fermer}</div><p class="d">Dernière activité : ${p.activite?esc(iso(p.activite[0]))+", "+esc(p.activite[1]):"jamais vue"}</p>
${/^[a-z][a-z0-9-]{1,30}$/.test(p.nom)?`<label>Équipes<select id="fe">${[["doc","Doc"],["dev","Dev"],["doc,dev","Doc et dev"]].map(e=>`<option value="${e[0]}"${p.equipes.startsWith(e[0])&&(e[0]!=="doc"||!p.equipes.includes("dev"))?" selected":""}>${e[1]}</option>`).join("")}</select></label><div class="bs"><button class="b p" data-eq="${esc(p.nom)}">Enregistrer les équipes</button></div>
<label>Priorité (0 passe en premier)<input id="fr" type="number" min="0" value="10"></label><div class="bs"><button class="b" data-rg="${esc(p.nom)}">Enregistrer la priorité</button></div>`:""}
<div class="sec"><h3>Clé personnelle</h3><div class="cmd"><code id="k">••••••••${esc(p.fin)}</code><button class="b" data-voir="${esc(p.nom)}">${i("oeil")}Afficher</button><button class="b" data-cop="${esc(p.nom)}">${i("copier")}Copier</button></div><p class="d" style="margin-top:.5rem">Chaque affichage est noté au journal.</p>
${/^[a-z][a-z0-9-]{1,30}$/.test(p.nom)?`<div class="bs">${dem("Nouvelle clé","comptes-nouvelle-cle",{id:p.nom},"","","L’ancienne clé cessera de marcher sur ses postes ; ses tunnels « piloter le poste » sont coupés.")}</div></div><div class="sec">${dem("Retirer cette personne","comptes-retirer",{id:p.nom},"r","","Son accès, sa clé et ses clés de poste seront supprimés. Ses dépôts restent.")}`:""}</div>`;$("#pan").showModal()};
const ajout=()=>{$("#pan").innerHTML=`<div class="ligne"><h2>Ajouter une personne</h2>${fermer}</div><label>Identifiant<input id="ai" placeholder="alice" autocomplete="off"></label><label>Courriel<input id="ac" type="email" placeholder="alice@exemple.fr"></label><label>Équipes<select id="ae"><option value="doc">Doc</option><option value="dev">Dev</option><option value="doc,dev">Doc et dev</option></select></label><label>Mot de passe initial<input id="am" type="password" autocomplete="new-password" placeholder="8 caractères au moins"></label><div class="bs"><button class="b p" data-ajout>Ajouter</button></div><div class="sec"><h3>Plusieurs personnes</h3><label>Une ligne par personne<textarea id="acsv" rows="4" placeholder="identifiant;courriel;doc|dev|doc,dev[;mot de passe]"></textarea></label><div class="bs"><button class="b" data-import>Importer</button></div></div>`;$("#pan").showModal()};
async function envoyer(action,params,extra={}){const r=await fetch("demande",{method:"POST",headers:{...H,"Content-Type":"application/json"},body:JSON.stringify({action,params,...extra})});const t=await r.json();
 if(!r.ok){mot("Refusé : "+t.erreur);return false}if($("#pan").open)$("#pan").close();mot("Demande envoyée : l’hôte Proxmox va la chercher");await charger();return true}
function confirmer(titre,q,ok){$("#conf").innerHTML=`<h2>${esc(titre)}</h2><p style="margin-top:.6rem">${esc(q)}</p><div class="bs"><button class="b p" data-ok>Confirmer</button><button class="b" data-f>Annuler</button></div>`;$("#conf")._ok=ok;$("#conf").showModal()}
const voirCle=async n=>(await (await fetch("cle?nom="+encodeURIComponent(n),{headers:H})).json()).cle;
document.addEventListener("click",async e=>{const x=e.target.closest("button,tr[data-p]");if(!x)return;const d=x.dataset;
 if(x.matches("tr[data-p]")||x.closest("tr[data-p]"))return fiche(+x.closest("tr[data-p]").dataset.p);
 if("f"in d)return x.closest("dialog").close();
 if("ok"in d){const f=$("#conf")._ok;$("#conf").close();return f&&f()}
 if(d.a==="ajout")return ajout();if(d.a){aller(d.a);return}
 if(d.voir){const k=$("#k");if(x.textContent.includes("Masquer")){k.textContent="••••••••";x.lastChild.textContent="Afficher";return}k.textContent=await voirCle(d.voir);x.lastChild.textContent="Masquer";return}
 if(d.cop){try{await navigator.clipboard.writeText(await voirCle(d.cop));mot("Clé copiée")}catch(_){mot("Copie refusée par le navigateur")}return}
 if(d.copie){navigator.clipboard.writeText(d.copie).then(()=>mot("Copié"),()=>mot("Copie refusée par le navigateur"));return}
 if(d.d){const par=JSON.parse(d.par||"{}");if(!d.q)return envoyer(d.d,par);return confirmer(d.t,d.q,()=>envoyer(d.d,par))}
 if("comp"in d){const l=[...document.querySelectorAll("#comp input:checked")].map(c=>c.value).join(",");return confirmer("Composants installés","Forge appliquera : "+l+". Les composants décochés sont retirés.",()=>envoyer("composants",{liste:l}))}
 if("band"in d)return envoyer("maintenance-annoncer",{message:$("#msg").value.trim()});
 if("regles"in d){const r=[...document.querySelectorAll("#regles select:not([disabled])")].map(s=>s.dataset.act+"="+s.value).join(",");const seuls=[...document.querySelectorAll("#regles select")].filter(s=>s.value==="seul").length;
  return confirmer("Changer les règles d’autonomie",seuls?seuls+" action(s) réglée(s) sur « Seul » s’appliqueront la nuit sans te demander.":"Tout attendra ton accord.",()=>envoyer("nuit-autonomie",{regles:r}))}
 if("prog"in d){const q=$("#pq").value;if(!q)return mot("Choisis une heure");const pv=$("#pp").checked;
  return confirmer("Mise à jour programmée","Tout Hibou se mettra à jour le "+quand(+q)+". Tu pourras l’annuler avant."+(pv?" L’équipe est prévenue dans le chat dès maintenant.":""),()=>envoyer("mettre-a-jour-programmee",{role:"tout",quand:q},{prevenir:pv,libelle:quand(+q)}))}
 if(d.annuler){return confirmer("Annuler la mise à jour programmée","Elle ne partira pas ; le bandeau annoncé est retiré.",async()=>{const r=await fetch("annuler",{method:"POST",headers:{...H,"Content-Type":"application/json"},body:JSON.stringify({id:d.annuler})});const t=await r.json();mot(r.ok?"Mise à jour annulée":"Refusé : "+t.erreur);charger()})}
 if(d.eq)return envoyer("comptes-equipes",{id:d.eq,equipes:$("#fe").value});
 if(d.rg)return envoyer("comptes-priorite",{id:d.rg,rang:String($("#fr").value)});
 if("ajout"in d)return envoyer("comptes-ajouter",{id:$("#ai").value.trim(),courriel:$("#ac").value.trim(),equipes:$("#ae").value,mdp:$("#am").value});
 if("import"in d)return envoyer("comptes-importer",{csv:$("#acsv").value});
});
document.addEventListener("input",e=>{if(e.target.id==="q"){const v=e.target.value.toLowerCase();document.querySelectorAll("tr[data-p]").forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(v))}if(e.target.id==="msg")$("#ap").textContent=e.target.value});
async function charger(){try{const r=await fetch("donnees",{headers:H});if(!r.ok)throw 0;D=await r.json()}catch(_){if(!D){$("main").innerHTML='<p class="alerte">Page illisible : réessaie dans un instant.</p>';return}}
 if(!document.querySelector("dialog[open]")&&!(document.activeElement&&document.activeElement.matches("input,textarea,select")))aller(cur)}
addEventListener("hashchange",()=>aller(location.hash.slice(1)));cur=location.hash.slice(1)||"accueil";charger();setInterval(charger,10000);
"""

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
assert "fonts.googleapis" not in page("x") and "Maquette" not in page("x")


class R(http.server.BaseHTTPRequestHandler):
    def qui(self):
        return self.headers.get("X-Auth-Request-Preferred-Username") or self.headers.get("X-Auth-Request-User") or ""

    def envoyer(self, code, corps, type_="application/json"):
        b = corps.encode() if isinstance(corps, str) else json.dumps(corps, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{type_}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; img-src data:")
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
        if p.endswith("/hote"):   # dernier passage de l'hôte qui exécute les demandes (#82)
            try:
                vu = int(open(os.path.join(D, "hote-vu")).read())
            except (OSError, ValueError):
                vu = 0
            return self.envoyer(200, {"vu": vu, "maintenant": int(time.time())})
        if p.endswith("/donnees"):
            if self.headers.get("X-Hibou-Admin") != "1":
                return self.envoyer(403, {"erreur": "en-tête manquant"})
            return self.envoyer(200, donnees())
        if p.endswith("/etat"):
            if self.headers.get("X-Hibou-Admin") != "1":
                return self.envoyer(403, {"erreur": "en-tête manquant"})
            return self.envoyer(200, historique())
        return self.envoyer(200, page(self.qui()), "text/html")

    def do_POST(self):
        # X-Hibou-Admin : un formulaire d'un autre site ne peut pas l'ajouter (protection contre les requêtes forgées).
        fin = self.path.rstrip("/").rsplit("/", 1)[-1]
        if not self.qui() or self.headers.get("X-Hibou-Admin") != "1" or fin not in ("demande", "annuler"):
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
        sys.exit(rendre(sys.argv[2], sys.argv[3]))
    ip = subprocess.run(["ip", "-4", "-o", "addr", "show", "docker0"], capture_output=True, text=True).stdout
    m = re.search(r"inet ([0-9.]+)/", ip)
    http.server.ThreadingHTTPServer((m.group(1) if m else "127.0.0.1", 8094), R).serve_forever()
