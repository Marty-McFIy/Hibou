# Hibou · Infra, palier 2 (0.22.0, #69) : actions sûres faites seul, sur forge.
# Liste fermée : chaque action sait détecter quand elle s'applique, agir, contrôler le résultat. Une action ne se fait
# que si elle est permise dans config.json (« actions »), pendant la plage horaire, sans arrêt d'urgence, une fois par
# cible et par nuit. Contrôle raté : l'action est notée en échec et rien d'autre n'est tenté sur cette cible.
# Tout va au journal d'audit et au rapport du matin (section « Fait seul cette nuit »).
import json, re, shutil, ssl, subprocess, time, urllib.parse, urllib.request

CONFIG = {}   # config.json de Hibou · Infra, posé par passe()

PROJETS = re.compile(r"^hibou-(forge|doc|dev)-")   # seuls les conteneurs de Hibou


def _cmd(args, delai=120):
    r = subprocess.run(args, capture_output=True, text=True, timeout=delai)
    return r.returncode, (r.stdout + r.stderr).strip()


# ─── Relancer un conteneur de Hibou arrêté ─────────────────────────────────────
def conteneurs_arretes():
    rc, out = _cmd(["docker", "ps", "-a", "--format", "{{json .}}"])
    if rc:
        return []
    cibles = []
    for l in out.splitlines():
        try:
            c = json.loads(l)
        except ValueError:
            continue
        # Arrêté par une panne (exited ≠ 0) ; un conteneur arrêté exprès (« docker stop », code 0) est laissé tel quel.
        if PROJETS.match(c.get("Names", "")) and c.get("State") == "exited" and not re.search(r"Exited \(0\)", c.get("Status", "")):
            cibles.append(c["Names"])
    return cibles


def relancer_conteneur(nom):
    rc, out = _cmd(["docker", "start", nom])
    if rc:
        return False, out[:200]
    time.sleep(30)
    rc, etat = _cmd(["docker", "inspect", "-f", "{{.State.Status}} {{.State.Restarting}}", nom])
    ok = etat.startswith("running false")
    return ok, "il tourne 30 s après" if ok else f"toujours en panne 30 s après ({etat})"


# ─── Relancer une tâche de nuit de Hibou en échec ──────────────────────────────
def unites_en_echec():
    rc, out = _cmd(["systemctl", "list-units", "--failed", "--plain", "--no-legend", "hibou-*.service"])
    return [l.split()[0] for l in out.splitlines() if l.strip() and l.split()[0] != "hibou-nuit.service"] if rc == 0 else []


def relancer_unite(u):
    _cmd(["systemctl", "reset-failed", u])
    rc, out = _cmd(["systemctl", "start", u], delai=3600)
    rc2, etat = _cmd(["systemctl", "is-failed", u])
    return rc == 0 and etat.strip() != "failed", (out[:200] or "terminée sans erreur") if rc == 0 else out[:200]


# ─── Nettoyer quand le disque de forge dépasse le seuil ────────────────────────
SEUIL_DISQUE = 85


def disque_plein():
    u = shutil.disk_usage("/")
    return ["/"] if u.used * 100 / u.total >= SEUIL_DISQUE else []


def nettoyer_disque(_):
    avant = shutil.disk_usage("/").used
    # Seulement ce qui se refait seul : images sans étiquette, cache de construction, journaux de plus de 14 jours.
    _cmd(["docker", "image", "prune", "-f"], delai=900)
    _cmd(["docker", "builder", "prune", "-f"], delai=900)
    _cmd(["journalctl", "--vacuum-time=14d"])
    apres = shutil.disk_usage("/").used
    libere = (avant - apres) / 1e9
    return apres < avant, f"{libere:.1f} Go libérés, disque à {apres * 100 / shutil.disk_usage('/').total:.0f} %"


# ─── Relancer une sauvegarde vzdump ratée dans les dernières 24 h ──────────────
# Jeton « sauvegarde » à privilèges séparés (rôle HibouNuitSauvegarde : VM.Backup, Datastore.AllocateSpace et lectures),
# créé par « hibou nuit actions » seulement si cette action est permise. Une sauvegarde ajoute une copie : rien à défaire.
def _pve(chemin, methode="GET", corps=None):
    p = CONFIG.get("proxmox") or {}
    if not p.get("url") or not p.get("jeton_sauvegarde"):
        raise RuntimeError("jeton sauvegarde absent")
    r = urllib.request.Request(p["url"].rstrip("/") + "/api2/json" + chemin, method=methode,
                               data=urllib.parse.urlencode(corps).encode() if corps else None,
                               headers={"Authorization": f"PVEAPIToken={p['jeton_sauvegarde']}"})
    with urllib.request.urlopen(r, timeout=60, context=ssl._create_unverified_context()) as rep:
        return json.loads(rep.read())["data"]


def invites_vzdump_rates(maintenant=None):
    maintenant = maintenant or time.time()
    taches = [t for t in _pve("/cluster/tasks") if t.get("type") == "vzdump" and t.get("endtime")
              and maintenant - t.get("starttime", 0) < 86400]
    rates, reussis = set(), set()
    for t in sorted(taches, key=lambda t: t["starttime"]):
        if t.get("status") == "OK":
            reussis.update(_vmids_tache(t, ok=True)); rates -= reussis
        else:
            vm = _vmids_tache(t, ok=False)
            rates |= vm; reussis -= vm
    return sorted(rates, key=int)


def _vmids_tache(t, ok):
    if t.get("id"):
        return {str(t["id"])}
    # Tâche groupée (toutes les VM) : les invités se lisent dans le journal de la tâche.
    log = _pve(f"/nodes/{t['node']}/tasks/{urllib.parse.quote(t['upid'], safe='')}/log?limit=5000")
    motif = r"Finished Backup of VM (\d+)" if ok else r"ERROR: Backup of VM (\d+) failed"
    return set(re.findall(motif, "\n".join(l.get("t", "") for l in log)))


def relancer_sauvegarde(vmid):
    res = _pve("/cluster/resources?type=vm")
    inv = next((r for r in res if str(r.get("vmid")) == vmid), None)
    if not inv:
        return False, "invité introuvable"
    taches = _pve("/cluster/backup")
    tache = next((j for j in taches if j.get("enabled", 1) and (j.get("all") or vmid in str(j.get("vmid", "")).split(","))), None)
    if not tache or not tache.get("storage"):
        return False, "aucune sauvegarde planifiée ne couvre cet invité"
    upid = _pve(f"/nodes/{inv['node']}/vzdump", "POST",
                {"vmid": vmid, "storage": tache["storage"], "mode": tache.get("mode", "snapshot"), "compress": tache.get("compress", "zstd")})
    for _ in range(360):   # jusqu'à 3 h
        time.sleep(30)
        st = _pve(f"/nodes/{inv['node']}/tasks/{urllib.parse.quote(upid, safe='')}/status")
        if st.get("status") == "stopped":
            return st.get("exitstatus") == "OK", f"vers {tache['storage']} : {st.get('exitstatus')}"
    return False, "toujours en cours après 3 h"


ACTIONS = {
    # nom : (libellé, détecter() → cibles, agir(cible) → (réussi, détail))
    "relancer-conteneur": ("Relancer un conteneur de Hibou arrêté par une panne", conteneurs_arretes, relancer_conteneur),
    "relancer-tache": ("Relancer une tâche de nuit de Hibou en échec", unites_en_echec, relancer_unite),
    "nettoyer-disque": (f"Nettoyer le disque de forge au-delà de {SEUIL_DISQUE} %", disque_plein, nettoyer_disque),
    "relancer-sauvegarde": ("Relancer la sauvegarde ratée d'un invité Proxmox", invites_vzdump_rates, relancer_sauvegarde),
}


def passe(permises, journal, arret, dans_plage, config=None):
    """Fait les actions permises qui s'appliquent ; → lignes du rapport. arret() et dans_plage() relus avant chaque action."""
    CONFIG.clear(); CONFIG.update(config or {})
    lignes = []
    for nom in permises:
        if nom not in ACTIONS:
            lignes.append(f"- Action inconnue ignorée : {nom}")
            continue
        libelle, detecter, agir = ACTIONS[nom]
        try:
            cibles = detecter()
        except Exception as x:   # noqa: BLE001
            lignes.append(f"- {libelle} : détection en échec ({x.__class__.__name__})")
            continue
        for cible in cibles:
            if arret() or not dans_plage():
                lignes.append("- Arrêt d'urgence ou fin de plage : actions suivantes abandonnées")
                return lignes
            journal("nuit action", f"{nom} : {cible}")
            try:
                ok, detail = agir(cible)
            except Exception as x:   # noqa: BLE001
                ok, detail = False, x.__class__.__name__
            journal("nuit action " + ("réussie" if ok else "en échec"), f"{nom} : {cible} : {detail}")
            lignes.append(f"- {'Fait' if ok else 'Échec'} : {libelle[0].lower() + libelle[1:]} ({cible}) : {detail}")
    return lignes


assert set(ACTIONS) == {"relancer-conteneur", "relancer-tache", "nettoyer-disque", "relancer-sauvegarde"}
assert PROJETS.match("hibou-forge-caddy-1") and not PROJETS.match("autre-projet-1")
assert passe(["inconnue"], lambda *a: None, lambda: False, lambda: True) == ["- Action inconnue ignorée : inconnue"]
