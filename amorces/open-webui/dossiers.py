# Hibou : dossiers du chat préparés pour chaque personne (0.34.0, N536). Lancé sur forge toutes les 5 minutes par hibou-dossiers.
# Liste : « dossiers.json » de hibou-docs (relu par pull request), sinon celle livrée avec Hibou.
#  - chaque dossier est créé une seule fois par personne : supprimé ou renommé, il ne revient pas ;
#  - une consigne changée dans la liste suit dans le dossier, sauf si la personne l'a réécrite ;
#  - un partage de dossier avec une équipe que la personne a quittée est retiré ; pas celui d'un dossier transmis à l'administrateur (N593).
# Écrit dans la base d'Open WebUI (0.13) : son API ne crée un dossier que pour la personne connectée.
import base64, hashlib, json, os, sqlite3, sys, time, urllib.request, uuid

BASE = os.environ.get("HIBOU_WEBUI_DB", "/var/lib/docker/volumes/hibou-forge_open-webui/_data/webui.db")
DONNES = os.environ.get("HIBOU_DOSSIERS_DONNES", "/srv/hibou/dossiers-donnes.json")
DEFAUT = os.environ.get("HIBOU_DOSSIERS", "/usr/local/lib/hibou/dossiers.json")
FORGE = os.environ.get("HIBOU_FORGE_URL", "http://127.0.0.1:3000")


def valider(liste):
    """Liste des dossiers → la même, nettoyée ; ValueError si elle est mal formée. Fonction pure."""
    if not isinstance(liste, list) or len(liste) > 12:
        raise ValueError("une liste de 12 dossiers au plus est attendue")
    propres, ids = [], set()
    for d in liste:
        i, nom, c, e = (str(d.get(k) or "").strip() for k in ("id", "nom", "consigne", "equipe"))
        if not i or i in ids or not 0 < len(nom) <= 60 or len(c) > 4000:
            raise ValueError(f"dossier refusé : {i or nom or d!r}")
        ids.add(i); propres.append({"id": i, "nom": nom, "consigne": c, "equipe": e})
    return propres


def liste_voulue():
    """dossiers.json de hibou-docs, ou la liste livrée s'il n'y en a pas. Illisible pour l'instant : liste vide, rien n'est créé ni changé
    (un dossier donné ne se reprend pas)."""
    defaut = valider(json.load(open(DEFAUT, encoding="utf-8")))
    try:
        jeton = next(l.split("=", 1)[1].strip() for l in open("/srv/hibou/inventaire.env") if l.startswith("JETON="))
        r = urllib.request.Request(f"{FORGE}/api/v1/repos/hibou/hibou-docs/contents/dossiers.json?ref=main", headers={"Authorization": f"token {jeton}"})
        return valider(json.loads(base64.b64decode(json.load(urllib.request.urlopen(r, timeout=10))["content"])))
    except (FileNotFoundError, StopIteration):   # pas de documentation installée
        return defaut
    except OSError as x:   # Forgejo arrêté ou en mise à jour : au prochain passage
        return defaut if getattr(x, "code", None) == 404 else []
    except (ValueError, AttributeError, KeyError) as x:
        print(f"dossiers.json de hibou-docs ignoré : {x}")
        return []


def sceau(t):
    return hashlib.sha256(t.encode()).hexdigest()[:16]


def appliquer(c, voulus, donnes, t):
    """→ (créés, mis à jour, partages retirés). donnes : {personne: [ids déjà donnés]}, complété sur place."""
    crees = maj = 0
    equipes = {}
    for u, g in c.execute('SELECT m.user_id, g.name FROM group_member m JOIN "group" g ON g.id = m.group_id'):
        equipes.setdefault(u, set()).add(g.split(":", 1)[-1])
    for (u,) in c.execute("SELECT id FROM user WHERE role IN ('user', 'admin')").fetchall():
        deja = donnes.setdefault(u, [])
        miens = c.execute("SELECT id, name, parent_id, data, meta FROM folder WHERE user_id = ?", (u,)).fetchall()
        for d in voulus:
            if d["equipe"] and d["equipe"] not in equipes.get(u, ()):
                continue
            marque = {"hibou": d["id"], "sceau": sceau(d["consigne"])}
            if d["id"] not in deja:
                deja.append(d["id"])
                if any(n == d["nom"] and not p for _, n, p, _, _ in miens):   # la personne a déjà le sien : le nom est unique
                    continue
                c.execute("INSERT INTO folder (id, parent_id, user_id, name, items, meta, data, is_expanded, created_at, updated_at) "
                          "VALUES (?, NULL, ?, ?, NULL, ?, ?, 0, ?, ?)",
                          (str(uuid.uuid4()), u, d["nom"], json.dumps(marque), json.dumps({"system_prompt": d["consigne"]}, ensure_ascii=False), t, t))
                crees += 1
                continue
            for i, _, _, data, meta in miens:
                m, x = json.loads(meta or "null") or {}, json.loads(data or "null") or {}
                if m.get("hibou") == d["id"] and m.get("sceau") != marque["sceau"] and sceau(x.get("system_prompt") or "") == m.get("sceau"):
                    c.execute("UPDATE folder SET data = ?, meta = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                              (json.dumps({**x, "system_prompt": d["consigne"]}, ensure_ascii=False), json.dumps({**m, **marque}), t, i, u))
                    maj += 1
    retires = c.execute(
        "DELETE FROM access_grant WHERE resource_type = 'folder' AND NOT (principal_type = 'group' AND EXISTS ("
        "SELECT 1 FROM folder f JOIN user u ON u.id = f.user_id JOIN \"group\" g ON g.id = access_grant.principal_id "
        "WHERE f.id = access_grant.resource_id AND instr(g.name, ':') > 0 AND (u.role = 'admin' "
        "OR EXISTS (SELECT 1 FROM group_member m WHERE m.user_id = u.id AND m.group_id = g.id))))").rowcount
    return crees, maj, retires


def main():
    if not os.path.exists(BASE):
        return 0   # chat pas encore lancé
    try:
        donnes = json.load(open(DONNES))
    except FileNotFoundError:
        donnes = {}
    voulus, t = liste_voulue(), int(time.time())
    c = sqlite3.connect(BASE, timeout=30)
    with c:
        r = appliquer(c, voulus, donnes, t)
    with open(DONNES + ".tmp", "w") as f:
        json.dump(donnes, f)
    os.replace(DONNES + ".tmp", DONNES)
    if any(r):
        print("Dossiers du chat : %d créé(s), %d consigne(s) mise(s) à jour, %d partage(s) hors équipe retiré(s)." % r)
    return 0


def autotest():
    c = sqlite3.connect(":memory:")
    c.executescript('CREATE TABLE user (id, role); CREATE TABLE "group" (id, name); CREATE TABLE group_member (group_id, user_id);'
                    "CREATE TABLE folder (id, parent_id, user_id, name, items, meta, data, is_expanded, created_at, updated_at);"
                    "CREATE TABLE access_grant (resource_type, resource_id, principal_type, principal_id, permission);")
    c.executemany("INSERT INTO user VALUES (?,?)", [("a", "user"), ("b", "admin"), ("p", "pending")])
    c.executemany('INSERT INTO "group" VALUES (?,?)', [("g0", "hibou"), ("g1", "hibou:dev"), ("g2", "hibou:rh")])
    c.executemany("INSERT INTO group_member VALUES (?,?)", [("g0", "a"), ("g1", "a"), ("g0", "b")])
    v = valider([{"id": "x", "nom": "X", "consigne": "un"}, {"id": "d", "nom": "D", "consigne": "dev", "equipe": "dev"}])
    donnes = {}
    assert appliquer(c, v, donnes, 1) == (3, 0, 0) and donnes["a"] == ["x", "d"] and "p" not in donnes
    assert appliquer(c, v, donnes, 2) == (0, 0, 0)
    c.execute("DELETE FROM folder WHERE user_id = 'a' AND name = 'X'")   # supprimé par la personne : ne revient pas
    v[0]["consigne"] = "deux"
    assert appliquer(c, v, donnes, 3) == (0, 1, 0)
    c.execute("""UPDATE folder SET data = '{"system_prompt": "la mienne"}' WHERE name = 'D'"""); v[1]["consigne"] = "dev 2"
    assert appliquer(c, v, donnes, 4) == (0, 0, 0)                          # consigne réécrite par la personne : gardée
    f = c.execute("SELECT id FROM folder WHERE user_id = 'a'").fetchone()[0]
    c.executemany("INSERT INTO access_grant VALUES ('folder', ?, ?, ?, 'read')", [(f, "group", "g1"), (f, "group", "g2"), (f, "group", "g0"), (f, "user", "b"), (f, "user", "*")])
    c.execute("INSERT INTO access_grant VALUES ('knowledge', 'k', 'user', '*', 'read')")
    assert appliquer(c, v, donnes, 5) == (0, 0, 4)
    assert c.execute("SELECT principal_id FROM access_grant WHERE resource_type = 'folder'").fetchall() == [("g1",)]
    f = c.execute("SELECT id FROM folder WHERE user_id = 'b'").fetchone()[0]    # administrateur, hors équipe : dossier transmis (N593)
    c.executemany("INSERT INTO access_grant VALUES ('folder', ?, ?, ?, 'read')", [(f, "group", "g2"), (f, "group", "g0"), (f, "user", "a")])
    assert appliquer(c, [], donnes, 6) == (0, 0, 2)
    for mauvais in ({}, [{"id": "x"}], [{"id": "x", "nom": "X"}, {"id": "x", "nom": "Y"}]):
        try:
            valider(mauvais)
        except ValueError:
            continue
        raise AssertionError(mauvais)
    valider(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dossiers.json"), encoding="utf-8")))


if __name__ == "__main__":
    sys.exit(autotest() if os.environ.get("HIBOU_AUTOTEST") else main())
