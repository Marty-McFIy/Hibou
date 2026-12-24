"""Hibou : tâches planifiées (0.26.0, #76), sur forge.

Une tâche est une demande à Hibou (modèle « hibou ») qui part à heure fixe, certains jours. Créée ou retirée depuis la page
d'administration par une demande signée (actions « tache-ajouter », « tache-retirer »), exécutée par l'hôte :
« hibou taches ajouter|retirer … », qui appelle ce fichier sur forge. Un minuteur (chaque minute) lance « taches.py tourner » :
les tâches dues partent, le résultat va par notification (ntfy, sujet hibou) ou en ticket Forgejo (dépôt choisi), et chaque
exécution est notée au journal (date, tâche, statut, durée ; jamais la réponse elle-même, qui ne va qu'à sa destination).
Ligne de commande (root) : taches.py ajouter <nom> <HH:MM> <jours> <envoi> <qui> (invite sur stdin) | retirer <nom> | tourner | liste
"""
import json, os, re, sys, time

D = os.environ.get("HIBOU_TACHES", "/srv/hibou/taches")
NOM = r"[a-z][a-z0-9-]{1,30}"
HEURE = r"([01][0-9]|2[0-3]):[0-5][0-9]"
JOURS = r"tous|ouvres|(lun|mar|mer|jeu|ven|sam|dim)(,(lun|mar|mer|jeu|ven|sam|dim)){0,6}"
ENVOI = r"notification|ticket:[A-Za-z0-9][A-Za-z0-9._-]{0,39}/[A-Za-z0-9][A-Za-z0-9._-]{0,59}"
NOMS_JOURS = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]
MAX_TACHES = 50


def valide(t):
    """→ None si la tâche est bien formée, sinon la raison. Fonction pure."""
    for k, rx in (("nom", NOM), ("heure", HEURE), ("jours", JOURS), ("envoi", ENVOI)):
        if not isinstance(t.get(k), str) or not re.fullmatch(rx, t[k]):
            return f"{k} refusé"
    if not isinstance(t.get("invite"), str) or not 5 <= len(t["invite"].strip()) <= 4000:
        return "invite de 5 à 4000 caractères"
    return None


def jour_ok(jours, wd):
    """wd : 0 = lundi. Fonction pure."""
    return jours == "tous" or (jours == "ouvres" and wd < 5) or NOMS_JOURS[wd] in jours.split(",")


def due(t, maintenant, derniere):
    """La tâche part-elle maintenant ? Heure locale atteinte aujourd'hui, jour prévu, pas déjà partie aujourd'hui, et pas plus
    de 15 min après l'heure (machine éteinte : on saute, on ne rattrape pas). Fonction pure (maintenant : time.struct_time)."""
    if not jour_ok(t["jours"], maintenant.tm_wday):
        return False
    h, m = map(int, t["heure"].split(":"))
    ecart = (maintenant.tm_hour * 60 + maintenant.tm_min) - (h * 60 + m)
    aujourdhui = time.strftime("%Y-%m-%d", maintenant)
    return 0 <= ecart <= 15 and (derniere or "")[:10] != aujourdhui


def charger():
    try:
        return json.load(open(os.path.join(D, "taches.json")))
    except (OSError, ValueError):
        return {}


def ecrire(ts):
    os.makedirs(D, mode=0o700, exist_ok=True)
    p = os.path.join(D, "taches.json")
    with open(p + ".tmp", "w") as f:
        json.dump(ts, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def journal(nom, statut, duree):
    with open(os.path.join(D, "journal.jsonl"), "a") as f:
        f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "tache": nom, "statut": statut, "duree": round(duree, 1)},
                           ensure_ascii=False) + "\n")


def lancer(t):
    """Demande à Hibou (Open WebUI, clé de service) puis envoi. → statut."""
    import urllib.request
    env = {}
    for f in ("/srv/hibou/owui-cle.env", os.path.join(D, "service.env")):   # OWUI_CLE (chat), JETON (Forgejo, tickets)
        env.update(l.split("=", 1) for l in open(f).read().split("\n") if "=" in l)
    # Open WebUI est publié sur la boucle locale de forge au port 8081 (compose) ; Forgejo au port 3000.
    r = urllib.request.Request("http://127.0.0.1:8081/api/chat/completions", json.dumps(
        {"model": "hibou", "stream": False, "messages": [{"role": "user", "content": t["invite"]}]}).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {env['OWUI_CLE']}"})
    reponse = json.load(urllib.request.urlopen(r, timeout=1800))["choices"][0]["message"]["content"]
    titre = f"Hibou · tâche « {t['nom']} » du {time.strftime('%d/%m à %H h %M')}"
    if t["envoi"] == "notification":   # même chemin que le résumé de la semaine : ntfy du conteneur de forge, sujet hibou
        import subprocess
        subprocess.run(["docker", "exec", "hibou-forge-ntfy-1", "ntfy", "publish", "--quiet", "--title", titre, "--tags", "owl",
                        "http://localhost/hibou", reponse[:3800]], check=True, timeout=60)
    else:
        depot = t["envoi"].split(":", 1)[1]
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:3000/api/v1/repos/{depot}/issues", json.dumps(
            {"title": titre, "body": reponse}).encode(), {"Content-Type": "application/json", "Authorization": f"token {env['JETON']}"}), timeout=30)
    return "réussi"


def tourner():
    if not os.path.exists("/srv/hibou/owui-cle.env") or not os.path.exists(os.path.join(D, "service.env")):
        return   # pas encore configuré (clé du chat, jeton) : rien ne part
    ts, etat_p = charger(), os.path.join(D, "dernieres.json")
    try:
        dern = json.load(open(etat_p))
    except (OSError, ValueError):
        dern = {}
    for nom, t in sorted(ts.items()):
        if not due(t, time.localtime(), dern.get(nom)):
            continue
        dern[nom] = time.strftime("%Y-%m-%dT%H:%M")
        json.dump(dern, open(etat_p, "w"))   # noté avant : une tâche qui plante ne repart pas en boucle
        debut = time.time()
        try:
            statut = lancer(t)
        except Exception as e:   # noqa: BLE001
            statut = f"échec : {type(e).__name__}"
        journal(nom, statut, time.time() - debut)


def principal(a):
    if a[:1] == ["ajouter"] and len(a) == 6:
        t = {"nom": a[1], "heure": a[2], "jours": a[3], "envoi": a[4], "invite": sys.stdin.read().strip(), "qui": a[5]}
        e = valide(t)
        ts = charger()
        if not e and len(ts) >= MAX_TACHES and a[1] not in ts:
            e = f"{MAX_TACHES} tâches au plus"
        if e:
            print(f"Refusé : {e}"); return 1
        ts[a[1]] = t; ecrire(ts); print(f"Tâche « {a[1]} » : {a[3]} à {a[2]}, envoi {a[4]}."); return 0
    if a[:1] == ["retirer"] and len(a) == 2 and re.fullmatch(NOM, a[1]):
        ts = charger(); ok = ts.pop(a[1], None) is not None; ecrire(ts)
        print(f"Tâche « {a[1]} » retirée." if ok else "Tâche inconnue."); return 0 if ok else 1
    if a == ["tourner"]:
        tourner(); return 0
    if a == ["liste"]:
        for n, t in sorted(charger().items()):
            print(f"{n}  {t['jours']} {t['heure']}  {t['envoi']}")
        return 0
    print(__doc__); return 2


if os.environ.get("HIBOU_AUTOTEST") == "1" or __name__ == "__main__" and sys.argv[1:] == ["autotest"]:
    _t = {"nom": "veille", "heure": "08:00", "jours": "ouvres", "envoi": "notification", "invite": "Résume les tickets ouverts."}
    assert valide(_t) is None and valide({**_t, "heure": "24:00"}) and valide({**_t, "jours": "lundi"}) and valide({**_t, "invite": "x"})
    assert valide({**_t, "envoi": "ticket:hibou/suivi"}) is None and valide({**_t, "envoi": "ticket:../x"})
    _l = time.strptime("2026-12-28 08:05", "%Y-%m-%d %H:%M")   # lundi
    assert due(_t, _l, None) and not due(_t, _l, "2026-12-28T08:00") and due(_t, _l, "2026-12-27T08:00")
    assert not due(_t, time.strptime("2026-12-28 07:59", "%Y-%m-%d %H:%M"), None)       # pas encore
    assert not due(_t, time.strptime("2026-12-28 08:16", "%Y-%m-%d %H:%M"), None)       # trop tard : pas de rattrapage
    assert not due(_t, time.strptime("2026-12-27 08:05", "%Y-%m-%d %H:%M"), None)       # dimanche, jours ouvrés
    assert due({**_t, "jours": "dim,mer"}, time.strptime("2026-12-27 08:05", "%Y-%m-%d %H:%M"), None)
    print("tâches planifiées : autotest réussi")
elif __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
