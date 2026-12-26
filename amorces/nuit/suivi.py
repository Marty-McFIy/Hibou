# Hibou · Infra (0.35.0, N856 à N858) : ce que les lectures de la nuit disent de plus, sans rien demander d'autre aux équipements.
#  - configurations à corriger : Telnet, SNMP trop ouvert, mots de passe réversibles, ports laissés ouverts sans rien de branché ;
#  - dossier de remplacement de chaque commutateur : dernière configuration prête à poser, câbles, marche à suivre ;
#  - saturation à venir : stockages, mémoire, disques et ports, d'après leur évolution sur 60 jours.
# Résultat : SUIVI.md et remplacement/ dans hibou-nuit. Un défaut n'est annoncé qu'une fois dans le rapport ; la liste reste à jour.
# Rien n'est corrigé ici : une correction passe par un ticket « à préparer » (action typée), ou par une personne.
import datetime, hashlib, json, os, re, shutil, urllib.parse

ETAT = os.environ.get("HIBOU_SUIVI", "/srv/hibou/nuit/suivi.json")
OUBLI, FENETRE, RECUL, HORIZON = 30, 60, 14, 90     # jours : port vide, mesures gardées, mesures nécessaires, prévision la plus lointaine

# (expression sur une ligne, défaut, correction). Une communauté ou un mot de passe n'est jamais recopié.
REGLES = [(re.compile(x, re.M | re.I), d, c) for x, d, c in (
    (r"^\s+transport input (?:.*\btelnet\b.*|all)\s*$", "Telnet accepté : les mots de passe passent en clair", "line vty 0 15\n transport input ssh"),
    (r"^feature telnet\s*$", "Telnet accepté : les mots de passe passent en clair", "no feature telnet"),
    (r"^\s*telnet server enable\s*$", "Telnet accepté : les mots de passe passent en clair", "undo telnet server enable"),
    (r"^telnet-server\s*$|^ip telnet server\s*$", "Telnet accepté : les mots de passe passent en clair", "no telnet-server"),
    (r"^set system services telnet\b", "Telnet accepté : les mots de passe passent en clair", "delete system services telnet"),
    (r"^snmp-server community \"?(?:public|private)\b", "Communauté SNMP d’usine, connue de tous", "no snmp-server community <public ou private>\nsnmp-server community <nouvelle communauté> RO"),
    (r"^\s*snmp-agent community (?:read|write) (?:simple |cipher )?\"?(?:public|private)\b", "Communauté SNMP d’usine, connue de tous", "undo snmp-agent community <public ou private>"),
    (r"^set snmp community (?:public|private)\b", "Communauté SNMP d’usine, connue de tous", "delete snmp community <public ou private>"),
    (r"^snmp-server community \S+ (?:view \S+ )?(?:RW|unrestricted|manager unrestricted)\b|^\s*snmp-agent community write\b", "SNMP permet d’écrire", "Remets cette communauté en lecture seule (RO)"),
    (r"^ip http server\s*$", "Page web d’administration sans chiffrement", "no ip http server"),
    (r"^enable password\b", "Mot de passe d’administration réversible", "enable secret <nouveau mot de passe>\nno enable password"),
    (r"^username \S+ (?:privilege \d+ )?password (?:[07] )?\S", "Mot de passe de compte réversible", "username <compte> secret <nouveau mot de passe>"),
    (r"^ip ssh version 1\s*$", "SSH en version 1, cassée", "ip ssh version 2"))]
JETABLE = re.compile(r"^(Building configuration.*|Current configuration.*|Using \d+ .*|! Last configuration change.*|! NVRAM config.*|ntp clock-period .*|"
                     r"!Command:.*|!Running configuration last done.*|!Time:.*|: Saved)\s*$", re.I)


def configuration(texte):
    """Partie « configuration » d'une lecture SSH, vide s'il n'y en a pas. Fonction pure."""
    for s in ("\n" + texte).split("\n## ")[1:]:
        titre, _, corps = s.partition("\n")
        if re.match(r"(show (run|configuration)|display current)", titre) and "|" not in titre and not corps.startswith("(REFUSÉE"):
            return corps
    return ""


def controler(nom, e, conf, carte):
    """→ [(identifiant, défaut, correction)]. Fonction pure."""
    out = [(f"{nom}/{i}", d, c) for i, (rx, d, c) in enumerate(REGLES) if rx.search(conf)]
    vus, uniques = set(), []
    for x in out:
        if x[1] not in vus:
            vus.add(x[1])
            uniques.append(x)
    if e.get("type") == "snmp" and (e.get("secret") or "").lower() in ("public", "private"):
        uniques.append((f"{nom}/snmp", "Communauté SNMP d’usine, connue de tous", "Change-la sur l’équipement, puis « hibou nuit ajouter » avec la nouvelle"))
    fiche = next((x for x in (carte or {}).get("appareils", []) if x["declare"] and x["nom"] == nom), None)
    if fiche and 23 in fiche["ports"] and "Telnet accepté" not in "".join(vus):
        uniques.append((f"{nom}/telnet", "Telnet répond sur le réseau", "Coupe Telnet dans sa configuration et garde SSH"))
    return uniques


def ports_oublies(avant, releves, jour):
    """Ports allumés sans rien de branché : {équipement: {port: depuis}}. Une nuit sans lecture garde le compte. Fonction pure."""
    out = {n: dict(p) for n, p in avant.items()}
    for n, r in releves.items():
        out[n] = {p: avant.get(n, {}).get(p, jour) for p, etat in r.get("ports", {}).items() if etat == "vide"}
    return out


def fin_prevue(mesures, jour, plein=100):
    """[(date, %)] → (date où plein est atteint, points gagnés par jour), ou None. Droite des moindres carrés ; rien si la hausse est
    faible, irrégulière ou lointaine. Fonction pure."""
    j0 = datetime.date.fromisoformat(jour)
    pts = [((datetime.date.fromisoformat(d) - j0).days, v) for d, v in mesures]
    if len(pts) < RECUL or pts[-1][0] - pts[0][0] < RECUL - 1 or pts[-1][1] < 50:
        return None
    mx, my = sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
    sxx, syy = sum((x - mx) ** 2 for x, _ in pts), sum((y - my) ** 2 for _, y in pts)
    pente = sum((x - mx) * (y - my) for x, y in pts) / sxx
    if pente <= 0 or not syy or pente ** 2 * sxx / syy < 0.6 or pente * (pts[-1][0] - pts[0][0]) < 2:
        return None
    jours = max(0, (plein - pts[-1][1]) / pente)
    return ((j0 + datetime.timedelta(days=round(jours))).isoformat(), pente) if jours <= HORIZON else None


def disques_linux(nom, texte):
    """« df -hP » d'un Linux déclaré → {mesure: %}. Fonction pure."""
    return {f"Disque {m[1]} de {nom}": float(m[0]) for m in re.findall(r"^/dev/\S+\s+\S+\s+\S+\s+\S+\s+(\d+)%\s+(/\S*)$", texte, re.M) if not m[1].startswith(("/boot", "/snap"))}


def prometheus(nuit):
    """Disques et mémoire des machines de Hibou, déjà suivis par la supervision."""
    url = os.environ.get("HIBOU_NUIT_PROM")
    out = {}
    for nom, q in (("Disque {mountpoint} de {machine}", 'max by (machine, mountpoint) (100 * (1 - node_filesystem_avail_bytes{fstype!~"tmpfs|overlay|squashfs|fuse.*|vfat", mountpoint!~"/boot.*"} / node_filesystem_size_bytes))'),
                   ("Mémoire de {machine}", "max by (machine) (100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes))")):
        if url:
            for x in nuit.http(f"{url.rstrip('/')}/api/v1/query?query={urllib.parse.quote(q)}")["data"]["result"]:
                if x["metric"].get("machine"):
                    out[nom.format(**{"mountpoint": "", **x["metric"]})] = float(x["value"][1])
    return out


def pour_neuf(conf):
    """Configuration lue → prête à poser sur un commutateur neuf : sans les lignes d'affichage, interfaces rallumées. Fonction pure.
    « show running-config » ne dit pas « no shutdown » : sans cette ligne, une interface VLAN d'un IOS neuf resterait éteinte."""
    lignes = [l.rstrip() for l in conf.splitlines() if not JETABLE.match(l)]
    if not re.search(r"^interface Vlan", conf, re.M | re.I) or not re.search(r"^(version|hostname) ", conf, re.M):
        return "\n".join(lignes).strip() + "\n"
    out, bloc = [], None
    for l in lignes + [""]:
        if bloc is not None and not l.startswith(" "):
            if not any(x.strip() == "shutdown" for x in bloc):
                bloc.append(" no shutdown")
            out += bloc
            bloc = None
        if re.match(r"interface Vlan", l, re.I):
            bloc = [l]
        elif bloc is not None:
            bloc.append(l)
        else:
            out.append(l)
    return "\n".join(out).strip() + "\n"


def vlans_absents(conf):
    """VLAN donnés à des ports mais jamais créés dans la configuration (chez Cisco, ils vivent dans vlan.dat). Fonction pure."""
    def deplier(t):
        return {n for x in t.split(",") if x.strip().replace("-", "").isdigit() for a, _, b in [x.strip().partition("-")] for n in range(int(a), int(b or a) + 1)}
    utiles = set().union(set(), *(deplier(x) for x in re.findall(r"switchport (?:access|voice|trunk native) vlan (\d+)", conf)))
    crees = set().union(set(), *(deplier(x) for x in re.findall(r"^vlan ([\d,\-]+)", conf, re.M)))
    return sorted(utiles - crees - {1}) if "switchport" in conf else []


def dossier(nom, conf, date, carte, fiche):
    """remplacement/<nom>.md. Fonction pure."""
    x = next((a for a in (carte or {}).get("appareils", []) if a["declare"] and a["nom"] == nom), {"cle": None})
    noms = {a["cle"]: a["nom"] or (a["ips"] or a["macs"] or ["?"])[0] for a in (carte or {}).get("appareils", [])}
    cables = [(l[p], noms[l[o]], l[q]) for l in (carte or {}).get("liens", []) for k, p, o, q in (("a", "pa", "b", "pb"), ("b", "pb", "a", "pa")) if l[k] == x["cle"]]
    cables += [(a["ou"][1], noms[a["cle"]], "") for a in (carte or {}).get("appareils", []) if not a["schema"] and a["ou"] and a["ou"][0] == x["cle"]]
    absents, vieux = vlans_absents(conf), fiche or {}
    t = (f"# Remplacer {nom}\n\nPréparé par Hibou · Infra d’après la dernière lecture qui a changé, le {date}. Configuration à poser : [{nom}.cfg]({nom}.cfg).\n\n"
         f"| | |\n| --- | --- |\n| Modèle | {vieux.get('modele') or 'non lu'} |\n| Version | {vieux.get('version') or 'non lue'} |\n"
         f"| Numéro de série (pour la garantie) | {', '.join(vieux.get('series') or []) or 'non lu'} |\n| Adresse | {', '.join(x.get('ips', [])[:3]) or 'non lue'} |\n\n"
         "## Marche à suivre\n\n"
         "1. Prends le même modèle, avec autant de ports. Un autre modèle peut nommer ses ports autrement : corrige alors chaque ligne `interface` du fichier.\n"
         f"2. Mets-lui la même version logicielle{' (' + vieux['version'] + ')' if vieux.get('version') else ''}, ou une plus récente de la même branche.\n"
         "3. Branche-toi sur le port console, sans relier le commutateur au réseau : deux appareils à la même adresse se gêneraient.\n"
         + (f"4. Crée d’abord les VLAN {', '.join(map(str, absents))} : des ports les utilisent, mais la configuration lue ne les crée pas.\n" if absents else
            "4. Vérifie que les VLAN sont dans le fichier. S’ils venaient d’un autre commutateur (VTP), règle ce point d’abord.\n")
         + "5. Colle le contenu du fichier en mode configuration, puis relis les messages d’erreur un par un.\n"
         "6. Refais ce qui ne se copie pas : clés SSH (`crypto key generate rsa` chez Cisco), certificats, licences, et tout mot de passe masqué à la lecture.\n"
         "7. Éteins l’ancien, rebranche les câbles comme ci-dessous, puis enregistre la configuration.\n"
         f"8. Vérifie : `hibou nuit essai`, puis {nom} dans `RESEAU.md`. Hibou refusera sa nouvelle clé SSH tant que l’ancienne n’est pas oubliée : "
         f"`ssh-keygen -R {x.get('ips', ['<adresse>'])[0] if x.get('ips') else '<adresse>'} -f /srv/hibou/nuit/known_hosts` sur forge.\n\n## Câbles\n\n")
    return t + ("| Port | Vers | Port d’en face |\n| --- | --- | --- |\n" + "".join(f"| {a} | {b} | {c or '—'} |\n" for a, b, c in sorted(cables, key=lambda c: [int(n) for n in re.findall(r"\d+", c[0])]))
                if cables else "Aucun câble connu : relève-les avant de débrancher.\n")


def fichier(nom):
    return re.sub(r"[^A-Za-z0-9._-]", "_", nom)


def passe(c, lectures, nuit, essai=False):
    """lectures : [(nom, type, texte)] de la nuit. → lignes du rapport."""
    jour, carte = datetime.date.today().isoformat(), c.get("carte")
    try:
        with open(ETAT) as f:
            avant = json.load(f)
    except (OSError, ValueError):
        avant = {}
    declares, textes = {e["nom"]: e for e in c.get("equipements", [])}, {n: t for n, _, t in lectures}
    confs = {n: configuration(t) for n, t in textes.items()}
    fiches = {f["source"]: f for f in c.get("parc", [])}

    # 1. Configurations. Un équipement muet cette nuit garde ses défauts connus.
    defauts = {n: [list(x) for x in controler(n, declares[n], confs[n], carte)] if n in textes else avant.get("defauts", {}).get(n, []) for n in declares}
    connus = {x[0] for v in avant.get("defauts", {}).values() for x in v}
    neufs = [f"{n} : {x[1]}" for n, v in defauts.items() for x in v if x[0] not in connus]
    vides = {n: p for n, p in ports_oublies(avant.get("vides", {}), c.get("releves") or {}, jour).items() if n in declares}
    limite = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=OUBLI)).isoformat()
    oublies = {n: sorted((p for p, d in v.items() if d <= limite), key=lambda p: [int(x) for x in re.findall(r"\d+", p)]) for n, v in vides.items()}

    # 2. Saturation à venir.
    mesures = dict(c.get("mesures") or {})
    for n, t in textes.items():
        mesures.update(disques_linux(n, t))
    for n, r in (c.get("releves") or {}).items():
        if len(r.get("ports", {})) >= 8:
            mesures[f"Ports de {n}"] = 100 * sum(e == "branché" for e in r["ports"].values()) / len(r["ports"])
    try:
        mesures.update(prometheus(nuit))
    except Exception:   # noqa: BLE001 — supervision arrêtée : les autres mesures suffisent
        pass
    if not any(k.startswith("Disque / ") for k in mesures):
        d = shutil.disk_usage("/")
        mesures["Disque / de forge"] = 100 * d.used / d.total
    debut = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=FENETRE)).isoformat()
    histoire = {k: [x for x in v if debut <= x[0] < jour] for k, v in avant.get("mesures", {}).items()}
    for k, v in mesures.items():
        histoire.setdefault(k, []).append([jour, round(v, 1)])
    histoire = {k: v for k, v in histoire.items() if v}
    prevues = sorted((f[0], k, v[-1][1], f[1]) for k, v in histoire.items() if v[-1][0] == jour for f in [fin_prevue(v, jour, 100 if k.startswith("Ports") else 95)] if f)
    annonces = {k: d for k, d in avant.get("annonces", {}).items() if k in {p[1] for p in prevues}}
    semaine = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=7)).isoformat()
    fr = lambda d: f"{d[8:]}/{d[5:7]}/{d[:4]}"
    dire = lambda p: f"{p[1]} : {p[2]:.0f} %, plein vers le {fr(p[0])} au rythme actuel (+{f'{p[3]:.1f}'.replace('.', ',')} point par jour)"
    a_dire = [p for p in prevues if annonces.get(p[1], "") <= semaine]
    annonces.update({p[1]: jour for p in a_dire})

    # 3. Dossiers de remplacement : écrits seulement quand la configuration ou les câbles ont changé.
    lien = lambda n: f"[{n}](remplacement/{fichier(n)}.md)"
    prets, dates = [], avant.get("dossiers", {})
    for n, conf in confs.items():
        if "interface" not in conf.lower() or "## uname" in textes[n]:
            continue
        neuf = pour_neuf(conf)
        if not essai:
            corps = dossier(n, conf, "@DATE@", carte, fiches.get(n))
            empreinte = hashlib.sha256((neuf + corps).encode()).hexdigest()[:12]
            if dates.get(n, ["", ""])[0] != empreinte:
                dates[n] = [empreinte, jour]
                nuit.ecrire_fichier(c, f"remplacement/{fichier(n)}.cfg", neuf, f"Remplacement de {n} : configuration")
                nuit.ecrire_fichier(c, f"remplacement/{fichier(n)}.md", corps.replace("@DATE@", fr(jour)), f"Remplacement de {n} : marche à suivre")
    dates = {n: d for n, d in dates.items() if n in declares}
    prets = sorted(dates)

    page = ("# Suivi du réseau\n\nTenu à jour chaque nuit par Hibou · Infra. Rien n’est corrigé sans toi.\n\n## Configurations à corriger\n\n"
            + ("".join(f"### {n}\n\n" + "".join(f"- **{d}**. Correction :\n\n```text\n{k}\n```\n\n" for _, d, k in v) for n, v in defauts.items() if v) or "Rien à signaler.\n\n")
            + f"## Ports allumés sans rien de branché depuis {OUBLI} jours\n\n"
            + ("".join(f"- {n} : {', '.join(p)}\n" for n, p in oublies.items() if p) + "\nPour en couper un sur un commutateur lu en SSH, ouvre ici un ticket étiqueté « à préparer » : "
               "« Désactive le port … de … ». Hibou prépare la différence et le retour en arrière, tu valides.\n\n" if any(oublies.values()) else "Aucun.\n\n")
            + f"## Saturation à venir, dans les {HORIZON} jours\n\n" + ("".join(f"- {dire(p)}\n" for p in prevues) or f"Rien de prévu. Il faut {RECUL} jours de mesures pour se prononcer.\n") + "\n"
            + "## Remplacer un commutateur en panne\n\n" + ("".join(f"- {lien(n)}\n" for n in prets) or "Aucune configuration lue en SSH.\n"))
    muets = [n for n in prets if n not in textes]
    lignes = [f"- À corriger : {x}" for x in neufs[:10]] + ([f"- et {len(neufs) - 10} défaut(s) de plus"] if len(neufs) > 10 else [])
    neufs_ports = sum(len(p) for p in oublies.values()) - avant.get("oublies", 0)
    if neufs_ports > 0:
        lignes.append(f"- {sum(len(p) for p in oublies.values())} port(s) allumé(s) sans rien de branché depuis {OUBLI} jours")
    lignes += [f"- À prévoir : {dire(p)}" for p in a_dire[:5]]
    lignes += [f"- {n} ne répond pas. S’il est en panne, son remplacement est prêt : `remplacement/{fichier(n)}.md`" for n in muets]
    if lignes:
        lignes.append("- Détail et corrections : `SUIVI.md` de ce dépôt.")
    if essai:
        print(page)
        return lignes
    nuit.ecrire_fichier(c, "SUIVI.md", page, "Suivi du réseau")
    with open(ETAT + ".tmp", "w") as f:
        json.dump({"defauts": defauts, "vides": vides, "oublies": sum(len(p) for p in oublies.values()), "mesures": histoire, "annonces": annonces, "dossiers": dates}, f, ensure_ascii=False)
    os.replace(ETAT + ".tmp", ETAT)
    return lignes


if os.environ.get("HIBOU_AUTOTEST"):
    _C = ("Building configuration...\n\nCurrent configuration : 1234 bytes\n!\nversion 15.2\nhostname sw1\nenable password 7 0822\nusername a privilege 15 password 0 x\n!\nvlan 20\n name bureaux\n!\n"
          "interface GigabitEthernet1/0/1\n switchport access vlan 20\n switchport voice vlan 30\n!\ninterface Vlan10\n ip address 192.0.2.2 255.255.255.0\n!\ninterface Vlan20\n shutdown\n!\n"
          "ip http server\nsnmp-server community secretdusite RW\nline vty 0 4\n transport input telnet ssh\n!\nend\n")
    assert configuration(f"## show running-config\n{_C}\n## show version\nx") == _C.rstrip("\n") + "\n" and not configuration("## show run | include x\ny")
    _d = [x[1] for x in controler("sw1", {"type": "ssh"}, _C, None)]
    assert len(_d) == 5 and "secretdusite" not in str(controler("sw1", {"type": "ssh"}, _C, None)), _d
    assert not controler("sw2", {"type": "ssh"}, "no ip http server\nline vty 0 4\n transport input ssh\nsnmp-server community x RO\nenable secret 9 y\nusername a secret 9 z\n", None)
    assert controler("sw3", {"type": "snmp", "secret": "public"}, "", None) and not controler("sw3", {"type": "snmp", "secret": "autre"}, "", None)
    for _x in ("feature telnet", " telnet server enable", "set system services telnet", "set snmp community public authorization read-only", " snmp-agent community read public", "snmp-server community public RO"):
        assert len(controler("x", {"type": "ssh"}, _x + "\n", None)) == 1, _x
    _n = pour_neuf(_C)
    assert _n.startswith("!\nversion 15.2") and "255.255.255.0\n no shutdown\n!" in _n and "interface Vlan20\n shutdown\n!" in _n and _n.count("no shutdown") == 1, _n
    assert vlans_absents(_C) == [30] and vlans_absents(_C + "vlan 20-31\n") == [] and vlans_absents("set vlans x") == []
    assert ports_oublies({"a": {"1": "2026-01-01", "2": "2026-01-01"}, "b": {"3": "2026-01-01"}}, {"a": {"ports": {"1": "vide", "2": "branché", "4": "vide"}}}, "2026-02-01") == {
        "a": {"1": "2026-01-01", "4": "2026-02-01"}, "b": {"3": "2026-01-01"}}
    _j = lambda f, n=20: [((datetime.date(2026, 11, 30) - datetime.timedelta(days=n - 1 - i)).isoformat(), f(i)) for i in range(n)]
    _f = fin_prevue(_j(lambda i: 70 + i), "2026-11-30")
    assert _f[0] == "2026-12-11" and round(_f[1], 2) == 1, _f
    assert fin_prevue(_j(lambda i: 70 + i, 10), "2026-11-30") is None and fin_prevue(_j(lambda i: 80), "2026-11-30") is None and fin_prevue(_j(lambda i: 60 + (i * 7) % 11), "2026-11-30") is None
    assert fin_prevue(_j(lambda i: 90 - i), "2026-11-30") is None and fin_prevue(_j(lambda i: 50 + i / 5), "2026-11-30") is None
    assert disques_linux("srv", "/dev/sda1  50G  40G  10G  81% /\n/dev/sda15 100M 6M 99M 6% /boot/efi\ntmpfs 1G 0 1G 0% /run") == {"Disque / de srv": 81.0}
    _k = {"appareils": [{"cle": "nom:sw1", "nom": "sw1", "declare": True, "schema": True, "ips": ["192.0.2.2"], "macs": [], "ports": [23], "ou": None}, {"cle": "nom:c", "nom": "coeur", "declare": True, "schema": True, "ips": [], "macs": [], "ports": [], "ou": None}],
          "liens": [{"a": "nom:c", "pa": "Te1/1", "b": "nom:sw1", "pb": "Te1/0/49"}]}
    _t = dossier("sw1", _C, "01/12/2026", _k, {"modele": "M1", "version": "15.2", "series": ["S1"]})
    assert "| Te1/0/49 | coeur | Te1/1 |" in _t and "VLAN 30 :" in _t and "S1" in _t, _t
    assert controler("sw1", {"type": "ssh"}, "", _k) == [("sw1/telnet", "Telnet répond sur le réseau", "Coupe Telnet dans sa configuration et garde SSH")]
