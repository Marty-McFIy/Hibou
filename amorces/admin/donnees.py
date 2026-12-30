# Hibou : remettre ses données à une personne (N838). Lecture seule partout.
#   python3 - chat <courriel>            dans le conteneur du chat : archive ZIP sur la sortie standard
#   python3 - compte <identifiant>               sur forge : identifiant exact et adresse, d'après Forgejo
#   python3 - ajouter <archive> <identifiant>    sur forge : Hibou · Code, forge et journal, ajoutés à l'archive
# Une page lisible par conversation, et les mêmes données en JSON pour les reprendre ailleurs. Jamais de mot de passe, de jeton ni
# de réglage qui en contient. Ce qui appartient à l'équipe (bases partagées, dépôts) n'y est pas : LISEZ-MOI le dit.
import datetime, io, json, os, re, sqlite3, sys, unicodedata, zipfile

BASE = os.environ.get("HIBOU_CHAT_DB", "/app/backend/data/webui.db")
FORGEJO = os.environ.get("HIBOU_FORGEJO_DB", "/srv/forgejo/data/gitea/gitea.db")
OPENCODE = os.environ.get("HIBOU_OPENCODE", "/srv/opencode")
AUDIT = os.environ.get("HIBOU_AUDIT", "/srv/hibou/audit")
# Tables de secrets, puis colonnes de secrets ou d'état technique dans les autres.
SANS = {"api_key", "auth_session", "oauth_session", "channel_webhook"}
COLONNES_SANS = {"valves", "token", "api_key", "key", "settings", "oauth", "scim", "path", "hash", "profile_image_url", "profile_banner_image_url"}
LISEZ = """# Tes données dans Hibou

Archive faite le {date} pour {qui}.

{contenu}

Les dossiers contiennent des pages à lire. Les fichiers `.json` contiennent les mêmes données, complètes, pour les reprendre dans un autre outil.

## Ce qui n’y est pas

- Tes mots de passe, clés et jetons.
- Les bases, dossiers et pages partagés par d’autres personnes.
- Tes dépôts : clone-les depuis la forge.
- Les copies de sauvegarde, effacées au fil de leur rotation.
"""


def jour(t):
    """Secondes, millisecondes ou nanosecondes, selon la table → « 2026-12-26 14:05 »."""
    try:
        t = float(t)
        while t > 1e11:
            t /= 1000
        return datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def nom_fichier(t, vus, defaut="sans titre"):
    """Nom sûr et unique dans l'archive : ni dossier, ni caractère refusé par Windows. Fonction pure (vus est complété)."""
    t = unicodedata.normalize("NFC", str(t or ""))
    t = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*]+', " ", t)
    t = re.sub(r"\s+", " ", t).strip(" .")[:80].strip(" .") or defaut
    base, ext = os.path.splitext(t) if re.search(r"\.\w{1,5}$", t) else (t, "")
    n, r = 1, t
    while r.lower() in vus:
        n += 1
        r = f"{base} ({n}){ext}"
    vus.add(r.lower())
    return r


def objet(v):
    """Valeur d'une colonne : le JSON rangé en texte redevient du JSON."""
    if isinstance(v, bytes):
        return None
    if isinstance(v, str) and v[:1] in ('[', '{', '"'):
        try:
            return json.loads(v)
        except ValueError:
            pass
    return v


def texte(contenu):
    """Texte d'un message : chaîne, ou liste de morceaux."""
    contenu = objet(contenu)
    if isinstance(contenu, list):
        return "\n\n".join(str(m.get("text") or m.get("content") or "") for m in contenu if isinstance(m, dict)).strip()
    return str(contenu or "").strip()


def lignes(b, sql, *valeurs):
    """Lignes en dictionnaires, sans les colonnes de secrets."""
    c = b.execute(sql, valeurs)
    noms = [d[0] for d in c.description]
    return [{n: objet(v) for n, v in zip(noms, l) if n not in COLONNES_SANS} for l in c]


def conversation(titre, date, messages):
    """Page Markdown d'une conversation. messages : [(qui, date, texte)]. Fonction pure."""
    p = [f"# {titre}", "", date, ""]
    for qui, d, t in messages:
        if t:
            p += [f"## {qui}" + (f", {d}" if d else ""), "", t, ""]
    return "\n".join(p)


def ouvrir(f):
    return sqlite3.connect(f"file:{f}?mode=ro", uri=True, timeout=60)


# --- chat --------------------------------------------------------------------
def chat(b, courriel, sortie, disque=None):
    """Tout ce que le chat garde de la personne. disque(chemin) → octets d'un fichier joint. Rend les nombres, ou None sans compte."""
    r = b.execute("SELECT id, name FROM user WHERE lower(email) = lower(?)", (courriel,)).fetchall()
    if len(r) != 1:
        return None
    uid = r[0][0]
    tables = [n for (n,) in b.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    brut = {"user": lignes(b, "SELECT * FROM user WHERE id = ?", uid)}
    for t in tables:
        if t not in SANS and "user_id" in {l[1] for l in b.execute(f'PRAGMA table_info("{t}")')}:
            l = lignes(b, f'SELECT * FROM "{t}" WHERE user_id = ?', uid)
            if l:
                brut[t] = l
    # Les réponses de Hibou portent parfois un autre user_id : tous les messages des conversations de la personne.
    brut["chat_message"] = lignes(b, "SELECT * FROM chat_message WHERE chat_id IN (SELECT id FROM chat WHERE user_id = ?) ORDER BY created_at", uid)
    par_chat = {}
    for m in brut["chat_message"]:
        par_chat.setdefault(m["chat_id"], []).append(m)
    vus = set()
    for c in brut.get("chat", []):
        ms = [("Toi" if m.get("role") == "user" else "Hibou", jour(m.get("created_at")), texte(m.get("content"))) for m in par_chat.get(c["id"], [])]
        d = jour(c.get("created_at"))
        sortie.writestr("conversations/" + nom_fichier(f"{d[:10]} {c.get('title') or ''}", vus) + ".md", conversation(c.get("title") or "Sans titre", d, ms))
    if brut.get("memory"):
        sortie.writestr("souvenirs.md", "# Tes souvenirs\n\n" + "\n".join(f"- {m.get('content')} ({jour(m.get('created_at'))[:10]})" for m in brut["memory"]) + "\n")
    vus = set()
    for n in brut.get("note", []):
        corps = ((n.get("data") or {}).get("content") or {}) if isinstance(n.get("data"), dict) else {}
        sortie.writestr("notes/" + nom_fichier(n.get("title"), vus) + ".md", f"# {n.get('title') or 'Sans titre'}\n\n" + str((corps.get("md") if isinstance(corps, dict) else corps) or "") + "\n")
    vus, perdus = set(), 0
    for i, nom, chemin in b.execute("SELECT id, filename, path FROM file WHERE user_id = ?", (uid,)).fetchall():
        try:
            sortie.writestr("fichiers/" + nom_fichier(nom, vus, i), disque(chemin))
        except Exception:   # noqa: BLE001  fichier disparu du disque : l'archive se fait sans lui, et le dit
            perdus += 1
    sortie.writestr("chat.json", json.dumps(brut, ensure_ascii=False, indent=1))
    n = lambda t: len(brut.get(t, []))
    # Le journal nomme les lignes du chat par le nom affiché : utilisable seulement s'il n'est qu'à cette personne.
    affiche = r[0][1] or brut["user"][0]["email"]
    seul = b.execute("SELECT count(*) FROM user WHERE coalesce(nullif(name, ''), email) = ?", (affiche,)).fetchone()[0] == 1
    return {"nom_journal": affiche if seul else None, "Conversations": n("chat"), "Fichiers": n("file") - perdus, "Fichiers absents du disque": perdus, "Souvenirs": n("memory"), "Notes": n("note")}


# --- forge -------------------------------------------------------------------
def code(nom, sortie):
    """Conversations de Hibou · Code, dans la base d'OpenCode : leur nombre, ou « illisibles »."""
    f = os.path.join(OPENCODE, nom, "share", "opencode", "opencode.db")
    if not os.path.exists(f):
        return 0
    b = ouvrir(f)
    try:
        # OpenCode 2 recopie tout dans ses propres tables et laisse les anciennes, figées : les siennes d'abord.
        if b.execute("SELECT 1 FROM sqlite_master WHERE name = 'session_v2'").fetchone():
            sessions = lignes(b, "SELECT * FROM session_v2 ORDER BY time_created")
            messages = lignes(b, "SELECT * FROM session_message WHERE type IN ('user', 'assistant') ORDER BY session_id, seq")
            parties = lignes(b, "SELECT * FROM session_part ORDER BY message_id, ordinal")
        else:
            sessions = lignes(b, "SELECT * FROM session ORDER BY time_created")
            messages = lignes(b, "SELECT * FROM message ORDER BY time_created")
            parties = lignes(b, "SELECT * FROM part ORDER BY time_created")
    except sqlite3.Error:   # base d'une autre version d'OpenCode : le dire, ne pas faire croire qu'il n'y a rien
        return "présentes mais illisibles, demande-les à l’administrateur"
    finally:
        b.close()
    morceaux, par_session, vus = {}, {}, set()
    for p in parties:
        if isinstance(p["data"], dict) and p["data"].get("type") == "text" and not p["data"].get("synthetic"):
            morceaux.setdefault(p["message_id"], []).append(p["data"].get("text") or "")
    for m in messages:
        par_session.setdefault(m["session_id"], []).append(m)
        d = m["data"] or {}
        # OpenCode 2 : question dans « text », réponse reprise de la version 1 dans « content », réponse neuve dans les parties.
        morceaux.setdefault(m["id"], []).extend(x for x in [d.get("text"), *(p.get("text") for p in d.get("content") or [] if p.get("type") == "text")] if x)
    for s in sessions:
        ms = [("Toi" if (m.get("type") or (m["data"] or {}).get("role")) == "user" else "Hibou · Code", jour(m["time_created"]), "\n\n".join(morceaux.get(m["id"], [])).strip())
              for m in par_session.get(s["id"], [])]
        d = jour(s["time_created"])
        sortie.writestr("hibou-code/" + nom_fichier(f"{d[:10]} {s.get('title') or ''}", vus) + ".md", conversation(s.get("title") or "Sans titre", d, ms))
    sortie.writestr("hibou-code.json", json.dumps({"session": sessions, "message": messages, "part": parties}, ensure_ascii=False, indent=1))
    return len(sessions)


def forge(nom, sortie):
    """Profil, tickets, pull requests et commentaires écrits par la personne."""
    b = ouvrir(FORGEJO)
    try:
        qui = b.execute("SELECT id FROM user WHERE lower_name = lower(?) AND type = 0", (nom,)).fetchone()
        if not qui:
            return 0, 0
        depot = "(SELECT owner_name || '/' || name FROM repository r WHERE r.id = i.repo_id)"
        profil = lignes(b, "SELECT name, full_name, email, location, website, description, created_unix, last_login_unix FROM user WHERE id = ?", qui[0])
        tickets = lignes(b, f"SELECT {depot} AS depot, i.\"index\" AS numero, i.is_pull, i.is_closed, i.name AS titre, i.content AS texte, i.created_unix "
                            "FROM issue i WHERE i.poster_id = ? ORDER BY i.created_unix", qui[0])
        comm = lignes(b, f"SELECT {depot} AS depot, i.\"index\" AS numero, i.name AS titre, c.content AS texte, c.created_unix FROM comment c JOIN issue i ON i.id = c.issue_id "
                         "WHERE c.poster_id = ? AND c.type IN (0, 21, 22) AND c.content != '' ORDER BY c.created_unix", qui[0])
    finally:
        b.close()
    p = ["# Ce que tu as écrit dans la forge", ""]
    for t in tickets:
        p += [f"## {t['depot']}#{t['numero']} : {t['titre']}", "", f"{'Pull request' if t['is_pull'] else 'Ticket'}, {jour(t['created_unix'])}", "", str(t["texte"] or ""), ""]
    for c in comm:
        p += [f"## Commentaire sur {c['depot']}#{c['numero']} : {c['titre']}", "", jour(c["created_unix"]), "", str(c["texte"]), ""]
    sortie.writestr("forge.md", "\n".join(p))
    sortie.writestr("forge.json", json.dumps({"profil": profil, "tickets": tickets, "commentaires": comm}, ensure_ascii=False, indent=1))
    return len(tickets), len(comm)


def journal(nom, sortie, nom_chat=None):
    """Lignes du journal d'audit à son nom : connexions, outils, droits. Celles du chat portent son nom affiché, pas son identifiant."""
    r = []
    for d, _, fs in os.walk(AUDIT):
        for f in sorted(fs):
            if ".jsonl" in f and not f.endswith(".gz"):
                with open(os.path.join(d, f), encoding="utf-8", errors="replace") as h:
                    for l in h:
                        try:
                            e = json.loads(l)
                        except ValueError:
                            continue
                        qui = str(e.get("qui", ""))
                        if qui == nom_chat if e.get("source") == "chat" else qui.lower() == nom.lower():
                            r.append(e)
    sortie.writestr("journal.json", json.dumps(r, ensure_ascii=False, indent=1))
    return len(r)


def ajouter(archive, nom):
    with zipfile.ZipFile(archive, "a", zipfile.ZIP_DEFLATED) as z:
        n = json.loads(z.comment or b"{}")
        doublon, nom_chat = "nom_journal" in n and n["nom_journal"] is None, n.pop("nom_journal", None)
        n["Conversations de Hibou · Code"] = code(nom, z)
        n["Tickets et pull requests"], n["Commentaires"] = forge(nom, z)
        n["Lignes du journal d’accès"] = journal(nom, z, nom_chat)
        if doublon:
            n["Usage du chat dans ce journal"] = "non joint, une autre personne a le même nom affiché"
        contenu = "\n".join(f"- {k} : {v}" for k, v in n.items() if v) or "Aucune donnée à ton nom."
        z.writestr("LISEZ-MOI.md", LISEZ.format(date=jour(datetime.datetime.now().timestamp()), qui=nom, contenu=contenu))
        z.comment = b""
    print("\n".join(f"{k} : {v}" for k, v in n.items() if v) or "Aucune donnée.")


def main():
    if sys.argv[1] == "compte":
        r = ouvrir(FORGEJO).execute("SELECT name, email FROM user WHERE lower_name = lower(?) AND type = 0", (sys.argv[2],)).fetchone()
        return print(*(r or ()))
    if sys.argv[1] == "ajouter":
        return ajouter(sys.argv[2], sys.argv[3])
    os.chdir("/app/backend")
    sys.path.insert(0, "/app/backend")
    vrai, sys.stdout = sys.stdout, sys.stderr   # Open WebUI écrit au démarrage : seule l'archive sort
    if not os.environ.get("WEBUI_SECRET_KEY") and os.path.exists("data/.webui_secret_key"):   # posée par start.sh, vide pour docker exec (N946)
        os.environ["WEBUI_SECRET_KEY"] = open("data/.webui_secret_key").read().strip()
    from open_webui.storage.provider import Storage

    def disque(chemin):
        with open(Storage.get_file(chemin), "rb") as f:
            return f.read()
    tampon = io.BytesIO()   # shortcut: archive en mémoire, à écrire sur le disque si une personne dépasse quelques Go de fichiers
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        n = chat(ouvrir(BASE), sys.argv[2], z, disque)
        z.comment = json.dumps(n or {}).encode()
    vrai.buffer.write(tampon.getvalue())


if __name__ == "__main__":
    main()
