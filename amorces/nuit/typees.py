# Hibou · Infra, palier 3 (0.24.0, #70) : actions typées, la seule voie pour changer un équipement.
# Une action typée est une déclaration, pas du code : paramètres (expressions régulières), lignes à envoyer, lignes de retour
# arrière, lignes attendues après coup, risque. Le modèle ne fait que choisir une action et ses paramètres ; Hibou calcule la
# différence (lecture de la configuration en cours), et rien n'est appliqué avant qu'une personne valide le matin.
# Catalogue : les actions de base ci-dessous, plus celles relues et fusionnées dans hibou/hibou-nuit (dossier actions/,
# un fichier JSON par action, proposé par Hibou en pull request quand une action manque).
import re

# Famille « ios » : syntaxe de configuration à la Cisco IOS (aussi Aruba-OS-CX, HPE ProCurve, Dell OS, la plupart des
# commutateurs d'entrée de gamme). Les lignes passent entre « configure terminal » et « end ».
INTERFACE = r"[A-Za-z][A-Za-z-]{0,20}[0-9]+(/[0-9]+){0,3}"
VLAN = r"([2-9]|[1-9][0-9]{1,2}|[1-3][0-9]{3}|40[0-8][0-9]|409[0-4])"   # 2 à 4094 : jamais le VLAN 1
TEXTE = r"[A-Za-z0-9 ._:/()-]{1,60}"                                     # description : ni « ; », ni « | », ni saut de ligne

BASE = {
    "vlan-ajouter": {
        "libelle": "Créer un VLAN", "famille": "ios", "risque": "faible",
        "parametres": {"vlan": VLAN, "nom": r"[A-Za-z0-9_-]{1,32}"},
        "lignes": ["vlan {vlan}", " name {nom}"], "retour": ["no vlan {vlan}"], "attendu": ["vlan {vlan}"]},
    "port-description": {
        "libelle": "Changer la description d'un port", "famille": "ios", "risque": "faible",
        "parametres": {"interface": INTERFACE, "texte": TEXTE},
        "lignes": ["interface {interface}", " description {texte}"],
        "retour": ["interface {interface}", " description {ancienne_description}"], "attendu": [" description {texte}"]},
    "port-acces-vlan": {
        "libelle": "Mettre un port en accès sur un VLAN", "famille": "ios", "risque": "moyen",
        "parametres": {"interface": INTERFACE, "vlan": VLAN},
        "lignes": ["interface {interface}", " switchport mode access", " switchport access vlan {vlan}"],
        "retour": ["interface {interface}", " switchport access vlan {ancien_vlan}"], "attendu": [" switchport access vlan {vlan}"]},
    "port-activer": {
        "libelle": "Activer un port", "famille": "ios", "risque": "moyen",
        "parametres": {"interface": INTERFACE},
        "lignes": ["interface {interface}", " no shutdown"], "retour": ["interface {interface}", " shutdown"], "attendu": []},
    "port-desactiver": {
        "libelle": "Désactiver un port", "famille": "ios", "risque": "élevé",
        "parametres": {"interface": INTERFACE},
        "lignes": ["interface {interface}", " shutdown"], "retour": ["interface {interface}", " no shutdown"], "attendu": [" shutdown"]},
}

# Mots refusés dans toute ligne d'une action, même relue : ce qui efface, redémarre, change les comptes ou l'accès.
INTERDITS = re.compile(r"\b(write\s+erase|erase|reload|delete|format|boot|username|enable\s+secret|password|crypto|aaa|"
                       r"snmp-server\s+community|line\s+vty|copy|archive|event\s+manager)\b", re.I)
CHAMP = re.compile(r"\{([a-z_]+)\}")


def valider_declaration(nom, d):
    """→ None si la déclaration d'action est acceptable, sinon la raison. Fonction pure."""
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,40}", nom or ""):
        return "nom d'action invalide"
    for k in ("libelle", "famille", "risque", "parametres", "lignes", "retour", "attendu"):
        if k not in d:
            return f"champ manquant : {k}"
    if d["famille"] != "ios":
        return f"famille inconnue : {d['famille']}"
    if d["risque"] not in ("faible", "moyen", "élevé"):
        return "risque attendu : faible, moyen ou élevé"
    if not d["lignes"] or not d["retour"]:
        return "lignes et retour arrière obligatoires"
    for k, rx in d["parametres"].items():
        if not re.fullmatch(r"[a-z_]{1,20}", k):
            return f"paramètre mal nommé : {k}"
        try:
            re.compile(rx)
        except re.error:
            return f"expression invalide pour {k}"
        if any(re.fullmatch(rx, x) for x in ("a\nb", "a;b", "a|b", "1\n2", "1;2", "1|2", "\n", ";", "|", "a\rb", "1\r2")):
            return f"le paramètre {k} accepte des caractères dangereux"
    autorises = set(d["parametres"]) | {"ancienne_description", "ancien_vlan"}
    for l in d["lignes"] + d["retour"] + d["attendu"]:
        if not isinstance(l, str) or re.search(r"[\x00-\x1f\x7f]", l):
            return "ligne refusée : caractère de contrôle ou saut de ligne"
        if INTERDITS.search(l):
            return f"ligne refusée : {l.strip()}"
        for c in CHAMP.findall(l):
            if c not in autorises:
                return f"champ inconnu dans une ligne : {c}"
    return None


def catalogue(declarees=None):
    """Actions de base + déclarations relues (dict nom → déclaration) ; une déclaration invalide est écartée."""
    c = dict(BASE)
    for nom, d in (declarees or {}).items():
        if nom not in BASE and valider_declaration(nom, d) is None:
            c[nom] = d
    return c


def verifier(cat, action, params):
    """→ None si l'action existe et que les paramètres collent à leur expression, sinon la raison. Fonction pure."""
    if action not in cat:
        return f"action inconnue : {action}"
    attendus = cat[action]["parametres"]
    if not isinstance(params, dict) or set(params) != set(attendus):
        return f"paramètres attendus : {', '.join(sorted(attendus)) or 'aucun'}"
    for k, rx in attendus.items():
        if not isinstance(params[k], str) or re.search(r"[\x00-\x1f\x7f;|]", params[k]) or not re.fullmatch(rx, params[k]):
            return f"paramètre refusé : {k}"
    return None


def remplir(lignes, valeurs):
    return [CHAMP.sub(lambda m: valeurs.get(m.group(1), ""), l) for l in lignes]


def bloc_interface(config, interface):
    """Lignes du bloc « interface X » d'une configuration en cours (vide s'il n'existe pas). Fonction pure."""
    out, dedans = [], False
    for l in config.splitlines():
        if re.fullmatch(rf"interface\s+{re.escape(interface)}\s*", l.strip(), re.I):
            dedans = True
            continue
        if dedans:
            if l.startswith(" "):
                out.append(l.rstrip())
            else:
                break
    return out


def etat_avant(action, params, config):
    """Ce que le retour arrière doit remettre : ancienne description, ancien VLAN d'accès. Fonction pure."""
    v = {}
    if "interface" in params:
        b = bloc_interface(config, params["interface"])
        d = next((l.split("description", 1)[1].strip() for l in b if l.strip().startswith("description ")), "")
        a = next((l.split()[-1] for l in b if re.match(r"\s*switchport access vlan \d+", l)), "1")
        v.update(ancienne_description=d or "-", ancien_vlan=a)
    return v


def preparer(cat, action, params, config):
    """→ proposition : lignes, retour arrière, différence lisible, risque. Rien n'est envoyé. Fonction pure."""
    d = cat[action]
    valeurs = {**etat_avant(action, params, config), **params}
    lignes, retour = remplir(d["lignes"], valeurs), remplir(d["retour"], valeurs)
    # N131 : pas de description avant → retour « no description » (et non « description - », qui en poserait une).
    retour = [" no description" if l == " description -" and valeurs.get("ancienne_description") == "-" else l for l in retour]
    present = {l.rstrip() for l in config.splitlines()}
    attendu = remplir(d["attendu"], valeurs)
    if action == "vlan-ajouter" and lignes[0] in present:
        # VLAN déjà là : seul son nom change, le retour arrière remet l'ancien (« no vlan » couperait les ports qui l'utilisent).
        ancien = re.search(rf"(?m)^{lignes[0]}\s*\n(?: .*\n)*? name (\S+)", config + "\n")
        retour, attendu = [lignes[0], f" name {ancien.group(1)}" if ancien else " no name"], lignes
    diff = []
    if "interface" in params:
        bloc = bloc_interface(config, params["interface"])
        # N131 : un port sans aucune ligne en dessous (tout par défaut) existe bien.
        existe = any(re.fullmatch(rf"interface\s+{re.escape(params['interface'])}\s*", l.strip(), re.I) for l in config.splitlines())
        diff.append(f"  interface {params['interface']}" + ("" if existe or not config else "   (n'existe pas dans la configuration lue)"))
        nouvelles = [l.rstrip() for l in lignes[1:]]
        for l in bloc:
            remplace = any(l.split()[:2] == n.split()[:2] and l != n for n in nouvelles)
            diff.append(("- " if remplace or (l.strip() == "shutdown" and " no shutdown" in nouvelles) else "  ") + l)
        diff += [f"+ {n}" for n in nouvelles if n not in bloc and n.strip() != "no shutdown"]
        if " no shutdown" in nouvelles and not any(l.strip() == "shutdown" for l in bloc):
            diff.append("  (le port est déjà actif : rien ne changera)")
    else:
        diff += [("  " if l.rstrip() in present else "+ ") + l.rstrip() for l in lignes]
    rien = all(l.startswith("  ") for l in diff if not l.startswith("  (")) and not any(l.startswith(("+", "-")) for l in diff)
    return {"action": action, "libelle": d["libelle"], "params": params, "risque": d["risque"], "lignes": lignes, "retour": retour,
            "attendu": attendu, "difference": "\n".join(diff), "sans_effet": rien}


def controle(proposition, config_apres):
    """Vrai si chaque ligne attendue se retrouve dans la configuration relue après application. Fonction pure."""
    present = {l.rstrip() for l in config_apres.splitlines()}
    return all(l.rstrip() in present for l in proposition["attendu"])


_C = """hostname sw1
!
interface Gi1/0/5
 description imprimante
 switchport access vlan 20
!
interface Gi1/0/6
 shutdown
!
vlan 20
 name bureaux
"""
assert verifier(BASE, "vlan-ajouter", {"vlan": "30", "nom": "voip"}) is None
_D = {"libelle": "x", "famille": "ios", "risque": "faible", "parametres": {"n": r"[0-9\n]+"}, "lignes": ["x {n}"], "retour": ["y"], "attendu": []}
assert valider_declaration("essai-x", _D), "expression qui accepte un saut de ligne"
assert valider_declaration("essai-x", dict(_D, parametres={"n": "[0-9]+"}, lignes=["x {n}\nreload"])), "saut de ligne dans une ligne"
assert valider_declaration("essai-x", dict(_D, parametres={"n": "[0-9]+"})) is None
assert verifier({"a": dict(_D, parametres={"n": "(?s).+"})}, "a", {"n": "1;2"}) and verifier({"a": dict(_D, parametres={"n": "(?s).+"})}, "a", {"n": "1\n2"})
assert verifier(BASE, "vlan-ajouter", {"vlan": "1", "nom": "x"}) and verifier(BASE, "vlan-ajouter", {"vlan": "30", "nom": "a;b"})
assert verifier(BASE, "port-description", {"interface": "Gi1/0/5", "texte": "x\nreload"}) and verifier(BASE, "rm", {})
_V = "interface Gi1/0/7\n!\nvlan 30\n name x\n"
assert "n'existe pas" not in preparer(BASE, "port-description", {"interface": "Gi1/0/7", "texte": "Imprimante"}, _V)["difference"]
assert preparer(BASE, "port-description", {"interface": "Gi1/0/7", "texte": "Imprimante"}, _V)["retour"] == ["interface Gi1/0/7", " no description"]
assert "n'existe pas" in preparer(BASE, "port-description", {"interface": "Gi1/0/9", "texte": "Imprimante"}, _V)["difference"]
assert bloc_interface(_C, "Gi1/0/5") == [" description imprimante", " switchport access vlan 20"]
_p = preparer(BASE, "port-acces-vlan", {"interface": "Gi1/0/5", "vlan": "30"}, _C)
assert _p["retour"] == ["interface Gi1/0/5", " switchport access vlan 20"] and "+  switchport access vlan 30" in _p["difference"]
assert "-  switchport access vlan 20" in _p["difference"] and not _p["sans_effet"]
assert preparer(BASE, "port-activer", {"interface": "Gi1/0/5"}, _C)["sans_effet"]
assert not preparer(BASE, "port-activer", {"interface": "Gi1/0/6"}, _C)["sans_effet"]
assert preparer(BASE, "vlan-ajouter", {"vlan": "20", "nom": "bureaux"}, _C)["sans_effet"]
_r = preparer(BASE, "vlan-ajouter", {"vlan": "20", "nom": "voix"}, _C)
assert _r["retour"] == ["vlan 20", " name bureaux"] and not controle(_r, _C)
assert preparer(BASE, "vlan-ajouter", {"vlan": "20", "nom": "voix"}, "vlan 20\n!\nvlan 30\n name x\n")["retour"] == ["vlan 20", " no name"]
assert preparer(BASE, "vlan-ajouter", {"vlan": "40", "nom": "voix"}, _C)["retour"] == ["no vlan 40"]
assert controle(_p, _C.replace("vlan 20\n!\ninterface Gi1/0/6", "vlan 30\n!\ninterface Gi1/0/6")) and not controle(_p, _C)
assert all(valider_declaration(n, d) is None for n, d in BASE.items())
assert valider_declaration("acl-x", {**BASE["vlan-ajouter"], "lignes": ["reload"]})
assert valider_declaration("libre", {**BASE["vlan-ajouter"], "parametres": {"vlan": ".*"}})
assert "x" not in catalogue({"x": {}}) and "vlan-voix" in catalogue({"vlan-voix": BASE["vlan-ajouter"]})
