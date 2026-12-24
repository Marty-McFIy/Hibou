"""Hibou : clé personnelle du chat pour Office, LibreOffice et le navigateur (0.28.0, #79 et #80), service hibou-integrations.

GET /integrations/cle, avec l'en-tête Authorization de la personne : jeton de sa session, ajouté par Caddy (navigateur, Office), ou
identifiant et mot de passe de la forge (installateur, pour LibreOffice). Forgejo dit qui elle est. Un jeton d'accès de la forge est
refusé, même en guise de mot de passe : donné à un outil avec des droits limités, il ouvrirait tout le chat.
Réponse : sa clé d'Open WebUI, créée au premier appel. Le chat répond donc avec ses droits et garde la conversation chez elle.
Toutes les heures, la clé de toute personne sortie de l'organisation hibou est supprimée.
"""
import base64, http.server, json, os, re, secrets, sqlite3, subprocess, sys, threading, time, urllib.error, urllib.request

FORGE = os.environ.get("HIBOU_FORGE", "http://127.0.0.1:3000/api/v1")
WEBUI = os.environ.get("HIBOU_WEBUI_DB", "/var/lib/docker/volumes/hibou-forge_open-webui/_data/webui.db")
JETON = os.environ.get("JETON", "")   # administrateur, read:organization et read:user


def lire(chemin, autorisation):
    with urllib.request.urlopen(urllib.request.Request(FORGE + chemin, headers={"Authorization": autorisation}), timeout=20) as r:
        return json.load(r)


def compte(autorisation):
    """Compte selon Forgejo, None si l'identification est inconnue, {} si elle est connue mais trop limitée pour lire le compte."""
    try:
        return lire("/user", autorisation)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return None if e.code == 401 else {}
        raise


def courriel(autorisation):
    """Adresse de la personne, ou None. Admis : jeton de session (JWT signé par Forgejo) et mot de passe ; jamais un jeton d'accès."""
    genre, _, valeur = autorisation.partition(" ")
    if genre.lower() == "bearer" and valeur.count(".") == 2:
        return (compte(autorisation) or {}).get("email", "").lower() or None
    if genre.lower() != "basic":
        return None
    try:
        nom, _, secret = base64.b64decode(valeur, validate=True).decode().partition(":")
    except ValueError:
        return None
    # Forgejo accepte un jeton à la place du mot de passe ou de l'identifiant : le secret ne doit rien ouvrir seul, le nom doit être le sien.
    if not secret or not secret.isprintable() or not (u := compte(autorisation)):
        return None
    if nom.lower() not in (u["login"].lower(), u["email"].lower()):
        return None
    if secret.isascii() and compte(f"token {secret}") is not None:
        return None
    return u["email"].lower()


def membres():
    """Adresses de l'organisation hibou (équipes doc, dev, propriétaires)."""
    m, page = set(), 1
    while lot := lire(f"/orgs/hibou/members?limit=50&page={page}", f"token {JETON}"):
        m |= {u["email"].lower() for u in lot}
        page += 1
    return m


# shortcut: table api_key d'Open WebUI 0.13, écrite comme Users.update_user_api_key_by_id. À revérifier à chaque version d'Open WebUI.
def base():
    return sqlite3.connect(f"file:{WEBUI}?mode=rw", uri=True, timeout=30, isolation_level=None)


def cle(adresse):
    """Clé de la personne, créée si elle n'en a pas ; None si elle n'a jamais ouvert le chat."""
    b = base()
    try:
        b.execute("BEGIN IMMEDIATE")   # deux appels simultanés : une seule clé
        p = b.execute('SELECT id FROM "user" WHERE lower(email) = ?', (adresse,)).fetchone()
        if not p:
            return None
        k = b.execute("SELECT key FROM api_key WHERE user_id = ?", p).fetchone()
        if not k:
            k, t = ("sk-" + secrets.token_hex(16),), int(time.time())
            b.execute("INSERT INTO api_key (id, user_id, key, created_at, updated_at) VALUES (?, ?, ?, ?, ?)", (f"key_{p[0]}", p[0], k[0], t, t))
        b.execute("COMMIT")
        return k[0]
    finally:
        b.close()


def purger(adresses):
    """Supprime les clés des personnes absentes de la liste ; liste vide : rien (réponse douteuse de Forgejo).
    Le premier compte du chat est celui de l'installation : sa clé sert à la synchronisation de la documentation, elle reste."""
    if not adresses:
        return 0
    b = base()
    try:
        partis = [i for i, m in b.execute('SELECT u.id, u.email FROM "user" u JOIN api_key a ON a.user_id = u.id '
                                             'WHERE u.id != (SELECT id FROM "user" ORDER BY created_at LIMIT 1)') if (m or "").lower() not in adresses]
        b.executemany("DELETE FROM api_key WHERE user_id = ?", [(i,) for i in partis])
        return len(partis)
    finally:
        b.close()


def ronde():
    while True:
        try:
            if n := purger(membres()):
                print(f"{n} clé(s) supprimée(s) : personnes sorties de l'organisation.", flush=True)
        except (OSError, ValueError, KeyError, sqlite3.Error) as e:
            print(f"Ronde des clés remise à plus tard : {type(e).__name__}.", flush=True)
        time.sleep(3600)


def reponse(autorisation):
    """(code, corps) pour GET /integrations/cle."""
    if not autorisation:
        return 401, {"erreur": "Connecte-toi avec ton compte de la forge."}
    try:
        qui = courriel(autorisation)
        if not qui:
            return 401, {"erreur": "Identifiant ou mot de passe refusé par la forge."}
        if qui not in membres():
            return 403, {"erreur": "Ton compte n'est dans aucune équipe de Hibou. Demande à l'administrateur de t'ajouter."}
        k = cle(qui)
    except (OSError, ValueError, KeyError, sqlite3.Error) as e:
        print(f"Clé non remise : {type(e).__name__}.", flush=True)
        return 503, {"erreur": "La forge ou le chat ne répond pas. Réessaie dans une minute."}
    return (200, {"cle": k}) if k else (409, {"erreur": "Ouvre le chat une première fois avec ton compte, puis recommence."})


class R(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        code, corps = reponse(self.headers.get("Authorization")) if self.path == "/integrations/cle" else (404, {"erreur": "Adresse inconnue."})
        b = json.dumps(corps, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    threading.Thread(target=ronde, daemon=True).start()
    # Adresse de docker0 : joignable par Caddy (host.docker.internal), pas depuis le réseau.
    ip = sys.argv[1] if len(sys.argv) > 1 else re.search(r"inet ([0-9.]+)/", subprocess.run(["ip", "-4", "-o", "addr", "show", "docker0"], capture_output=True, text=True).stdout)[1]
    http.server.ThreadingHTTPServer((ip, 8095), R).serve_forever()
