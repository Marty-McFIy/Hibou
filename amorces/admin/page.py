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
    # #82 : l'hôte est passé (même sans rien prendre) : la page sait que les demandes seront traitées.
    with open(os.path.join(D, "hote-vu"), "w") as f:
        f.write(str(int(time.time())))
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


def champ(nom, rx, oblig):
    req = " required" if oblig else ""
    if nom == "role":
        return f'<select name="{nom}">' + "".join(f"<option>{x}</option>" for x in ("tout", "forge", "doc", "dev")) + "</select>"
    if nom == "equipes":
        return f'<select name="{nom}"><option>doc</option><option>dev</option><option value="doc,dev">doc et dev</option></select>'
    if nom == "csv":
        return f'<textarea name="{nom}" rows="4"{req} placeholder="identifiant;courriel;doc|dev|doc,dev[;mot de passe]"></textarea>'
    t = {"mdp": "password", "courriel": "email", "rang": "number"}.get(nom, "text")
    return f'<input name="{nom}" type="{t}"{req} autocomplete="off" placeholder="{EXEMPLES.get(nom, "")}">'


NOMS = {"id": "Identifiant", "courriel": "Courriel", "equipes": "Équipes", "mdp": "Mot de passe initial", "rang": "Rang",
        "liste": "Composants", "role": "Serveur", "message": "Message", "csv": "Fichier CSV",
        "confirmer": "Confirmer en heures ouvrées"}
EXEMPLES = {"id": "alice", "courriel": "alice@exemple.fr", "rang": "0 = prioritaire", "mdp": "8 caractères au moins",
            "liste": "chat,code,images", "confirmer": "oui (charge les cartes)", "message": "Ce soir de 20 h à 21 h : mise à jour…"}
# Regroupement de la liste fermée : une section par sujet, une carte par action, un bouton par carte.
SECTIONS = [
    ("personnes", "Personnes", "Comptes, équipes, priorité et clés.",
     ["comptes-ajouter", "comptes-importer", "comptes-equipes", "comptes-priorite", "comptes-nouvelle-cle", "comptes-retirer"]),
    ("serveurs", "Serveurs", "Mises à jour, composants et secrets.", ["mettre-a-jour", "composants", "renouveler-secrets"]),
    ("controles", "Contrôles", "Vérifier que tout va bien.", ["diagnostic", "essai", "bench"]),
    # #82 : « Maintenance » (et non « Annonces ») : le bandeau de maintenance du chat, plus une notification à l'équipe.
    ("annonces", "Maintenance", "Afficher le bandeau de maintenance dans le chat et prévenir l'équipe, puis le retirer.",
     ["maintenance-annoncer", "maintenance-retirer"]),
    ("nuit", "Infra", "Changements préparés par Hibou · Infra : relis la différence, puis applique ou refuse.",
     ["nuit-appliquer", "nuit-refuser", "nuit-annuler", "nuit-arreter", "nuit-reprendre"]),
]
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


def carte_arret():
    e = html.escape
    if os.path.exists(os.path.join(os.path.dirname(PROPOSITIONS), "ARRET")):
        return ('<div class="carte nuit arret"><h3>Hibou · Infra est à l’arrêt d’urgence</h3><p class="par">Plus aucune lecture ni '
                'action la nuit. Les retours arrière restent possibles.</p><div class="boutons"><form data-action="nuit-reprendre" '
                f'data-libelle="{e("Reprendre Hibou · Infra")}"><button class="principal">Reprendre</button></form></div></div>')
    return ('<div class="carte nuit"><h3>Arrêt d’urgence</h3><p class="par">Arrête tout de suite Hibou · Infra : plus aucune lecture ni '
            'action, jusqu’à la reprise.</p><div class="boutons"><form data-action="nuit-arreter" '
            f'data-libelle="{e("Arrêt d’urgence de Hibou · Infra")}"><button class="principal danger">Arrêter</button></form></div></div>')


def cartes_nuit():
    l = propositions()
    e = html.escape
    out = [carte_arret()]
    for p in appliques_seuls():
        cache = f'<input type="hidden" name="id" value="{e(p["id"])}">'
        lib = f'{p.get("libelle", "")} sur {p.get("equipement", "")}'
        out.append(f'<div class="carte nuit"><h3>{e(lib)} · appliqué seul</h3><p class="par">Ticket #{e(str(p.get("ticket")))} · '
                   f'{e(p.get("titre", ""))} · risque <b>{e(p.get("risque", ""))}</b> · <code>{e(p["id"])}</code> · {e(p.get("resultat", ""))}</p>'
                   f'<pre>{e(p.get("difference", ""))}</pre><div class="boutons"><form data-action="nuit-annuler" '
                   f'data-libelle="{e("Revenir en arrière : " + lib)}">{cache}<button class="principal danger">Revenir en arrière</button></form></div></div>')
    if not l:
        out.append('<p class="vide">Rien à valider : Hibou · Infra n’a rien préparé, ou tout a été traité.</p>')
        return "".join(out)
    for p in l:
        cache = f'<input type="hidden" name="id" value="{e(p["id"])}">'
        lib = f'{p.get("libelle", "")} sur {p.get("equipement", "")}'
        out.append(f'<div class="carte nuit"><h3>{e(lib)}</h3><p class="par">Ticket #{e(str(p.get("ticket")))} · {e(p.get("titre", ""))} · '
                   f'risque <b>{e(p.get("risque", ""))}</b> · <code>{e(p["id"])}</code></p>'
                   f'<pre>{e(p.get("difference", ""))}</pre><details><summary>Retour arrière</summary><pre>{e(chr(10).join(p.get("retour", [])))}</pre></details>'
                   f'<div class="boutons"><form data-action="nuit-appliquer" data-libelle="{e("Appliquer : " + lib)}">{cache}'
                   f'<button class="principal">Appliquer</button></form><form data-action="nuit-refuser" data-libelle="{e("Refuser : " + lib)}">'
                   f'{cache}<button class="principal danger">Refuser</button></form></div></div>')
    return "".join(out)
BOUTONS = {"comptes-ajouter": "Ajouter", "comptes-importer": "Importer", "comptes-equipes": "Changer", "comptes-priorite": "Changer",
           "comptes-nouvelle-cle": "Nouvelle clé", "composants": "Appliquer", "comptes-retirer": "Retirer", "renouveler-secrets": "Renouveler", "mettre-a-jour": "Mettre à jour",
           "diagnostic": "Lancer", "essai": "Lancer", "bench": "Lancer", "maintenance-retirer": "Retirer le bandeau", "maintenance-annoncer": "Afficher le bandeau"}
SENSIBLES = {"comptes-retirer", "renouveler-secrets", "mettre-a-jour"}
HIBOU_SVG = ('<svg viewBox="0 0 64 64" width="30" height="30" aria-hidden="true"><path d="M32 6c-12 0-22 9-22 22v18c0 7 6 12 13 12h18'
             'c7 0 13-5 13-12V28C54 15 44 6 32 6z" fill="#F2B544"/><circle cx="23" cy="28" r="8" fill="#0E1424"/><circle cx="41" cy="28" '
             'r="8" fill="#0E1424"/><circle cx="23" cy="28" r="3" fill="#E9E4D8"/><circle cx="41" cy="28" r="3" fill="#E9E4D8"/>'
             '<path d="M29 37l3 5 3-5z" fill="#0E1424"/></svg>')


def carte(a):
    lib, ob, fac = actions.ACTIONS[a]
    ch = "".join(f'<label><span>{NOMS.get(k, k)}{"" if k in ob else " <em>facultatif</em>"}</span>{champ(k, rx, k in ob)}</label>'
                 for k, rx in {**ob, **fac}.items())
    cls = " danger" if a in SENSIBLES else ""
    return (f'<form class="carte" data-action="{a}" data-libelle="{html.escape(lib)}"><h3>{html.escape(lib)}</h3>{ch}'
            f'<button class="principal{cls}">{BOUTONS.get(a, "Valider")}</button></form>')


def page(qui):
    onglets = "".join(f'<button class="onglet" role="tab" data-cible="{i}">{t}</button>' for i, t, _, _ in SECTIONS)
    onglets += '<button class="onglet" role="tab" data-cible="demandes">Demandes <span id="nb" class="pastille"></span></button>'
    tableau = ('<div class="carte cles"><h3>Clés d’API personnelles</h3><p class="par">Chat, OpenCode et Continue sur les postes. '
               'Chaque affichage est noté au journal d’audit.</p><table id="cles"><thead><tr><th>Personne</th><th>Équipes</th>'
               '<th>Clé</th><th></th></tr></thead><tbody></tbody></table></div>')
    sections = "".join(f'<section data-id="{i}" class="volet" hidden><header><h2>{t}</h2><p>{d}</p></header>{tableau if i == "personnes" else ""}'
                       f'<div class="grille{" large" if i == "nuit" else ""}">{cartes_nuit() if i == "nuit" else "".join(carte(a) for a in l)}</div></section>'
                       for i, t, d, l in SECTIONS)
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>Hibou · Administration</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="dark light">
<style>
:root{{--fond:#0E1424;--surface:#151C30;--bord:#252E48;--texte:#E9E4D8;--doux:#8A93A6;--ambre:#F2B544;--danger:#F0876B;--succes:#5CC8B8;--champ:#0B1020}}
@media (prefers-color-scheme: light){{:root{{--fond:#F7F5F0;--surface:#FFFFFF;--bord:#E4E0D6;--texte:#1B2033;--doux:#5E6678;--champ:#F7F5F0;--ambre:#C98A12;--danger:#B9472F}}}}
*{{box-sizing:border-box}} body{{margin:0;font:15px/1.5 Inter,system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--fond);color:var(--texte)}}
.barre{{position:sticky;top:0;z-index:2;display:flex;align-items:center;gap:12px;padding:14px 28px;background:color-mix(in srgb,var(--fond) 88%,transparent);backdrop-filter:blur(8px);border-bottom:1px solid var(--bord)}}
.barre h1{{font:600 18px/1 Georgia,"Times New Roman",serif;margin:0}} .barre .qui{{margin-left:auto;color:var(--doux);font-size:13px}}
.barre .qui b{{color:var(--texte);font-weight:600}}
nav{{display:flex;gap:4px;max-width:1100px;margin:0 auto;padding:12px 28px 0;overflow-x:auto;scrollbar-width:none}}
.onglet{{background:none;border:0;color:var(--doux);font:inherit;font-weight:500;padding:8px 14px;border-radius:999px;cursor:pointer;white-space:nowrap}}
.onglet:hover{{color:var(--texte)}} .onglet[aria-selected=true]{{background:var(--surface);color:var(--texte);box-shadow:inset 0 0 0 1px var(--bord)}}
main{{max-width:1100px;margin:0 auto;padding:20px 28px 60px}} .volet header h2{{margin:0;font:600 22px Georgia,serif}}
.volet header p{{margin:4px 0 18px;color:var(--doux)}}
.grille{{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}}
.carte{{display:flex;flex-direction:column;gap:10px;background:var(--surface);border:1px solid var(--bord);border-radius:14px;padding:18px}}
.carte h3{{margin:0 0 2px;font-size:15px;font-weight:600}}
label{{display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--doux)}} label em{{font-style:normal;opacity:.7}}
input,select,textarea{{font:inherit;color:var(--texte);background:var(--champ);border:1px solid var(--bord);border-radius:8px;padding:8px 10px}}
input:focus,select:focus,textarea:focus,button:focus-visible{{outline:2px solid var(--ambre);outline-offset:1px}}
.principal{{margin-top:auto;align-self:flex-start;font:inherit;font-weight:600;border:0;border-radius:8px;padding:8px 16px;cursor:pointer;background:var(--ambre);color:#0E1424}}
.principal.danger{{background:none;color:var(--danger);box-shadow:inset 0 0 0 1px var(--danger)}} .principal:hover{{filter:brightness(1.08)}}
.liste{{display:flex;flex-direction:column;gap:8px}} .vide{{color:var(--doux)}}
details.demande{{background:var(--surface);border:1px solid var(--bord);border-radius:12px;padding:12px 16px}}
details.demande summary{{display:flex;gap:12px;align-items:center;cursor:pointer;list-style:none}} summary::-webkit-details-marker{{display:none}}
.quand{{color:var(--doux);font-size:13px;min-width:130px}} .act{{flex:1;font-weight:500}} .par{{color:var(--doux);font-weight:400}}
.etat{{font-size:12px;font-weight:600;padding:2px 10px;border-radius:999px;background:var(--bord);color:var(--texte)}}
.etat.r{{background:color-mix(in srgb,var(--succes) 20%,transparent);color:var(--succes)}} .etat.e{{background:color-mix(in srgb,var(--danger) 20%,transparent);color:var(--danger)}}
.etat.c{{color:var(--ambre)}} pre{{white-space:pre-wrap;max-height:320px;overflow:auto;background:var(--champ);padding:10px;border-radius:8px;margin:10px 0 0;font-size:12px}}
.pastille{{font-size:11px;background:var(--ambre);color:#0E1424;border-radius:999px;padding:0 7px;margin-left:4px}} .pastille:empty{{display:none}}
.pied{{color:var(--doux);font-size:12px;margin-top:28px}}
.carte.cles{{margin-bottom:16px}} table{{border-collapse:collapse;width:100%;font-size:14px}}
th{{text-align:left;color:var(--doux);font-weight:500;padding:6px 8px;border-bottom:1px solid var(--bord)}} td{{padding:6px 8px;border-bottom:1px solid var(--bord)}}
td code{{font-size:13px}} td button{{font:inherit;font-size:13px;background:none;border:1px solid var(--bord);color:var(--texte);border-radius:6px;padding:2px 10px;cursor:pointer;margin-right:6px}}
td a{{color:var(--ambre)}}
.grille.large{{grid-template-columns:1fr}} .carte.nuit pre{{margin:0}} .boutons{{display:flex;gap:10px}} .boutons form{{margin:0}}
.carte.nuit .par{{margin:0;color:var(--doux);font-size:13px}} .alerte{{margin:0 0 12px;padding:10px 14px;border-radius:10px;border:1px solid #b8860b;background:rgba(242,177,64,.12)}} code{{font-size:12px}}
@media (max-width:600px){{.barre,nav,main{{padding-left:16px;padding-right:16px}} .quand{{min-width:0}} .barre .qui span{{display:none}}}}
</style></head><body>
<div class="barre">{HIBOU_SVG}<h1>Administration</h1><div class="qui"><span>Connecté : </span><b>{html.escape(qui)}</b></div></div>
<nav role="tablist">{onglets}</nav>
<main>{sections}
<section data-id="demandes" class="volet" hidden><header><h2>Demandes</h2><p>Exécutées par l'hôte Proxmox, dans l'ordre ; le compte rendu s'ouvre d'un clic.</p></header>
<p id="hote" class="alerte" hidden></p><div id="h" class="liste"></div></section>
<p class="pied">Chaque demande est signée, vérifiée par l'hôte (liste fermée d'actions) et journalisée.</p></main>
<script>
const h = document.getElementById('h'), ouverts = new Set();
function montrer(id) {{
  document.querySelectorAll('.volet').forEach(s => s.hidden = s.dataset.id !== id);
  document.querySelectorAll('.onglet').forEach(b => b.setAttribute('aria-selected', b.dataset.cible === id));
  history.replaceState(null, '', '#' + id);
}}
document.querySelectorAll('.onglet').forEach(b => b.addEventListener('click', () => montrer(b.dataset.cible)));
montrer((location.hash || '#personnes').slice(1)); scrollTo(0, 0);
async function rafraichir() {{
  const r = await fetch('etat', {{headers: {{'X-Hibou-Admin': '1'}}}}); const l = await r.json();
  h.replaceChildren();
  let actives = 0;
  if (!l.length) {{ const p = document.createElement('p'); p.className = 'vide'; p.textContent = 'Aucune demande pour l’instant.'; h.append(p); }}
  for (const d of l) {{
    const det = document.createElement('details'); det.className = 'demande'; det.open = ouverts.has(d.id);
    det.addEventListener('toggle', () => det.open ? ouverts.add(d.id) : ouverts.delete(d.id));
    const s = document.createElement('summary'), sp = (c, t) => {{ const e = document.createElement('span'); e.className = c; e.textContent = t; s.append(e); return e; }};
    sp('quand', d.t ? new Date(d.t * 1000).toLocaleString('fr-FR', {{dateStyle: 'short', timeStyle: 'short'}}) : '—');
    const a = sp('act', d.action || '(demande illisible)');
    const par = Object.entries(d.params || {{}}).map(([k, v]) => k + '=' + v).join(' ');
    if (par) {{ const e = document.createElement('span'); e.className = 'par'; e.textContent = ' · ' + par; a.append(e); }}
    sp('quand', d.qui || '—');
    const st = d.statut || '—'; if (st === 'en attente' || st === 'en cours') actives++;
    sp('etat ' + (st === 'réussi' ? 'r' : (st === 'échec' || st === 'refusé') ? 'e' : 'c'), st);
    det.append(s);
    if (d.compte_rendu) {{ const p = document.createElement('pre'); p.textContent = d.compte_rendu; det.append(p); }}
    h.append(det);
  }}
  document.getElementById('nb').textContent = actives || '';
  // #82 : une demande « en attente » ne part que si l'hôte Proxmox passe la chercher ; sinon, on dit quoi faire.
  const ho = document.getElementById('hote');
  try {{
    const e = await (await fetch('hote', {{headers: {{'X-Hibou-Admin': '1'}}}})).json();
    const absent = !e.vu || e.maintenant - e.vu > 180;
    const attend = l.some(d => d.statut === 'en attente' && d.t && e.maintenant - d.t > 60);
    ho.hidden = !(absent && attend);
    ho.textContent = !e.vu
      ? "Les demandes restent en attente : aucun hôte Proxmox ne vient les chercher. Sur l'hôte Proxmox (une fois par hôte), lance : hibou admin-web activer"
      : "Les demandes restent en attente : l'hôte Proxmox n'est pas passé depuis " + Math.round((e.maintenant - e.vu) / 60) + " min (éteint, ou service hibou-admin arrêté). Sur l'hôte : hibou admin-web activer";
  }} catch (_) {{ ho.hidden = true; }}
}}
document.querySelectorAll('form').forEach(f => f.addEventListener('submit', async ev => {{
  ev.preventDefault(); const p = {{}};
  f.querySelectorAll('input,select,textarea').forEach(x => {{ if (x.value) p[x.name] = x.value; }});
  if (!confirm('Demander « ' + f.dataset.libelle + ' » ?')) return;
  const r = await fetch('demande', {{method: 'POST', headers: {{'Content-Type': 'application/json', 'X-Hibou-Admin': '1'}},
    body: JSON.stringify({{action: f.dataset.action, params: p}})}});
  const t = await r.json(); if (!r.ok) {{ alert('Refusé : ' + t.erreur); return; }}
  f.reset(); ouverts.add(t.id); montrer('demandes'); rafraichir();
}}));
async function lesCles() {{
  const r = await fetch('cles', {{headers: {{'X-Hibou-Admin': '1'}}}}); if (!r.ok) return;
  const tb = document.querySelector('#cles tbody'); tb.replaceChildren();
  const forge = 'https://forge.' + location.hostname.replace(/^accueil\\./, '');
  for (const c of await r.json()) {{
    const tr = document.createElement('tr'), td = t => {{ const e = document.createElement('td'); if (t !== undefined) e.textContent = t; tr.append(e); return e; }};
    td(c.nom); td(c.equipes);
    const k = document.createElement('code'); k.textContent = '••••' + c.fin; td().append(k);
    const act = td();
    const voir = async () => {{ const x = await fetch('cle?nom=' + encodeURIComponent(c.nom), {{headers: {{'X-Hibou-Admin': '1'}}}}); return (await x.json()).cle; }};
    const b1 = document.createElement('button'); b1.textContent = 'Afficher';
    b1.onclick = async () => {{ if (b1.textContent === 'Masquer') {{ k.textContent = '••••' + c.fin; b1.textContent = 'Afficher'; return; }} k.textContent = await voir(); b1.textContent = 'Masquer'; }};
    const b2 = document.createElement('button'); b2.textContent = 'Copier';
    b2.onclick = async () => {{ await navigator.clipboard.writeText(await voir()); b2.textContent = 'Copiée'; setTimeout(() => b2.textContent = 'Copier', 2000); }};
    act.append(b1, b2);
    if (c.equipes.startsWith('dev') || c.equipes.split(',').includes('dev')) {{ const a = document.createElement('a'); a.href = forge + '/' + c.nom + '/poste-opencode'; a.textContent = 'poste-opencode'; act.append(a); }}
    tb.append(tr);
  }}
}}
lesCles(); rafraichir(); setInterval(rafraichir, 5000);
</script></body></html>"""


_t = "/tmp/hibou-acces-essai.txt"
open(_t, "w").write("x\nClés d’API personnelles (en-tête) :\n  https://a   https://b\n  alice                doc,dev   " + "A1" * 20 + "\n\nautre\n")
ACCES, _a, OPENCODE, _o = _t, ACCES, "/nonexistent", OPENCODE
assert cles() == {"alice": ("doc,dev", "A1" * 20)}
ACCES, OPENCODE = _a, _o; os.remove(_t)
assert role_de("mettre-a-jour", {"role": "dev"}) == "dev" and role_de("diagnostic", {}) == "forge"
assert role_de("mettre-a-jour", {"role": "forge"}) == "forge"
assert sorted(a for _, _, _, l in SECTIONS for a in l) == sorted(actions.ACTIONS), "chaque action dans une section"


class R(http.server.BaseHTTPRequestHandler):
    def qui(self):
        return self.headers.get("X-Auth-Request-Preferred-Username") or self.headers.get("X-Auth-Request-User") or ""

    def envoyer(self, code, corps, type_="application/json"):
        b = corps.encode() if isinstance(corps, str) else json.dumps(corps, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{type_}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'")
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
        if p.endswith("/etat"):
            if self.headers.get("X-Hibou-Admin") != "1":
                return self.envoyer(403, {"erreur": "en-tête manquant"})
            return self.envoyer(200, historique())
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
