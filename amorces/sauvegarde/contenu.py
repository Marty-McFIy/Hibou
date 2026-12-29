"""Hibou : ce que contient une forge (N700). Preuve qu'une sauvegarde n'est pas seulement démarrable, mais remplie.

Des nombres seulement (comptes, dépôts, conversations…), jamais un nom ni un contenu. Bases ouvertes en lecture seule.
  contenu.py lire [--integrite] [dossier Forgejo] [dossier du chat]   → JSON ; sur forge, ou dans la VM restaurée
  contenu.py dump <forgejo-db.sql> <webui.db ou ->                    → même JSON, depuis la copie hors cluster (SQL rejoué)
  contenu.py comparer <JSON en service ou vide> <JSON restauré>       → une phrase ; code 1 si des données manquent
Sortie en ASCII pour « lire » : l'agent QEMU se bloque sur un caractère accentué.
"""
import json
import os
import re
import sqlite3
import sys

FORGEJO, CHAT = "/srv/forgejo/data", "/var/lib/docker/volumes/hibou-forge_open-webui/_data"
REQUETES = {
    "forgejo": {"comptes": 'SELECT count(*) FROM "user" WHERE type = 0', "depots": "SELECT count(*) FROM repository",
                "tickets": "SELECT count(*) FROM issue"},
    "chat": {"comptes": 'SELECT count(*) FROM "user"', "conversations": "SELECT count(*) FROM chat", "fichiers": 'SELECT count(*) FROM "file"'},
}
# N941 : fichiers des personnes seulement ; les bases « Hibou · … » sont refaites par Hibou (pages republiées, base sécurité) et varient seules.
FICHIERS_PERSONNES = """SELECT count(*) FROM "file" WHERE id NOT IN (SELECT kf.file_id FROM knowledge_file kf JOIN knowledge k ON k.id = kf.knowledge_id WHERE k.name LIKE 'Hibou · %')"""
LIBELLES = {("forgejo", "comptes"): "compte(s) Forgejo", ("forgejo", "depots"): "dépôt(s)", ("forgejo", "tickets"): "ticket(s) et pull requests",
            ("chat", "comptes"): "compte(s) du chat", ("chat", "conversations"): "conversation(s)", ("chat", "fichiers"): "fichier(s) joints"}
# unistr() de SQLite 3.50, utilisée par « forgejo dump », absente des SQLite plus anciens (même règle que « hibou reconstruire »).
_esc = re.compile(r'\\(?:u([0-9a-fA-F]{4})|\+([0-9a-fA-F]{6})|U([0-9a-fA-F]{8})|([0-9a-fA-F]{4})|(\\))')


def unistr(s):
    if s is None:
        return None
    return _esc.sub(lambda m: "\\" if m.group(5) else chr(int(next(g for g in m.groups()[:4] if g), 16)), s)


def compter(connexion, quoi, integrite):
    r = {k: connexion.execute(q).fetchone()[0] for k, q in REQUETES[quoi].items()}
    if quoi == "chat":
        try:
            r["fichiers"] = connexion.execute(FICHIERS_PERSONNES).fetchone()[0]
        except sqlite3.Error:   # chat plus ancien, sans table knowledge_file : tous les fichiers, comme avant
            pass
    if integrite:
        r["integre"] = connexion.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    return r


def base(chemin, quoi, integrite=False):
    """→ nombres, None si la base n'existe pas (chat non installé), {"erreur": …} si elle ne se lit pas."""
    if not os.path.exists(chemin):
        return None
    try:
        c = sqlite3.connect(f"file:{chemin}?mode=ro", uri=True, timeout=30)
        try:
            return compter(c, quoi, integrite)
        finally:
            c.close()
    except sqlite3.Error as e:
        return {"erreur": str(e)[:200]}


def dump(sql, chat):
    c = sqlite3.connect("")   # base temporaire de SQLite, effacée à la fermeture
    c.create_function("unistr", 1, unistr, deterministic=True)
    try:
        with open(sql, encoding="utf-8") as f:
            c.executescript(f.read())
        forgejo = compter(c, "forgejo", True)
    except (sqlite3.Error, UnicodeDecodeError) as e:
        forgejo = {"erreur": str(e)[:200]}
    return {"forgejo": forgejo, "chat": None if chat == "-" else base(chat, "chat", True)}


def comparer(vivant, restaure):
    """→ (phrase, anomalies). vivant : None si la forge en service ne répond pas (contrôle sans comparaison). Fonction pure."""
    vus, manque = [], []
    for quoi in REQUETES:
        r, v = restaure.get(quoi), (vivant or {}).get(quoi) or {}
        nom = "Forgejo" if quoi == "forgejo" else "chat"
        if r is None:
            if v or quoi == "forgejo":
                manque.append(f"base {nom} absente")
            continue
        if "erreur" in r:
            manque.append(f"base {nom} illisible ({r['erreur']})")
            continue
        if r.get("integre") is False:
            manque.append(f"base {nom} abîmée")
        for k in REQUETES[quoi]:
            n, en_service, lib = r[k], v.get(k), LIBELLES[quoi, k]
            vus.append(f"{n} {lib}" if en_service is None or en_service == n else f"{n} {lib} (en service : {en_service})")
            # Moins de la moitié : pas l'activité d'une nuit. Écart de 5 au plus toléré, pour une forge toute neuve.
            if en_service is not None and en_service - n > 5 and n * 2 < en_service:
                manque.append(f"{n} {lib} sur {en_service}")
        if not r["comptes"] and (quoi == "forgejo" or v.get("comptes")):
            manque.append(f"aucun compte dans la base {nom}")
    return ", ".join(vus), manque


def principal(a):
    if a[:1] == ["lire"]:
        ch = [x for x in a[1:] if x != "--integrite"]
        f, c = ch if len(ch) == 2 else (FORGEJO, CHAT)
        i = "--integrite" in a
        print(json.dumps({"forgejo": base(f"{f}/gitea/gitea.db", "forgejo", i), "chat": base(f"{c}/webui.db", "chat", i)}))
        return 0
    if a[:1] == ["dump"] and len(a) == 3:
        print(json.dumps(dump(a[1], a[2])))
        return 0
    if a[:1] == ["comparer"] and len(a) == 3:
        try:
            vivant = json.loads(a[1])
        except ValueError:
            vivant = None
        try:
            phrase, manque = comparer(vivant, json.loads(a[2]))
        except (ValueError, KeyError, AttributeError):
            print("contenu de la sauvegarde illisible")
            return 1
        phrase += "" if vivant else " (forge en service injoignable : pas de comparaison)"
        print("données manquantes : " + " ; ".join(manque) + (f". Contenu : {phrase}" if phrase else "") if manque else phrase)
        return 1 if manque else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
