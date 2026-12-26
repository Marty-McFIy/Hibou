# Hibou · Infra (0.35.0, N850 à N855) : carte du réseau, en lecture seule.
# Trois lectures, faites après celles des équipements, le balayage en premier :
#  - voisins : LLDP et CDP, tables ARP et d'adresses MAC des équipements déclarés (SNMP ou SSH) → qui est branché sur quel port ;
#  - Proxmox : nœuds, et adresses MAC des VM pour leur donner un nom ;
#  - balayage des seules plages autorisées par « hibou nuit balayage » : un ping, quelques ports TCP ouverts puis refermés sans
#    rien envoyer, le nom dans le DNS. Aucun mot de passe ni communauté n'est essayé sur un appareil non déclaré.
# Une adresse vue dans une table mais hors des plages autorisées est comptée, jamais listée.
# De la carte viennent aussi ce qu'une coupure toucherait, le plan d'adresses et l'annonce des nouveaux appareils.
# Résultat : RESEAU.md et ADRESSES.md dans hibou-nuit chaque nuit, reseau.json pour le chat (filtre « Parc matériel »), et la page docs/infrastructure/reseau.md de hibou-docs en pull request.
# Ce qu'un appareil dit de lui-même (nom, port, modèle) est une donnée non fiable : propre() la réduit avant tout usage.
import base64, concurrent.futures, datetime, errno, hashlib, ipaddress, json, os, re, select, socket, subprocess, time, urllib.error

ETAT = os.environ.get("HIBOU_RESEAU", "/srv/hibou/nuit/reseau.json")
CHAT = os.environ.get("HIBOU_RESEAU_CHAT", "/srv/hibou/parc/reseau.json")
OUI = "/usr/lib/udev/hwdb.d/20-OUI.hwdb"          # constructeurs par adresse MAC : base de l'IEEE livrée avec Ubuntu (udev)
DOCS, PAGE, BRANCHE = "hibou/hibou-docs", "docs/infrastructure/reseau.md", "hibou-infra/reseau"
ADRESSES, FILS, GARDE, SCHEMA = 4096, 32, 30, 120  # adresses balayées, à la fois, jours gardés sans être vu, cases du schéma
VIVANT = (22, 80, 443, 445)                        # essayés quand le ping reste sans réponse
INDICES = {22: "SSH", 23: "Telnet", 80: "web", 443: "web", 445: "partage Windows", 554: "caméra", 631: "impression", 3389: "bureau Windows", 8006: "Proxmox"}
# Pas de port 9100 : certaines imprimantes impriment une page à chaque connexion.
SSH = {"show": (("show lldp neighbors detail", "show lldp neighbor-info detail"), ("show cdp neighbors detail",),
                ("show ip arp", "show arp"), ("show mac address-table", "show mac-address-table", "show ethernet-switching table")),
       "display": (("display lldp neighbor-information verbose", "display lldp neighbor"), ("display arp",), ("display mac-address",)),
       "linux": (("ip neigh",),)}
MAC = re.compile(r"(?<![0-9A-Fa-f:.-])(?:[0-9A-Fa-f]{2}([:-])(?:[0-9A-Fa-f]{2}\1){4}[0-9A-Fa-f]{2}|[0-9A-Fa-f]{4}([.-])[0-9A-Fa-f]{4}\2[0-9A-Fa-f]{4})(?![0-9A-Fa-f:.-])")
IP = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
PORT = re.compile(r"[A-Za-z][A-Za-z-]*\d+(?:/\d+)+(?:\.\d+)?|\d+/\d+(?:/\d+)*|(?:Po|Port-channel|Trk|lag|ae|Eth-Trunk|BAGG|Et|Eth|Gi|Te)\d+", re.I)
COURTS = (("hundredgigabitethernet", "Hu"), ("fortygigabitethernet", "Fo"), ("twentyfivegige", "Twe"), ("ten-gigabitethernet", "Te"),
          ("tengigabitethernet", "Te"), ("gigabitethernet", "Gi"), ("fastethernet", "Fa"), ("ethernet", "Et"), ("port-channel", "Po"))
BANALS = {"", "switch", "router", "localhost", "localhost.localdomain", "ubuntu", "debian", "raspberrypi", "null", "none", "unknown"}


# ─── Lire ce qui vient du réseau (fonctions pures) ───────────────────────────────────────────────────────────────────
def propre(v, n=60):
    """Texte annoncé par un appareil → lettres, chiffres et ponctuation simple : ni Markdown, ni HTML, ni mention."""
    return " ".join("".join(x if x.isalnum() or x in " ._:/+-," else " " for x in str(v or "")).split())[:n].strip(" -,")


def mac(v):
    x = re.sub(r"[^0-9a-f]", "", v.hex() if isinstance(v, bytes) else str(v).lower())
    ok = len(x) == 12 and x != "0" * 12 and not int(x[:2], 16) & 1       # ni vide, ni diffusion
    return ":".join(x[i:i + 2] for i in range(0, 12, 2)) if ok else ""


def ip(v):
    """IPv4 d'un appareil, vide si elle ne désigne personne."""
    try:
        a = ipaddress.IPv4Address(v)
    except ValueError:
        return ""
    return "" if a.is_loopback or a.is_multicast or a.is_unspecified or a.is_link_local or int(a) == 2 ** 32 - 1 else str(a)


def court(p):
    """GigabitEthernet1/0/1 → Gi1/0/1 ; ge-0/0/1.0 → ge-0/0/1."""
    p = re.sub(r"(?<=[A-Za-z]) (?=\d)", "", propre(p, 40))
    for long, bref in COURTS:
        if re.match(long + r"\d", p, re.I):
            return bref + p[len(long):]
    return re.sub(r"(?<=\d)\.0$", "", p)


def port_distant(ident, desc):
    """Port annoncé par un voisin : son nom, sinon sa description quand le nom est une adresse MAC ou un simple numéro."""
    ident = "" if MAC.fullmatch(str(ident).strip()) else court(ident)
    return ident if ident and not ident.isdigit() else court(desc) or ident


def nature(capacites):
    c = capacites.lower()
    for rx, n in ((r"phone|\bt\b", "téléphone"), (r"wlan|\bw\b|access point|trans-bridge", "borne Wi-Fi"), (r"bridge|switch|\bb\b", "commutateur"),
                  (r"router|\br\b", "routeur"), (r"station|host|\bs\b|\bh\b", "poste ou serveur")):
        if re.search(rx, c):
            return n
    return ""


def voisins_texte(t):
    """« show lldp|cdp neighbors detail » et « display lldp … verbose » → [voisin]. Syntaxes IOS, NX-OS, EOS, AOS-CX, Comware, VRP."""
    out, v, port = [], {}, ""

    def finir():
        if v.get("local") or port:
            m, ch = mac(v.get("chassis", "")) if MAC.fullmatch(v.get("chassis", "")) else "", v.get("chassis", "")
            if m or v.get("nom") or ch:
                out.append({"port": court(v.get("local") or port), "nom": propre(v.get("nom") or ("" if m else ch)), "mac": m, "ip": v.get("ip", ""),
                            "distant": port_distant(v.get("id", ""), v.get("desc", "")), "nature": nature(v.get("cap", "")),
                            "modele": propre(re.sub(r"^cisco\s+", "", v.get("plateforme", ""), flags=re.I))})
        v.clear()

    for l in t.splitlines():
        h = re.match(r"^\s*(?:Interface (\S+) detected \d+|(\S+) has \d+ neighbor|LLDP neighbor-information of port \d+\s*\[([^\]]+)\]|"
                     r"Local Intf\s*:\s*(\S+)|Port\s*:\s*(\S+)\s*$)", l, re.I)
        if h:
            if v:
                finir()
            port = next(x for x in h.groups() if x)
            continue
        c = re.match(r"^\s*(?:- )?([A-Za-z][A-Za-z0-9()\- ]*?)\s*:\s*(.*?)\s*$", l)
        if not c:
            continue
        k, x = " ".join(c[1].lower().replace("-", " ").split()), c[2].strip('"')
        k = re.sub(r"^neighbor (?=chassis|system|port|management)", "", k)
        if k in ("chassis id", "device id"):
            if "chassis" in v:
                finir()
            v["chassis"] = x
            if k == "device id":                 # CDP : le nom, parfois suivi du numéro de série entre parenthèses
                port, v["nom"] = "", re.sub(r"\(.*$", "", x)
        elif k == "local port id":
            v["local"] = x
        elif k == "interface":
            m = re.match(r"([^,]+),\s*Port ID[^:]*:\s*(.+)", x, re.I)
            if m:
                v["local"], v["id"] = m.groups()
        elif k in ("port id", "port description", "port desc"):
            v["id" if k == "port id" else "desc"] = "" if "not advertised" in x.lower() else x
        elif k in ("system name", "chassis name") and "not advertised" not in x.lower():
            v["nom"] = x or v.get("nom", "")
        elif k == "platform":
            v["plateforme"], _, cap = x.partition(",")
            v["cap"] = cap.partition(":")[2]
        elif re.fullmatch(r"enabled( system)? capabilities|(system|chassis) capabilities enabled", k):
            v["cap"] = x
        elif k in ("management address", "management address value", "ip", "ip address", "ipv4 address") and ip(x):
            v.setdefault("ip", ip(x))
    if v:
        finir()
    return out


def arp_texte(t):
    """Une adresse IP et une adresse MAC sur la même ligne → {ip: mac}. Même format pour « show ip arp », « display arp », « ip neigh »."""
    out = {}
    for l in t.splitlines():
        i, m = IP.search(l), MAC.search(l)
        if i and m and ip(i[0]) and mac(m[0]):
            out[ip(i[0])] = mac(m[0])
    return out


def mac_texte(t):
    """Table d'adresses MAC → [(mac, port)] ; les lignes sans port (CPU, routeur) sont laissées."""
    out = []
    for l in t.splitlines():
        m = MAC.search(l)
        p = [x for x in l[m.end():].split() if PORT.fullmatch(x)] if m else []
        if p and mac(m[0]):
            out.append((mac(m[0]), court(p[-1])))
    return out


def propres_ips(texte):
    """Adresses de l'équipement lui-même, lues dans sa configuration ou « ip -br address »."""
    return {x for x in map(ip, re.findall(r"^\s*ip address (\d[\d.]+)", texte, re.M) + re.findall(r"^\S+\s+(?:UP|DOWN|UNKNOWN)\s.*?(\d+\.[\d.]+)/\d+", texte, re.M)) if x}


def plages_valides(texte):
    """« 10.0.0.0/24,… » → (plages, None) ou ([], raison)."""
    out = []
    for x in filter(None, (y.strip() for y in texte.split(","))):
        try:
            r = ipaddress.IPv4Network(x, strict=False)
        except ValueError:
            return [], f"« {x} » n’est pas une plage IPv4 (exemple : 10.0.0.0/24)"
        if not any(r.subnet_of(ipaddress.IPv4Network(p)) for p in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
            return [], f"« {x} » n’est pas une plage privée : Hibou ne balaie que ton réseau"
        out.append(r)
    out = list(ipaddress.collapse_addresses(out))
    if sum(r.num_addresses for r in out) > ADRESSES:
        return [], f"plus de {ADRESSES} adresses au total (un /20) : autorise des plages plus petites"
    return [str(r) for r in out], None


def ports_texte(t):
    """« show interfaces status » → {port: branché, vide, coupé}, ports physiques seulement."""
    out = {}
    for l in t.splitlines():
        m = re.match(r"^\s*(\S+)\s.*?\b(connected|notconnect|notconnec|disabled|err-disabled|sfpAbsent|xcvrAbsen|inactive)\b", l)
        if m and re.fullmatch(r"(?!Po|Vl|Lo|Tu|mgmt)[A-Za-z-]+\d+(/\d+)*", m[1], re.I):
            out[court(m[1])] = {"connected": "branché", "disabled": "coupé", "err-disabled": "coupé"}.get(m[2], "vide")
    return out


# ─── Lire les équipements déclarés ───────────────────────────────────────────────────────────────────────────────────
def oid_valeurs(sortie):
    """snmpbulkwalk -On -Ox → {oid: bytes, int ou texte}."""
    out = {}
    for o, v in re.findall(r"^\.([\d.]+) = (.*?)(?=^\.[\d.]+ = |\Z)", sortie, re.M | re.S):
        t, _, x = v.strip().partition(": ")
        if t == "Hex-STRING":
            out[o] = bytes.fromhex("".join(x.split()))
        elif t in ("INTEGER", "Gauge32", "Counter32"):
            m = re.search(r"-?\d+", x)
            out[o] = int(m[0]) if m else 0
        elif t == "STRING":
            out[o] = x.strip('"').encode()
        elif t == "IpAddress":
            out[o] = x
    return out


def lire_snmp(e, colonne):
    """colonne(oid, communaute=None) → {suffixe: valeur}. → relevé d'un équipement."""
    ns = lambda b: b.decode("utf-8", "replace") if isinstance(b, bytes) else str(b)
    ports = {**colonne("1.3.6.1.2.1.2.2.1.2"), **{i: n for i, n in colonne("1.3.6.1.2.1.31.1.1.1.1").items() if n}}     # ifDescr, puis ifName
    r = {"noms": {ns(x) for x in colonne("1.3.6.1.2.1.1.5").values()}, "ips": set(filter(None, map(ip, colonne("1.3.6.1.2.1.4.20.1.1").values()))),
         "macs": {mac(x) for x in colonne("1.3.6.1.2.1.2.2.1.6").values() if isinstance(x, bytes)}, "complet": True, "voisins": [], "arp": {}, "table": []}
    admin, lien = colonne("1.3.6.1.2.1.2.2.1.7"), colonne("1.3.6.1.2.1.2.2.1.8")        # ports Ethernet : réglage, puis câble
    r["ports"] = {court(ns(ports.get(i, i))): "coupé" if admin.get(i) == 2 else "branché" if lien.get(i) == 1 else "vide"
                  for i, sorte in colonne("1.3.6.1.2.1.2.2.1.3").items() if sorte == 6}
    lldp, local = colonne("1.0.8802.1.1.2.1.4.1.1"), colonne("1.0.8802.1.1.2.1.3")
    r["macs"] |= {mac(x) for k, x in local.items() if k == "2.0" and isinstance(x, bytes) and len(x) == 6}
    r["macs"].discard("")
    gestion = {}
    for k in colonne("1.0.8802.1.1.2.1.4.2.1.3"):                  # index : temps.port.rang.famille(1 = IPv4).longueur.a.b.c.d
        x = k.split(".")
        if x[3:5] == ["1", "4"] and ip(".".join(x[5:9])):
            gestion.setdefault(".".join(x[1:3]), ip(".".join(x[5:9])))
    lignes = {}
    for k, x in lldp.items():
        col, _, index = k.partition(".")
        lignes.setdefault(index, {})[int(col)] = x
    bits = ("autre", "repeater", "bridge", "wlan", "router", "telephone", "docsis", "station")
    for index, x in lignes.items():
        _, p, rang = (index.split(".") + ["", ""])[:3]
        chassis, st = x.get(5, b""), x.get(4)
        m = mac(chassis) if st == 4 and isinstance(chassis, bytes) else ""
        ident = x.get(7, b"")
        nom_port = local.get(f"7.1.3.{p}", b"") if local.get(f"7.1.2.{p}") in (1, 2, 5) else b""
        r["voisins"].append({
            "port": court(ns(nom_port or ports.get(p) or local.get(f"7.1.4.{p}") or p)), "mac": m, "ip": gestion.get(f"{p}.{rang}", ""),
            "nom": propre(ns(x.get(9, b"")) or ("" if m else ns(chassis))),
            "distant": port_distant("" if x.get(6) == 3 else ns(ident), ns(x.get(8, b""))), "modele": "",
            "nature": nature(" ".join(b for i, b in enumerate(bits) if x.get(12) and x[12][0] & (0x80 >> i)) if isinstance(x.get(12), bytes) else "")})
    cdp, lignes = colonne("1.3.6.1.4.1.9.9.23.1.2.1.1"), {}
    for k, x in cdp.items():
        col, _, index = k.partition(".")
        lignes.setdefault(index, {})[int(col)] = x
    for index, x in lignes.items():
        c = int.from_bytes(x[9], "big") if isinstance(x.get(9), bytes) else 0
        a = x.get(4, b"")
        r["voisins"].append({
            "port": court(ns(ports.get(index.split(".")[0], index))), "nom": propre(re.sub(r"\(.*$", "", ns(x.get(6, b"")))), "mac": "",
            "ip": ip(".".join(map(str, a))) if isinstance(a, bytes) and len(a) == 4 else "", "distant": court(ns(x.get(7, b""))),
            "modele": propre(re.sub(r"^cisco\s+", "", ns(x.get(8, b"")), flags=re.I)),
            "nature": nature(" ".join(n for b, n in ((0x80, "phone"), (0x2, "trans-bridge"), (0x8, "switch"), (0x1, "router"), (0x10, "host")) if c & b))})
    for k, x in colonne("1.3.6.1.2.1.4.22.1.2").items():            # ifIndex.a.b.c.d
        a = ip(".".join(k.split(".")[1:]))
        if a and isinstance(x, bytes) and mac(x):
            r["arp"][a] = mac(x)

    def table(comm=None):
        pont = colonne("1.3.6.1.2.1.17.1.4.1.2", comm)               # port du pont → ifIndex
        n = lambda p: court(ns(ports.get(str(pont.get(str(p), "")), p)))
        for base, saut in (("1.3.6.1.2.1.17.4.3.1.2", 0), ("1.3.6.1.2.1.17.7.1.2.2.1.2", 1)):      # sans VLAN, puis par VLAN
            for k, p in colonne(base, comm).items():
                o = k.split(".")[saut:]
                m = mac(bytes(map(int, o))) if len(o) == 6 else ""
                if m and p:
                    r["table"].append((m, n(p)))
    table()
    for k, x in colonne("1.3.6.1.4.1.9.9.46.1.3.1.1.2").items():     # Cisco : une table par VLAN, sous « communauté@vlan »
        vlan = k.split(".")[-1]
        if x == 1 and vlan not in ("1", "1002", "1003", "1004", "1005"):
            table(f"{e['secret']}@{vlan}")
    r["table"] = sorted(set(r["table"]))
    return r


def lire_ssh(texte, commande):
    """texte : lecture déjà faite cette nuit ; commande(c) → sortie ou vide. → relevé d'un équipement."""
    sorte = "linux" if "## uname" in texte or "## ip " in texte else "display" if "## display" in texte else "show"
    noms = set(re.findall(r"^\s*(?:hostname|sysname|set system host-name)\s+\"?([\w.-]+)", texte, re.M))
    r = {"noms": noms, "ips": propres_ips(texte), "macs": set(), "complet": False, "voisins": [], "arp": {}, "table": [], "ports": ports_texte(texte)}
    for lot in SSH[sorte]:
        for c in lot:
            t = commande(c)
            if "lldp" in c or "cdp" in c:
                v = voisins_texte(t)
                r["voisins"] += v
            elif "arp" in c or "neigh" in c:
                v = arp_texte(t)
                r["arp"].update(v)
            else:
                v = mac_texte(t)
                r["table"] += v
            if v:
                break
    r["table"] = sorted(set(r["table"]))
    return r


def lire_equipement(e, texte, nuit):
    """→ relevé, ou None pour une API. Une panne de lecture lève une erreur : l'ancien relevé est gardé."""
    if e["type"] == "snmp":
        nuit.journal("nuit lecture snmp", f"{e['nom']} : voisins, tables ARP et MAC")

        def colonne(oid, comm=None):
            r = subprocess.run(["snmpbulkwalk", "-v2c", "-c", comm or e["secret"], "-m", "", "-On", "-Ox", "-t", "5", "-r", "1", e["adresse"], oid],
                               capture_output=True, text=True, timeout=300)
            if r.returncode and not comm:
                raise RuntimeError(r.stderr.strip()[:200] or "pas de réponse SNMP")
            return {k[len(oid) + 1:]: v for k, v in oid_valeurs(r.stdout).items() if k.startswith(oid + ".")}
        return lire_snmp(e, colonne)
    if e["type"] == "ssh":
        def commande(c):
            if nuit.arret():
                raise RuntimeError("arrêt d'urgence")
            nuit.journal("nuit lecture ssh", f"{e['nom']} : {c}")
            r = subprocess.run(nuit.commande_ssh(e) + [c], capture_output=True, text=True, timeout=120)
            if r.returncode == 255:
                raise RuntimeError("connexion SSH impossible")
            return r.stdout if r.returncode == 0 else ""
        return lire_ssh(texte, commande)
    return None


def lire_proxmox(c, nuit):
    """→ (nœuds [(nom, ip)], {mac: (VM, nœud)}, {mesure: % utilisé})."""
    p = c.get("proxmox") or {}
    if not p.get("url") or not p.get("jeton"):
        return [], {}, {}
    g = lambda x: nuit.http(p["url"].rstrip("/") + "/api2/json" + x, entetes={"Authorization": f"PVEAPIToken={p['jeton']}"}, verifier=False)["data"]
    nuit.journal("nuit lecture proxmox", "nœuds et adresses MAC des VM")
    noeuds = [(x["name"], ip(x.get("ip", ""))) for x in g("/cluster/status") if x.get("type") == "node"]
    vm, mesures = {}, {}
    for r in g("/cluster/resources"):
        if r.get("type") == "storage" and r.get("maxdisk"):          # un stockage partagé n'est compté qu'une fois
            mesures[f"Stockage {propre(r['storage'])}" + ("" if r.get("shared") else f" de {propre(r.get('node'))}")] = 100 * r.get("disk", 0) / r["maxdisk"]
        if r.get("type") == "node" and r.get("maxmem"):
            mesures[f"Mémoire de {propre(r['node'])}"] = 100 * r.get("mem", 0) / r["maxmem"]
        if r.get("type") not in ("qemu", "lxc"):
            continue
        try:
            conf = g(f"/nodes/{r['node']}/{r['type']}/{r['vmid']}/config")
        except (urllib.error.URLError, KeyError, ValueError):      # nœud éteint : ses VM restent sans nom
            continue
        for k, v in conf.items():
            m = MAC.search(str(v)) if re.fullmatch(r"net\d+", k) else None
            if m and mac(m[0]):
                vm[mac(m[0])] = (propre(r.get("name") or r["vmid"]), propre(r["node"]))
    return noeuds, vm, mesures


# ─── Balayer les plages autorisées ───────────────────────────────────────────────────────────────────────────────────
def essayer(a, ports, delai=1.0):
    """Ouvre puis referme une connexion sur chaque port, sans rien envoyer. → (ports ouverts, l'appareil a répondu)."""
    p, socks, ouverts, vivant = select.poll(), {}, [], False
    fin = time.monotonic() + delai
    try:
        for port in ports:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setblocking(False)
            socks[s.fileno()] = (s, port)
            if s.connect_ex((a, port)) in (0, errno.EINPROGRESS):
                p.register(s, select.POLLOUT)
        reste = len(socks)
        while reste and time.monotonic() < fin:
            for fd, _ in p.poll(max(0, (fin - time.monotonic()) * 1000)):
                p.unregister(fd)
                reste -= 1
                x = socks[fd][0].getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                vivant |= x in (0, errno.ECONNREFUSED)
                if x == 0:
                    ouverts.append(socks[fd][1])
    finally:
        for s, _ in socks.values():
            s.close()
    return sorted(ouverts), vivant


def mac_voisine(a):
    """Adresse MAC apprise par forge pour une IP de son propre réseau."""
    try:
        with open("/proc/net/arp") as f:
            x = next((l.split() for l in f if l.startswith(a + " ")), None)
    except OSError:
        return ""
    return mac(x[3]) if x and x[2] != "0x0" else ""


def sonder(a):
    """→ {mac, nom, ports} si quelqu'un répond à cette adresse, sinon None."""
    vivant = subprocess.run(["ping", "-n", "-c", "1", "-W", "1", a], capture_output=True).returncode == 0
    ouverts, repond = essayer(a, tuple(INDICES) if vivant else VIVANT)
    m = mac_voisine(a)
    if not (vivant or repond or m):
        return None
    try:
        nom = socket.gethostbyaddr(a)[0]
    except OSError:
        nom = ""
    return {"mac": m, "nom": propre(nom), "ports": ouverts}


def balayer(plages, continuer):
    """→ ({ip: réponse}, balayage terminé ?). Relit continuer() avant chaque adresse (arrêt d'urgence, fin de la plage horaire)."""
    adresses = [str(a) for p in plages for a in ipaddress.IPv4Network(p).hosts()]
    with concurrent.futures.ThreadPoolExecutor(FILS) as f:
        vus = list(f.map(lambda a: sonder(a) if continuer() else False, adresses))
    return {a: v for a, v in zip(adresses, vus) if v}, False not in vus


# ─── Assembler la carte (fonctions pures) ────────────────────────────────────────────────────────────────────────────
class Carte:
    """Appareils sans doublon : un même appareil est vu par son adresse MAC, son IP ou son nom."""

    def __init__(self):
        self.liste, self.par = [], {}

    def trouver(self, ips, macs, nom):
        loin = lambda x: bool(macs and x["macs"] and not macs & x["macs"])
        for m in sorted(macs):
            if ("mac", m) in self.par:
                return self.par["mac", m]
        for a in sorted(ips):
            x = self.par.get(("ip", a))
            if x and not (x["complet"] and loin(x)):
                return x
        x = self.par.get(("nom", nom.lower().split(".")[0])) if nom.lower() not in BANALS else None
        return x if x and not (loin(x) and (x["complet"] or not x["declare"])) else None

    def ajouter(self, ips=(), macs=(), noms=(), **infos):
        ips, macs, noms = {a for a in ips if a}, {m for m in macs if m}, [n for n in noms if n]
        x = next((y for y in (self.trouver(ips, macs, n) for n in noms or [""]) if y), None)
        if x is None:
            x = {"nom": "", "nature": "", "modele": "", "schema": False, "declare": False, "complet": False, "ips": set(), "macs": set(), "ports": [], "ou": None}
            self.liste.append(x)
        x["ips"] |= ips
        x["macs"] |= macs
        x["nom"] = x["nom"] or (noms[0] if noms else "")
        for k, v in infos.items():
            x[k] = x[k] or v
        for cle in [("mac", m) for m in macs] + [("ip", a) for a in ips] + [("nom", n.lower().split(".")[0]) for n in noms if n.lower() not in BANALS]:
            self.par.setdefault(cle, x)
        return x


def conflits(tables, plages):
    """Une adresse IP portée par deux adresses MAC la même nuit → {ip: [mac]}. Les adresses partagées exprès (VRRP, HSRP) sont laissées."""
    vus = {}
    for t in tables:
        for a, m in t.items():
            if m and not re.match(r"00:00:5e:00:0[12]|00:00:0c:07:ac|00:00:0c:9f:f", m) and any(ipaddress.IPv4Address(a) in ipaddress.IPv4Network(p) for p in plages):
                vus.setdefault(a, set()).add(m)
    return {a: sorted(m) for a, m in vus.items() if len(m) > 1}


def liens_uniques(vus):
    """Un même câble est vu des deux côtés : [(a, port a, b, port b annoncé)] → [{a, pa, b, pb}]."""
    out = []
    for a, pa, b, pb in vus:
        n = lambda p: p.lower()
        memes = [l for l in out if l["a"] is b and l["b"] is a]
        if any(l["a"] is a and l["b"] is b and n(l["pa"]) == n(pa) for l in out):
            continue                                                  # LLDP et CDP sur le même port
        l = next((l for l in memes if n(l["pb"]) == n(pa) or n(l["pa"]) == n(pb)), None)
        if l is None and len(memes) == 1 and sum(1 for x in vus if x[0] is a and x[2] is b) == 1 == sum(1 for x in vus if x[0] is b and x[2] is a):
            l = memes[0]                                              # un seul câble entre les deux, noms de ports différents
        if l:
            l["pb"] = pa                                              # le nom donné par l'équipement lui-même l'emporte
            continue
        out.append({"a": a, "pa": pa, "b": b, "pb": pb, "deduit": False})
    return out


def assembler(releves, equipements, noeuds, vm, balayage, plages, constructeur=lambda m: ""):
    """Relevés de la nuit → {appareils, liens, hors} ; hors : adresses vues dans une table mais hors des plages autorisées."""
    c, declares, vus = Carte(), {}, []
    for e in equipements:                                            # {nom, ip, modele}
        r = releves.get(e["nom"]) or {}
        declares[e["nom"]] = c.ajouter([e["ip"], *r.get("ips", ())], r.get("macs", ()), [e["nom"], *sorted(r.get("noms", ()))],
                                       declare=True, schema=True, complet=r.get("complet", False), modele=e.get("modele", ""))
        declares[e["nom"]]["nom"] = e["nom"]
    for nom, a in noeuds:
        c.ajouter([a], (), [nom], schema=True, nature="hyperviseur Proxmox")
    arp = {}
    for r in releves.values():
        arp.update(r["arp"])
    for x in c.liste:                                                 # adresse MAC d'un équipement connu par son IP
        if not x["complet"]:
            x["macs"] |= {arp[a] for a in x["ips"] if a in arp}
            for m in x["macs"]:
                c.par.setdefault(("mac", m), x)
    for nom, r in releves.items():
        a = declares[nom]
        if r["table"] or any(v["nature"] != "téléphone" for v in r["voisins"]):
            a["nature"] = a["nature"] or "commutateur"
        for v in r["voisins"]:
            b = c.ajouter([v["ip"]], [v["mac"]], [v["nom"]], nature=v["nature"], modele=v["modele"], schema=v["nature"] not in ("téléphone", "poste ou serveur"))
            if b is a:
                continue
            if b["schema"]:
                vus.append((a, v["port"], b, v["distant"]))
            else:
                b["ou"] = (a, v["port"], 1)
    reseaux = [ipaddress.IPv4Network(p) for p in plages]
    permise = lambda a: any(ipaddress.IPv4Address(a) in r for r in reseaux)
    hors = {a for a in arp if ("ip", a) not in c.par and not permise(a)}
    for a in sorted({a for a in arp if permise(a)} | set(balayage), key=lambda a: int(ipaddress.IPv4Address(a))):
        s = balayage.get(a) or {"mac": "", "nom": "", "ports": []}
        m = s["mac"] or arp.get(a, "")
        nom_vm = vm.get(m, ("", ""))[0]
        x = c.ajouter([a], [m], [nom_vm or s["nom"]])
        x["ports"] = sorted(set(x["ports"]) | set(s["ports"]))
    liens = liens_uniques(vus)
    # Sur quel port : le port le moins partagé, hors des câbles entre deux équipements dont la table est lue.
    avec_table = {id(declares[n]) for n, r in releves.items() if r["table"]}
    montants = {(id(l[k]), l[p].lower()) for l in liens for k, p, o in (("a", "pa", "b"), ("b", "pb", "a")) if id(l[o]) in avec_table}
    par_port, ou = {}, {}
    for n, r in releves.items():
        for m, p in r["table"]:
            par_port.setdefault((n, p), set()).add(m)
    for (n, p), ms in par_port.items():
        if (id(declares[n]), p.lower()) in montants:
            continue
        for m in ms:
            if m not in ou or len(ms) < ou[m][2]:
                ou[m] = (declares[n], p, len(ms))
    lies = {id(l[k]) for l in liens for k in ("a", "b")}
    for x in c.liste:
        if x["ou"] is None:
            x["ou"] = min((ou[m] for m in x["macs"] if m in ou and ou[m][0] is not x), key=lambda o: o[2], default=None)
        if x["schema"] and x["ou"] and id(x) not in lies:
            liens.append({"a": x["ou"][0], "pa": x["ou"][1], "b": x, "pb": "", "deduit": True})
        hote = next((vm[m] for m in sorted(x["macs"]) if m in vm), None)
        if hote and not x["schema"]:
            x["nature"], x["ou"] = "VM", (None, hote[1], 1)
        ident = sorted(x["macs"])
        x["constructeur"] = next(filter(None, map(constructeur, ident)), "")
        x["cle"] = f"nom:{x['nom']}" if x["declare"] or x["nature"] == "hyperviseur Proxmox" else f"mac:{ident[0]}" if ident else f"ip:{min(x['ips'])}" if x["ips"] else f"nom:{x['nom']}"
    cle = lambda x: x["cle"]
    appareils = [{"cle": x["cle"], "nom": x["nom"], "nature": x["nature"], "modele": x["modele"], "constructeur": x["constructeur"], "schema": x["schema"],
                  "declare": x["declare"], "ips": sorted(x["ips"], key=lambda a: int(ipaddress.IPv4Address(a))), "macs": sorted(x["macs"]), "ports": x["ports"],
                  "ou": x["ou"] and [x["ou"][0] and cle(x["ou"][0]), x["ou"][1], x["ou"][2]]} for x in c.liste]
    return {"appareils": appareils, "liens": [{"a": cle(l["a"]), "pa": l["pa"], "b": cle(l["b"]), "pb": l["pb"], "deduit": l["deduit"]} for l in liens], "hors": len(hors),
            "conflits": {a: m for a, m in conflits([r["arp"] for r in releves.values()] + [{a: s["mac"] for a, s in balayage.items()}], plages).items()
                         if not any(x["complet"] and set(m) <= x["macs"] for x in c.liste)}}


def titre(x):
    return x["nom"] or (x["ips"] or x["macs"] or ["appareil sans nom"])[0]


def endroit(x, noms):
    o = x.get("ou")
    if not o:
        return ""
    if not o[0]:
        return f"VM sur {o[1]}"
    return f"{noms.get(o[0], '?')}, port {o[1]}" + (f" (partagé, {o[2]} adresses)" if o[2] > 1 else "")


def suivre(ancien, neuf, jour, plages, lus, declares):
    """Compare à la nuit précédente et garde ce qui n'a pas répondu cette nuit. → (carte, changements, anomalies, nouveaux appareils).
    lus : équipements dont les voisins ont été lus cette nuit ; sans lecture, leurs liens sont gardés."""
    premier = not ancien.get("appareils")
    index = {("mac", m): x for x in ancien.get("appareils", []) for m in x["macs"]} | {("ip", a): x for x in ancien.get("appareils", []) if not x["macs"] for a in x["ips"]} \
        | {("cle", x["cle"]): x for x in ancien.get("appareils", [])}
    # Sans adresse MAC cette nuit (table ARP vidée, autre réseau) : l'appareil déjà connu à cette adresse IP garde la sienne, il n'est pas nouveau.
    par_ip, prises, refaites = {a: x for x in ancien.get("appareils", []) if x["macs"] for a in x["ips"]}, {m for x in neuf["appareils"] for m in x["macs"]}, {}
    for x in neuf["appareils"]:
        v = next((par_ip[a] for a in x["ips"] if a in par_ip), None) if not x["macs"] else None
        if v and not prises & set(v["macs"]):
            x["macs"], x["constructeur"] = v["macs"], x["constructeur"] or v["constructeur"]
            prises |= set(v["macs"])
            if x["cle"].startswith("ip:") and v["cle"].startswith("mac:"):
                refaites[x["cle"]], x["cle"] = v["cle"], v["cle"]
    for l in neuf["liens"]:
        l["a"], l["b"] = refaites.get(l["a"], l["a"]), refaites.get(l["b"], l["b"])
    for x in neuf["appareils"]:
        if x["ou"]:
            x["ou"][0] = refaites.get(x["ou"][0], x["ou"][0])
    noms = {x["cle"]: titre(x) for x in ancien.get("appareils", []) + neuf["appareils"]}
    changements, anomalies, nouveaux, repris, remplace = [], [], [], set(), {}
    def detail(x):
        plus = ", ".join(v for v in [*x["ips"][:1], x["constructeur"], x["nature"]] if v and v != titre(x))
        return titre(x) + (f" ({plus})" if plus else "") + (f" : {endroit(x, noms)}" if endroit(x, noms) else "")
    for x in neuf["appareils"]:
        v = next((index[k] for k in [("cle", x["cle"])] + [("mac", m) for m in x["macs"]] + [("ip", a) for a in x["ips"]] if k in index), None)
        x["depuis"], x["vu"] = v["depuis"] if v else jour, jour
        if v:
            repris.add(v["cle"])
            remplace[v["cle"]] = x["cle"]
            if v.get("ou") and x["ou"] and v["ou"][0] and x["ou"][0] and v["ou"][:2] != x["ou"][:2]:
                changements.append(f"Déplacé : {titre(x)}, de {endroit(v, noms)} à {endroit(x, noms)}")
            for k in ("nom", "nature", "modele", "ou", "schema"):      # un voisin dont le switch est muet garde son nom et ses câbles (N842)
                x[k] = x[k] or v[k]
        elif not premier:
            nouveaux.append(detail(x))
    limite = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=GARDE)).isoformat()
    hier = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=2)).isoformat()
    reseaux = [ipaddress.IPv4Network(p) for p in plages]
    for v in ancien.get("appareils", []):
        if v["cle"] in repris or (v["declare"] and v["nom"] not in declares):
            continue
        if not v["schema"] and not (v["ou"] and v["nature"] in ("téléphone", "poste ou serveur")) \
                and not any(ipaddress.IPv4Address(a) in r for a in v["ips"] for r in reseaux):
            continue                                                  # plage retirée de l'autorisation : l'appareil sort de la carte
        aleatoire = not v["nom"] and v["macs"] and all(int(m[:2], 16) & 2 for m in v["macs"])      # adresse changée à chaque connexion
        if v["vu"] < (hier if aleatoire else limite):
            changements += [] if aleatoire else [f"Plus vu depuis le {v['vu']}, retiré : {detail(v)}"]
            continue
        neuf["appareils"].append(v)
    connus = {x["cle"]: x for x in neuf["appareils"]}
    clef = lambda l: frozenset([(l["a"], l["pa"].lower()), (l["b"], l["pb"].lower())])
    paires = {}
    for l in neuf["liens"]:
        l["vu"] = jour
        paires.setdefault(frozenset((l["a"], l["b"])), []).append(l)
    nommer = lambda l: f"{noms[l['a']]} {l['pa']} vers {noms[l['b']]} {l['pb']}".strip()
    avant = set()
    for l in ancien.get("liens", []):
        l = {**l, "a": remplace.get(l["a"], l["a"]), "b": remplace.get(l["b"], l["b"])}
        avant.add(clef(l))
        if l["a"] not in connus or l["b"] not in connus or any(clef(x) == clef(l) for x in paires.get(frozenset((l["a"], l["b"])), [])):
            continue
        cotes = [connus[k]["nom"] for k in (l["a"], l["b"]) if connus[k]["declare"]]
        if cotes and all(n in lus for n in cotes):
            (anomalies if len(cotes) == 2 and not l["deduit"] else changements).append(f"Lien réseau disparu : {nommer(l)}")
        elif l["vu"] >= limite:
            neuf["liens"].append(l)
    if not premier:
        changements += [f"Nouveau lien : {nommer(l)}" for l in neuf["liens"] if l["vu"] == jour and clef(l) not in avant and not l["deduit"]]
    neuf["appareils"].sort(key=lambda x: (not x["declare"], not x["schema"], [int(ipaddress.IPv4Address(a)) for a in x["ips"][:1]] or [2 ** 32], titre(x).lower()))
    anomalies += [f"Adresse {a} utilisée par deux appareils : {', '.join(m)}" for a, m in neuf["conflits"].items() if a not in ancien.get("conflits", {})]
    suivi = {p: ancien.get("suivi", {}).get(p, jour) for p in plages}      # une adresse n'est dite libre que depuis ce jour-là
    return {"date": jour, "plages": plages, "suivi": suivi, **neuf}, changements, anomalies, nouveaux


# ─── Et si ça tombe ? Plan d'adresses (fonctions pures) ──────────────────────────────────────────────────────────────
def isoles(carte, noeud=None, port=None):
    """Ce qui n'atteindrait plus le reste du réseau sans cet équipement, ou sans ce port de cet équipement. → [appareils]
    « Le reste » est le morceau qui garde un routeur, sinon le plus gros. Un second câble ou un autre chemin suffit à ne rien isoler."""
    ports = {(l[k], l[p].lower()): l for l in carte["liens"] for k, p in (("a", "pa"), ("b", "pb"))}
    coupe = ports.get((noeud, port.lower())) if port else None
    voisins = {x["cle"]: set() for x in carte["appareils"] if x["schema"]}
    for l in carte["liens"]:
        if l is not coupe:
            voisins[l["a"]].add(l["b"])
            voisins[l["b"]].add(l["a"])

    def morceau(depart, sans=None):
        vu, pile = set(), [depart]
        while pile:
            k = pile.pop()
            if k not in vu and k != sans:
                vu.add(k)
                pile += voisins[k]
        return vu
    par = {x["cle"]: x for x in carte["appareils"]}
    branches = {}
    for x in carte["appareils"]:
        if x["ou"]:                                                   # une VM est « branchée » sur son nœud Proxmox
            branches.setdefault(x["ou"][0] or f"nom:{x['ou'][1]}", []).append(x)
    departs = ([coupe["a"], coupe["b"]] if coupe else []) if port else sorted(voisins[noeud])
    morceaux = []
    for d in departs:
        if not any(d in m for m in morceaux):
            morceaux.append(morceau(d, None if port else noeud))
    poids = lambda m: (any(par[k]["nature"] == "routeur" for k in m), sum(1 + len(branches.get(k, [])) for k in m))
    perdus = set().union(*sorted(morceaux, key=poids)[:-1]) if morceaux else set()
    touches = [x for k in perdus for x in [par[k], *branches.get(k, [])]]
    touches += [x for x in branches.get(noeud, []) if not port or (x["ou"][0] and x["ou"][1].lower() == port.lower())]
    vus = {x["cle"]: x for x in touches if x["cle"] != noeud}
    return sorted(vus.values(), key=lambda x: (not x["schema"], titre(x).lower()))


def adresses(carte):
    """→ {plage: {total, prises: [(ip, appareil)], libres: [(début, fin)]}}. Sans réponse depuis GARDE jours : libre."""
    par_ip, out = {a: x for x in carte["appareils"] for a in x["ips"]}, {}
    for p in carte["plages"]:
        hotes = [str(a) for a in ipaddress.IPv4Network(p).hosts()]
        libres = []
        for a in hotes:
            if a in par_ip:
                continue
            n = int(ipaddress.IPv4Address(a))
            if libres and libres[-1][1] == n - 1:
                libres[-1][1] = n
            else:
                libres.append([n, n])
        out[p] = {"total": len(hotes), "prises": [(a, par_ip[a]) for a in hotes if a in par_ip],
                  "libres": [tuple(str(ipaddress.IPv4Address(n)) for n in x) for x in libres]}
    return out


def etendue(x):
    return x[0] if x[0] == x[1] else f"{x[0]} à {x[1]}"


def page_adresses(carte):
    """ADRESSES.md."""
    t = "# Plan d’adresses IP\n\nTenu à jour par Hibou · Infra sur les plages que tu lui as autorisées.\n\n"
    for p, r in adresses(carte).items():
        t += (f"## {p}\n\n{len(r['prises'])} adresse(s) utilisée(s) sur {r['total']}. Suivie depuis le {carte['suivi'][p]}.\n\n"
              f"Libres : {', '.join(map(etendue, r['libres'])) or 'aucune'}.\n\n")
        ici = [a for a in carte["conflits"] if any(a == b for b, _ in r["prises"])]
        if ici:
            t += "En conflit, une adresse pour deux appareils : " + " ; ".join(f"{a} ({', '.join(carte['conflits'][a])})" for a in ici) + ".\n\n"
        t += "| Adresse | Appareil | Nature | Vu le |\n| --- | --- | --- | --- |\n" + "".join(
            f"| {a} | {x['nom'] or x['constructeur'] or '—'} | {x['nature'] or '—'} | {x['vu']} |\n" for a, x in r["prises"]) + "\n"
    return t + (f"« Libre » : personne n’y a répondu depuis {GARDE} jours, ou depuis le début du suivi s’il est plus récent. Un appareil éteint n’y répond pas : "
                "vérifie aussi la plage de ton serveur DHCP.\n")


def pour_le_chat(carte, equipes, lien):
    """Ce que lit le filtre du chat : endroits, coupures et adresses libres déjà calculés, réponses exactes sans modèle."""
    noms = {x["cle"]: titre(x) for x in carte["appareils"]}
    bref = lambda xs: [titre(x) for x in xs]
    coupures = {}
    for x in carte["appareils"]:
        if x["schema"]:
            ports = {l[p] for l in carte["liens"] for k, p in (("a", "pa"), ("b", "pb")) if l[k] == x["cle"] and l[p]} | {y["ou"][1] for y in carte["appareils"] if y["ou"] and y["ou"][0] == x["cle"]}
            coupures[titre(x)] = {"tout": bref(isoles(carte, x["cle"])), "ports": {p: bref(isoles(carte, x["cle"], p)) for p in sorted(ports)}}
    return {"date": carte["date"], "equipes": equipes, "lien": lien, "plages": carte["plages"], "coupures": coupures,
            "appareils": [{"nom": titre(x), "nature": x["nature"], "ips": x["ips"], "macs": x["macs"], "modele": x["modele"] or x["constructeur"],
                           "endroit": endroit(x, noms), "vu": x["vu"], "cables": [f"port {l[p]} vers {noms[l[o]]}" + (f", port {l[q]}" if l[q] else "") for l in carte["liens"]
                                                                                 for k, p, o, q in (("a", "pa", "b", "pb"), ("b", "pb", "a", "pa")) if l[k] == x["cle"]]} for x in carte["appareils"]],
            "adresses": {p: {"total": r["total"], "utilisees": len(r["prises"]), "libres": [etendue(x) for x in r["libres"]], "depuis": carte["suivi"][p]} for p, r in adresses(carte).items()},
            "conflits": carte["conflits"]}


# ─── Dessiner ────────────────────────────────────────────────────────────────────────────────────────────────────────
def schema(carte):
    """Schéma Mermaid : équipements, câbles, et le nombre d'appareils branchés sur chacun."""
    noms = {x["cle"]: x for x in carte["appareils"]}
    poids = {}
    for l in carte["liens"]:
        for k in (l["a"], l["b"]):
            poids[k] = poids.get(k, 0) + 1
    tous = [x for x in carte["appareils"] if x["schema"]]
    cases = sorted(tous, key=lambda x: (not x["declare"], -poids.get(x["cle"], 0), titre(x).lower()))[:SCHEMA]
    ids, lignes = {x["cle"]: f"n{i}" for i, x in enumerate(cases, 1)}, ["flowchart LR"]
    formes = {"routeur": '(["%s"])', "borne Wi-Fi": '("%s")', "hyperviseur Proxmox": '[["%s"]]'}
    for x in cases:
        details = ", ".join(filter(None, [x["nature"], x["ips"][0] if x["ips"] else ""]))
        lignes.append(f"  {ids[x['cle']]}" + formes.get(x["nature"], '["%s"]') % (titre(x) + (f"<br/>{details}" if details else "")))
    groupes = {}
    for l in carte["liens"]:
        if l["a"] in ids and l["b"] in ids:
            groupes.setdefault((l["a"], l["b"], l["deduit"]), []).append(" – ".join(filter(None, [l["pa"], l["pb"]])))
    for (a, b, deduit), ports in groupes.items():
        ports = [p for p in ports if p]
        texte = "<br/>".join(ports) if len(ports) < 4 else f"{len(ports)} câbles"
        lignes.append(f"  {ids[a]} {'-.-' if deduit else '---'}" + (f'|"{texte}"|' if texte else "") + f" {ids[b]}")
    branches = {}
    for x in carte["appareils"]:
        if not x["schema"] and x["ou"] and x["ou"][0] in ids:
            branches[x["ou"][0]] = branches.get(x["ou"][0], 0) + 1
    for k, n in branches.items():
        lignes.append(f"  {ids[k]} --- {ids[k]}a(\"{n} appareil{'s' if n > 1 else ''}\")")
    return "\n".join(lignes), len(tous) - len(cases), noms


def page(carte, tete="", dates=True):
    """RESEAU.md (dates=True) ou la page de hibou-docs. Aucun texte brut du réseau : tout est passé par propre()."""
    dessin, absents, _ = schema(carte)
    noms = {x["cle"]: titre(x) for x in carte["appareils"]}
    c = lambda v: str(v or "—")
    date = lambda x: f" {x['vu']} |" if dates else ""
    indices = lambda x: x["nature"] or ", ".join(dict.fromkeys(INDICES[p] for p in x["ports"] if p in INDICES))
    ligne = lambda x: (f"| {titre(x)} | {c(indices(x))} | {c(', '.join(x['ips'][:4]))} | {c(', '.join(x['macs'][:2]))} | "
                       f"{c(x['modele'] or x['constructeur'])} | {c(endroit(x, noms))} |{date(x)}\n")
    col = ("| Appareil | Nature | Adresse IP | Adresse MAC | Modèle ou constructeur | Branché sur |" + (" Vu le |" if dates else "") + "\n"
           + "| --- " * (7 if dates else 6) + "|\n")
    infra, autres = [x for x in carte["appareils"] if x["schema"]], [x for x in carte["appareils"] if not x["schema"]]
    t = tete + "# Carte du réseau\n\nTenue à jour par Hibou · Infra, qui lit sans rien modifier. Une retouche à la main serait remplacée : garde tes notes dans une autre page.\n\n"
    t += "## Schéma\n\n" + (f"```mermaid\n{dessin}\n```\n\nTrait plein : câble annoncé par les équipements eux-mêmes. Pointillé : déduit des adresses MAC vues sur le port.\n\n" if infra else "Aucun équipement déclaré.\n\n")
    if absents:
        t += f"{absents} équipement(s) de plus dans le tableau, trop nombreux pour le schéma.\n\n"
    if carte["liens"]:
        t += "## Câbles entre équipements\n\n| De | Port | Vers | Port |" + (" Vu le |" if dates else "") + "\n" + "| --- " * (5 if dates else 4) + "|\n"
        t += "".join(f"| {noms[l['a']]} | {c(l['pa'])} | {noms[l['b']]} | {c(l['pb'])} |{date(l)}\n" for l in carte["liens"]) + "\n"
    if infra:
        t += "## Équipements\n\n" + col + "".join(map(ligne, infra)) + "\n"
    t += "## Autres appareils\n\n"
    if autres:
        t += col + "".join(map(ligne, autres)) + "\n"
    t += (f"Plages balayées : {', '.join(carte['plages'])}." if carte["plages"] else "Aucune plage balayée : `hibou nuit balayage <plages>` en autorise.")
    return t + (f" {carte['hors']} adresse(s) vue(s) hors de ces plages, non listée(s).\n" if carte.get("hors") and dates else "\n")


def empreintes(carte):
    """→ (équipements et câbles, autres appareils) : ce qui change vraiment, sans date ni adresse IP attribuée au hasard."""
    h = lambda v: hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest()[:12]
    return (h([[(x["nom"], x["nature"], x["modele"], x["ips"]) for x in carte["appareils"] if x["schema"]], sorted([l["a"], l["pa"], l["b"], l["pb"]] for l in carte["liens"])]),
            h([carte["plages"], sorted([x["cle"], x["nom"], (x["ou"] or [])[:2]] for x in carte["appareils"] if not x["schema"])]))


# ─── Publier ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def proposer_page(c, forge, carte, equipes, lien):
    """Page de hibou-docs en pull request, une seule ouverte à la fois. Équipements changés : tout de suite ; le reste : au plus
    une fois par semaine. → adresse si elle est à relire, sinon vide."""
    def lire(ref):
        try:
            r = forge(c, "GET", f"/repos/{DOCS}/contents/{PAGE}?ref={ref}")
        except urllib.error.HTTPError as x:
            if x.code != 404:
                raise
            return None, "", "", ""
        t = base64.b64decode(r["content"]).decode("utf-8", "replace")
        e = re.search(r"^empreinte: (\w+)-(\w+)$", t, re.M)
        d = re.search(r"^releve: (\S+)$", t, re.M)
        return r["sha"], *(e.groups() if e else ("", "")), d[1] if d else ""
    try:
        forge(c, "GET", f"/repos/{DOCS}")
    except urllib.error.HTTPError as x:
        if x.code == 404:                                             # installation sans documentation
            return ""
        raise
    infra, reste = empreintes(carte)
    semaine = (datetime.date.fromisoformat(carte["date"]) - datetime.timedelta(days=7)).isoformat()
    ouverte = next((p for p in forge(c, "GET", f"/repos/{DOCS}/pulls?state=open&limit=50") if p.get("head", {}).get("ref") == BRANCHE), None)
    sha, i, r, d = lire("main")
    if (i, r) == (infra, reste) or (not ouverte and i == infra and d > semaine):
        return ""
    qui = [e for e in equipes if e != "owners"] or ["owners"]         # les propriétaires lisent déjà tout
    tete = (f"---\ntitre: Carte du réseau\nequipes: {', '.join(qui)}\nrevue-mois: 120\nreleve: {carte['date']}\nempreinte: {infra}-{reste}\n---\n")
    corps = {"content": base64.b64encode(page(carte, tete, dates=False).encode()).decode(), "message": f"Carte du réseau relevée le {carte['date']}"}
    if ouverte:
        sha, i, r, _ = lire(BRANCHE)
        if (i, r) != (infra, reste):
            forge(c, "PUT" if sha else "POST", f"/repos/{DOCS}/contents/{PAGE}", corps={**corps, "branch": BRANCHE, **({"sha": sha} if sha else {})})
        return ouverte.get("html_url", "")
    try:                                                              # reste d'une pull request fermée ou fusionnée
        forge(c, "GET", f"/repos/{DOCS}/branches/{BRANCHE}")          # Forgejo 17 répond 500, et non 404, à l'effacement d'une branche absente
        forge(c, "DELETE", f"/repos/{DOCS}/branches/{BRANCHE}")
    except urllib.error.HTTPError as x:
        if x.code != 404:
            raise
    forge(c, "PUT" if sha else "POST", f"/repos/{DOCS}/contents/{PAGE}", corps={**corps, "branch": "main", "new_branch": BRANCHE, **({"sha": sha} if sha else {})})
    return forge(c, "POST", f"/repos/{DOCS}/pulls", corps={
        "head": BRANCHE, "base": "main", "title": "Carte du réseau",
        "body": f"Schéma et inventaire relevés par Hibou · Infra, en lecture seule. Page réservée sur le site et dans le chat à : {', '.join(qui)}. "
                f"Tant que cette pull request est ouverte, elle est mise à jour chaque nuit. Relevé complet, avec les dates : {lien or 'RESEAU.md de hibou-nuit'}."}).get("html_url", "")


def constructeurs(chemin=OUI):
    """→ fonction adresse MAC → constructeur (préfixe le plus long de la base IEEE)."""
    base = {}
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            for p, n in re.findall(r"^OUI:([0-9A-F]+)\*\n ID_OUI_FROM_DATABASE=(.+)$", f.read(), re.M):
                base[p] = propre(n, 40)
    except OSError:
        pass
    return lambda m: next((base[x] for x in (m.replace(":", "").upper()[:n] for n in (9, 7, 6)) if x in base), "")


def ecrire_json(chemin, doc):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin + ".tmp", "w") as f:
        json.dump(doc, f, ensure_ascii=False)
    os.replace(chemin + ".tmp", chemin)


def etat():
    try:
        with open(ETAT) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def inconnus(ancien, vus):
    """Adresses qui répondent et que la carte ne connaît pas, par adresse MAC, sinon par IP. Fonction pure."""
    macs = {m for x in ancien.get("appareils", []) for m in x["macs"]}
    ips = {a for x in ancien.get("appareils", []) for a in x["ips"]}
    return sorted(a for a, s in vus.items() if (s["mac"] not in macs if s["mac"] else a not in ips))


def passe(c, textes, nuit, continuer, equipes, lien, essai=False, vus=None):
    """textes : {équipement: lecture de la nuit} ; vus : balayage déjà fait. → (lignes du rapport, anomalies, échecs, nouveaux appareils).
    Pose dans c ce que le suivi réutilise : releves, carte, mesures."""
    jour, releves, echecs, ancien = datetime.date.today().isoformat(), {}, [], etat()
    # Le balayage d'abord : les appareils muets répondent, et les switchs apprennent sur quel port ils sont.
    plages, fini = c.get("balayage") or [], True
    if vus is None:
        vus = {}
        if plages and continuer():
            nuit.journal("nuit balayage", ", ".join(plages))
            vus, fini = balayer(plages, continuer)
    if not fini:
        echecs.append("balayage du réseau interrompu avant la fin (arrêt d'urgence ou fin de la plage horaire)")
    equipements = []
    for e in c.get("equipements", []):
        hote = re.sub(r"^\w+://|[:/].*$", "", e["adresse"])
        try:
            a = ip(hote) or ip(socket.gethostbyname(hote))
        except OSError:
            a = ""
        fiche = next((f for f in c.get("parc", []) if f["source"] == e["nom"]), {}) if e["type"] != "api" else {}
        equipements.append({"nom": e["nom"], "ip": a, "modele": propre(" ".join(filter(None, [fiche.get("constructeur"), fiche.get("modele")])))})
        if e["nom"] not in textes or not continuer():                 # déjà en échec cette nuit, ou plus le temps
            continue
        try:
            r = lire_equipement(e, textes[e["nom"]], nuit)
            if r is not None:
                releves[e["nom"]] = r
        except Exception as x:   # noqa: BLE001 — un équipement muet n'empêche pas la carte des autres
            echecs.append(f"{e['nom']} : voisins non lus ({str(x)[:120]})")
    noeuds, vm, mesures = [], {}, {}
    try:
        if continuer():
            noeuds, vm, mesures = lire_proxmox(c, nuit)
    except Exception as x:   # noqa: BLE001
        echecs.append(f"carte du réseau : Proxmox non lu ({x.__class__.__name__})")
    c.update(releves=releves, mesures=mesures)
    if not equipements and not plages:
        return [], [], echecs, []
    neuf = assembler(releves, equipements, noeuds, vm, vus, plages, constructeurs())
    carte, changements, anomalies, nouveaux = suivre(ancien, neuf, jour, plages, set(releves), {e["nom"] for e in equipements})
    c["carte"] = carte
    n = sum(x["schema"] for x in carte["appareils"])
    lignes = [f"- {n} équipement(s), {len(carte['liens'])} câble(s), {len(carte['appareils']) - n} autre(s) appareil(s) : {'[RESEAU.md](' + lien + ')' if lien else '`RESEAU.md`'}."]
    lignes += [f"- **Nouvel appareil** : {x}" for x in nouveaux[:15]] + ([f"- et {len(nouveaux) - 15} nouveaux appareils de plus"] if len(nouveaux) > 15 else [])
    lignes += [f"- {x}" for x in changements[:15]] + ([f"- et {len(changements) - 15} changement(s) de plus"] if len(changements) > 15 else [])
    if essai:
        print(page(carte))
        return lignes, anomalies, echecs, nouveaux
    nuit.ecrire_fichier(c, "RESEAU.md", page(carte), "Carte du réseau relevée cette nuit")
    if plages:
        nuit.ecrire_fichier(c, "ADRESSES.md", page_adresses(carte), "Plan d’adresses relevé cette nuit")
    ecrire_json(ETAT, carte)
    ecrire_json(CHAT, pour_le_chat(carte, equipes, lien))
    try:
        pr = proposer_page(c, nuit.forge, carte, equipes, lien)
        if pr:
            lignes.append(f"- Page de la documentation à relire : {pr}")
    except Exception as x:   # noqa: BLE001 — RESEAU.md est déjà à jour
        echecs.append(f"carte du réseau non proposée à la documentation ({x.__class__.__name__})")
    return lignes, anomalies, echecs, nouveaux


if os.environ.get("HIBOU_AUTOTEST"):
    assert plages_valides("10.0.0.7/25, 10.0.0.128/25") == (["10.0.0.0/24"], None) and plages_valides("8.8.8.0/24")[1] and plages_valides("10.0.0.0/8")[1] and plages_valides("x")[1]
    assert propre('sw1<script>|`@tous`](http://x)\n# titre') == "sw1 script tous http://x titre" and mac("0000.5e33.4455") == "00:00:5e:33:44:55" and not mac(b"\xff" * 6)
    assert [court(x) for x in ("GigabitEthernet1/0/1", "Gi 1/0/1", "ge-0/0/1.0", "1/1/3")] == ["Gi1/0/1", "Gi1/0/1", "ge-0/0/1", "1/1/3"]
    _ios = ("Local Intf: Gi1/0/48\nChassis id: 0000.5e33.4400\nPort id: Gi1/0/1\nPort Description: vers sw1\nSystem Name: sw2.exemple.lan\nSystem Capabilities: B,R\nEnabled Capabilities: B\n"
            "Management Addresses:\n    IP: 192.0.2.3\n{}\nLocal Intf: Gi1/0/5\nChassis id: 0000.5e33.9900\nPort id: 00005e339900\nSystem Name: tel-12\nEnabled Capabilities: B,T\n").format("-" * 40)
    _v = voisins_texte(_ios)
    assert [(v["port"], v["nom"], v["mac"], v["ip"], v["distant"], v["nature"]) for v in _v] == [("Gi1/0/48", "sw2.exemple.lan", "00:00:5e:33:44:00", "192.0.2.3", "Gi1/0/1", "commutateur"),
                                                                                              ("Gi1/0/5", "tel-12", "00:00:5e:33:99:00", "", "00005e339900", "téléphone")], _v
    for _t, _a in (("Chassis id: 0000.5e33.4400\nPort id: Ethernet1/2\nLocal Port id: Eth1/7\nSystem Name: n9k\nEnabled Capabilities: B, R\nManagement Address: 192.0.2.4\n", ("Eth1/7", "n9k", "Et1/2", "commutateur")),
                   ("Interface Ethernet3 detected 1 LLDP neighbors:\n\n  Neighbor 0000.5e33.4400/Ethernet9, age 12 seconds\n  - Chassis ID type: MAC address (4)\n    Chassis ID     : 0000.5e33.4400\n"
                    "  - Port ID type: Interface name(5)\n    Port ID     : \"Ethernet9\"\n  - System Name: \"eos2\"\n  - System Capabilities : Bridge, Router\n    Enabled Capabilities: Router\n", ("Et3", "eos2", "Et9", "routeur")),
                   ("Port                           : 1/1/3\nNeighbor Entries               : 1\nNeighbor Chassis-Name          : cx2\nNeighbor Chassis-ID            : 00:00:5e:33:44:00\n"
                    "Chassis Capabilities Enabled   : Bridge\nNeighbor Port-ID               : 1/1/9\n", ("1/1/3", "cx2", "1/1/9", "commutateur")),
                   ("LLDP neighbor-information of port 1[GigabitEthernet1/0/2]:\n Chassis type        : MAC address\n Chassis ID          : 0000-5e33-4400\n Port ID             : Ten-GigabitEthernet1/0/9\n"
                    " System name         : h3c\n System capabilities enabled   : Bridge,Router\n", ("Gi1/0/2", "h3c", "Te1/0/9", "commutateur")),
                   ("GigabitEthernet0/0/1 has 1 neighbor(s):\n\nNeighbor index :1\nChassis ID     :0000-5e33-4400\nPort ID        :GigabitEthernet0/0/2\nSystem name         :vrp\nSystem capabilities enabled   :bridge router\n",
                    ("Gi0/0/1", "vrp", "Gi0/0/2", "commutateur")),
                   ("Device ID: ap7.exemple.lan\nEntry address(es): \n  IP address: 192.0.2.9\nPlatform: cisco AIR-AP2802I,  Capabilities: Router Trans-Bridge \nInterface: GigabitEthernet1/0/9,  Port ID (outgoing port): GigabitEthernet0\n",
                    ("Gi1/0/9", "ap7.exemple.lan", "Gi0", "borne Wi-Fi"))):
        assert [(v["port"], v["nom"], v["distant"], v["nature"]) for v in voisins_texte(_t)] == [_a], (_a, voisins_texte(_t))
    assert arp_texte("Internet  192.0.2.5   12   0000.5e33.4455  ARPA   Vlan10\n192.0.2.6 dev eth0 lladdr 00:00:5e:33:44:66 REACHABLE\n192.0.2.7 dev eth0  FAILED") == {
        "192.0.2.5": "00:00:5e:33:44:55", "192.0.2.6": "00:00:5e:33:44:66"}
    assert mac_texte("  10    0000.5e33.4455    DYNAMIC     Gi1/0/5\n All    0100.0ccc.cccc    STATIC      CPU\n0000-5e33-4466   10   Learned   GigabitEthernet1/0/7   Y\n00:00:5e:33:44:77  20  dynamic  1/1/3") == [
        ("00:00:5e:33:44:55", "Gi1/0/5"), ("00:00:5e:33:44:66", "Gi1/0/7"), ("00:00:5e:33:44:77", "1/1/3")]
    assert oid_valeurs('.1.2.1 = Hex-STRING: 00 11 \n22 33 \n.1.2.2 = INTEGER: 7\n.1.2.3 = ""\n.1.2.4 = IpAddress: 192.0.2.1\n') == {"1.2.1": b"\0\x11\x22\x33", "1.2.2": 7, "1.2.4": "192.0.2.1"}
    # sw1 et sw2 déclarés, câble vu des deux côtés ; pc branché sur sw2, vu aussi par sw1 au bout du câble ; adresse hors plage non listée.
    _r = {"sw1": {"noms": set(), "ips": set(), "macs": set(), "complet": False, "voisins": voisins_texte(_ios), "arp": {"10.0.0.5": "00:00:5e:33:44:55", "10.99.0.9": "00:00:5e:33:44:99"},
                  "table": [("00:00:5e:33:44:55", "Gi1/0/48"), ("00:00:5e:33:44:01", "Gi1/0/48")]},
          "sw2": {"noms": set(), "ips": set(), "macs": set(), "complet": False, "arp": {}, "table": [("00:00:5e:33:44:55", "Gi1/0/9")],
                  "voisins": [{"port": "Gi1/0/1", "nom": "sw1", "mac": "", "ip": "", "distant": "uplink", "nature": "commutateur", "modele": ""}]}}
    _e = [{"nom": "sw1", "ip": "192.0.2.2"}, {"nom": "sw2", "ip": "192.0.2.3"}]
    _n = assembler(_r, _e, [("pve1", "192.0.2.10")], {"00:00:5e:33:44:77": ("web", "pve1")}, {"10.0.0.7": {"mac": "00:00:5e:33:44:77", "nom": "", "ports": [80]}}, ["10.0.0.0/24"])
    _c, _x, _a, _ = suivre({}, _n, "2026-12-01", ["10.0.0.0/24"], {"sw1", "sw2"}, {"sw1", "sw2"})
    _noms = {x["cle"]: titre(x) for x in _c["appareils"]}
    assert [(l["a"], l["pa"], l["b"], l["pb"]) for l in _c["liens"]] == [("nom:sw1", "Gi1/0/48", "nom:sw2", "Gi1/0/1")] and not _x and not _a and _c["hors"] == 1, _c["liens"]
    assert {titre(x): endroit(x, _noms) for x in _c["appareils"] if not x["schema"]} == {"tel-12": "sw1, port Gi1/0/5", "10.0.0.5": "sw2, port Gi1/0/9", "web": "VM sur pve1"}
    assert '---|"Gi1/0/48 – Gi1/0/1"|' in schema(_c)[0] and "10.99.0.9" not in page(_c)
    # Le lendemain : pc déplacé, sw1 muet (câble gardé) ; puis câble retiré des deux côtés (signalé) ; appareil oublié après 30 jours.
    _copie = lambda v: json.loads(json.dumps(v))
    _r2 = {"sw2": {**_r["sw2"], "voisins": [], "table": [("00:00:5e:33:44:55", "Gi1/0/12")]}}
    _n2 = assembler({"sw1": {**_r["sw1"], "table": []}, "sw2": _r2["sw2"]}, _e, [], {}, {}, ["10.0.0.0/24"])
    assert suivre(_copie(_c), _n2, "2026-12-02", ["10.0.0.0/24"], {"sw1", "sw2"}, {"sw1", "sw2"})[1:] == (["Déplacé : 10.0.0.5, de sw2, port Gi1/0/9 à sw2, port Gi1/0/12"], [], [])
    _c3, _x3, _a3, _ = suivre(_copie(_c), assembler({}, _e, [], {}, {}, ["10.0.0.0/24"]), "2026-12-02", ["10.0.0.0/24"], set(), {"sw1", "sw2"})
    assert len(_c3["liens"]) == 1 and not _a3 and empreintes(_c3) == empreintes(_c), (_x3, _a3)
    _c4, _, _a4, _ = suivre(_copie(_c), assembler({n: {**r, "voisins": []} for n, r in _r.items()}, _e, [], {}, {}, []), "2026-12-02", [], {"sw1", "sw2"}, {"sw1", "sw2"})
    assert _a4 == ["Lien réseau disparu : sw1 Gi1/0/48 vers sw2 Gi1/0/1"] and "10.0.0.5" not in [titre(x) for x in _c4["appareils"]], _a4
    _a1 = {"sw1": {**_r["sw1"], "voisins": []}}     # N842 : sw2 seul annonce le câble, puis se tait
    _z = suivre({}, assembler({**_r, **_a1}, _e, [], {}, {}, []), "2026-12-01", [], {"sw1", "sw2"}, {"sw1", "sw2"})[0]
    _y = suivre(_copie(_z), assembler(_a1, _e, [], {}, {}, []), "2026-12-02", [], {"sw1"}, {"sw1", "sw2"})
    assert len(_y[0]["liens"]) == 1 and not _y[1] and not _y[2], _y
    assert not [x for x in suivre(_copie(_c), assembler({}, _e, [], {}, {}, ["10.0.0.0/24"]), "2027-02-01", ["10.0.0.0/24"], set(), {"sw1", "sw2"})[0]["appareils"] if not x["declare"]]
    # Nouvel appareil ; conflit d'adresse ; coupures ; adresses libres.
    _n5 = assembler(_r, _e, [], {}, {"10.0.0.8": {"mac": "00:00:5e:33:44:88", "nom": "", "ports": [23]}, "10.0.0.5": {"mac": "00:00:5e:33:44:89", "nom": "", "ports": []}}, ["10.0.0.0/24"])
    _c5, _, _a5, _n5 = suivre(_copie(_c), _n5, "2026-12-02", ["10.0.0.0/24"], {"sw1", "sw2"}, {"sw1", "sw2"})
    assert _n5 == ["10.0.0.5", "10.0.0.8"] and _a5 == ["Adresse 10.0.0.5 utilisée par deux appareils : 00:00:5e:33:44:55, 00:00:5e:33:44:89"], (_n5, _a5)
    # N842 : la borne n'est connue que par sw1 ; il est muet, elle répond au balayage : son câble reste, et le chat garde sa carte.
    _b = {"10.0.0.9": {"mac": "", "nom": "", "ports": [80]}}
    _v = {"port": "Gi1/0/7", "nom": "borne", "mac": "00:00:5e:33:44:07", "ip": "10.0.0.9", "distant": "eth0", "nature": "borne Wi-Fi", "modele": ""}
    _c8 = suivre({}, assembler({"sw1": {**_r["sw1"], "voisins": [_v]}}, _e, [], {}, _b, ["10.0.0.0/24"]), "2026-12-01", ["10.0.0.0/24"], {"sw1"}, {"sw1", "sw2"})[0]
    _c8 = suivre(_copie(_c8), assembler({}, _e, [], {}, _b, ["10.0.0.0/24"]), "2026-12-02", ["10.0.0.0/24"], set(), {"sw1", "sw2"})[0]
    assert pour_le_chat(_c8, [], "")["coupures"]["sw1"]["ports"]["Gi1/0/7"] == ["borne"]
    # Table ARP vidée, puis revenue : ni nouvel appareil, ni doublon (constaté sur le banc virtuel, N853).
    _muet = assembler({}, _e, [], {}, {"10.0.0.5": {"mac": "", "nom": "", "ports": []}, "10.0.0.6": {"mac": "", "nom": "", "ports": []}}, ["10.0.0.0/24"])
    _c6, _, _, _n6 = suivre(_copie(_c), _muet, "2026-12-02", ["10.0.0.0/24"], set(), {"sw1", "sw2"})
    assert _n6 == ["10.0.0.6"] and [(x["cle"], endroit(x, _noms)) for x in _c6["appareils"] if "10.0.0.5" in x["ips"]] == [("mac:00:00:5e:33:44:55", "sw2, port Gi1/0/9")]
    _revenu = assembler({}, _e, [], {}, {"10.0.0.6": {"mac": "00:00:5e:33:44:66", "nom": "", "ports": []}}, ["10.0.0.0/24"])
    _c7, _, _, _n7 = suivre(_copie(_c6), _revenu, "2026-12-03", ["10.0.0.0/24"], set(), {"sw1", "sw2"})
    assert not _n7 and [x["cle"] for x in _c7["appareils"] if "10.0.0.6" in x["ips"]] == ["mac:00:00:5e:33:44:66"]
    assert inconnus(_c, {"10.0.0.5": {"mac": "00:00:5e:33:44:55"}, "10.0.0.9": {"mac": ""}, "10.0.0.7": {"mac": "00:00:5e:33:44:01"}}) == ["10.0.0.7", "10.0.0.9"]
    _l = adresses(_c)["10.0.0.0/24"]
    assert (_l["total"], len(_l["prises"]), [etendue(x) for x in _l["libres"]]) == (254, 2, ["10.0.0.1 à 10.0.0.4", "10.0.0.6", "10.0.0.8 à 10.0.0.254"]), _l
    _app = lambda n, ou=None, nature="commutateur", schema=True: {"cle": "nom:" + n, "nom": n, "nature": nature, "schema": schema, "declare": schema, "ips": [], "macs": [], "ou": ou}
    _lien = lambda a, pa, b, pb: {"a": "nom:" + a, "pa": pa, "b": "nom:" + b, "pb": pb, "deduit": False}
    _k = {"appareils": [_app("r", nature="routeur"), _app("c"), _app("e1"), _app("e2"), _app("p", nature="hyperviseur Proxmox"), _app("pc", ["nom:e1", "Gi5", 1], "", False), _app("vm", [None, "p", 1], "VM", False)],
          "liens": [_lien("r", "g0", "c", "g1"), _lien("c", "g2", "e1", "g1"), _lien("c", "g3", "e2", "g1"), _lien("c", "g4", "e2", "g2"), _lien("e2", "g9", "p", "")]}
    _i = lambda *a: [x["nom"] for x in isoles(_k, *a)]
    assert _i("nom:e1") == ["pc"] and _i("nom:c") == ["e1", "e2", "p", "pc", "vm"] and _i("nom:p") == ["vm"] and _i("nom:r") == []
    assert _i("nom:c", "g2") == ["e1", "pc"] and _i("nom:c", "g3") == [] and _i("nom:e1", "Gi5") == ["pc"] and _i("nom:e2", "g9") == ["p", "vm"] and _i("nom:e1", "Gi7") == []
    assert ports_texte("Port Name Status Vlan\nGi1/0/1  bureau 3  connected  10 a-full\nGi1/0/2            notconnect 1\nGi1/0/3  disabled 1\nPo1 connected trunk") == {"Gi1/0/1": "branché", "Gi1/0/2": "vide", "Gi1/0/3": "coupé"}
