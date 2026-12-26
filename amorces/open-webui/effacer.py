# Hibou : données d'une personne et durée de conservation dans le chat (N593). Lancé dans le conteneur Open WebUI.
#   python3 - compter <courriel>        ce qui serait effacé ou transmis, rien n'est touché
#   python3 - effacer <courriel>        efface définitivement (« hibou comptes effacer », sur l'hôte)
#   python3 - conserver <mois> [--compter]   conversations sans activité depuis tant de mois
# La suppression d'un compte par Open WebUI laisse ses fichiers, mémoires, notes, évaluations… : ils sont retirés ici, disque et
# vecteurs compris. Ce que la personne a partagé reste à l'équipe, au nom de l'administrateur.
import asyncio, datetime, json, os, re, shutil, sqlite3, sys

BASE = "/app/backend/data/webui.db"
VECTEURS = "/app/backend/data/vector_db"
# Propre à la personne : effacé.
PERSONNEL = ("api_key", "auth_session", "automation", "calendar_event_attendee", "channel_member", "chat_file", "chat_message",
             "chat_view_state", "chatidtag", "comment", "comment_reaction", "document", "feedback", "folder_view_state",
             "group_member", "memory", "message", "message_reaction", "notification", "oauth_session", "pinned_note",
             "resource_pin", "resource_tag", "shared_chat", "tag", "team_member")
# Transmis à l'administrateur s'il est partagé (droits donnés, ou rangé dans un dossier partagé), effacé sinon.
PARTAGEABLE = ("folder", "knowledge", "prompt", "skill", "tool", "model", "note", "calendar", "artifact", "canvas", "task")
# Commun par nature : transmis à l'administrateur.
COMMUN = ("app", "channel", "channel_file", "channel_webhook", "function", "group", "team", "knowledge_directory", "knowledge_file",
          "calendar_event", "prompt_history", "skill_history", "tool_history", "model_history", "function_history",
          "artifact_history", "task_history")
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def colonnes(b, table):
    return {l[1] for l in b.execute(f'PRAGMA table_info("{table}")')}


def tables(b):
    """Tables qui portent un user_id."""
    noms = [n for (n,) in b.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    return [n for n in noms if "user_id" in colonnes(b, n)]


def partages(b, table, uid):
    """Identifiants des éléments de la personne que d'autres utilisent : droits donnés, ou dossier (parents compris) partagé."""
    donnes = {(t, r) for t, r in b.execute("SELECT resource_type, resource_id FROM access_grant "
                                           "WHERE NOT (principal_type = 'user' AND principal_id = ?)", (uid,))}
    parents = dict(b.execute("SELECT id, parent_id FROM folder"))

    def dossier_partage(d):
        vus = set()
        while d and d not in vus:
            if ("folder", d) in donnes:
                return True
            vus.add(d)
            d = parents.get(d)
        return False
    avec_dossier = "folder_id" in colonnes(b, table)
    lignes = b.execute(f'SELECT id, {"folder_id" if avec_dossier else "NULL"} FROM "{table}" WHERE user_id = ?', (uid,)).fetchall()
    return {i for i, d in lignes if (table, i) in donnes or dossier_partage(i if table == "folder" else d)}


def fichiers_transmis(b, uid):
    """Fichiers de la personne dont une base ou un dossier gardé, ou une autre personne, se sert."""
    gardees = partages(b, "knowledge", uid)
    siens = {i for (i,) in b.execute("SELECT id FROM file WHERE user_id = ?", (uid,))}
    r = {f for f, k, u in b.execute("SELECT kf.file_id, k.id, k.user_id FROM knowledge_file kf JOIN knowledge k ON k.id = kf.knowledge_id")
         if u != uid or k in gardees}
    r |= {f for (f,) in b.execute("SELECT cf.file_id FROM chat_file cf JOIN chat c ON c.id = cf.chat_id WHERE c.user_id != ?", (uid,))}
    r |= {f for (f,) in b.execute("SELECT resource_id FROM access_grant WHERE resource_type = 'file' "
                                  "AND NOT (principal_type = 'user' AND principal_id = ?)", (uid,))}
    for t in ("folder", "model", "note", "canvas", "artifact"):   # joints directement (dossier du chat, connaissances d'un modèle…)
        if colonnes(b, t):
            gardes = partages(b, t, uid)
            q = b.execute(f'SELECT id, user_id, * FROM "{t}"')
            r |= {f for i, u, *l in q if u != uid or i in gardes for v in l if isinstance(v, str) for f in UUID.findall(v)}
    return siens & r


def nettoyer(b, uid, admin):
    """Ce que la suppression du compte par Open WebUI laisse dans la base. Rend les tables où la personne figure encore."""
    presentes = tables(b)
    for t in PARTAGEABLE:
        if t not in presentes:
            continue
        gardes = partages(b, t, uid)
        b.executemany(f'UPDATE "{t}" SET user_id = ? WHERE id = ?', [(admin, i) for i in gardes])
        for (i,) in b.execute(f'SELECT id FROM "{t}" WHERE user_id = ?', (uid,)).fetchall():
            for h, col in ((f"{t}_history", f"{t}_id"), ("calendar_event", "calendar_id")):
                if col in colonnes(b, h) and (h != "calendar_event" or t == "calendar"):
                    b.execute(f'DELETE FROM "{h}" WHERE {col} = ?', (i,))
            b.execute("DELETE FROM access_grant WHERE resource_type = ? AND resource_id = ?", (t, i))
            b.execute(f'DELETE FROM "{t}" WHERE id = ?', (i,))
    if "automation_run" in {n for (n,) in b.execute("SELECT name FROM sqlite_master")}:
        b.execute("DELETE FROM automation_run WHERE automation_id IN (SELECT id FROM automation WHERE user_id = ?)", (uid,))
    if "notification" in presentes:
        b.execute("DELETE FROM notification WHERE actor_type = 'user' AND actor_id = ?", (uid,))
    for t in PERSONNEL:
        if t in presentes:
            b.execute(f'DELETE FROM "{t}" WHERE user_id = ?', (uid,))
    for t in COMMUN + ("file",):   # il ne reste ici que les fichiers transmis
        if t in presentes:
            b.execute(f'UPDATE "{t}" SET user_id = ? WHERE user_id = ?', (admin, uid))
    b.commit()
    return [f"{t} ({n})" for t in presentes if (n := b.execute(f'SELECT count(*) FROM "{t}" WHERE user_id = ?', (uid,)).fetchone()[0])]


def fichiers_inutiles(b, chats):
    """Fichiers joints à ces conversations et cités nulle part ailleurs (autre conversation, base, dossier, note…)."""
    chats, joints, ailleurs = set(chats), set(), set()
    tous = {i for (i,) in b.execute("SELECT id FROM file")}
    for c, f in b.execute("SELECT chat_id, file_id FROM chat_file"):
        (joints if c in chats else ailleurs).add(f)
    for table, cle in (("chat", "id"), ("chat_message", "chat_id")):
        for l in b.execute(f'SELECT {cle} AS c, * FROM "{table}"'):
            cites = {u for v in l if isinstance(v, str) for u in UUID.findall(v)} & tous
            (joints if l[0] in chats else ailleurs).update(cites)
    for table in ("knowledge_file", "folder", "note", "model", "automation", "message", "channel_file", "artifact", "canvas", "task"):
        for l in b.execute(f'SELECT * FROM "{table}"') if colonnes(b, table) else ():
            ailleurs.update({u for v in l if isinstance(v, str) for u in UUID.findall(v)} & tous)
    return joints - ailleurs


def anciennes(b, limite):
    """Conversations sans activité depuis la limite. Une conversation interne suit sa conversation d'origine."""
    vivantes = {i for (i,) in b.execute("SELECT id FROM chat WHERE updated_at >= ?", (limite,))}
    r = []
    for i, u, meta in b.execute("SELECT id, user_id, meta FROM chat WHERE updated_at < ?", (limite,)):
        try:
            parent = (json.loads(meta or "{}") or {}).get("parent_chat_id")
        except (ValueError, AttributeError):
            parent = None
        if parent not in vivantes:
            r.append((i, u))
    return r


def limite_mois(mois, maintenant=None):
    d = maintenant or datetime.datetime.now()
    n = d.year * 12 + d.month - 1 - mois
    return int(d.replace(year=n // 12, month=n % 12 + 1, day=min(d.day, 28)).timestamp())


# ─── Dans le conteneur ───────────────────────────────────────────────────────
def ouvrir():
    b = sqlite3.connect(BASE, timeout=120)
    b.execute("PRAGMA secure_delete = ON")   # le contenu effacé est remplacé par des zéros dans le fichier
    return b


def reussi(ok, quoi):
    if not ok:
        sys.exit(f"Open WebUI n'a pas supprimé {quoi} : relance la commande, elle reprend où elle s'est arrêtée.")


class Chat:
    """Le code d'Open WebUI lui-même. Son API refuserait selon les réglages du site (accès des administrateurs aux conversations)."""

    def __init__(self):
        for c in ("/app/backend/data/.webui_secret_key", "/app/backend/.webui_secret_key"):
            if not os.environ.get("WEBUI_SECRET_KEY") and os.path.exists(c):
                os.environ["WEBUI_SECRET_KEY"] = open(c).read().strip()
        os.chdir("/app/backend")
        sys.path.insert(0, "/app/backend")
        from open_webui.models.auths import Auths
        from open_webui.models.chats import Chats
        from open_webui.models.files import Files
        from open_webui.models.knowledge import Knowledges
        from open_webui.retrieval.vector.factory import VECTOR_DB_CLIENT
        from open_webui.storage.provider import Storage
        self.auths, self.chats, self.files, self.bases, self.vecteurs, self.disque = Auths, Chats, Files, Knowledges, VECTOR_DB_CLIENT, Storage

    def collection(self, nom):
        """Collection de vecteurs, avec son dossier d'index que Chroma laisse sur le disque."""
        if not self.vecteurs.has_collection(nom):
            return
        v = sqlite3.connect(f"file:{VECTEURS}/chroma.sqlite3?mode=ro", uri=True, timeout=120)
        index = [i for (i,) in v.execute("SELECT s.id FROM segments s JOIN collections c ON c.id = s.collection WHERE c.name = ?", (nom,))]
        v.close()
        self.vecteurs.delete_collection(nom)
        for i in index:
            if UUID.fullmatch(i):
                shutil.rmtree(f"{VECTEURS}/{i}", ignore_errors=True)

    async def fichier(self, b, i):
        for (base,) in b.execute("SELECT knowledge_id FROM knowledge_file WHERE file_id = ?", (i,)).fetchall():
            if self.vecteurs.has_collection(base):
                self.vecteurs.delete(collection_name=base, filter={"file_id": i})
        b.execute("DELETE FROM knowledge_file WHERE file_id = ?", (i,))
        b.commit()
        self.collection(f"file-{i}")
        # Le disque d'abord : la ligne de la base est ce qui permet de reprendre.
        self.disque.delete_file(b.execute("SELECT path FROM file WHERE id = ?", (i,)).fetchone()[0] or i)
        reussi(await self.files.delete_file_by_id(i), f"le fichier {i}")


def tasser(b):
    """Dernières traces du contenu effacé : journal de la base et pages de la base de vecteurs."""
    b.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    try:
        v = sqlite3.connect(f"{VECTEURS}/chroma.sqlite3", timeout=120)
        v.execute("VACUUM")
        v.close()
    except sqlite3.Error as e:
        print(f"NOTE base de vecteurs occupée ({e}) : ses pages libres garderont des traces jusqu'à leur réécriture")


def personne(b, courriel):
    r = b.execute("SELECT id FROM user WHERE lower(email) = lower(?)", (courriel,)).fetchall()
    if len(r) > 1:
        sys.exit(f"Plusieurs comptes de chat ont l'adresse {courriel} : rien n'est effacé.")
    return r[0][0] if r else None


def compter(b, uid):
    n = lambda t: b.execute(f'SELECT count(*) FROM "{t}" WHERE user_id = ?', (uid,)).fetchone()[0] if colonnes(b, t) else 0
    garde = {t: len(partages(b, t, uid)) for t in PARTAGEABLE if colonnes(b, t)}
    f = len(fichiers_transmis(b, uid))
    print(f"CHAT {n('chat')} conversation(s), {n('file') - f} fichier(s), {n('memory')} mémoire(s), {n('note') - garde['note']} note(s), "
          f"{n('feedback')} évaluation(s), {n('automation')} automatisation(s)")
    print(f"PARTAGE {sum(garde.values())} élément(s) partagé(s) (bases, prompts, dossiers…), {f} fichier(s)")


async def effacer(b, uid):
    admin = b.execute("SELECT id FROM user WHERE role = 'admin' ORDER BY created_at LIMIT 1").fetchone()
    if not admin or uid == admin[0]:
        sys.exit("C'est le premier administrateur du chat, ou il n'y en a pas : rien n'est effacé.")
    o, transmis, gardees = Chat(), fichiers_transmis(b, uid), partages(b, "knowledge", uid)
    for (i,) in b.execute("SELECT id FROM file WHERE user_id = ?", (uid,)).fetchall():
        if i not in transmis:
            await o.fichier(b, i)
    for (i,) in b.execute("SELECT id FROM knowledge WHERE user_id = ?", (uid,)).fetchall():
        if i not in gardees:
            o.collection(i)
            reussi(await o.bases.delete_knowledge_by_id(i), f"la base {i}")
    o.collection(f"user-memory-{uid}")
    # Le compte en dernier : tant qu'il existe, une commande interrompue se relance. Second passage : ce qui s'est écrit entre-temps.
    nettoyer(b, uid, admin[0])
    reussi(await o.auths.delete_auth_by_id(uid), "le compte")
    restes = nettoyer(b, uid, admin[0])
    tasser(b)
    if restes:
        sys.exit("Compte effacé, mais il figure encore dans : " + ", ".join(restes) + ". Signale-le : cette version du chat a une table de plus.")
    print("EFFACE")


async def conserver(b, mois, sec):
    limite = limite_mois(mois)
    chats = anciennes(b, limite)
    if sec:
        return print(f"CONCERNE {len(chats)} {len({u for _, u in chats})}")
    fichiers = fichiers_inutiles(b, [i for i, _ in chats]) if chats else set()
    if chats:
        o = Chat()
        for i in fichiers:   # avant les conversations : après un arrêt, elles permettent de les retrouver
            await o.fichier(b, i)
        for i, _ in chats:
            reussi(await o.chats.delete_chat_by_id(i), f"la conversation {i}")
    b.execute("DELETE FROM chat_file WHERE chat_id NOT IN (SELECT id FROM chat)")
    # Une réponse notée garde une copie de la conversation : la note reste, la copie part.
    b.execute("UPDATE feedback SET snapshot = NULL WHERE snapshot IS NOT NULL AND updated_at < ?", (limite,))
    b.commit()
    if chats:
        tasser(b)
    print(f"Conservation : {len(chats)} conversation(s) sans activité depuis {mois} mois effacée(s), {len(fichiers)} fichier(s) joint(s).")


def main():
    action, valeur = sys.argv[1], sys.argv[2]
    b = ouvrir()
    if action == "conserver":
        if not re.fullmatch(r"[1-9][0-9]{0,2}", valeur):
            sys.exit("Durée de conservation : un nombre de mois, de 1 à 999.")
        return asyncio.run(conserver(b, int(valeur), "--compter" in sys.argv))
    uid = personne(b, valeur)
    if not uid:
        print("AUCUN")
    elif action == "effacer":
        asyncio.run(effacer(b, uid))
    else:
        compter(b, uid)


if __name__ == "__main__":
    main()
