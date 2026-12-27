# Hibou : vulnérabilités connues du matériel, sans Internet (0.34.0, N540).
# Construction, à la préparation du bundle (machine connectée) : python3 vulnerabilites.py <dossier> → nvd.json.gz, extrait de la
# base publique du NIST (NVD) limité aux micrologiciels et systèmes d'équipements. Rien ne sort de l'infrastructure ensuite :
# forge compare la nuit, sur place, les versions relevées à cet extrait.
import concurrent.futures, datetime, gzip, io, json, os, re, sys, unicodedata, urllib.request

NVD = "https://nvd.nist.gov/feeds/json/cve/2.0/nvdcve-2.0-{}.json.gz"
PREMIERE = 2015
# Systèmes de postes et de serveurs : suivis par leurs propres mises à jour, ils pèseraient plus que tout le reste.
HORS = {"linux", "microsoft", "google", "apple", "debian", "fedoraproject", "canonical", "redhat", "opensuse", "suse", "freebsd", "openbsd",
        "netbsd", "oracle", "ibm", "huawei-harmonyos", "qualcomm", "mediatek", "samsung", "samsung_mobile", "novell", "sun", "amazon", "gentoo", "mageia"}
# Ce qu'un équipement écrit de lui-même → produit de la base. Le reste passe par « <modèle>_firmware ».
SYSTEMES = [(r"IOS[- ]XE", ["cisco:ios_xe"]), (r"NX-OS", ["cisco:nx-os"]), (r"Cisco IOS|IOS \(tm\)|Cisco Internetwork Operating", ["cisco:ios"]),
            (r"Adaptive Security Appliance", ["cisco:adaptive_security_appliance_software"]), (r"JUNOS", ["juniper:junos"]),
            (r"Forti(OS|Gate)", ["fortinet:fortios"]), (r"FortiSwitch", ["fortinet:fortiswitch"]), (r"PAN-OS|Palo Alto", ["paloaltonetworks:pan-os"]),
            (r"Arista|\bEOS\b", ["arista:eos"]), (r"RouterOS|MikroTik", ["mikrotik:routeros"]),
            (r"A(ruba)?OS-CX|\b[FGLMPX]L\.10\.\d", ["arubanetworks:arubaos-cx", "arubanetworks:aos-cx", "arubanetworks:aos-cx_firmware", "hpe:arubaos-cx"]), (r"ArubaOS\b(?!-)", ["arubanetworks:arubaos"]),
            (r"iDRAC9", ["dell:idrac9_firmware"]), (r"iDRAC8", ["dell:idrac8_firmware"]), (r"SonicOS", ["sonicwall:sonicos"]),
            (r"OS10|SmartFabric OS", ["dell:smartfabric_os10", "dell:networking_os10", "dell:emc_networking_os10"]), (r"DiskStation|DSM", ["synology:diskstation_manager"]), (r"\bQTS\b", ["qnap:qts"])]   # ESXi absent exprès : « 7.0.3 » y est noté « 7.0, update_3x », la comparaison dirait « rien » à tort


def slug(t):
    t = unicodedata.normalize("NFKD", (t or "").lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9.+-]+", "_", t).strip("_")


def cle(v):
    """« 15.2(7)E3 » → morceaux comparables : nombres entre eux, puis lettres. Fonction pure."""
    return [(1, int(x), "") if x.isdigit() else (0, 0, x) for x in re.findall(r"\d+|[a-z]+", (v or "").lower())]


def compare(a, b):
    """-1, 0 ou 1 ; « 7.0 » égale « 7.0.0 ». Fonction pure."""
    a, b = cle(a), cle(b)
    n = max(len(a), len(b))
    a, b = a + [(1, 0, "")] * (n - len(a)), b + [(1, 0, "")] * (n - len(b))
    return (a > b) - (a < b)


def touche(version, borne):
    """borne : [version exacte] ou [depuis inclus, depuis exclu, jusqu'à inclus, jusqu'à exclu]. Fonction pure."""
    if len(borne) == 1:
        return compare(version, borne[0]) == 0
    di, de, ai, ae = borne
    return not ((di and compare(version, di) < 0) or (de and compare(version, de) <= 0)
                or (ai and compare(version, ai) > 0) or (ae and compare(version, ae) >= 0))


def extraire(vulnerabilites):
    """Entrées NVD 2.0 → (cves {id: [score, exploitée, résumé]}, produits {vendeur:produit: [[id, borne], …]}). Fonction pure."""
    cves, produits = {}, {}
    for v in vulnerabilites:
        c, vus = v["cve"], set()
        if c.get("vulnStatus") == "Rejected":
            continue
        for conf in c.get("configurations") or []:
            for noeud in conf.get("nodes") or []:
                for m in noeud.get("cpeMatch") or []:
                    # « : » protégé par une barre oblique dans un nom : rare, ces lignes sont laissées.
                    p = m.get("criteria", "").split(":")
                    if len(p) != 13 or not m.get("vulnerable") or p[2] != "o" or p[3] in HORS or p[3].startswith("samsung"):
                        continue
                    version = "" if p[5] in ("*", "-") else (p[5] + ("" if p[6] in ("*", "-") else p[6])).replace("\\", "")
                    borne = [version] if version else [m.get(k) or "" for k in ("versionStartIncluding", "versionStartExcluding", "versionEndIncluding", "versionEndExcluding")]
                    if version or any(borne):      # sans aucune version, la base ne dit rien d'utile
                        vus.add((f"{p[3]}:{p[4]}".replace("\\", ""), tuple(borne)))
        if not vus:
            continue
        notes = [x["cvssData"]["baseScore"] for k in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2") for x in (c.get("metrics") or {}).get(k, [])[:1]]
        texte = next((d["value"] for d in c.get("descriptions", []) if d.get("lang") == "en"), "")
        cves[c["id"]] = [notes[0] if notes else 0, 1 if c.get("cisaExploitAdd") else 0, re.sub(r"\s+", " ", texte)[:180]]
        for prod, borne in sorted(vus):
            produits.setdefault(prod, []).append([c["id"], list(borne)])
    return cves, produits


def construire(dossier):
    annees = range(PREMIERE, datetime.date.today().year + 1)

    def lire(a):
        for essai in range(3):
            try:
                r = urllib.request.Request(NVD.format(a), headers={"User-Agent": "Hibou"})
                with urllib.request.urlopen(r, timeout=180) as f:
                    d = json.load(gzip.open(io.BytesIO(f.read())))
                return extraire(d["vulnerabilities"])
            except urllib.error.HTTPError as x:
                if x.code == 404 and a == annees[-1]:      # premiers jours de janvier : pas encore de fichier
                    return {}, {}
                if essai == 2:
                    raise
            except OSError:
                if essai == 2:
                    raise
    cves, produits = {}, {}
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for c, p in ex.map(lire, annees):
            cves.update(c)
            for k, l in p.items():
                produits.setdefault(k, []).extend(l)
    if len(cves) < 5000:
        raise RuntimeError(f"base trop petite ({len(cves)} vulnérabilités) : format changé ?")
    os.makedirs(dossier, exist_ok=True)
    f = os.path.join(dossier, "nvd.json.gz")
    with open(f + ".tmp", "wb") as g, gzip.GzipFile(fileobj=g, mode="wb", mtime=0, filename="") as z:
        z.write(json.dumps({"date": datetime.date.today().isoformat(), "cves": cves, "produits": produits}, separators=(",", ":")).encode())
    os.replace(f + ".tmp", f)
    return len(cves), len(produits)


def charger(fichier):
    with gzip.open(fichier) as f:
        return json.load(f)


def produits_de(base, e):
    """Équipement relevé → produits de la base qui le décrivent (liste vide : inconnu, donc non vérifié). Fonction pure."""
    texte = " ".join(e.get(k) or "" for k in ("logiciel", "constructeur", "modele"))
    trouves = next((p for rx, p in SYSTEMES if re.search(rx, texte, re.I)), [])
    fab, mod = slug(e.get("constructeur")).split("_")[0], slug(e.get("modele"))
    if fab and mod:
        court = mod.removeprefix(fab + "_")
        trouves = trouves + [f"{v}:{m}_firmware" for v in {fab, *{"hewlett": ("hp", "hpe"), "hewlett-packard": ("hp", "hpe"), "hp": ("hpe",), "aruba": ("arubanetworks",)}.get(fab, ())}
                             for m in {mod, court}]
    return [p for p in dict.fromkeys(trouves) if p in base["produits"]]


def chercher(base, e):
    """→ None si le produit ou la version est inconnu, sinon [(id, score, exploitée, résumé)] du plus au moins grave."""
    prods = produits_de(base, e)
    if not prods or not re.search(r"\d", e.get("version") or ""):
        return None
    ids = {i for p in prods for i, borne in base["produits"][p] if touche(e["version"], borne)}
    return sorted(((i, *base["cves"][i]) for i in ids), key=lambda x: (-x[2], -x[1], x[0]))


if __name__ == "__main__" and len(sys.argv) == 2:
    n, p = construire(sys.argv[1])
    print(f"{n} vulnérabilités sur {p} micrologiciels et systèmes d'équipements")

assert compare("15.2(7)E3", "15.2(7)e3") == 0 and compare("7.0", "7.0.0") == 0 and compare("7.0.9", "7.0.13") < 0 < compare("7.2.0", "7.0.13")
assert touche("7.4.2", ["7.4.0", "", "", "7.4.3"]) and not touche("7.4.3", ["7.4.0", "", "", "7.4.3"]) and touche("6.0", ["", "", "6.0", ""])
_C, _P = extraire([{"cve": {"id": "CVE-1", "cisaExploitAdd": "x", "descriptions": [{"lang": "en", "value": "a\n b"}], "metrics": {"cvssMetricV31": [{"cvssData": {"baseScore": 9.8}}]},
    "configurations": [{"nodes": [{"cpeMatch": [
        {"vulnerable": True, "criteria": "cpe:2.3:o:fortinet:fortios:*:*:*:*:*:*:*:*", "versionStartIncluding": "7.4.0", "versionEndExcluding": "7.4.3"},
        {"vulnerable": True, "criteria": "cpe:2.3:o:cisco:ios:15.2\\(7\\)e3:*:*:*:*:*:*:*"}, {"vulnerable": False, "criteria": "cpe:2.3:h:x:y:-:*:*:*:*:*:*:*"},
        {"vulnerable": True, "criteria": "cpe:2.3:o:linux:linux_kernel:5.1:*:*:*:*:*:*:*"}, {"vulnerable": True, "criteria": "cpe:2.3:o:exemplia:xs-24_firmware:-:*:*:*:*:*:*:*"}]}]}]}}])
_B = {"cves": _C, "produits": _P}
assert _C == {"CVE-1": [9.8, 1, "a b"]} and set(_P) == {"fortinet:fortios", "cisco:ios"}, (_C, _P)
assert [x[0] for x in chercher(_B, {"logiciel": "Cisco IOS Software", "version": "15.2(7)E3"})] == ["CVE-1"]
assert chercher(_B, {"logiciel": "FortiGate-60F", "version": "7.4.3"}) == [] and chercher(_B, {"modele": "inconnu", "version": "1"}) is None
