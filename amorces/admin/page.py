"""Hibou : page d'administration (0.20.0, #62), service hibou-admin sur forge (docker0:8094, derrière Caddy).

Caddy ne laisse passer que les administrateurs (groupe hibou:owners, connexion unique) et ajoute X-Auth-Request-User.
Une demande valable (liste fermée d'actions.py) est signée avec la clé de la page (ssh-keygen -Y sign, espace « hibou-admin »)
et déposée dans la file. L'hôte Proxmox vient la chercher (connexion sortante de l'hôte, jamais l'inverse), vérifie la
signature avec la clé publique qu'il a retenue, revérifie la demande, l'exécute et rend son compte rendu, affiché ici.
Ligne de commande (root, appelée par l'hôte en SSH) : page.py prendre | page.py rendre <id> <statut> (compte rendu sur stdin).
"""
import html, http.server, json, os, re, subprocess, sys, time, uuid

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


def chemin(etat, i):
    return os.path.join(D, etat, f"{i}.json")


def deposer(qui, action, params):
    i = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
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


def prendre():
    """Plus ancienne demande en attente → stdout (JSON), retirée de la file (son mot de passe ne reste pas sur forge)."""
    for n in sorted(os.listdir(os.path.join(D, "file"))):
        p = os.path.join(D, "file", n)
        t = open(p).read()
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


def champ(nom, rx):
    types = {"mdp": "password", "csv": "textarea"}
    if nom == "role":
        return f'<select name="{nom}">' + "".join(f"<option>{x}</option>" for x in ("forge", "doc", "dev", "tout")) + "</select>"
    if nom == "equipes":
        return f'<select name="{nom}"><option>doc</option><option>dev</option><option value="doc,dev">doc et dev</option></select>'
    if types.get(nom) == "textarea":
        return f'<textarea name="{nom}" rows="4" placeholder="identifiant;courriel;doc|dev|doc,dev[;mot de passe]"></textarea>'
    return f'<input name="{nom}" type="{types.get(nom, "text")}" placeholder="{nom}">'


NOMS = {"id": "identifiant", "courriel": "courriel", "equipes": "équipes", "mdp": "mot de passe initial", "rang": "rang",
        "liste": "composants (séparés par des virgules)", "role": "serveur", "message": "message", "csv": "fichier CSV"}


def page(qui):
    formes = []
    for a, (lib, ob, fac) in actions.ACTIONS.items():
        ch = "".join(f"<label>{NOMS.get(k, k)}{'' if k in ob else ' (facultatif)'} {champ(k, rx)}</label>" for k, rx in {**ob, **fac}.items())
        formes.append(f'<form data-action="{a}"><h3>{html.escape(lib)}</h3>{ch}<button>Demander</button></form>')
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>Hibou · Administration</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{{font-family:Inter,system-ui,sans-serif;background:#0E1424;color:#E8E2D4;margin:0;padding:24px 32px}}
h1{{font-family:Georgia,serif;font-weight:600}} h3{{margin:0 0 8px;font-size:15px;color:#F5B942}}
.grille{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px}}
form{{background:#18203A;border:1px solid #2A3352;border-radius:10px;padding:14px}} label{{display:block;font-size:13px;margin:6px 0;color:#8A93A6}}
input,select,textarea{{width:100%;box-sizing:border-box;background:#0E1424;color:#E8E2D4;border:1px solid #2A3352;border-radius:6px;padding:6px}}
button{{margin-top:8px;background:#F5B942;color:#0E1424;border:0;border-radius:6px;padding:7px 12px;font-weight:600;cursor:pointer}}
table{{width:100%;border-collapse:collapse;margin-top:12px;font-size:13px}} td,th{{border-bottom:1px solid #2A3352;padding:6px;text-align:left;vertical-align:top}}
pre{{white-space:pre-wrap;max-height:240px;overflow:auto;background:#0B1020;padding:8px;border-radius:6px;margin:4px 0}}
.r{{color:#5CC8B8}} .e{{color:#F0876B}}</style></head><body>
<h1>Hibou · Administration</h1><p>Connecté : <strong>{html.escape(qui)}</strong>. Chaque demande est signée, exécutée par l'hôte Proxmox
(liste fermée d'actions), journalisée ; son compte rendu s'affiche ci-dessous.</p>
<div class="grille">{''.join(formes)}</div>
<h2>Demandes</h2><table id="h"><tr><th>Quand</th><th>Qui</th><th>Action</th><th>État</th><th>Compte rendu</th></tr></table>
<script>
const h = document.getElementById('h');
async function rafraichir() {{
  const r = await fetch('etat', {{headers: {{'X-Hibou-Admin': '1'}}}}); const l = await r.json();
  h.querySelectorAll('tr:not(:first-child)').forEach(x => x.remove());
  for (const d of l) {{
    const tr = h.insertRow(); const c = s => {{ const td = tr.insertCell(); td.textContent = s; return td; }};
    c(d.t ? new Date(d.t * 1000).toLocaleString('fr-FR') : '—'); c(d.qui || '—');
    c((d.action || '(demande illisible)') + ' ' + Object.entries(d.params || {{}}).map(([k, v]) => k + '=' + v).join(' '));
    const e = c(d.statut); e.className = d.statut === 'réussi' ? 'r' : (d.statut === 'échec' || d.statut === 'refusé') ? 'e' : '';
    const td = tr.insertCell(); if (d.compte_rendu) {{ const p = document.createElement('pre'); p.textContent = d.compte_rendu; td.appendChild(p); }}
  }}
}}
document.querySelectorAll('form').forEach(f => f.addEventListener('submit', async ev => {{
  ev.preventDefault(); const p = {{}};
  f.querySelectorAll('input,select,textarea').forEach(x => {{ if (x.value) p[x.name] = x.value; }});
  if (!confirm('Demander « ' + f.querySelector('h3').textContent + ' » ?')) return;
  const r = await fetch('demande', {{method: 'POST', headers: {{'Content-Type': 'application/json', 'X-Hibou-Admin': '1'}},
    body: JSON.stringify({{action: f.dataset.action, params: p}})}});
  const t = await r.json(); if (!r.ok) alert('Refusé : ' + t.erreur); else f.reset(); rafraichir();
}}));
rafraichir(); setInterval(rafraichir, 5000);
</script></body></html>"""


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
        sys.exit(prendre())
    if sys.argv[1:2] == ["rendre"]:
        sys.exit(rendre(sys.argv[2], sys.argv[3]))
    ip = subprocess.run(["ip", "-4", "-o", "addr", "show", "docker0"], capture_output=True, text=True).stdout
    m = re.search(r"inet ([0-9.]+)/", ip)
    http.server.ThreadingHTTPServer((m.group(1) if m else "127.0.0.1", 8094), R).serve_forever()
