"""Hibou : rapport de panne sans secret ni nom (N704).

  anonymiser.py relever                          → en root sur une machine de Hibou : ce qu'il faut retirer, « genre<TAB>valeur »
  anonymiser.py nettoyer <connus> <config.env>   → entrée standard nettoyée sur la sortie standard

Deux filets : les valeurs connues (secrets lus dans les fichiers de Hibou, personnes, dépôts, adresses, machines), puis les
formes reconnues (mots de passe, jetons, clés, courriels, adresses). Le même mot est toujours remplacé par le même repère, pour
que le rapport reste lisible. Dernier contrôle : une valeur secrète encore présente, et rien n'est écrit (code 1).
"""
import glob
import ipaddress
import json
import os
import re
import shlex
import sqlite3
import sys

MOTS = r"secret|token|jeton|password|passwd|pass|mdp|pwd|api[_-]?key|private[_-]?key|cle|clé|key|communaute|community|credential|cookie|authorization"
NOM_SECRET = re.compile(rf"(?:^|[_\W])(?:{MOTS})(?:$|[_\W])", re.I)
OPAQUE = re.compile(r"(?=.*[0-9])(?=.*[A-Za-z])[A-Za-z0-9+/_=.~-]{20,}")
FORGEJO, CHAT = "/srv/forgejo/data/gitea/gitea.db", "/var/lib/docker/volumes/hibou-forge_open-webui/_data"
# Comptes et dépôts créés par Hibou lui-même : utiles pour comprendre une panne, ils ne disent rien du site.
HIBOU = re.compile(r"(hibou|modele|poste|materiel)([-_].*)?|admin|administrateur|root|git|doc|dev|forge|ghost|test|opencode", re.I)
# Mots du produit : un stockage ou un serveur du site qui porte ce nom (« hibou », proposé d'office pour PBS) ne se retire pas, tout le rapport y passerait.
PRODUIT = {"hibou", "forge", "doc", "docs", "dev", "chat", "code", "infra", "forgejo", "proxmox"}


# --- relever -----------------------------------------------------------------
def secrets_de_texte(texte):
    """Fichier NOM=valeur, app.ini, configuration de curl ou secret seul sur une ligne → valeurs secrètes. Fonction pure."""
    vus = set()
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if not ligne or ligne[0] in "#;[":
            continue
        m = re.match(r"(?:export\s+)?([\w.-]+)\s*=\s*(.*)$", ligne)
        nom, valeur = m.groups() if m else ("secret", ligne)
        formes = {valeur, valeur.strip("'\"")}
        try:
            formes.add(" ".join(shlex.split(valeur)))
        except ValueError:
            pass
        for v in formes:
            if nom == "user" and ":" in v:          # curl : user = "compte:mot de passe"
                vus.add(v.split(":", 1)[1])
            elif NOM_SECRET.search(nom) or OPAQUE.fullmatch(v):
                vus.add(v)
            vus.update(x for x in re.findall(r"://[^/\s:@]+:([^/\s@]+)@", v))
    return {v for v in vus if len(v) >= 6 and not re.fullmatch(r"\d{1,8}|/[\w./-]+|https?://[^@\s]+|true|false", v)}


def secrets_de_json(x, nom="", cles=False):
    """cles : les noms du premier niveau sont eux-mêmes des clés d'API (priorite.json)."""
    if isinstance(x, dict):
        r = {k for k in x if cles and len(k) >= 16}
        for k, v in x.items():
            r |= secrets_de_json(v, k, k in ("cles", "services"))
        return r
    if isinstance(x, list):
        return set().union(*(secrets_de_json(v, nom) for v in x)) if x else set()
    return {x} if isinstance(x, str) and len(x) >= 6 and NOM_SECRET.search(nom) and not x.startswith("/") else set()


def noms_de_json(x):
    if isinstance(x, dict):
        return {str(v) for k, v in x.items() if k in ("nom", "name") and isinstance(v, str)}.union(*map(noms_de_json, x.values()))
    return set().union(*map(noms_de_json, x)) if isinstance(x, list) and x else set()


def lire(f):
    try:
        with open(f, encoding="utf-8", errors="replace") as h:
            return h.read(1_000_000)
    except OSError:
        return ""


def requete(base, sql):
    try:
        c = sqlite3.connect(f"file:{base}?mode=ro", uri=True, timeout=20)
        try:
            return c.execute(sql).fetchall()
        finally:
            c.close()
    except sqlite3.Error:
        return []


def relever():
    r = {("hote", os.uname().nodename.split(".")[0])}
    fichiers = ["/srv/forgejo/data/gitea/conf/app.ini", "/etc/hibou/admin-phrase", "/etc/hibou/hors-cluster.cle", f"{CHAT}/.webui_secret_key"]
    for m in ("/srv/forgejo/*.env", "/srv/forgejo/.env", "/srv/hibou/*.env", "/srv/hibou/*/*.env", "/srv/hibou/*.curl", "/srv/supervision/*.env",
              "/srv/hibou/secrets/*", "/etc/hibou/*.env"):
        fichiers += glob.glob(m)
    for f in fichiers:
        if os.path.isfile(f):
            r |= {("secret", v) for v in secrets_de_texte(lire(f))}
    for f in glob.glob("/srv/hibou/*.json") + glob.glob("/srv/hibou/nuit/config.json"):
        try:
            j = json.loads(lire(f))
        except ValueError:
            continue
        r |= {("secret", v) for v in secrets_de_json(j)}
        if f.endswith("/priorite.json"):
            r |= {("personne", n) for n in noms_de_json(j)}
        if f.endswith("/nuit/config.json"):
            r |= {("equipement", n) for n in noms_de_json(j)}
    for ident, nom, courriel in requete(FORGEJO, 'SELECT name, full_name, email FROM "user" WHERE type = 0'):
        r |= {("personne", ident), ("personne", nom or ""), ("personne", (courriel or "").split("@")[0])}
    r |= {("personne", n or "") for (n,) in requete(f"{CHAT}/webui.db", 'SELECT name FROM "user"')}
    r |= {("equipe", n) for (n,) in requete(FORGEJO, 'SELECT name FROM "user" WHERE type = 1')}
    r |= {("depot", n) for (n,) in requete(FORGEJO, "SELECT name FROM repository")}
    for g, v in sorted(r):
        v = v.replace("\t", " ").strip()
        if "\n" not in v and len(v) >= 3 and (g in ("secret", "hote") or not HIBOU.fullmatch(v)):
            print(f"{g}\t{v}")


# --- nettoyer ----------------------------------------------------------------
def reglages(texte):
    """config.env → {nom: valeur} et les noms des équipements de Hibou · Infra. Fonction pure."""
    r = {}
    for nom, v in re.findall(r"^(HIBOU_\w+)=(.*)$", texte, re.M):   # écrit par printf %q
        try:
            r[nom] = " ".join(shlex.split(v))
        except ValueError:
            r[nom] = v
    return r, [e.split("|")[0] for e in r.get("HIBOU_NUIT_EQUIPEMENTS", "").split(";") if e]


class Repere:
    """Même valeur, même repère : « ip-3 », « personne-1 »."""
    def __init__(self, fixes=()):
        self.vus, self.n = dict(fixes), {}

    def __call__(self, genre, valeur):
        c = (genre, valeur.lower())
        if c not in self.vus:
            self.n[genre] = self.n.get(genre, 0) + 1
            self.vus[c] = f"{genre}-{self.n[genre]}"
        return self.vus[c]


def adresse(texte):
    try:
        return ipaddress.ip_address(texte)
    except ValueError:
        return None


def nettoyer(texte, connus, config=""):
    """→ texte sans secret, ni personne, ni adresse, ni nom du site. Fonction pure."""
    conf, equipements = reglages(config)
    connus = list(connus) + [("equipement", e) for e in equipements]
    secrets = sorted({v for g, v in connus if g == "secret" and len(v) >= 6}, key=len, reverse=True)
    fixes = {}
    for role in ("FORGE", "DOC", "DEV"):
        if conf.get(f"HIBOU_IP_{role}"):
            fixes["ip", conf[f"HIBOU_IP_{role}"].lower()] = f"ip-{role.lower()}"
    rep = Repere(fixes)
    t = re.sub(r"-----BEGIN [A-Z ]*-----.*?(-----END [A-Z ]*-----|\Z)", "<clé ou certificat>", texte, flags=re.S)
    if secrets:
        t = re.sub("|".join(map(re.escape, secrets)), "<secret>", t)
    # Texte d'une conversation cité par une erreur : fin de ligne coupée après un champ qui en porte, longue phrase entre
    # guillemets retirée (fermés ou non : les lignes sont tronquées à 300 caractères).
    t = re.sub(r"""(?i)(\b(?:content|contenu|messages|prompt|query|question|questions|input|text|texte|title|titre|body|documents?|arguments|reasoning_content|response|réponse)["']?\s*[:=]\s*)(?=["'\[{]).*""",
               r"\1<texte>", t)
    t = re.sub(r"(?i)((?:parse|parsing) input at pos \d+:|last read:).*", r"\1 <texte>", t)
    t = re.sub(r"""["«“](?=(?:[^"»”\n]*?\s){7})[^"»”\n]{40,}(?:["»”]|$)|(?<!\w)'(?=(?:[^'\n]*?\s){7})[^'\n]{40,}(?:'|$)""", "<texte>", t, flags=re.M)
    t = re.sub(r"://[^/\s:@]+:[^/\s@]+@", "://<secret>@", t)
    t = re.sub(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9+/_=.~-]{8,}", r"\1 <secret>", t)
    t = re.sub(r"\beyJ[\w-]+\.[\w-]+\.[\w-]*|\b(?:sk|ghp|gho|ghs|hf|glpat|github_pat)[-_](?=[\w-]*\d)[A-Za-z0-9_-]{12,}", "<secret>", t)
    # NOM=valeur ou "nom": "valeur" ; un nombre court reste (« n_tokens = 512 »).
    t = re.sub(rf"""(?i)((?<![a-z0-9])(?:[a-z0-9]+[_-])*(?:{MOTS})(?:[_-][a-z0-9]+)*["']?\s*[:=]\s*["']?)(?!<secret>|\d{{1,8}}\b|true\b|false\b|none\b|null\b)([^\s"',;&<>]{{4,}})""",
               r"\1<secret>", t)
    t = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", lambda m: rep("courriel", m[0]), t)
    t = re.sub(r"\b(?:DC|OU|CN)=[^,\s\"']+(?:,\s*(?:DC|OU|CN)=[^,\s\"']+)+", "<annuaire>", t, flags=re.I)
    if conf.get("HIBOU_DOMAINE"):
        t = re.sub(re.escape(conf["HIBOU_DOMAINE"]) + r"(?![\w-])", "domaine.exemple", t, flags=re.I)
    for cle, v in conf.items():     # annuaire et sauvegarde hors cluster du site
        v = v if "EMPREINTE" in cle else v.split(":")[0]
        if re.fullmatch(r"HIBOU_(AD|PBS)_(SERVEUR|BASE|DATASTORE|COMPTE|GROUPE_\w+|JETON|EMPREINTE)", cle) and len(v) >= 4 and v.lower() not in PRODUIT and not HIBOU.fullmatch(v) and not adresse(v):
            t = re.sub(rf"(?<![\w-]){re.escape(v)}(?![\w-])", f"<{cle[6:].lower()}>", t, flags=re.I)
    t = re.sub(r"(?i)(?<![\w.-])(?!threading\.local)(?:[a-z0-9-]+\.)+(?:local|lan|intra|intranet|internal|corp|home|fr|eu)(?![\w-])", lambda m: rep("serveur", m[0]), t)
    t = re.sub(r"(?i)(?<![\w:])[0-9a-f]{2}(?::[0-9a-f]{2}){5}(?![\w:])", lambda m: rep("mac", m[0]), t)
    t = re.sub(r"(?i)(?<![\w:.])[0-9a-f]{0,4}(?::[0-9a-f]{0,4}){2,7}(?![\w:])",
               lambda m: rep("ip", m[0]) if m[0].count(":") > 2 and (a := adresse(m[0])) and not (a.is_loopback or a.is_unspecified) else m[0], t)
    t = re.sub(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.]\d|\w)",
               lambda m: rep("ip", m[0]) if (a := adresse(m[0])) and not (a.is_loopback or a.is_unspecified) else m[0], t)
    t = re.sub(r"(?i)\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", lambda m: rep("id", m[0]), t)
    t = re.sub(r"\btag=\d+", "tag=<vlan>", t)
    for role in ("FORGE", "DOC", "DEV"):   # numéros des VM, sans toucher aux durées ni aux tailles
        if re.fullmatch(r"\d{3,}", conf.get(f"HIBOU_VMID_{role}", "")):
            t = re.sub(rf"(?<![\w.]){conf[f'HIBOU_VMID_{role}']}(?![\w.]|\s*(?:s|ms|min|[KMGkmgT]i?[oB]?|%)\b)", f"vm-{role.lower()}", t)
    stockages = {conf.get("HIBOU_STOCKAGE"): "stockage-vm", conf.get("HIBOU_STOCKAGE_SAUVEGARDE"): "stockage-sauvegardes",
                 conf.get("HIBOU_STOCKAGE_DONNEES"): "stockage-donnees"}
    noms = [(v, lib) for v, lib in stockages.items() if v and len(v) >= 3 and v not in ("local", "local-lvm", "local-zfs")]
    noms += [(v, None if g != "hote" else "") for g, v in connus if g in ("personne", "equipe", "equipement", "hote", "stockage") and len(v) >= 3
             and v.lower() not in ("hibou-forge", "hibou-doc", "hibou-dev", "hibou-bundle", "local", "local-lvm", "local-zfs", *filter(None, stockages))]
    genres = {v.lower(): g for g, v in connus if g != "secret"}
    # N902 : instance OpenCode d'une personne (hibou-forge-opencode-<identifiant>-1) : le tiret empêche la règle générale.
    t = re.sub(r"(?i)(opencode-)([a-z0-9][a-z0-9._-]*?)(-\d+\b)", lambda m: m[0] if HIBOU.fullmatch(m[2]) else m[1] + rep("personne", m[2]) + m[3], t)
    for v, lib in sorted({n for n in noms if n[0].lower() not in PRODUIT}, key=lambda x: -len(x[0])):
        t = re.sub(rf"(?<![\w-]){re.escape(v)}(?![\w-])", lib or (lambda m, v=v: rep(genres[v.lower()], v)), t, flags=re.I)
    for v in sorted({v for g, v in connus if g == "depot"}, key=len, reverse=True):   # après « / » seulement : un dépôt peut s'appeler « site »
        t = re.sub(rf"(?<=/){re.escape(v)}(?=\.git\b|[/\s\"'#?:,)]|$)", lambda m, v=v: rep("depot", v), t, flags=re.I | re.M)
    # Reste : une longue suite de lettres et de chiffres n'aide personne et peut être une clé.
    t = re.sub(r"(?<![\w/.-])(?=[A-Za-z_=+-]*[0-9])(?=[0-9_=+-]*[A-Za-z])[A-Za-z0-9+_=-]{40,}(?![\w-])", "<long>", t)
    return t


def oublis(texte, connus):
    """Valeurs secrètes encore présentes. Fonction pure."""
    return sum(v in texte for g, v in connus if g == "secret" and len(v) >= 6 and v not in "<secret>")


def principal(a):
    if a == ["relever"]:
        relever()
        return 0
    if a[:1] == ["nettoyer"] and len(a) == 3:
        connus = [tuple(x.split("\t", 1)) for x in lire(a[1]).splitlines() if "\t" in x]
        t = nettoyer(sys.stdin.buffer.read().decode("utf-8", "replace"), connus, lire(a[2]))
        if oublis(t, connus):
            print("secret encore présent après nettoyage : rapport non écrit", file=sys.stderr)
            return 1
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(t)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
