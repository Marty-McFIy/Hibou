# Hibou · Infra, palier 3 (0.24.0, #70) : actions typées, la seule voie pour changer un équipement.
# Une action typée est une déclaration, pas du code : paramètres (expressions régulières), lignes à envoyer, lignes de retour
# arrière, lignes attendues après coup, risque. Le modèle ne fait que choisir une action et ses paramètres ; Hibou calcule la
# différence (lecture de la configuration en cours), et rien n'est appliqué avant qu'une personne valide le matin.
# Catalogue : les actions de base ci-dessous, plus celles relues et fusionnées dans hibou-administration/hibou-nuit (dossier actions/,
# un fichier JSON par action, proposé par Hibou en pull request quand une action manque).
# Famille (0.34.0, N538) : comment parler à une sorte d'équipement (SSH ou API). « ios » est intégrée ; les autres sont
# déclarées dans familles/<nom>.json de hibou-nuit, écrites par Hibou d'après la documentation et relues une fois.
import json, re, urllib.parse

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
    "port-trunk-vlan": {      # 0.35.0 (N859) : le contrôle relit la liste entière, l'équipement la réécrit à sa façon (10,20-22)
        "libelle": "Laisser passer un VLAN sur un lien entre switchs", "famille": "ios", "risque": "moyen",
        "parametres": {"interface": INTERFACE, "vlan": VLAN},
        "lignes": ["interface {interface}", " switchport trunk allowed vlan add {vlan}"],
        "retour": ["interface {interface}", " switchport trunk allowed vlan remove {vlan}"], "attendu": []},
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

FAMILLES = {"ios": {"libelle": "Syntaxe Cisco IOS et proches", "type": "ssh", "lecture": "show running-config",
                    "entree": ["configure terminal"], "sortie": ["end", "exit"]}}
# Familles déclarées : en plus des mots ci-dessus, ce qui éteint, remet à zéro, touche aux comptes ou lance un programme.
INTERDITS_SSH = re.compile(r"\b(reboot|halt|poweroff|zeroize|factory\S*|restore|rm|mv|dd|mkfs\S*|sudo|su|passwd|useradd|userdel|"
                           r"usermod|chmod|chown|curl|wget|nc|bash|sh|python\S*|perl|execute|request\s+system|secret|radius|tacacs\S*|"
                           r"local-user|super-user|login|system\s+(admin|user)\S*|user\s+(local|group))\b", re.I)
INTERDITS_API = re.compile(r"passw|secret|credential|token|oauth|api[-_]?client|admin|account|privilege|/roles?\b|certif|licen[cs]e|"
                           r"reboot|restart|shutdown|power|reset|firmware|erase|factory|wipe|backup|restore|script|exec|command|"
                           r"\.\.|\\|%2f|%2e|%5c|//|#", re.I)
DANGEREUX = re.compile(r"[;|&`$<>\"\\\n\r]")          # dans une valeur ou une ligne d'une famille déclarée


def valider_famille(nom, f):
    """→ None si la famille est acceptable, sinon la raison. Fonction pure."""
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,30}", nom or "") or nom in FAMILLES:
        return "nom de famille invalide ou déjà pris"
    if not isinstance(f, dict) or f.get("type") not in ("ssh", "api") or not str(f.get("libelle") or "").strip():
        return "champs attendus : libelle, type (ssh ou api), lecture"
    eq, lecture = f.get("equipements", []), f.get("lecture")
    if not isinstance(eq, list) or not all(isinstance(e, str) for e in eq) or not isinstance(lecture, str) or not lecture.strip():
        return "equipements (liste de noms) et lecture (commande ou chemin) attendus"
    if f["type"] == "api":
        return None if lecture_api(lecture) else f"lecture refusée : {lecture}"
    for l in (f.get("entree") or []) + (f.get("sortie") or []):
        if not isinstance(l, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 -]{0,60}", l) or INTERDITS.search(l) or INTERDITS_SSH.search(l):
            return f"entrée ou sortie refusée : {l}"
    return None


def lecture_api(chemin):
    """Vrai si le chemin se lit sans risque (GET, sur l'équipement, hors comptes et secrets). Fonction pure."""
    return bool(re.fullmatch(r"/[^\s]{0,300}", chemin or "")) and not INTERDITS_API.search(chemin)


def ligne_refusee(type_, ligne, retour=False):
    """Ligne d'une famille déclarée → raison du refus, ou None. En API : « MÉTHODE /chemin {corps JSON} ». Fonction pure."""
    if type_ == "api":
        m = re.fullmatch(r"(POST|PUT|PATCH|DELETE) (/\S*)(?: (\{.*\}))?", ligne)
        if not m or INTERDITS_API.search(ligne):
            return f"requête refusée : {ligne}"
        return f"DELETE seulement en retour arrière : {ligne}" if m.group(1) == "DELETE" and not retour else None
    nue = re.sub(r"^\s*delete(?=(\s+\S+){3,}\s*$)", "", ligne) if retour else ligne   # « delete vlans x » défait un « set vlans x »
    if INTERDITS.search(nue) or INTERDITS_SSH.search(nue) or DANGEREUX.search(re.sub(r'"([^"\\]*)"', r"\1", ligne)):
        return f"ligne refusée : {ligne.strip()}"
    return None


def valider_autre(d, type_):
    """Action d'une famille déclarée : lignes, retour, valeurs d'avant et contrôle obligatoires. Fonction pure."""
    avant, connus = d.get("avant") or {}, set(d["parametres"])
    if not isinstance(avant, dict) or not all(re.fullmatch(r"[a-z_]{1,30}", k) and isinstance(v, str) for k, v in avant.items()):
        return "avant : {nom: où lire l'ancienne valeur}"
    if not d["attendu"]:
        return "attendu obligatoire : sans contrôle, une erreur passerait inaperçue"
    if type_ == "api":
        if not isinstance(d["attendu"], dict) or not lecture_api(CHAMP.sub("x", str(d.get("etat") or ""))):
            return "etat (chemin à lire avant et après) et attendu ({chemin JSON: valeur}) obligatoires"
        controles = [d["etat"]] + [str(v) for v in d["attendu"].values()] + list(d["attendu"])
    else:
        controles = d["attendu"]
        for v in avant.values():
            try:
                if re.compile(CHAMP.sub("x", v)).groups != 1:
                    return "avant : une expression avec un seul groupe par valeur"
            except re.error:
                return "avant : expression invalide"
    for k, ls in (("lignes", d["lignes"]), ("retour", d["retour"])):
        for l in ls:
            raison = ligne_refusee(type_, l, k == "retour") if isinstance(l, str) else "ligne invalide"
            if raison:
                return raison
    for l, ok in [(l, connus) for l in d["lignes"] + controles + list(avant.values())] + [(l, connus | set(avant)) for l in d["retour"]]:
        inconnus = set(CHAMP.findall(l)) - ok
        if inconnus:
            return f"champ inconnu : {', '.join(sorted(inconnus))}"
    return None


def valider_declaration(nom, d, familles=FAMILLES):
    """→ None si la déclaration d'action est acceptable, sinon la raison. Fonction pure."""
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,40}", nom or ""):
        return "nom d'action invalide"
    for k in ("libelle", "famille", "risque", "parametres", "lignes", "retour", "attendu"):
        if k not in d:
            return f"champ manquant : {k}"
    if d["famille"] not in familles:
        return f"famille inconnue : {d['famille']}"
    if not isinstance(d["parametres"], dict) or not all(isinstance(d[k], list) for k in ("lignes", "retour")):
        return "parametres : dictionnaire ; lignes et retour : listes"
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
    if d["famille"] != "ios":
        return valider_autre(d, familles[d["famille"]]["type"])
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


def valable(regle, *a):
    """Un JSON relu mais de la mauvaise forme (texte au lieu d'une liste…) est écarté comme les autres : lui seul (N877)."""
    try:
        return regle(*a) is None
    except (TypeError, AttributeError, ValueError, KeyError, IndexError, re.error):
        return False


def familles(declarees=None):
    """Famille intégrée + familles relues ; une famille invalide est écartée."""
    return {**FAMILLES, **{n: f for n, f in (declarees or {}).items() if valable(valider_famille, n, f)}}


def famille_de(e, fams):
    """Équipement → nom de sa famille, ou None. Un SSH sans déclaration est « ios » ; nommé par deux familles : aucune. Fonction pure."""
    siennes = [n for n, f in fams.items() if e["nom"] in f.get("equipements", []) and f["type"] == e.get("type")]
    if len(siennes) == 1:
        return siennes[0]
    return "ios" if not siennes and e.get("type") == "ssh" else None


def catalogue(declarees=None, fams=FAMILLES):
    """Actions de base + déclarations relues (dict nom → déclaration) ; une déclaration invalide est écartée."""
    c = dict(BASE)
    for nom, d in (declarees or {}).items():
        if nom not in BASE and valable(valider_declaration, nom, d, fams):
            c[nom] = d
    return c


def verifier(cat, action, params, famille="ios"):
    """→ None si l'action existe pour cette famille et que les paramètres collent à leur expression, sinon la raison. Fonction pure."""
    if action not in cat:
        return f"action inconnue : {action}"
    if cat[action]["famille"] != famille:
        return f"l'action {action} est faite pour la famille {cat[action]['famille']}, pas {famille or 'inconnue'}"
    attendus = cat[action]["parametres"]
    if not isinstance(params, dict) or set(params) != set(attendus):
        return f"paramètres attendus : {', '.join(sorted(attendus)) or 'aucun'}"
    for k, rx in attendus.items():
        if not isinstance(params[k], str) or re.search(r"[\x00-\x1f\x7f;|]", params[k]) or not re.fullmatch(rx, params[k]):
            return f"paramètre refusé : {k}"
        if famille != "ios" and (DANGEREUX.search(params[k]) or ".." in params[k]):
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


def vlans_permis(config, interface):
    """VLAN qu'un lien entre switchs laisse passer : ensemble, ou None s'il les laisse tous. ValueError si ce n'est pas un tel lien. Fonction pure."""
    bloc = [l.strip().lower() for l in bloc_interface(config, interface)]
    listes = [m[1] for m in (re.fullmatch(r"switchport trunk allowed vlan (?:add )?(.+)", l) for l in bloc) if m]
    if "switchport mode trunk" not in bloc:
        raise ValueError(f"{interface} n'est pas réglé comme lien entre switchs (switchport mode trunk)")
    if not listes or listes == ["all"]:
        return None
    out = set()
    for x in ",".join(listes).replace(" ", "").split(","):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", x)
        if not m and x != "none":
            raise ValueError(f"liste de VLAN non comprise sur {interface}")
        out |= set(range(int(m[1]), int(m[2] or m[1]) + 1)) if m else set()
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


def valeur(doc, chemin):
    """« attributes/Name » dans un document JSON ; « * » : toutes les valeurs d'une liste. None si absent. Fonction pure."""
    for i, k in enumerate(m := chemin.split("/")):
        if k == "*":
            return [valeur(x, "/".join(m[i + 1:])) if m[i + 1:] else x for x in doc] if isinstance(doc, list) else None
        if isinstance(doc, list) and k.isdigit() and int(k) < len(doc):
            doc = doc[int(k)]
        elif isinstance(doc, dict) and k in doc:
            doc = doc[k]
        else:
            return None
    return doc


def egal(lu, voulu):
    lu = lu if isinstance(lu, list) else [lu]
    return any(voulu == (x if isinstance(x, str) else json.dumps(x)) for x in lu if x is not None)


def requete(ligne, valeurs):
    """Modèle « PATCH /x/{id} {"nom": "{nom}"} » → requête remplie : chemin encodé, corps JSON valide. ValueError sinon. Fonction pure."""
    methode, chemin, *corps = ligne.split(" ", 2)
    chemin = CHAMP.sub(lambda m: urllib.parse.quote(str(valeurs[m.group(1)]), safe=""), chemin)
    texte = lambda v: json.dumps(v, ensure_ascii=False)[1:-1] if isinstance(v, str) else json.dumps(v)
    corps = json.dumps(json.loads(CHAMP.sub(lambda m: texte(valeurs[m.group(1)]), corps[0])), ensure_ascii=False) if corps else ""
    return f"{methode} {chemin} {corps}".strip()


def etat_api(d, params):
    return CHAMP.sub(lambda m: urllib.parse.quote(params[m.group(1)], safe=""), d["etat"])


def preparer_autre(d, action, params, texte):
    """Comme preparer, pour une famille déclarée : texte = configuration (SSH) ou état JSON (API). ValueError si l'ancienne
    valeur manque : sans elle, pas de retour arrière, donc pas de proposition. Fonction pure."""
    api = isinstance(d["attendu"], dict)
    doc, valeurs = json.loads(texte) if api else None, dict(params)
    for k, ou in (d.get("avant") or {}).items():
        if api:
            v = valeur(doc, remplir([ou], params)[0])
        else:
            m = re.search(CHAMP.sub(lambda c: re.escape(params[c.group(1)]), ou), texte, re.M)
            v = m.group(1).strip() if m else None
        if v is None or isinstance(v, (list, dict)) or (not api and DANGEREUX.search(v)):
            raise ValueError(f"valeur actuelle introuvable ({k}) : pas de retour arrière possible, rien n'est proposé")
        valeurs[k] = v
    if api:
        lignes, retour = [[requete(l, valeurs) for l in d[k]] for k in ("lignes", "retour")]
        attendu = {remplir([k], params)[0]: remplir([v], params)[0] for k, v in d["attendu"].items()}
        diff = []
        for k, v in attendu.items():
            lu = valeur(doc, k)
            if egal(lu, v):
                diff.append(f"  {k} : {v}")
            else:
                diff += ([] if lu is None or "*" in k else [f"- {k} : {lu}"]) + [f"+ {k} : {v}"]
    else:
        lignes, retour, attendu = (remplir(d[k], valeurs) for k in ("lignes", "retour", "attendu"))
        present = {l.strip() for l in texte.splitlines()}
        diff = [("  " if l.strip() in present else "+ ") + l for l in lignes]
    for l in lignes + retour:      # relu une fois rempli : une valeur ne doit pas former une ligne interdite
        raison = ligne_refusee("api" if api else "ssh", l, l in retour)
        if raison:
            raise ValueError(raison)
    p = {"action": action, "libelle": d["libelle"], "params": params, "risque": d["risque"], "lignes": lignes, "retour": retour,
         "attendu": attendu, "difference": "\n".join(diff)}
    return {**p, "sans_effet": controle(p, texte)}


def preparer(cat, action, params, config):
    """→ proposition : lignes, retour arrière, différence lisible, risque. Rien n'est envoyé. Fonction pure."""
    d = cat[action]
    if d["famille"] != "ios":
        return preparer_autre(d, action, params, config)
    if action == "port-trunk-vlan":
        permis = vlans_permis(config, params["interface"])
        lignes, retour = remplir(d["lignes"], params), remplir(d["retour"], params)
        deja = permis is None or int(params["vlan"]) in permis
        avant = "tous" if permis is None else ", ".join(map(str, sorted(permis))) or "aucun"
        return {"action": action, "libelle": d["libelle"], "params": params, "risque": d["risque"], "lignes": lignes, "retour": retour, "attendu": [], "sans_effet": deja,
                "difference": f"  interface {params['interface']}\n  VLAN permis avant : {avant}" + ("" if deja else f"\n+ {lignes[1]}")}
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
            remplace = any(l != n and l.split()[:k] == n.split()[:k] for n in nouvelles for k in [1 if n.split()[0] == "description" else 2])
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
    """Vrai si chaque ligne (ou valeur, en API) attendue se retrouve dans ce qui est relu après application. Fonction pure."""
    if isinstance(proposition["attendu"], dict):
        try:
            doc = json.loads(config_apres)
        except ValueError:
            return False
        return all(egal(valeur(doc, k), v) for k, v in proposition["attendu"].items())
    if proposition.get("action") == "port-trunk-vlan":
        try:
            permis = vlans_permis(config_apres, proposition["params"]["interface"])
        except ValueError:
            return False
        return permis is None or int(proposition["params"]["vlan"]) in permis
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
assert "-  description imprimante" in preparer(BASE, "port-description", {"interface": "Gi1/0/5", "texte": "Borne"}, _C)["difference"]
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
_T = "interface Te1/0/1\n switchport trunk allowed vlan 10,20-22\n switchport trunk allowed vlan add 40\n switchport mode trunk\n!\ninterface Te1/0/2\n switchport mode trunk\n!\ninterface Gi1/0/5\n switchport access vlan 20\n"
assert vlans_permis(_T, "Te1/0/1") == {10, 20, 21, 22, 40} and vlans_permis(_T, "Te1/0/2") is None
_p = preparer(BASE, "port-trunk-vlan", {"interface": "Te1/0/1", "vlan": "30"}, _T)
assert _p["lignes"][1] == " switchport trunk allowed vlan add 30" and _p["retour"][1].endswith("remove 30") and not _p["sans_effet"] and not controle(_p, _T)
assert controle(_p, _T.replace("20-22", "20-22,30")) and preparer(BASE, "port-trunk-vlan", {"interface": "Te1/0/2", "vlan": "30"}, _T)["sans_effet"]
try:
    raise AssertionError(preparer(BASE, "port-trunk-vlan", {"interface": "Gi1/0/5", "vlan": "30"}, _T))
except ValueError:
    pass
assert valider_declaration("acl-x", {**BASE["vlan-ajouter"], "lignes": ["reload"]})
assert valider_declaration("libre", {**BASE["vlan-ajouter"], "parametres": {"vlan": ".*"}})
assert "x" not in catalogue({"x": {}}) and "vlan-voix" in catalogue({"vlan-voix": BASE["vlan-ajouter"]})

# Familles déclarées : une syntaxe « set / delete » en SSH, une API JSON.
_F = familles({"junos": {"libelle": "Junos", "type": "ssh", "lecture": "show configuration | display set", "entree": ["configure"],
                         "sortie": ["commit and-quit"], "equipements": ["coeur"]},
               "nac": {"libelle": "NAC", "type": "api", "lecture": "/api/endpoint", "equipements": ["nac1"]},
               "pirate": {"libelle": "x", "type": "ssh", "lecture": "show x", "entree": ["request system reboot"]}})
assert set(_F) == {"ios", "junos", "nac"} and famille_de({"nom": "coeur", "type": "ssh"}, _F) == "junos"
assert famille_de({"nom": "sw1", "type": "ssh"}, _F) == "ios" and famille_de({"nom": "sw1", "type": "api"}, _F) is None
_S = {"libelle": "Description", "famille": "junos", "risque": "faible", "parametres": {"port": r"[a-z]{2}-[0-9]/[0-9]/[0-9]{1,2}", "texte": r"[A-Za-z0-9 _-]{1,40}"},
      "avant": {"ancien": r'^set interfaces {port} description "?([^"\n]*)"?$'},
      "lignes": ['set interfaces {port} description "{texte}"'], "retour": ['set interfaces {port} description "{ancien}"'],
      "attendu": ['set interfaces {port} description "{texte}"']}
_A = {"libelle": "Statut", "famille": "nac", "risque": "moyen", "parametres": {"mac": r"[0-9a-f]{12}", "statut": r"Known|Disabled"},
      "etat": "/api/endpoint/mac-address/{mac}", "avant": {"ancien": "status"}, "attendu": {"status": "{statut}"},
      "lignes": ['PATCH /api/endpoint/mac-address/{mac} {"status": "{statut}"}'], "retour": ['PATCH /api/endpoint/mac-address/{mac} {"status": "{ancien}"}']}
_K = catalogue({"junos-description": _S, "nac-statut": _A, "vlan-ajouter": _S}, _F)
assert {"junos-description", "nac-statut"} <= set(_K) and _K["vlan-ajouter"] is BASE["vlan-ajouter"], [valider_declaration("abc", x, _F) for x in (_S, _A)]
_p = preparer(_K, "junos-description", {"port": "ge-0/0/1", "texte": "Borne wifi"}, 'set interfaces ge-0/0/1 description "Vieux nom"\n')
assert _p["retour"] == ['set interfaces ge-0/0/1 description "Vieux nom"'] and not _p["sans_effet"] and controle(_p, _p["lignes"][0])
_p = preparer(_K, "nac-statut", {"mac": "aabbccddeeff", "statut": "Known"}, '{"status": "Unknown"}')
assert _p["difference"] == "- status : Unknown\n+ status : Known" and _p["retour"][0].endswith('{"status": "Unknown"}')
assert controle(_p, '{"status": "Known"}') and not controle(_p, "<html>") and not controle(_p, '{"status": "Unknown"}')
for _x, _t in (("junos-description", ""), ("nac-statut", "{}")):   # ancienne valeur absente : rien n'est proposé
    try:
        preparer(_K, _x, {"port": "ge-0/0/1", "texte": "a"} if _x[0] == "j" else {"mac": "aabbccddeeff", "statut": "Known"}, _t)
    except ValueError:
        continue
    raise AssertionError(_x)
assert verifier(_K, "vlan-ajouter", {"vlan": "30", "nom": "voip"}, "junos") and verifier(_K, "nac-statut", {"mac": "../admin", "statut": "Known"}, "nac")
for _l in ("DELETE /api/x/1", "PATCH /api/admin-user/1 {}", 'POST /api/x {"password": "a"}', "POST /api/../x {}", "GET /api/x", "POST http://x/ {}"):
    assert ligne_refusee("api", _l), _l
for _l in ("request system reboot", "set system login user x", "delete vlans x y z", "set x; y", "run $(id)", "set system radius-server x"):
    assert ligne_refusee("ssh", _l), _l
assert ligne_refusee("ssh", "delete vlans voix vlan-id", True) is None and ligne_refusee("ssh", "delete vlans", True) and ligne_refusee("api", "DELETE /api/x/1", True) is None
assert valider_declaration("sans-controle", {**_A, "attendu": {}}, _F) and valider_declaration("sans-famille", _A)
assert valider_declaration("champ-faux", {**_A, "retour": ['PATCH /api/endpoint/1 {"status": "{autre}"}']}, _F)
assert valeur({"value": [{"Id": 1}, {"Id": 7}]}, "value/*/Id") == [1, 7] and egal([1, 7], "7") and valeur({"a": [{"b": 2}]}, "a/0/b") == 2
assert catalogue({"faux": {**_A, "attendu": "x"}, "nac-statut": _A}, _F).keys() == {*BASE, "nac-statut"} and "f" not in familles({"f": {**_F["nac"], "entree": "x"}})
