"""Contrôle anti-fuite du dépôt public : rien de propre à un site, aucun secret (CONTRIBUTING, règles 3 et 8).

    python3 .github/scripts/fuites.py                    tous les fichiers suivis
    python3 .github/scripts/fuites.py --depuis <commit>  en plus : lignes ajoutées et messages des commits depuis <commit>
                                                         (une valeur ajoutée puis retirée reste dans l'historique)

Deux sortes de règles. Génériques, ci-dessous : une adresse privée, un nom interne, un numéro de VLAN ou de VM, un courriel
ou une clé qui n'est pas un exemple connu. Exactes : les vraies valeurs d'un site, une par ligne, jamais écrites ici ni
affichées ; elles viennent de la variable HIBOU_VALEURS_SITE (secret GitHub) ou du fichier ~/.config/hibou/valeurs-site
(poste de travail). « re: » en tête de ligne : expression régulière, pour un nombre court (re:vlan\\D{0,5}123\\b).
Le compte rendu donne le fichier, la ligne et la règle, jamais la valeur : le journal de la CI est public lui aussi.
"""
import ipaddress, os, re, subprocess, sys

# Exemples permis dans la documentation et les tests.
RESEAUX = [ipaddress.ip_network(r) for r in ("10.0.0.0/24", "10.99.0.0/24", "10.1.2.3/32", "172.16.0.0/32", "172.16.5.4/32", "172.18.0.0/28",
                                             "192.168.0.0/32", "192.168.1.50/32", "192.168.10.0/24", "192.168.11.1/32")]
DOMAINES = re.compile(r"(^|\.)(hibou\.lan|x\.lan|exemple\.lan|essai\.lan|atelier\.lan|docker\.internal|(exemple|example)\.[a-z]+|x\.fr|squidfunk\.com|"
                      r"anthropic\.com|users\.noreply\.github\.com|repo\.local|handoff\.local|user\.home)$", re.I)
VLANS, VMS = {"1", "10", "20", "30", "40", "4094"}, {"100", "101", "102", "220", "230", "299", "900"}
PRIVEE = re.compile(r"(?<![\w.])(?:10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])|192\.168)\.\d{1,3}\.\d{1,3}(?![\w]|\.\d)")
INTERNE = re.compile(r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:lan|local|intra|corp|internal|home|priv)\b(?![(\w-])", re.I)
COURRIEL = re.compile(r"[\w.+-]*\w@(?!v?\d)([a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,})\b", re.I)   # ni paquet@1.2.3, ni « +@decorateur » d’un diff
MAC = re.compile(r"(?<![0-9a-f:])(?!(?:00:00:5e|02:00:00|00:00:00|aa:bb:cc|bc:24:11:aa:bb:cc))[0-9a-f]{2}(?::[0-9a-f]{2}){5}(?![0-9a-f:])", re.I)
VLAN = re.compile(r"(?<![a-z])vlan(?:[ _]?id)?[\"'`]?[ =:]{1,3}[\"'`]?(\d{1,4})\b", re.I)
VM = re.compile(r"(?<![a-z])(?:vm|vmid(?:_[a-z]+)?|ct)[\"'`]?[ =:]{1,3}[\"'`]?(\d{3,9})\b", re.I)
SECRET = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----\s*[A-Za-z0-9+/]|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{40,}|\bsk-[A-Za-z0-9_-]{32,}|\bAKIA[0-9A-Z]{16}\b")
# Commits déjà publiés, acceptés un par un par le propriétaire : (commit entier, fichier, règle). Tout le reste du commit est contrôlé.
EXCEPTIONS = {("commit 61411a5dc7bf2b56235df93b23a05a5769523a52, hibou", "courriel")}   # adresse inventée d’un test, retirée depuis
BINAIRES = (".png", ".jpg", ".webp", ".gif", ".ico", ".woff2", ".pdf")


def exactes(texte):
    """Valeurs du site → [(n°, expression)]. Une ligne vide ou « # » est ignorée."""
    out = []
    for n, l in enumerate(texte.splitlines(), 1):
        l = l.strip()
        if l and not l.startswith("#"):
            out.append((n, re.compile(l[3:] if l.startswith("re:") else rf"(?<!\w){re.escape(l)}(?!\w)", re.I)))
    return out


def regles(ligne, valeurs=()):
    """→ noms des règles enfreintes par une ligne. Fonction pure."""
    r = []
    for m in PRIVEE.finditer(ligne):
        try:
            ip = ipaddress.ip_address(m.group())
        except ValueError:
            continue
        if not any(ip in x for x in RESEAUX) and ip != ipaddress.ip_address("10.0.0.0"):
            r.append("adresse privée")
    if any(not DOMAINES.search(m.group()) for m in INTERNE.finditer(ligne)):
        r.append("nom de domaine interne")
    if any(not DOMAINES.search(m.group(1)) for m in COURRIEL.finditer(ligne)):
        r.append("courriel")
    if MAC.search(ligne):
        r.append("adresse MAC")
    if any(m.group(1) not in VLANS for m in VLAN.finditer(ligne)):
        r.append("numéro de VLAN")
    if any(m.group(1) not in VMS for m in VM.finditer(ligne)):
        r.append("numéro de VM")
    if SECRET.search(ligne):
        r.append("clé ou jeton")
    return r + [f"valeur du site n° {n}" for n, x in valeurs if x.search(ligne)]


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def ajoutees(depuis):
    """Messages et lignes ajoutées de chaque commit depuis « depuis » (exclu) : [(endroit, ligne)]."""
    ou = ""
    for l in git("log", "-p", "--no-color", "--no-ext-diff", "--unified=0", "--format=%x00%H%n%B", f"{depuis}..HEAD").splitlines():
        if l.startswith("\0"):
            commit = l[1:]; ou = f"message du commit {commit}"
        elif l.startswith("+++ "):
            ou = f"commit {commit}, {l[6:]}"
        elif l.startswith("+") or ou.startswith("message"):
            yield ou, l


def main():
    texte = os.environ.get("HIBOU_VALEURS_SITE", "")
    local = os.path.expanduser("~/.config/hibou/valeurs-site")
    if os.path.exists(local):
        texte += "\n" + open(local, encoding="utf-8").read()
    valeurs, trouves = exactes(texte), []
    for f in git("ls-files", "-z").split("\0"):
        if not f or not os.path.isfile(f):
            continue
        trouves += [(f, r) for r in regles(f, valeurs)]
        if not f.lower().endswith(BINAIRES):
            for n, l in enumerate(open(f, encoding="utf-8", errors="replace"), 1):
                trouves += [(f"{f}:{n}", r) for r in regles(l, valeurs)]
    if sys.argv[1:2] == ["--depuis"]:
        trouves += [(ou, r) for ou, l in ajoutees(sys.argv[2]) for r in regles(l, valeurs) if (ou, r) not in EXCEPTIONS]
    for ou, r in dict.fromkeys(trouves):
        print(f"{ou} : {r}")
    print(f"{len(set(trouves))} fuite(s) possible(s) ; {len(valeurs)} valeur(s) exacte(s) du site cherchée(s)." +
          ("" if valeurs else " Sans elles, seules les règles générales veillent (voir CONTRIBUTING)."))
    return bool(trouves)


assert regles("ssh 10." + "20.3.4") == ["adresse privée"] and not regles("ip 10.0.0.2, 10.0.0.0/8, version 10.2.0")
assert regles("HIBOU_VLAN" + "=123") == ["numéro de VLAN"] and not regles("VLAN 30 (voix)")
assert regles("sur srv1.societe" + ".local") == ["nom de domaine interne"] and not regles("https://forge.hibou.lan")
assert regles("a@societe" + ".fr") == ["courriel"] and not regles("alice@exemple.fr")
assert not regles("+@page" + ".on(1)") and regles("+a.b@societe" + ".fr") == ["courriel"] and regles("172.18" + ".1.5") == ["adresse privée"]
assert regles("qm start, VM" + " 4321") == ["numéro de VM"] and regles("0c:42:a1:00:00" + ":01") == ["adresse MAC"]
assert regles("Le pont Zeta7", exactes("# commentaire\nzeta7\nre:pont\\s+z")) == ["valeur du site n° 2", "valeur du site n° 3"]
assert not regles("Zeta70", exactes("zeta7"))

if __name__ == "__main__":
    sys.exit(main())
