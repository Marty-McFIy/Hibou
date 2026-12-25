# Hibou · Infra (0.34.0, N539) : parc matériel tiré des lectures de la nuit — numéro de série, modèle, micrologiciel.
# Rien de plus n'est demandé aux équipements : tout vient de ce que chaque lecture a rendu (show version, SNMP, API).
# Résultat : parc.json et PARC.md dans hibou-nuit, et /srv/hibou/parc/parc.json, lu par le chat (filtre « Parc matériel »).
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vulnerabilites   # noqa: E402

BASE = os.environ.get("HIBOU_VULNERABILITES", "/srv/hibou/vulnerabilites/nvd.json.gz")
SERIE = re.compile(r"(?:\b|_|(?<=[a-z]))(?:serial(?:[ _-]?(?:number|num|no\b\.?))?|service[ _-]?tag|s/n|processor board id)\"?\s*(?:[:=#]|(?<=number)|(?<=id)|(?<=num))\s*\"?([A-Z0-9][A-Z0-9-]{4,30})\b", re.I)
MODELE = re.compile(r"\b(?:hardware |chassis |product |system )?(?:model(?:[ _-]?(?:number|name|no))?|product[ _-]?name)\"?\s*[:=]\s*\"?([^\",\r\n]{2,50})", re.I)
FABRICANT = re.compile(r"\b(?:manufacturer|vendor|mfg(?:[ _-]?name)?)\"?\s*[:=]\s*\"?([^\",\r\n]{2,40})", re.I)
VERSIONS = [re.compile(r"\bjunos:?\s+(\d+\.\d+[RX]\d+(?:-S\d+)?)", re.I),                       # 21.4R1.12 : la compilation ne compte pas
            re.compile(r"\bforti\w+(?:-\w+)*\s+v(\d+(?:\.\d+)+)", re.I),
            re.compile(r"\b(?:software |firmware |system |os |nxos: |lifecycle controller )?(?:version|firmware(?:[ _-]?(?:version|revision))?)\"?\s*[:=,]?\s*\"?(?:[A-Z]{2}\.|v)?(\d[\w.()-]*\w\)?)", re.I)]
MARQUES = re.compile(r"\b(cisco|juniper|aruba|hewlett[ -]packard|hpe?|dell|fortinet|arista|mikrotik|ubiquiti|netgear|zyxel|tp-link|d-link|"
                     r"synology|qnap|vmware|palo alto|sonicwall|huawei|lenovo|supermicro|apc|eaton|axis|moxa|siemens)\b", re.I)
CLES = {"serie": ("serialnumber", "serial", "deviceservicetag", "servicetag", "chassisservicetag", "serialno"),
        "modele": ("model", "modelname", "devicemodel", "productname", "hardwaremodel"), "constructeur": ("manufacturer", "vendor", "devicemanufacturer"),
        "version": ("firmwareversion", "softwareversion", "osversion", "swversion", "firmware", "version"), "nom": ("devicename", "hostname", "name")}
RANG = {".1.3.6.1.2.1.47.1.1.1.1.10": "version", ".1.3.6.1.2.1.47.1.1.1.1.11": "serie", ".1.3.6.1.2.1.47.1.1.1.1.12": "constructeur",
        ".1.3.6.1.2.1.47.1.1.1.1.13": "modele"}


def objets(doc):
    """Tous les objets JSON qui portent un numéro de série → [{serie, modele, constructeur, version, nom}]. Fonction pure."""
    out = []
    if isinstance(doc, dict):
        plat = {re.sub(r"[^a-z]", "", k.lower()): v for k, v in doc.items() if isinstance(v, (str, int, float)) and not isinstance(v, bool)}
        r = {c: next((str(plat[k]).strip() for k in ks if str(plat.get(k) or "").strip()), "") for c, ks in CLES.items()}
        if r["serie"]:
            out.append(r)
        doc = list(doc.values())
    if isinstance(doc, list):
        for x in doc:
            out += objets(x) if isinstance(x, (dict, list)) else []
    return out


def entites(texte):
    """ENTITY-MIB (snmpwalk -On) → première pièce qui a un numéro de série : le châssis. Fonction pure."""
    pieces = {}
    for oid, i, v in re.findall(r"^(\.1\.3\.6\.1\.2\.1\.47\.1\.1\.1\.1\.1[0-3])\.(\d+) = STRING: \"?([^\"\n]*)\"?", texte, re.M):
        pieces.setdefault(int(i), {})[RANG[oid]] = v.strip()
    return next((pieces[i] for i in sorted(pieces) if pieces[i].get("serie")), {})


def premier(rx, t):
    m = rx.search(t)
    return m.group(1).strip().rstrip(".") if m else ""


def relever(nom, type_, texte, jour):
    """Lecture d'un équipement → fiches du parc (une, ou une par appareil quand une API en liste plusieurs). Fonction pure."""
    sections = [(s.split("\n", 1) + [""])[:2] for s in ("\n" + texte).split("\n## ")[1:]] or [["", texte]]
    if type_ == "api":
        fiches = []
        for titre, corps in sections:
            try:
                fiches += objets(json.loads(corps))
            except ValueError:
                continue
        return [{"nom": f["nom"] or nom, "source": nom, "constructeur": f["constructeur"], "modele": f["modele"], "series": [f["serie"]],
                 "logiciel": "", "version": f["version"], "lu": jour} for f in fiches]
    # La configuration n'est pas lue ici : « version 15.2 » y est plus vague, et une description peut contenir n'importe quoi.
    utile = "\n".join(c for t, c in sections if not re.search(r"config|interfaces", t, re.I))
    ent = entites(utile)
    systeme = next((l.strip().strip('"')[:120] for l in utile.splitlines() for rx, _ in vulnerabilites.SYSTEMES if re.search(rx, l, re.I)), "")
    systeme = re.sub(r"^\S+ = STRING: \"?", "", systeme) or premier(re.compile(r"^PRETTY_NAME=\"?([^\"\n]+)", re.M), utile)
    series = [s for s in ([ent["serie"]] if ent.get("serie") else []) + SERIE.findall(utile) if re.search(r"\d", s)]
    return [{"nom": nom, "source": nom, "constructeur": ent.get("constructeur") or premier(FABRICANT, utile) or premier(MARQUES, utile),
             "modele": ent.get("modele") or premier(MODELE, utile), "series": sorted(set(series), key=series.index)[:12], "logiciel": systeme,
             "version": next((v for v in (premier(rx, utile) for rx in VERSIONS) if v), "") or re.sub(r"^[A-Z]{2}\.(?=\d)", "", ent.get("version", "")), "lu": jour}]


def passe(lectures, jour, anciennes, equipes, lien):
    """Lectures de la nuit [(nom, type, texte)] → (parc, PARC.md, anomalies). Fonction pure, sauf la base lue sur le disque."""
    try:
        base = vulnerabilites.charger(BASE)
    except (OSError, ValueError):
        base = None
    fiches = reunir(anciennes, [f for l in lectures for f in relever(*l, jour)])
    anomalies = evaluer(fiches, anciennes, base)
    return {"date": jour, "base": base and base["date"], "equipes": equipes, "lien": lien, "fiches": fiches}, tableau(fiches, base), anomalies


def reunir(anciennes, nouvelles):
    """Fiches de la nuit + celles des sources non lues cette nuit (gardées, avec leur date). Fonction pure."""
    lues = {f["source"] for f in nouvelles}
    return sorted(nouvelles + [f for f in anciennes if f["source"] not in lues], key=lambda f: (f["nom"].lower(), f["series"]))


def evaluer(fiches, anciennes, base):
    """Pose « failles » sur chaque fiche ; → anomalies : ce qui est grave ou exploité et n'était pas connu la veille. Fonction pure."""
    avant = {(f["nom"], tuple(f["series"])): set((f.get("failles") or {}).get("graves", [])) for f in anciennes}
    anomalies = []
    for f in fiches:
        r = vulnerabilites.chercher(base, f) if base else None
        f["failles"] = None
        if r is None:
            continue
        graves = [x for x in r if x[2] or x[1] >= 9]
        f["failles"] = {"nombre": len(r), "exploitees": sum(x[2] for x in r), "base": base["date"], "graves": [x[0] for x in graves],
                        "premieres": [{"id": i, "score": s, "exploitee": bool(e), "resume": t} for i, s, e, t in r[:5]]}
        neuves = [x for x in graves if x[0] not in avant.get((f["nom"], tuple(f["series"])), set())]
        if neuves:
            anomalies.append(f"{f['nom']} ({f['version']}) : {len(neuves)} vulnérabilité(s) grave(s) connue(s) à vérifier, dont "
                             + ", ".join(x[0] + (" (déjà exploitée)" if x[2] else "") for x in neuves[:3]))
    return anomalies


def tableau(fiches, base):
    """PARC.md. Fonction pure."""
    c = lambda v: str(v or "—").replace("|", "\\|")
    def failles(f):
        x = f.get("failles")
        return "non vérifié" if x is None else f"{x['nombre']} possible(s), {x['exploitees']} déjà exploitée(s)" if x["nombre"] else "aucune connue"
    return ("# Parc matériel\n\nRelevé chaque nuit par Hibou · Infra. Vulnérabilités : " +
            (f"base du NIST embarquée, du {base['date']}" if base else "base absente du bundle") + ". « Possible » : la version est concernée, "
            "pas forcément ta configuration ; l’avis du constructeur tranche. « Non vérifié » : modèle ou version absent de la base.\n\n"
            "| Équipement | Constructeur | Modèle | Numéro de série | Version | Vulnérabilités | Lu le |\n| --- | --- | --- | --- | --- | --- | --- |\n" +
            "".join(f"| {c(f['nom'])} | {c(f['constructeur'])} | {c(f['modele'])} | {c(', '.join(f['series']))} | {c(f['version'])} | {failles(f)} | {f['lu']} |\n"
                    for f in fiches))


_S = """## show running-config
version 15.2
 description serial number: FAUX12345
## show version
Cisco IOS Software, C2960X Software (C2960X-UNIVERSALK9-M), Version 15.2(7)E3, RELEASE SOFTWARE (fc2)
Processor board ID FCW1234A5BC
Model number                    : WS-C2960X-48FPS-L
System serial number            : FCW1234A5BC
"""
_F = relever("sw1", "ssh", _S, "2026-12-24")[0]
assert (_F["version"], _F["modele"], _F["series"], _F["constructeur"]) == ("15.2(7)E3", "WS-C2960X-48FPS-L", ["FCW1234A5BC"], "Cisco"), _F
_F = relever("r1", "ssh", "## show version\nHostname: r1\nModel: ex4300-48t\nJunos: 21.4R1.12\n", "j")[0]
assert (_F["version"], _F["modele"]) == ("21.4R1", "ex4300-48t"), _F
_F = relever("fw", "ssh", "## get system status\nVersion: FortiGate-60F v7.0.10,build0450,230221 (GA.M)\nSerial-Number: FGT60FTK00000001\n", "j")[0]
assert (_F["version"], _F["series"]) == ("7.0.10", ["FGT60FTK00000001"]), _F
_F = relever("cx", "snmp", "## système\n.1.3.6.1.2.1.1.1.0 = STRING: Aruba JL635A FL.10.10.1000\n## matériel\n.1.3.6.1.2.1.47.1.1.1.1.10.1 = STRING: \"FL.10.10.1000\"\n"
             ".1.3.6.1.2.1.47.1.1.1.1.11.1 = STRING: \"SG00000001\"\n.1.3.6.1.2.1.47.1.1.1.1.13.1 = STRING: \"JL635A\"\n", "j")[0]
assert (_F["series"], _F["modele"], _F["constructeur"], _F["version"]) == (["SG00000001"], "JL635A", "Aruba", "10.10.1000"), _F
_F = relever("ome", "api", '## GET https://x/api\n{"value": [{"DeviceName": "srv1", "Model": "PowerEdge R750", "DeviceServiceTag": "ABC1234"}, {"Id": 2}]}', "j")
assert [(f["nom"], f["modele"], f["series"]) for f in _F] == [("srv1", "PowerEdge R750", ["ABC1234"])], _F
assert relever("l", "ssh", "## uname -a\nLinux l 6.1\n## cat /etc/os-release\nPRETTY_NAME=\"Debian GNU/Linux 12\"\n", "j")[0]["series"] == []
_B = {"date": "2026-12-01", "cves": {"CVE-1": [9.8, 1, "x"], "CVE-2": [5.0, 0, "y"]}, "produits": {"cisco:ios": [["CVE-1", ["15.2(7)e3"]], ["CVE-2", ["15.2(7)e3"]]]}}
_F = relever("sw1", "ssh", _S, "j")
assert len(evaluer(_F, [], _B)) == 1 and _F[0]["failles"]["nombre"] == 2 and evaluer(relever("sw1", "ssh", _S, "j"), _F, _B) == []
assert [f["nom"] for f in reunir(_F + relever("vieux", "ssh", "x", "hier"), relever("sw1", "ssh", _S, "j2"))] == ["sw1", "vieux"] and "1 déjà exploitée" in tableau(_F, _B)
