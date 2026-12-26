"""Hibou : bilan du mois en une page (N839). Le 1er du mois à 7 h sur forge (hibou-bilan.timer), ou « hibou-bilan » à tout moment.

    hibou-bilan                le mois écoulé, en PDF dans /srv/hibou/bilans, annoncé aux administrateurs
    hibou-bilan --afficher [AAAA-MM]   à l'écran, sans rien écrire

Des nombres seulement : ni nom de personne, ni contenu. Lu dans les bases du chat, de Hibou · Code et de la forge, et dans Prometheus.
"""
import datetime, glob, json, os, re, sqlite3, subprocess, sys, time, urllib.parse, urllib.request

DOSSIER = os.environ.get("HIBOU_BILAN_DOSSIER", "/srv/hibou/bilans")
CHAT = os.environ.get("HIBOU_CHAT_DB", "/var/lib/docker/volumes/hibou-forge_open-webui/_data/webui.db")
FORGEJO = os.environ.get("HIBOU_FORGEJO_DB", "/srv/forgejo/data/gitea/gitea.db")
OPENCODE = os.environ.get("HIBOU_OPENCODE", "/srv/opencode")
PROM = os.environ.get("HIBOU_BILAN_PROM", "")   # essai : adresse directe
RETENTION = 30   # jours gardés par Prometheus
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
RESEAU = 'fstype!~"tmpfs|overlay|squashfs"'


# --- fonctions pures ---------------------------------------------------------
def bornes(mois):
    """« 2026-11 » → (début, fin) en secondes, heure locale."""
    a, m = map(int, mois.split("-"))
    return datetime.datetime(a, m, 1).timestamp(), datetime.datetime(a + m // 12, m % 12 + 1, 1).timestamp()


def precedent(mois):
    a, m = map(int, mois.split("-"))
    return f"{a - (m == 1)}-{(m - 2) % 12 + 1:02d}"


def en_lettres(mois):
    return f"{MOIS[int(mois[5:]) - 1]} {mois[:4]}"


def nombre(v, unite=""):
    if v is None:
        return "non mesuré"
    t = f"{v:,.0f}".replace(",", " ") if v == int(v) or abs(v) >= 100 else f"{v:.1f}".replace(".", ",")
    return t + (" " + unite if unite else "")


def ecart(v, avant):
    """« +12 % », « -8 % », « pareil », vide sans mois précédent."""
    if v is None or not avant:
        return ""
    p = round(100 * (v - avant) / avant)
    return "pareil" if p == 0 else f"{p:+d} %".replace("-", "−")


def disque_plein(libre, pente, maintenant):
    """Date où un disque sera plein au rythme des deux dernières semaines ; None au-delà d'un an, ou s'il ne se remplit pas."""
    if pente is None or pente >= 0 or libre / -pente > 365 * 86400:
        return None
    return maintenant + libre / -pente


def page(mois, d, avant):
    """Bilan en Markdown, sur une page. avant : les mêmes nombres un mois plus tôt, ou {}."""
    t = lambda libelle, c, unite="": f"| {libelle} | {nombre(d.get(c), unite)} | {nombre(avant[c], unite) if avant.get(c) is not None else ''} | {ecart(d.get(c), avant.get(c))} |"
    pct = lambda v: "non mesuré" if v is None else f"{v:.1f}".removesuffix(".0").replace(".", ",") + " %"
    dispo = d.get("disponibilite") or {}
    resume = []
    if d.get("personnes_chat") is not None:
        resume.append(f"{nombre(d['personnes_chat'])} personne{'s' if d['personnes_chat'] > 1 else ''} {'ont' if d['personnes_chat'] > 1 else 'a'} utilisé le chat, pour {nombre(d['questions'])} question{'s' if d['questions'] > 1 else ''}.")
    if d.get("documents") is not None:
        resume.append(f"La documentation a reçu {nombre(d['documents'])} publication{'s' if d['documents'] > 1 else ''}." if d["documents"] else "Rien n’a été publié dans la documentation.")
    if dispo:
        pire = min(dispo, key=dispo.get)
        resume.append("Tous les services ont répondu en permanence." if dispo[pire] >= 99.95 else f"Service le moins disponible : {pire[0].lower() + pire[1:]}, {pct(dispo[pire])} du temps.")
    p = [" ".join(resume), "", "## Usage", "", f"| | {en_lettres(mois).capitalize()} | Mois précédent | Écart |", "| --- | ---: | ---: | ---: |",
         t("Personnes, chat", "personnes_chat"), t("Questions, chat", "questions")]
    if "personnes_code" in d:
        p += [t("Personnes, Hibou · Code", "personnes_code"), t("Demandes, Hibou · Code", "demandes_code")]
    p += [t("Documentation publiée", "documents"), t("Pull requests fusionnées", "fusions"), t("Tickets fermés", "tickets"), ""]
    p += ["## Fonctionnement", "", "Mesuré sur les 30 derniers jours du mois.", "", f"| Disponibilité | {en_lettres(mois).capitalize()} | Mois précédent | Écart |", "| --- | ---: | ---: | ---: |"]
    p += [f"| {s} | {pct(v)} | {pct(avant['disponibilite'][s]) if s in (avant.get('disponibilite') or {}) else ''} | |" for s, v in sorted(dispo.items())]
    p += [t("Alertes différentes", "alertes"), t("Électricité (" + d.get("mesure_energie", "cartes") + ")", "energie", "kWh"), ""]
    prevoir = []
    for machine, point, quand in sorted(d.get("disques") or [], key=lambda x: x[2]):
        prevoir.append(f"Le disque « {point} » de {machine} sera plein vers le {datetime.date.fromtimestamp(quand):%d/%m/%Y} au rythme actuel : libère de la place ou agrandis-le.")
    for s, v in sorted(dispo.items()):
        if v < 99:
            prevoir.append(f"{s} : {pct(100 - v)} du mois sans réponse. Grafana (« Services de forge ») dit quand.")
    if d.get("restauration") is not None and d["restauration"] > 40:
        prevoir.append(f"Dernier essai de restauration réussi il y a {d['restauration']} jours : relance-le sur l’hôte avec « hibou essai-restauration ».")
    elif d.get("restauration_jamais"):
        prevoir.append("Aucun essai de restauration réussi : rien ne prouve encore que les sauvegardes marchent.")
    p += ["## À prévoir", ""] + ([f"- {x}" for x in prevoir] or ["Rien de particulier."])
    if d.get("partiel"):
        p += ["", "Mois en cours : nombres provisoires."]
    return "\n".join(p) + "\n"


# --- relevé ------------------------------------------------------------------
def requete(q, quand):
    u = f"{PROM or 'http://localhost:9090'}/api/v1/query?" + urllib.parse.urlencode({"query": q, "time": int(quand)})
    if PROM:
        r = json.load(urllib.request.urlopen(u, timeout=120))
    else:
        r = json.loads(subprocess.run(["docker", "exec", "hibou-forge-prometheus-1", "wget", "-qO-", u], capture_output=True, text=True, timeout=120, check=True).stdout)
    return [(x["metric"], float(x["value"][1])) for x in r["data"]["result"] if x["value"][1] != "NaN"]


def un(b, sql, *v):
    return b.execute(sql, v).fetchone()[0] or 0


def bases(debut, fin):
    """Nombres tirés des bases : exacts pour n'importe quel mois passé."""
    d = {}
    ouvrir = lambda f: sqlite3.connect(f"file:{f}?mode=ro", uri=True, timeout=60)
    if os.path.exists(CHAT):
        b = ouvrir(CHAT)
        ou = "FROM chat_message m JOIN user u ON u.id = m.user_id WHERE m.role = 'user' AND m.created_at >= ? AND m.created_at < ? AND u.email NOT LIKE 'essai-%'"
        d["questions"], d["personnes_chat"] = un(b, f"SELECT count(*) {ou}", debut, fin), un(b, f"SELECT count(DISTINCT m.user_id) {ou}", debut, fin)
        b.close()
    codes = [f for f in glob.glob(os.path.join(OPENCODE, "*", "share", "opencode", "opencode.db")) if not os.path.relpath(f, OPENCODE).startswith("essai-")]
    if codes:
        n = []
        for f in codes:
            try:
                b = ouvrir(f)
                # OpenCode 2 a ses propres tables et laisse les anciennes, figées. Une demande faite à un sous-agent ne compte pas.
                demandes = "session_message WHERE type = 'user' AND session_id IN (SELECT id FROM session_v2 WHERE parent_id IS NULL)" \
                    if un(b, "SELECT count(*) FROM sqlite_master WHERE name = 'session_v2'") else "message WHERE json_extract(data, '$.role') = 'user'"
                n.append(un(b, f"SELECT count(*) FROM {demandes} AND time_created >= ? AND time_created < ?", debut * 1000, fin * 1000))
                b.close()
            except sqlite3.Error:   # base d'une autre version d'OpenCode : un total partiel tromperait
                n = None
                break
        d["demandes_code"], d["personnes_code"] = (None, None) if n is None else (sum(n), sum(x > 0 for x in n))
    if os.path.exists(FORGEJO):
        b = ouvrir(FORGEJO)
        docs = os.environ.get("HIBOU_USAGE_DOCS", "hibou-docs")
        pr = "SELECT count(*) FROM pull_request p JOIN repository r ON r.id = p.base_repo_id WHERE p.has_merged = 1 AND p.merged_unix >= ? AND p.merged_unix < ? AND r.lower_name"
        # Dossier de conformité, dépendances… : ouvertes par Hibou, ce n'est pas l'équipe qui écrit.
        d["documents"] = un(b, f"{pr} = ? AND p.head_branch NOT LIKE 'conformite/%' AND p.head_branch NOT LIKE 'hibou/%'", debut, fin, docs)
        d["fusions"] = un(b, f"{pr} NOT IN (?, 'hibou-nuit')", debut, fin, docs)
        d["tickets"] = un(b, "SELECT count(*) FROM issue i JOIN repository r ON r.id = i.repo_id WHERE i.is_pull = 0 AND i.is_closed = 1 AND i.closed_unix >= ? AND i.closed_unix < ? AND r.lower_name != 'hibou-nuit'", debut, fin)
        b.close()
    return d


def mesures(debut, fin, machines):
    """Nombres tirés de Prometheus : les 30 derniers jours du mois, il ne garde pas plus."""
    d, n = {}, min(RETENTION, max(1, round((fin - debut) / 86400)))
    def section(f):
        try:
            f()
        except Exception as x:   # noqa: BLE001  une mesure absente n'empêche pas le bilan
            print(f"{f.__name__} : {x.__class__.__name__}", file=sys.stderr)
    def disponibilite():
        # Heures sans aucune mesure (forge arrêtée) comptées comme une coupure, depuis la première mesure.
        x = 'min by (service) (hibou_service_actif{detail=""})'
        premiers = {m["service"]: v for m, v in requete(f"min_over_time(timestamp({x})[{n}d:5m])", fin)}
        d["disponibilite"] = {m["service"]: min(100.0, 100 * v / max(1, (fin - max(premiers[m["service"]], fin - n * 86400)) // 300))
                              for m, v in requete(f"sum_over_time(({x})[{n}d:5m])", fin) if m["service"] in premiers}
    def alertes():
        r = requete(f'count(max_over_time(ALERTS{{alertstate="firing"}}[{n}d]))', fin)
        d["alertes"] = r[0][1] if r else 0
    def energie():
        for nom, m in (("serveurs", "hibou_serveur_puissance_watts"), ("cartes", "nvidia_smi_power_draw_watts")):
            r = requete(f"sum(sum_over_time({m}[{n}d:1m])) / 60000", fin)
            if r:
                d["energie"], d["mesure_energie"] = r[0][1], nom
                return
    def disques():
        libre = {(m["instance"], m["mountpoint"]): v for m, v in requete(f"node_filesystem_avail_bytes{{{RESEAU}}}", fin)}
        pente = {(m["instance"], m["mountpoint"]): v for m, v in requete(f"deriv(node_filesystem_avail_bytes{{{RESEAU}}}[14d])", fin)}
        d["disques"] = [(machines.get(i.split(":")[0], i.split(":")[0]), p, q) for (i, p), l in libre.items() if (q := disque_plein(l, pente.get((i, p)), fin))]
    def restauration():
        r = requete("max(hibou_essai_restauration_derniere_reussite_timestamp)", fin)
        if r and r[0][1]:
            d["restauration"] = int((fin - r[0][1]) // 86400)
        elif r or requete('hibou_sauvegarde_derniere_reussite_timestamp{type="forgejo"}', fin):
            d["restauration_jamais"] = True
    for f in (disponibilite, alertes, energie, disques, restauration):
        section(f)
    return d


def releve(mois, maintenant):
    debut, fin = bornes(mois)
    d = bases(debut, fin)
    if fin > maintenant:
        d["partiel"], fin = True, maintenant
    try:   # adresse → « forge », « doc », « dev »
        machines = {ip: r.lower() for r, ip in re.findall(r"^HIBOU_IP_(FORGE|DOC|DEV)=['\"]?([0-9.]+)", open("/usr/local/lib/hibou/config.env").read(), re.M)}
    except OSError:
        machines = {}
    if maintenant - fin < 3 * 86400:   # plus tard, Prometheus n'a plus tout le mois
        d.update(mesures(debut, fin, machines))
    else:
        d.update({k: v for k, v in garde(mois).items() if k not in d})
    return d


def garde(mois):
    try:
        return json.load(open(os.path.join(DOSSIER, mois + ".json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def main():
    maintenant = time.time()
    courant = time.strftime("%Y-%m", time.localtime(maintenant))
    choisi = next((a for a in sys.argv[1:] if re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", a)), None)
    mois = choisi or (courant if "--afficher" in sys.argv else precedent(courant))
    if mois > courant:
        sys.exit("Ce mois n'a pas commencé.")
    d, avant = releve(mois, maintenant), precedent(mois)
    a = {**garde(avant), **bases(*bornes(avant))}
    if not any(a.get(k) for k in ("questions", "demandes_code", "fusions", "documents", "tickets", "disponibilite")):
        a = {}   # Hibou n'était pas encore là : pas de colonne de zéros
    titre, texte = f"Hibou en {en_lettres(mois)}", page(mois, d, a)
    if "--afficher" in sys.argv:
        print(f"# {titre}\n\n{texte}")
        return
    os.makedirs(DOSSIER, mode=0o700, exist_ok=True)
    for nom, contenu in ((mois + ".json", json.dumps(d, ensure_ascii=False).encode()), (mois + ".md", f"# {titre}\n\n{texte}".encode()), (mois + ".pdf", None)):
        if contenu is None:
            r = subprocess.run(["/usr/local/bin/hibou-conformite", "--rendre", titre], input=texte.encode(), capture_output=True)
            if r.returncode or not r.stdout.startswith(b"%PDF"):
                print("PDF impossible (chat arrêté ou absent), bilan gardé en texte :", r.stderr.decode(errors="replace")[-200:].strip(), file=sys.stderr)
                continue
            contenu = r.stdout
        with open(os.path.join(DOSSIER, nom), "wb") as f:
            f.write(contenu)
    subprocess.run(["docker", "exec", "hibou-forge-ntfy-1", "ntfy", "publish", "--quiet", "--title", titre, "http://localhost/hibou",
                    texte.split("\n", 1)[0] + "\nLe bilan complet est dans la page d’administration."], capture_output=True, timeout=60)
    print(f"{titre} : " + ", ".join(sorted(glob.glob(os.path.join(DOSSIER, mois + ".[mp]d*")))))


def autotest():
    assert precedent("2026-01") == "2025-12" and precedent("2026-12") == "2026-11" and en_lettres("2026-08") == "août 2026"
    d, f = bornes("2026-12")
    assert datetime.datetime.fromtimestamp(f) == datetime.datetime(2027, 1, 1) and d < f == bornes("2027-01")[0]
    assert nombre(None) == "non mesuré" and nombre(12345) == "12 345" and nombre(2.34, "kWh") == "2,3 kWh"
    assert ecart(110, 100) == "+10 %" and ecart(90, 100) == "−10 %" and ecart(5, 5) == "pareil" and ecart(5, 0) == "" == ecart(None, 3)
    assert disque_plein(1000, -1, 0) == 1000 and disque_plein(1000, 1, 0) is None and disque_plein(1e12, -1, 0) is None and disque_plein(5, None, 0) is None
    j = 86400
    t = page("2026-11", {"questions": 1200, "personnes_chat": 8, "documents": 1, "fusions": 0, "tickets": 4, "disponibilite": {"Le chat": 98.5, "La forge": 100.0}, "alertes": 2,
                         "energie": 310.4, "disques": [("doc", "/", 400 * j), ("forge", "/srv", 300 * j)], "restauration": 55}, {"questions": 1000, "disponibilite": {}})
    assert "8 personnes ont utilisé le chat, pour 1 200 questions. La documentation a reçu 1 publication. Service le moins disponible : le chat, 98,5 % du temps." in t, t
    assert "| Questions, chat | 1 200 | 1 000 | +20 % |" in t and "Hibou · Code" not in t and t.index("de forge sera plein") < t.index("de doc sera plein") and "il y a 55 jours" in t
    vide = page("2026-11", {}, {})
    assert "Rien de particulier." in vide and "non mesuré" in vide and "None" not in vide, vide
    assert "| Demandes, Hibou · Code | non mesuré | 5 |  |" in page("2026-11", {"personnes_code": None, "demandes_code": None}, {"demandes_code": 5})
    print("bilan : autotest réussi")


if __name__ == "__main__":
    autotest() if "--autotest" in sys.argv else main()
