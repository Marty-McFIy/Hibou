# Hibou : maintenance annoncée (0.15.0, N64). Lancé dans le conteneur Open WebUI par « hibou maintenance ».
# Pose, retire ou lit la bannière « hibou-maintenance » du chat, sans toucher aux autres bannières posées par un administrateur.
# Passe par l'API d'Open WebUI (les pages ouvertes la reçoivent tout de suite) avec un jeton court signé de la clé du conteneur,
# au nom du premier administrateur. Aucun mot de passe demandé, rien d'écrit hors de la configuration des bannières.
#   python3 - annoncer "message"   |   python3 - retirer   |   python3 - etat
import datetime, json, os, sqlite3, sys, time, urllib.request, uuid

ID = "hibou-maintenance"
API = "http://127.0.0.1:8080/api/v1/configs/banners"


def cle():
    k = os.environ.get("WEBUI_SECRET_KEY", "")
    for c in ("/app/backend/data/.webui_secret_key", "/app/backend/.webui_secret_key"):
        if not k and os.path.exists(c):
            k = open(c).read().strip()
    if not k:
        sys.exit("Clé d'Open WebUI introuvable : bannière non posée.")
    return k


def jeton():
    import jwt
    b = sqlite3.connect("file:/app/backend/data/webui.db?mode=ro", uri=True, timeout=30)
    # Compte utilisable : « archived_at » vide (Open WebUI 0.14), « active » avant (annonce posée juste avant la mise à jour).
    archives = any(c[1] == "archived_at" for c in b.execute("PRAGMA table_info(user)"))
    r = b.execute("SELECT u.id, a.session_stamp FROM user u JOIN auth a ON a.id = u.id WHERE u.role = 'admin' AND "
                  + ("u.archived_at IS NULL" if archives else "a.active") + " ORDER BY u.created_at LIMIT 1").fetchone()
    if not r:
        sys.exit("Aucun administrateur dans le chat : bannière non posée.")
    maintenant = datetime.datetime.now(datetime.timezone.utc)
    # automation : un jeton de session doit désormais correspondre à une connexion ouverte.
    # session_stamp : Open WebUI refuse un jeton qui ne porte pas celui du compte (révocation à chaque changement de mot de passe).
    return jwt.encode({"id": r[0], "typ": "automation", "session_stamp": r[1], "jti": str(uuid.uuid4()), "iat": maintenant,
                       "exp": maintenant + datetime.timedelta(minutes=5)}, cle(), algorithm="HS256")


def appel(methode, corps=None):
    for essai in range(30):   # forge vient peut-être de redémarrer : le chat met un moment à répondre
        try:
            q = urllib.request.Request(API, method=methode, data=json.dumps(corps).encode() if corps is not None else None,
                                       headers={"Authorization": f"Bearer {jeton()}", "Content-Type": "application/json"})
            with urllib.request.urlopen(q, timeout=20) as r:
                return json.loads(r.read() or b"[]") or []
        except urllib.error.HTTPError:
            raise
        except OSError:
            if essai == 29:
                raise
            time.sleep(4)


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "etat"
    toutes = appel("GET")
    autres = [b for b in toutes if b.get("id") != ID]
    actuelle = next((b for b in toutes if b.get("id") == ID), None)
    if action == "etat":
        print(f"ANNONCE {actuelle['content']}" if actuelle else "AUCUNE")
    elif action == "annoncer":
        texte = " ".join(sys.argv[2:]).strip()
        if not texte:
            sys.exit("Message d'annonce vide.")
        # warning : bandeau ambré ; refermable, mais revient à chaque nouvelle annonce (horodatage changé).
        appel("POST", {"banners": autres + [{"id": ID, "type": "warning", "title": "Maintenance", "content": texte,
                                             "dismissible": True, "timestamp": int(time.time())}]})
        print("POSEE")
    elif action == "retirer":
        if actuelle:
            appel("POST", {"banners": autres})
        print("RETIREE" if actuelle else "AUCUNE")
    else:
        sys.exit(f"Action inconnue : {action}.")


if __name__ == "__main__":
    main()
