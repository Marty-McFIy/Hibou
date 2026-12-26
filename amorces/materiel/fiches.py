# Hibou : fiches des grands équipementiers livrées d'avance (N790). Source : bibliothèque publique de types d'équipements de NetBox
# (github.com/netbox-community/devicetype-library), versée au domaine public (CC0). Les PDF des constructeurs restent chez eux :
# plusieurs interdisent la copie automatique ou la redistribution. Seul leur lien est gardé, vers leur propre site.
# Rafraîchir, sur une machine connectée (pyyaml) :
#   git clone --depth 1 --filter=blob:none --sparse https://github.com/netbox-community/devicetype-library /tmp/dtl
#   git -C /tmp/dtl sparse-checkout set device-types && python3 amorces/materiel/fiches.py /tmp/dtl
import collections, os, pathlib, re, subprocess, sys, urllib.parse

# Dossier de la bibliothèque → domaines du constructeur (liens gardés).
MARQUES = {
    "Allied Telesis": ["alliedtelesis.com"], "APC": ["apc.com", "se.com", "schneider-electric.com"], "Arista": ["arista.com"],
    "Brocade": ["broadcom.com", "brocade.com"], "Check Point": ["checkpoint.com"], "Cisco": ["cisco.com", "meraki.com"],
    "D-Link": ["dlink.com", "dlink.eu"], "Dell": ["dell.com", "delltechnologies.com"], "Eaton": ["eaton.com"],
    "Extreme Networks": ["extremenetworks.com"], "F5": ["f5.com"], "Fortinet": ["fortinet.com"], "Fujitsu": ["fujitsu.com"],
    "HPE": ["hpe.com", "hp.com", "arubanetworks.com"], "Huawei": ["huawei.com"], "IBM": ["ibm.com"], "Juniper": ["juniper.net"],
    "Lenovo": ["lenovo.com"], "Mellanox": ["nvidia.com", "mellanox.com"], "MikroTik": ["mikrotik.com", "mt.lv"], "NetApp": ["netapp.com"],
    "Netgear": ["netgear.com"], "Palo Alto Networks": ["paloaltonetworks.com"], "QNAP": ["qnap.com"], "Ruckus": ["ruckuswireless.com", "commscope.com", "ruckusnetworks.com"],
    "SonicWall": ["sonicwall.com"], "Sophos": ["sophos.com"], "Stormshield": ["stormshield.com", "stormshield.eu"], "Supermicro": ["supermicro.com"],
    "Synology": ["synology.com"], "TP-Link": ["tp-link.com"], "Ubiquiti": ["ui.com", "ubnt.com"], "Vertiv": ["vertiv.com"],
    "WatchGuard": ["watchguard.com"], "Zyxel": ["zyxel.com"]}
CAGES = {"sfp": "SFP", "sfpp": "SFP+", "sfp28": "SFP28", "sfp56": "SFP56", "sfpdd": "SFP-DD", "qsfpp": "QSFP+", "qsfp28": "QSFP28", "qsfp56": "QSFP56",
         "qsfpdd": "QSFP-DD", "qsfp112": "QSFP112", "osfp": "OSFP", "dsfp": "DSFP", "gbic": "GBIC", "xfp": "XFP", "x2": "X2"}
NOMS = {"dc-terminal": "bornier continu", "hardwired": "câblage fixe", "rj-45": "RJ45", "8p8c": "RJ45", "de-9": "DE-9 (série)", "usb-a": "USB-A", "usb-b": "USB-B",
        "usb-c": "USB-C", "usb-mini-b": "USB mini-B", "usb-micro-b": "USB micro-B", "other": "autre", "other-wireless": "autre radio", "ieee802.15.1": "Bluetooth",
        "ieee802.11n": "Wi-Fi 4 (802.11n)", "ieee802.11ac": "Wi-Fi 5 (802.11ac)", "ieee802.11ax": "Wi-Fi 6 (802.11ax)", "ieee802.11be": "Wi-Fi 7 (802.11be)"}
POE = {"type1-ieee802.3af": "PoE 802.3af", "type2-ieee802.3at": "PoE+ 802.3at", "type3-ieee802.3bt": "PoE++ 802.3bt type 3", "type4-ieee802.3bt": "PoE++ 802.3bt type 4"}
AIR = {"front-to-rear": "avant vers arrière", "rear-to-front": "arrière vers avant", "left-to-right": "gauche vers droite", "right-to-left": "droite vers gauche",
       "side-to-rear": "côté vers arrière", "rear-to-side": "arrière vers côté", "bottom-to-top": "bas vers haut", "top-to-bottom": "haut vers bas",
       "passive": "sans ventilateur", "mixed": "mixte"}
KILO = {"kg": 1, "g": 0.001, "lb": 0.45359237, "oz": 0.028349523125}
SANS_PORT = ("virtual", "lag", "bridge")


def nombre(x, chiffres=2):
    return f"{float(x):.{chiffres}f}".rstrip("0").rstrip(".").replace(".", ",") if chiffres else str(round(float(x)))


def libelle(t):
    """« 10gbase-x-sfpp » → « SFP+ 10 Gbit/s ». Fonction pure."""
    t = str(t or "other").split(" ")[0]
    if t in NOMS:
        return NOMS[t]
    m = re.fullmatch(r"([\d.]+)(g|t)?base-x-(\w+)", t)
    if m and m.group(3) in CAGES:
        v, u = float(m.group(1)), m.group(2)
        v, u = (v / 1000, "g") if not u and v >= 1000 else (v, u)
        return f"{CAGES[m.group(3)]} {nombre(v)} {'Gbit/s' if u == 'g' else 'Tbit/s' if u == 't' else 'Mbit/s'}"
    m = re.fullmatch(r"([\d.]+)(g?)base-(t|tx)", t)
    if m:
        v, u = float(m.group(1)), m.group(2)
        v, u = (v / 1000, "g") if not u and v >= 1000 else (v, u)
        return f"RJ45 {nombre(v)} {'Gbit/s' if u else 'Mbit/s'}"
    m = re.fullmatch(r"(\d+)gfc-(\w+)", t)
    if m:
        return f"Fibre Channel {m.group(1)} Gbit/s ({CAGES.get(m.group(2), m.group(2))})"
    m = re.fullmatch(r"iec-60320-(c\d+)", t)
    return m.group(1).upper() if m else t.upper()


def compter(elements, nom=lambda e: libelle(e.get("type"))):
    c = collections.Counter(nom(e) for e in elements)
    return ", ".join(f"{n} × {k}" for k, n in c.items())


def propre(t):
    """Texte de la bibliothèque sur une ligne, sans ce qui ferait un titre, un lien ou une balise. Fonction pure."""
    return re.sub(r"\s+", " ", re.sub(r"[<>\[\]`|#*]", " ", str(t if t is not None else ""))).strip()[:120]


def liens(commentaire, domaines):
    r = []
    for u in re.findall(r"https?://[^\s)>\]\"'|]+", commentaire or ""):
        hote = (urllib.parse.urlsplit(u).hostname or "").lower()
        if any(hote == d or hote.endswith("." + d) for d in domaines) and u not in r:
            r.append(u)
    return r[:2]


def port(p):
    poe = "" if p.get("poe_mode") != "pse" else f" ({POE.get(p.get('poe_type'), 'PoE')})"
    return libelle(p.get("type")) + poe


def fiche(d, domaines):
    """Type d'équipement → fiche Markdown (une section). Fonction pure."""
    l = [f"## {propre(d['model'])}", ""]
    ref = propre(d.get("part_number"))
    if ref and ref != propre(d["model"]):
        l.append(f"- Référence : {ref}")
    if d.get("u_height"):
        l.append(f"- Hauteur : {nombre(d['u_height'])} U, {'pleine profondeur' if d.get('is_full_depth', True) else 'demi-profondeur'}")
    if d.get("weight") and d.get("weight_unit") in KILO:
        l.append(f"- Poids : {nombre(d['weight'] * KILO[d['weight_unit']])} kg")
    if d.get("airflow") in AIR:
        l.append(f"- Flux d'air : {AIR[d['airflow']]}")
    ports = [p for p in d.get("interfaces") or [] if p.get("type") not in SANS_PORT]
    for nom, lot in (("Ports", [p for p in ports if not p.get("mgmt_only")]), ("Administration", [p for p in ports if p.get("mgmt_only")])):
        if lot:
            l.append(f"- {nom} : {compter(lot, port)}")
    if any(p.get("poe_mode") == "pd" for p in ports):
        l.append("- Alimenté par le réseau : " + ", ".join(sorted({POE.get(p.get("poe_type"), "PoE") for p in ports if p.get("poe_mode") == "pd"})))
    if d.get("console-ports"):
        l.append(f"- Console : {compter(d['console-ports'])}")
    alim = d.get("power-ports") or []
    if alim:
        w = sorted({p["maximum_draw"] for p in alim if p.get("maximum_draw")})
        l.append(f"- Entrées d'alimentation : {compter(alim)}" + (f", {' ou '.join(map(str, w))} W au plus par entrée" if w else ""))
    if d.get("power-outlets"):
        l.append(f"- Prises de sortie : {compter(d['power-outlets'])}")
    baies = [propre(b.get("name")) for b in (d.get("module-bays") or []) + (d.get("device-bays") or [])]
    if baies:
        l.append(f"- Emplacements ({len(baies)}) : " + ", ".join(baies[:8]) + (" …" if len(baies) > 8 else ""))
    for u in liens(d.get("comments"), domaines):
        l.append(f"- Document du constructeur : <{u}>")
    return "\n".join(l) + "\n"


def construire(source, sortie):
    import yaml
    charge = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    version = subprocess.run(["git", "-C", source, "log", "-1", "--format=%cs, %h"], capture_output=True, text=True, check=True).stdout.strip()
    sortie.mkdir(exist_ok=True)
    total = 0
    for marque, domaines in MARQUES.items():
        types = [yaml.load(f.read_text(encoding="utf-8"), charge) for f in pathlib.Path(source, "device-types", marque).glob("*.y*ml")]
        if not types:
            raise SystemExit(f"{marque} : rien dans la bibliothèque, dossier renommé ?")
        types.sort(key=lambda d: (str(d["model"]).lower(), d["slug"]))
        tete = (f"# {marque} : fiches des équipements\n\n{len(types)} modèles. Fiches livrées avec Hibou et refaites à chaque mise à jour : ne les modifie pas ici.\n"
                f"Source : bibliothèque publique de NetBox, domaine public (CC0), version du {version}. Un doute : le document du constructeur fait foi.\n\n")
        nom = re.sub(r"[^a-z0-9]+", "-", marque.lower())
        (sortie / f"{nom}.md").write_text(tete + "\n".join(fiche(d, domaines) for d in types), encoding="utf-8")
        total += len(types)
    print(f"{total} fiches, {len(MARQUES)} marques, bibliothèque du {version}")


if os.environ.get("HIBOU_AUTOTEST"):
    assert [libelle(t) for t in ("1000base-t", "2.5gbase-t", "100base-tx", "10gbase-x-sfpp", "1000base-x-sfp", "1.6tbase-x-osfp", "iec-60320-c14", "32gfc-sfpp", None)] == \
        ["RJ45 1 Gbit/s", "RJ45 2,5 Gbit/s", "RJ45 100 Mbit/s", "SFP+ 10 Gbit/s", "SFP 1 Gbit/s", "OSFP 1,6 Tbit/s", "C14", "Fibre Channel 32 Gbit/s (SFP+)", "autre"]
    _f = fiche({"model": "XS 24P", "part_number": "XS24", "u_height": 1, "weight": 10, "weight_unit": "lb", "comments": "[a](https://ex.com/a.pdf) https://faux-ex.com/b http://ex.com.pirate.io/c https://ex.com@pirate/",
                "interfaces": [{"type": "1000base-t", "poe_mode": "pse", "poe_type": "type2-ieee802.3at"}] * 24 + [{"type": "virtual"}, {"type": "1000base-t", "mgmt_only": True}],
                "power-ports": [{"type": "iec-60320-c14", "maximum_draw": 400}]}, ["ex.com"])
    assert "- Ports : 24 × RJ45 1 Gbit/s (PoE+ 802.3at)\n- Administration : 1 × RJ45 1 Gbit/s\n" in _f and "4,54 kg" in _f and "400 W" in _f, _f
    assert _f.count("https://") == 1 and "<https://ex.com/a.pdf>" in _f, _f
elif __name__ == "__main__":
    construire(sys.argv[1], pathlib.Path(__file__).with_name("fiches"))
