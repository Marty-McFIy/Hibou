"""Hibou : agent par étiquette (0.13.0), lancé toutes les 2 minutes sur forge par hibou-agent.

Un ticket ouvert portant l'étiquette « hibou », posée par un membre de l'équipe dev (ou un administrateur) :
- étiquette remplacée par « hibou-en-cours », commentaire « je m'en occupe » ;
- instance OpenCode temporaire au nom de la personne (même image et mêmes réglages que son instance), espace de travail jetable ;
- demande : traiter le ticket sur une branche agent/<n>-<sujet> et ouvrir la pull request (forgejo-pr ajoute « Closes #n ») ;
- au bout : « hibou-fait » et lien de la PR, ou « hibou-echec » et le dernier message de l'agent ; instance retirée.
Étiquette « hibou-plan » (N801) : l'agent lit le code et écrit son plan dans le ticket, sans rien modifier ; « hibou » lance ensuite le travail.
Étiquettes « hibou-decoupe » (N813) et « hibou-solutions » (N817), fusion qui casse la branche principale (N811), notes de version (N812) : suites.py.
Ticket qui décrit un défaut (N810) : l'agent écrit d'abord le test qui le montre ; il est rejoué ici sur la branche principale, sans la correction.
Relecture d'une pull request de l'agent (N803) : il corrige sur la même branche et répond dans chaque fil. D'office pour celles nées
d'un ticket ; pour toute autre, avec l'étiquette « hibou » posée sur la pull request (remarques du relecteur comprises).
Un travail à la fois (le modèle de dev sert aussi les personnes : la file de priorité les fait passer avant).
Bibliothèque standard seulement. Rien n'est écrit hors du ticket, de la branche de l'agent et de /var/lib/hibou/agent.
"""
import base64, contextlib, difflib, json, os, re, shlex, shutil, signal, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request

ENV = dict(l.rstrip("\n").split("=", 1) for l in open(os.environ.get("HIBOU_AGENT_ENV", "/srv/hibou/opencode.env"))
           if "=" in l and not l.startswith("#"))
API = "http://127.0.0.1:3000/api/v1"
ORG = ENV.get("FORGEJO_ORG", "hibou")
H = {"Authorization": f"token {ENV['FORGEJO_TOKEN']}", "Content-Type": "application/json"}
DUREE = int(os.environ.get("HIBOU_AGENT_DUREE", "1800"))
ETAT = "/var/lib/hibou/agent"
PROM = "/srv/supervision/metriques/agent.prom"
COMPTES = {"hibou-dev", "hibou-relecteur", "hibou-redac", "hibou-ci"}   # comptes de service : jamais une demande d'une personne
DOMAINE = ENV.get("FORGEJO_URL", "https://forge.hibou.lan").split("//", 1)[-1].split("/", 1)[0].split(".", 1)[-1]


def api(m, p, corps=None):
    r = urllib.request.Request(API + p, method=m, headers=H, data=json.dumps(corps).encode() if corps is not None else None)
    with urllib.request.urlopen(r, timeout=60) as f:
        d = f.read()
        return json.loads(d) if d else None


def etiquettes():
    return {l["name"]: l["id"] for l in api("GET", f"/orgs/{ORG}/labels?limit=100") or []}


def poser(depot, n, ids, ajouter, retirer):
    # Ensemble remplacé d'un coup (PUT) : Forgejo refuse de retirer une étiquette d'organisation par son identifiant
    # (DELETE …/labels/<id> → 422 « label does not exist », vu le 09/12), alors qu'il accepte de la poser.
    actuelles = {l["name"]: l["id"] for l in api("GET", f"/repos/{ORG}/{depot}/issues/{n}/labels") or []}
    for e in retirer:
        actuelles.pop(e, None)
    for e in ajouter:
        if e in ids:
            actuelles[e] = ids[e]
    api("PUT", f"/repos/{ORG}/{depot}/issues/{n}/labels", {"labels": sorted(actuelles.values())})


def duree_lisible(s):
    return f"{s} s" if s < 90 else f"{round(s / 60)} min"


def commenter(depot, n, texte):
    api("POST", f"/repos/{ORG}/{depot}/issues/{n}/comments", {"body": texte})


def demandeur(depot, n, etiquette="hibou"):
    """Dernière personne à avoir posé l'étiquette (fil du ticket ou de la pull request). L'agent ne se confie rien à lui-même."""
    qui = None
    for ev in api("GET", f"/repos/{ORG}/{depot}/issues/{n}/timeline?limit=200") or []:
        if ev.get("type") == "label" and (ev.get("label") or {}).get("name") == etiquette and ev.get("body") == "1" \
                and (ev.get("user") or {}).get("login") not in COMPTES:
            qui = ev["user"]["login"]
    return qui


def autorise(login):
    if not login:
        return False
    for eq in api("GET", f"/orgs/{ORG}/teams?limit=50") or []:
        if eq["name"] in ("dev", "Owners"):
            try:
                api("GET", f"/teams/{eq['id']}/members/{urllib.parse.quote(login)}")
                return True
            except urllib.error.HTTPError:
                pass
    return False


def accepte(depot, n, ids, etiquette):
    """Personne de l'équipe dev qui a posé l'étiquette, ou None : l'étiquette est alors retirée, avec la raison."""
    qui = demandeur(depot, n, etiquette)
    if autorise(qui):
        return qui
    poser(depot, n, ids, [], [etiquette])
    commenter(depot, n, f"L'étiquette « {etiquette} » est réservée à l'équipe dev{f' (posée par @{qui})' if qui else ''} : je ne traite pas ce ticket.")
    mesurer("refuse", 0)
    return None


def defaut(t):
    """Le ticket décrit-il un défaut à reproduire ? Étiquette, ou mots du titre et du texte. Fonction pure, testée par autotest."""
    noms = " ".join(l["name"].lower() for l in t.get("labels") or [])
    if re.search(r"bug|bogue|d[ée]faut|anomalie|r[ée]gression", noms):
        return True
    texte = f"{t.get('title', '')}\n{t.get('body') or ''}".lower()
    return bool(re.search(r"\b(bugs?|bogues?|plante|crash\w*|r[ée]gression|ne (marche|fonctionne) (pas|plus)|au lieu de|traceback|exception|erreur 5\d\d)\b", texte))


def mesurer(resultat, duree):
    f = os.path.join(ETAT, "compteurs.json")
    c = json.load(open(f)) if os.path.exists(f) else {}
    c[resultat] = c.get(resultat, 0) + 1
    c["duree_" + resultat] = c.get("duree_" + resultat, 0) + duree
    json.dump(c, open(f, "w"))
    lignes = ["# HELP hibou_agent_tickets_total Tickets traités par l'agent Hibou (étiquette « hibou »), par résultat"]
    for r in ("fait", "echec", "refuse", "questions", "plan", "relecture", "decoupe", "solutions", "annulation", "notes"):
        lignes.append(f'hibou_agent_tickets_total{{resultat="{r}"}} {c.get(r, 0)}')
        lignes.append(f'hibou_agent_duree_secondes_total{{resultat="{r}"}} {c.get("duree_" + r, 0)}')
    lignes.append(f"hibou_agent_timestamp {int(time.time())}")
    if os.path.isdir(os.path.dirname(PROM)):
        open(PROM + ".tmp", "w").write("\n".join(lignes) + "\n")
        os.replace(PROM + ".tmp", PROM)


MDP = os.urandom(24).hex()   # OpenCode 2 demande toujours un mot de passe ; celui-ci ne sert qu'à ce passage


def oc(url, m, p, corps=None):
    r = urllib.request.Request(f"{url}/api{p}", method=m, data=json.dumps(corps).encode() if corps is not None else None,
                               headers={"Content-Type": "application/json", "Authorization": "Basic " + base64.b64encode(f"opencode:{MDP}".encode()).decode()})
    with urllib.request.urlopen(r, timeout=60) as f:
        d = f.read()
        return json.loads(d).get("data") if d else None


REFUS = "Refusé : reste dans le dossier du projet, en lecture seule. Continue sans cette commande."


def attendre(url, sid, t0, reponse="once"):
    """Attend le repos, en répondant aux demandes de permission (« once » : acceptées une fois).

    Un sous-agent travaille en fond : l'agent rend la main, puis repart avec le résultat. Le repos, c'est donc plus aucune session active,
    deux fois de suite.
    """
    time.sleep(5)
    calme = 0
    while time.time() - t0 < DUREE:
        actives = oc(url, "GET", "/session/active") or {}
        for s in {sid, *actives}:   # par session, sous-agents compris : /permission/request ne voit que le dossier par défaut
            for dm in oc(url, "GET", f"/session/{s}/permission") or []:   # personne devant l'écran : ce qu'une personne accepterait, une fois
                # Refus avec une phrase : le modèle le reçoit et continue ; sans elle, OpenCode arrête son étape (N981).
                corps = {"decision": reponse} | ({"message": REFUS} if reponse == "reject" else {})
                try:
                    oc(url, "POST", f"/session/{s}/permission/{dm['id']}/reply", corps)
                except urllib.error.HTTPError as e:   # un refus règle d'un coup les autres demandes de la session : 404 sur les suivantes (N982)
                    if e.code != 404:
                        raise
        calme = 0 if actives else calme + 1
        if calme == 2:
            return
        time.sleep(5)


def pr_du_ticket(depot, n):
    for p in api("GET", f"/repos/{ORG}/{depot}/pulls?state=open&limit=50") or []:
        if p["head"]["ref"].startswith(f"agent/{n}-") or re.search(rf"(?i)(close[sd]?|fix(e[sd])?|resolve[sd]?) #{n}\b", p.get("body") or ""):
            return p
    return None


def ci(depot, sha, t0):
    """(réussie, extrait du journal de la tâche en échec) ; (True, "") sans CI ou au bout du temps (#53)."""
    base = f"/repos/{ORG}/{depot}/actions"
    debut = time.time()
    while time.time() - t0 < DUREE:
        runs = (api("GET", f"{base}/runs?head_sha={sha}") or {}).get("workflow_runs") or []
        if not runs and time.time() - debut > 90:
            return True, ""
        if runs and all(r.get("status") not in ("waiting", "running", "blocked", "queued", "pending", "unknown") for r in runs):
            for r in runs:
                for j in api("GET", f"{base}/runs/{r['id']}/jobs") or []:
                    if j.get("status") in ("failure", "cancelled"):
                        q = urllib.request.Request(f"{API}{base}/jobs/{j['id']}/logs", headers=H)
                        with urllib.request.urlopen(q, timeout=60) as f:
                            return False, f"{j.get('name', '?')} :\n" + f.read().decode(errors="replace")[-3000:]
            return True, ""
        time.sleep(15)
    return True, ""


def questions(texte):
    """Questions de l'agent si le ticket est trop flou (ligne « QUESTIONS : »), sinon "". Fonction pure."""
    m = re.search(r"(?ims)^\W*QUESTIONS(?:[\s*_]*:(?:\*\*|__)?\s*|[*_]*[ \t]*\n\s*)(.+)", texte or "")   # « QUESTIONS : », en gras, ou en titre (N963)
    return m.group(1).strip()[:1500] if m else ""


assert questions("Je regarde.\nQUESTIONS : quel format ?\n- et la date ?") == "quel format ?\n- et la date ?" and questions("fini") == ""
assert questions("**QUESTIONS :** quel format ?") == questions("**Questions** : quel format ?") == questions("## Questions\n\nquel format ?") == "quel format ?"
assert questions("Les questions de droits sont réglées.\nQuestions ouvertes : aucune") == ""


RUBRIQUES = r"(Ce que je vais faire|[ÉE]tapes|Tests|[ÀA] d[ée]cider)\b"


def lire_plan(texte):
    """Plan rendu par le modèle, rubriques en gras quelle que soit sa façon de les écrire (gras, titre, seules sur leur ligne) ; "" sans étapes (N963). Fonction pure."""
    noms = {"c": "Ce que je vais faire", "t": "Tests", "é": "Étapes", "e": "Étapes", "à": "À décider", "a": "À décider"}
    lignes = []
    for l in (texte or "").splitlines():
        m = (re.match(rf"(?i)\s*#{{1,6}}\s+(?:\d+[.)]\s*)?[*_]*{RUBRIQUES}[*_]*\s*:?(.*)$", l) or re.match(rf"(?i)\s*(?:[-*]\s+)?(?:\*\*|__){RUBRIQUES}\s*:?\s*(?:\*\*|__)\s*:?(.*)$", l)
             or re.match(rf"(?i)\s*{RUBRIQUES}\s*:?\s*()$", l))
        lignes.append(f"**{noms[m[1][0].lower()]}**" + (f" : {m[2].strip(' *_')}" if m[2].strip(" *_") else "") if m else l)
    plan = "\n".join(lignes)
    if not re.search(r"\*\*Étapes\*\*[\s:]*(?!\*\*(?:Tests|À décider))\S", plan):
        return ""
    return plan[max(0, plan.find("**Ce que je vais faire**")):].strip()


_p = "**Ce que je vais faire**\n\nAjouter la TVA.\n\n**Étapes**\n\n1. `panier.py`\n\n**Tests**\n\n- a\n\n**À décider**\n\nRien."
assert lire_plan(_p) == lire_plan("# Plan du ticket n° 1\n\n" + re.sub(r"(?m)^\*\*(.+)\*\*$", r"## \1", _p)) == lire_plan("Voici.\n" + re.sub(r"(?m)^\*\*(.+)\*\*$", r"### **\1** :", _p)) == _p
assert lire_plan(re.sub(r"(?m)^\*\*(.+)\*\*$", r"\1 :", _p)) == _p and lire_plan("- **Étapes** : 1. a") == "**Étapes** : 1. a"
assert lire_plan("Je lis le code.") == lire_plan("## Étapes\n\n## Tests\n\n- a") == lire_plan("Les étapes sont claires.\nTests unitaires : pytest") == lire_plan(None) == ""


ETATS = ["hibou", "hibou-plan", "hibou-decoupe", "hibou-solutions", "hibou-suite", "hibou-plan-pret", "hibou-fait", "hibou-echec", "hibou-questions"]
SUIVI = os.path.join(ETAT, "relectures.json")   # pull requests nées d'un ticket : demandeur et dernière remarque vue
# Personne devant l'écran : l'outil « question » attendrait une réponse jusqu'au bout du temps. Les questions de l'agent passent par le ticket.
SEUL = [{"action": "question", "resource": "*", "effect": "deny"}]
# Plan : lecture seule, quoi que le modèle décide ; ces règles passent après celles de l'agent « plan » d'OpenCode.
LECTURE = SEUL + [{"action": "shell", "resource": m, "effect": e} for m, e in
                  [("*", "deny")] + [(c, "allow") for c in ("git log*", "git show*", "git diff*", "git status*", "ls*", "cat*", "head*", "tail*",
                                                            "wc*", "grep*", "rg*", "forgejo-tickets*", "forgejo-chercher*")]]


@contextlib.contextmanager
def instance(depot, n, qui, reglages="/srv/hibou"):
    """Instance OpenCode jetable au nom de la personne : (nom du conteneur, adresse). reglages : autre dossier, pour les essais de hibou-eval."""
    nom, travail = f"hibou-agent-{depot}-{n}-{int(time.time())}", tempfile.mkdtemp(prefix="hibou-agent.")
    for d in ("espace", "etat"):
        os.makedirs(f"{travail}/{d}"); os.chown(f"{travail}/{d}", 1000, 1000)
    ca = "/etc/hibou/ca-bundle.crt"
    # .config en mémoire : créé par Docker pour les fichiers montés dessous, il serait à root et Chromium ne pourrait pas y écrire (N980).
    cmd = ["docker", "run", "-d", "--name", nom, "--network", "hibou-forge_default", "--tmpfs", "/home/node/.config:uid=1000,gid=1000,mode=755",
           "-v", f"{travail}/espace:/workspace", "-v", f"{travail}/etat:/home/node/.local",
           "-v", f"{reglages}/opencode.json:/home/node/.config/opencode/opencode.json:ro", "-v", f"{reglages}/ssh:/home/node/.ssh:ro",
           "-v", f"{reglages}/AGENTS.md:/home/node/.config/opencode/AGENTS.md:ro", "-v", "/srv/hibou/npmrc:/home/node/.npmrc:ro", *"-v /srv/hibou/paquets-dev:/etc/hibou/paquets:ro -v /srv/hibou/paquets-dev/settings.xml:/etc/maven/settings.xml:ro -v /srv/hibou/paquets-dev/NuGet.Config:/nuget.config:ro -v /srv/hibou/paquets-dev/cargo.toml:/.cargo/config.toml:ro".split(),
           "-v", f"/srv/hibou/ca-bundle.crt:{ca}:ro", "--env-file", f"{reglages}/opencode.env",
           "-e", f"CURL_CA_BUNDLE={ca}", "-e", f"GIT_SSL_CAINFO={ca}", "-e", f"NODE_EXTRA_CA_CERTS={ca}",
           "-e", f"HIBOU_UTILISATEUR={'' if qui in COMPTES else qui}", "-e", f"GIT_AUTHOR_NAME={qui}", "-e", f"GIT_AUTHOR_EMAIL={qui}@{DOMAINE}",
           "-e", "GIT_COMMITTER_NAME=hibou-dev", "-e", f"GIT_COMMITTER_EMAIL=hibou-dev@{DOMAINE}", "-e", "OPENCODE_PASSWORD", "hibou/opencode:actuel"]
    try:
        subprocess.run(cmd, check=True, capture_output=True, env={**os.environ, "OPENCODE_PASSWORD": MDP})
        ip = subprocess.run(["docker", "inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", nom],
                            check=True, capture_output=True, text=True).stdout.strip()
        url = f"http://{ip}:4096"
        for _ in range(60):
            try:
                oc(url, "GET", "/info"); break
            except Exception:
                time.sleep(2)
        yield nom, url
    finally:
        subprocess.run(["docker", "rm", "-f", nom], capture_output=True)
        shutil.rmtree(travail, ignore_errors=True)


def lancer(nom, commande, depot="", delai=300):
    """Commande lancée dans le conteneur de l'agent, dans le dossier du projet ; (code de sortie, sortie). 124 : délai dépassé."""
    r = subprocess.run(["docker", "exec", "-w", f"/workspace/{depot}", nom, "timeout", str(delai), "sh", "-c", commande], capture_output=True, text=True, errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def dans(nom, commande, depot=""):
    code, sortie = lancer(nom, commande, depot)
    return code == 0, sortie


def reponse(url, sid):
    """Dernier texte écrit par l'agent."""
    textes = [p["text"] for m in oc(url, "GET", f"/session/{sid}/message?order=desc&type=assistant") or []
              for p in reversed(m.get("content") or []) if p.get("type") == "text" and p.get("text")]
    return textes[0] if textes else ""   # du plus récent au plus ancien


def terminer(url, sid, t0, permission, assez):
    """Attend la fin du travail. Dernier message sans texte et rien d'utile avant : la raison donnée par OpenCode va au journal, puis une seule relance (N963)."""
    attendre(url, sid, t0, permission)
    for reste in (1, 0):
        m = (oc(url, "GET", f"/session/{sid}/message?order=desc&type=assistant") or [{}])[0]
        if any(p.get("type") == "text" and (p.get("text") or "").strip() for p in m.get("content") or []) or assez(reponse(url, sid)):
            return
        print(f"{sid} : dernier message vide, " + json.dumps({k: m.get(k) for k in ("finish", "rawFinish", "error", "retry", "tokens")}, ensure_ascii=False)[:600])
        if not reste or time.time() - t0 > DUREE:
            raise RuntimeError(f"le modèle a rendu une réponse vide{', deux fois' if not reste else ''} (fin : {(m.get('error') or {}).get('message') or m.get('finish') or 'inconnue'})")
        oc(url, "POST", f"/session/{sid}/prompt", {"text": "Ta dernière réponse est vide. Finis ce qui était demandé, puis écris ta réponse."})
        attendre(url, sid, t0, permission)


def corriger_ci(url, sid, t0, trouver, depot):
    """CI verte avant relecture (#53) : l'agent corrige sur la même branche, trois essais au plus. Rend la pull request."""
    pr = None
    for _ in range(3):
        pr = trouver()
        if not pr:
            break
        ok, journal = ci(depot, pr["head"]["sha"], t0)
        if ok:
            break
        oc(url, "POST", f"/session/{sid}/prompt", {"text":
            "La CI de ta pull request échoue. Corrige sur la même branche, commite et fais git push "
            "(pas de nouvelle pull request). C'est le code qui doit passer : ne change rien dans .forgejo/workflows, sauf si le ticket le demande. Fin du journal :\n\n" + journal})
        attendre(url, sid, t0)
    return pr


PARLE_CI = re.compile(r"\bCI\b|(?i:workflow|int[ée]gration continue|\.forgejo|tests\.yml|pipeline|\brunner\b)")   # « CI » en capitales : « celui-ci » n’en parle pas
# Étape des tests de modele-projet (l'autotest compare) ; avant la 0.35.0, deux étapes sans hibou-tests, donc sans vraie base.
ETAPE_TESTS = """      - name: Dépendances et tests
        working-directory: depot
        run: |
          if [ -f package.json ]; then
            npm config set registry "$HIBOU_NPM_REGISTRY"
            npm config set "${HIBOU_NPM_REGISTRY#*:}:_authToken" "$HIBOU_PAQUETS_JETON"
          fi
          # Même commande que l'agent : Makefile « test », pytest, npm, Go, Maven, Gradle, Cargo, .NET ; vraie base si « .hibou/base » existe. 3 : aucun test, pas une erreur.
          hibou-tests || [ $? = 3 ]
"""


def ci_a_jour(texte):
    """Workflow d'un projet né d'un ancien modèle, son étape de tests remplacée par celle d'aujourd'hui ; "" si une personne l'a réécrit. Fonction pure."""
    m = re.search(r"(?ms)^      - name: Dépendances\n.*?(?=^\s*^  \w|\Z)", texte)
    ancien = m and m[0].count("- name: ") == 2 and "- name: Tests\n" in m[0] and "python3 -m pytest -q; fait=1" in m[0]
    return texte[:m.start()] + ETAPE_TESTS + texte[m.end():] if ancien else ""


def ci_de_la_base(nom, depot):
    """Le projet a une vraie base, mais sa CI ne lance pas hibou-tests : elle ne peut pas l'ouvrir (N983). Rend la phrase pour la pull request."""
    f = ".forgejo/workflows/tests.yml"
    if dans(nom, "[ -z \"$(find .forgejo/workflows .github/workflows -type f 2>/dev/null)\" ] || grep -rqs hibou-tests .forgejo/workflows .github/workflows", depot)[0]:
        return ""
    neuf = ci_a_jour(dans(nom, f"cat {f}", depot)[1] + "\n")
    if neuf and dans(nom, f"echo {base64.b64encode(neuf.encode()).decode()} | base64 -d > {f} && git add {f} && git commit -qm 'CI : hibou-tests, comme dans modele-projet' && git push -q origin HEAD", depot)[0]:
        return (f"Changement de CI à relire : l'ancienne étape de tests de ce projet n'ouvrait pas la vraie base. `{f}` lance maintenant `hibou-tests`, comme dans modele-projet.")
    return ("À faire à la main : la CI de ce projet ne lance pas `hibou-tests`, ses tests n'y trouvent donc pas la base de `.hibou/base` (`DATABASE_URL`). "
            "Dans `.forgejo/workflows`, remplace la commande des tests par `hibou-tests || [ $? = 3 ]`, comme dans modele-projet.")


def remettre_ci(nom, depot, depart="$(git merge-base origin/main HEAD)"):
    """CI changée par l'agent alors que la demande n'en parle pas (N983) : remise comme au départ, par un commit à part."""
    dans(nom, f"d={depart}; c='.forgejo/workflows .github/workflows'; git diff --quiet $d HEAD -- $c || {{ git rm -rqf --ignore-unmatch $c; "
              "git -c core.quotePath=false ls-tree -r --name-only $d -- $c | xargs -r -d '\\n' git checkout -q $d --; "
              "git commit -qm 'CI remise comme avant : la demande n’en parle pas' && git push -q origin HEAD; }", depot)


REPRODUIT = {0: "Défaut reproduit : les nouveaux tests échouent sur la branche principale et passent avec la correction.",
             1: "À vérifier : les nouveaux tests passent déjà sur la branche principale, ils ne montrent donc pas le défaut.",
             2: "À vérifier : aucun test ne montre le défaut.",
             3: "À vérifier : les nouveaux tests échouent encore avec la correction.",
             4: "Défaut non contrôlé : les tests de la branche principale échouaient déjà avant."}


def reproduire(nom, url, sid, t0, depot):
    """Le défaut est-il montré par un test (N810) ? Contrôlé ici, pas sur la parole du modèle ; une reprise au plus. Rend la phrase pour le ticket."""
    code, sortie = lancer(nom, "hibou-reproduire", depot, 900)
    if code in (1, 2, 3) and time.time() - t0 < DUREE:
        oc(url, "POST", f"/session/{sid}/prompt", {"text":
            f"J'ai lancé hibou-reproduire sur ta branche :\n\n{sortie[-2000:]}\n\nReprends : il faut un test qui échoue sur main à cause du défaut décrit dans le ticket, "
            "et qui passe avec ta correction. Relance hibou-reproduire jusqu'à lire « Défaut reproduit … passent avec ta correction », puis commite et fais git push."})
        attendre(url, sid, t0)
        code, _ = lancer(nom, "hibou-reproduire", depot, 900)
    return REPRODUIT.get(code, "Défaut non contrôlé : les tests n'ont pas pu être rejoués.")


BASES = {"postgres": ("PostgreSQL", "psycopg[binary] en Python (psycopg.connect(os.environ[\"DATABASE_URL\"])), pg en Node (new Pool({connectionString: process.env.DATABASE_URL}))"),
         "mariadb": ("MariaDB", "pymysql en Python (host, user, password et database lus dans MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD et MYSQL_DATABASE), "
                                "mysql2 en Node (createConnection(process.env.DATABASE_URL))")}
PARLE_BASE = re.compile(r"(?i)\b(postgres\w*|mariadb|mysql|sql|database_url|bases? de données|(dans|en|la) (la )?base|tables?)\b")


def base_du_projet(nom, depot):
    """« postgres » ou « mariadb » si le projet a une vraie base pour ses tests (« .hibou/base »), "" sinon."""
    ok, sortie = dans(nom, "cat .hibou/base", depot)
    return {"postgres": "postgres", "mariadb": "mariadb", "mysql": "mariadb"}.get(sortie.strip(), "") if ok else ""


def consigne_base(base):
    """Le petit modèle, sans base quand il lance python lui-même, se rabattait sur SQLite (N969)."""
    nom, pilotes = BASES[base]
    return (f"Ce projet a une vraie base {nom}. hibou-tests l'ouvre, neuve à chaque passage, et donne son adresse dans DATABASE_URL, qui n'existe pas ailleurs : lance tes tests seulement par "
            f"hibou-tests.\nPilote disponible ici : {pilotes} ; ajoute-le aux dépendances du projet. Jamais une autre base à la place (ni SQLite, ni fichier, ni simulation).\n\n")


def base_utilisee(nom, url, sid, t0, depot, base):
    """Les tests du ticket ont-ils ouvert la vraie base (N969) ? Une reprise au plus. Rend la phrase pour la pull request."""
    def bilan():
        ok, sortie = dans(nom, "hibou-tests 2>&1", depot)
        return next((l for l in reversed(sortie.splitlines()) if l.startswith("Base : ")), "") if ok else ""
    b = bilan()
    if "aucune connexion" in b and time.time() - t0 < DUREE:
        oc(url, "POST", f"/session/{sid}/prompt", {"text":
            f"Tes tests passent, mais aucun ne s'est connecté à la base {BASES[base][0]}.\n{consigne_base(base)}"
            "Corrige le code et les tests, relance hibou-tests jusqu'à lire « Base : … connexion(s) », puis commite et fais git push."})
        attendre(url, sid, t0)
        b = bilan()
    return f"À vérifier : les tests passent sans jamais se connecter à la base {BASES[base][0]} du projet." if "aucune connexion" in b else b if "connexion" in b else ""


def filmer(nom, url, sid, t0, depot, n):
    """Défaut qui se voit dans une page : le geste du ticket rejoué après la correction, en film dans la pull request n (N966). Rend la phrase à y écrire, "" sinon."""
    def film():
        return any("<video" in (c.get("body") or "") for c in api("GET", f"/repos/{ORG}/{depot}/issues/{n}/comments") or [])

    if film() or time.time() - t0 > DUREE:
        return ""
    _, genre = lancer(nom, "hibou-app demarrer >/dev/null 2>&1 && curl -sL -m 30 -o /dev/null -w '%{content_type}' http://localhost:8080/", depot, 600)
    if "text/html" not in genre:   # pas d'application, ou pas de page
        return ""
    # Le film est-il possible ici ? Essayé par le code : un navigateur en panne n'est pas un ticket sans page (N980).
    ok, sortie = dans(nom, "cd /tmp && echo 'await expect(page.locator(\"body\")).toHaveCount(1);' > essai-film.js && hibou-parcours essai-film.js essai-film", depot)
    if not ok:
        print(f"{depot}#{n} : navigateur en panne, {sortie[:600]}")
        return "Pas de film : le navigateur de l'agent ne démarre pas. À essayer à la main avant de fusionner."
    oc(url, "POST", f"/session/{sid}/prompt", {"text":
        "Ta correction est en ligne et l'application tourne sur http://localhost:8080. Relis le ticket : décrit-il quelque chose qu'on voit ou qu'on fait dans une page, même si tu as corrigé "
        "un autre fichier ? Si non, réponds seulement « SANS PAGE ». Si oui, écris dans /tmp/film.js les gestes du ticket, jusqu'au bon résultat vérifié avec « expect » (page est déjà "
        "ouverte sur l'accueil ; hibou-parcours seul donne un exemple), puis lance hibou-parcours /tmp/film.js correction. Si une étape échoue, corrige /tmp/film.js et recommence, deux fois "
        "au plus. Ne change rien au projet. Une fois le parcours suivi jusqu'au bout, lance forgejo-pr : il joint le film."})
    attendre(url, sid, t0)
    if film() or ("SANS PAGE" in reponse(url, sid) and not dans(nom, "[ -s /tmp/film.js ]")[0]):   # un film commencé : il y a bien une page
        return ""
    # Film fait mais pas envoyé : refait et joint ici. Un parcours qui échoue n'est pas joint.
    dans(nom, "[ -s /tmp/film.js ] && hibou-parcours /tmp/film.js correction && forgejo-pr", depot)
    return "" if film() else "Pas de film : le geste décrit dans le ticket n'a pas pu être rejoué dans la page. À essayer à la main avant de fusionner."


def suivi():
    try:
        return json.load(open(SUIVI))
    except (OSError, ValueError):
        return {}


def noter_suivi(cle, valeur):
    s = suivi()
    s[cle] = valeur
    if valeur is None:
        del s[cle]
    json.dump(s, open(SUIVI + ".tmp", "w"))
    os.replace(SUIVI + ".tmp", SUIVI)


def ouverte(depot, n, ids, pr, qui, duree, plus="", resultat="fait"):
    """Fin d'un ticket réussi : pull request suivie, étiquette et message."""
    noter_suivi(f"{depot}#{pr['number']}", {"qui": qui, "revue": 0, "commentaire": 0, "maj": ""})
    poser(depot, n, ids, ["hibou-fait"], ["hibou-en-cours", "hibou-plan"])
    commenter(depot, n, f"Pull request ouverte : {pr['html_url']} (en {duree_lisible(duree)}). À relire avant de fusionner ; "
                        f"tes remarques envoyées en relecture sont reprises ici d'office, et le ticket se fermera à la fusion.{plus}")
    mesurer(resultat, duree)


def lecteurs(depot):
    """(privé, équipes et personnes ajoutées) : qui peut ouvrir ce projet."""
    base = f"/repos/{ORG}/{depot}"
    return bool(api("GET", base)["private"]), ({"équipe " + e["name"] for e in api("GET", f"{base}/teams") or []}
                                               | {u["login"] for u in api("GET", f"{base}/collaborators?limit=100") or []})


def deja_ecrit(nom, depot, texte):
    """(texte à joindre à la demande, fonctions) : fonctions proches déjà écrites dans d'autres projets (N968). Le petit modèle ne pense pas à les chercher.

    Seulement des projets que tous les lecteurs de celui-ci peuvent déjà ouvrir : le code repris et sa source seront écrits dans la pull request.
    """
    try:
        corps = shlex.quote(json.dumps({"texte": texte, "projet": depot}))
        ok, sortie = dans(nom, 'curl -fsS -m 60 --noproxy "*" -H "X-Hibou-Agent: $FORGEJO_TOKEN" -H "Content-Type: application/json" '
                               f'--data-binary {corps} "${{HIBOU_RECHERCHE:-http://hibou-recherche:8091}}/fonctions"')
        trouvees = json.loads(sortie) if ok else []
        prive, qui = lecteurs(depot) if trouvees else (True, set())
        ouverts = {}
        for d in {f["depot"] for f in trouvees}:
            p, q = lecteurs(d)
            ouverts[d] = qui <= q and (prive or not p)
        trouvees = [f for f in trouvees if ouverts[f["depot"]]]
    except Exception as e:  # noqa: BLE001 : une aide de plus, jamais un arrêt
        print(f"{depot} : fonctions des autres projets non cherchées ({e.__class__.__name__})")
        return "", []
    if not trouvees:
        return "", []
    return ("Fonctions déjà écrites dans d'autres projets, qui font peut-être ce que le ticket demande :\n"
            + "\n".join(f"- {f['signature']} : forgejo-chercher --lire {f['depot']}/{f['chemin']} (ligne {f['ligne']})" for f in trouvees)
            + "\nLis-les avant d'écrire du code. Si l'une convient, reprends-la telle quelle au lieu d'en écrire une autre, et écris « Repris de <projet>/<chemin> » dans la description "
              "de la pull request. Sinon, dis dans cette description, en une ligne, pourquoi elle ne convient pas.\n\n"), trouvees


def reprise(ligne, source, ajoute):
    """La fonction qui commence à cette ligne de la source est-elle dans les lignes ajoutées ? Au moins la moitié de ses lignes, telles quelles. Fonction pure."""
    lignes = source.splitlines()[ligne - 1:]
    if not lignes:
        return False
    retrait, corps = len(lignes[0]) - len(lignes[0].lstrip()), [lignes[0]]
    for l in lignes[1:80]:
        if l.strip() and len(l) - len(l.lstrip()) <= retrait:
            break
        corps.append(l)
    corps = [l.strip() for l in corps if len(l.strip()) >= 12]
    return len(corps) > 1 and 2 * sum(l in ajoute for l in corps) >= len(corps)


def citer_sources(nom, depot, n, trouvees):
    """Fonction reprise d'un autre projet sans que la pull request n le dise : la source y est ajoutée par le code (N984)."""
    if not trouvees:
        return
    ajoute = {l[1:].strip() for l in dans(nom, "git diff origin/main...HEAD", depot)[1].splitlines() if l.startswith("+")}
    corps = api("GET", f"/repos/{ORG}/{depot}/pulls/{n}").get("body") or ""
    neuves = [f"Repris de {f['depot']}/{f['chemin']}" for f in trouvees if f"{f['depot']}/{f['chemin']}" not in corps
              and reprise(f["ligne"], dans(nom, f"forgejo-chercher --lire {shlex.quote(f['depot'] + '/' + f['chemin'])}")[1], ajoute)]
    if neuves:
        api("PATCH", f"/repos/{ORG}/{depot}/pulls/{n}", {"body": corps + "\n\n" + "\n".join(dict.fromkeys(neuves))})


def traiter(t, ids, plan=False, confie=""):
    """confie : personne (ou compte de l'agent, la nuit) pour qui il travaille, quand aucune étiquette « hibou » n'est posée sur ce ticket."""
    depot, n = t["repository"]["name"], t["number"]
    etiquette = "hibou-plan" if plan else "hibou"
    nuit = confie == "hibou-dev"
    qui = confie or accepte(depot, n, ids, etiquette)
    if not qui:
        return
    poser(depot, n, ids, ["hibou-en-cours"], [e for e in ETATS if not (plan and e == etiquette)])   # gardée : un plan interrompu reste un plan
    commenter(depot, n, f"Je m'en occupe{'' if nuit else f', à la demande de @{qui}'}. Je reviens ici avec "
                        + ("un plan, sans toucher au code." if plan else "une pull request à relire."))
    t0, dernier, pr, preuve = time.time(), "", None, ""
    try:
        with instance(depot, n, qui) as (nom, url):
            # Dépôt cloné d'avance et session ouverte dedans : chaque commande de l'agent repart de ce dossier (N936).
            clone, sortie = dans(nom, f"git clone -q git@forge.{DOMAINE}:{ORG}/{depot}.git")
            session = {"title": f"Ticket {depot}#{n}", "location": {"directory": f"/workspace/{depot}" if clone else "/workspace"}, "permissions": SEUL}
            if plan:
                if not clone:
                    raise RuntimeError(f"dépôt non cloné : {sortie[-200:]}")
                session |= {"agent": "plan", "permissions": LECTURE}
            sid = oc(url, "POST", "/session", session)["id"]
            corps = (t.get("body") or "").strip()[:4000]
            # Échanges du ticket (plan, réponses aux questions d'un passage précédent), sans les messages d'état de l'agent.
            tous = [c for c in api("GET", f"/repos/{ORG}/{depot}/issues/{n}/comments") or []
                    if not (c.get("body") or "").startswith(("Je m'en occupe", "Pull request ouverte", "Je n'ai pas abouti"))]
            messages = [c for c in tous[:-10] if est_plan(c)][-1:] * (not any(map(est_plan, tous[-10:]))) + tous[-10:]   # le dernier plan reste, même loin
            fil = "\n\n".join(f"@{(c.get('user') or {}).get('login', '?')} : {(c.get('body') or '').strip()[:6000 if est_plan(c) else 1500]}" for c in messages)
            base = base_du_projet(nom, depot) if clone else ""
            ailleurs, trouvees = deja_ecrit(nom, depot, f"{t['title']}\n{corps}")
            ci_libre = PARLE_CI.search("\n".join([t["title"], corps, *(c.get("body") or "" for c in messages if (c.get("user") or {}).get("login") not in COMPTES)]))
            demande = (f"Dans le dépôt {ORG}/{depot}, {'prépare le plan du' if plan else 'traite le'} ticket n° {n} : « {t['title']} ».\n\n{corps}\n\n"
                       + (f"Échanges dans le ticket :\n\n{fil}\n\n" if fil else "") + ailleurs
                       + (consigne_base(base) if base else "")
                       + ("Un plan ne pose pas de question : un choix que le ticket laisse ouvert va dans « À décider », avec ce que tu proposes.\n\n" if plan else
                          "Si la demande est trop floue pour être faite sans deviner, n'écris aucun code : réponds seulement par une ligne "
                          "« QUESTIONS : » suivie de tes questions, courtes et numérotées.\n\n"))
            if plan:
                demande += (f"Tout le projet est dans /workspace/{depot} : ne cherche rien ailleurs. Lis le code concerné, sans rien modifier, puis réponds seulement par le plan, en Markdown, 40 lignes au plus :\n"
                            "- « **Ce que je vais faire** » : deux phrases ;\n- « **Étapes** » : liste numérotée, avec les fichiers réels à changer ou à créer ;\n"
                            "- « **Tests** » : ce qui prouvera que ça marche ;\n- « **À décider** » : les choix à confirmer, ou « Rien ».")
            else:
                if any(map(est_plan, messages)):
                    demande += "Le dernier plan ci-dessus fait foi, corrigé par les commentaires qui le suivent.\n\n"
                if not nuit and defaut(t):
                    demande += ("Ce ticket décrit un défaut. Avant de corriger, écris un test qui échoue à cause de lui, avec l'outil de tests du projet, et lance hibou-reproduire : "
                                "il doit dire « Défaut reproduit ». Corrige ensuite le code, sans toucher à ce test, jusqu'à ce que hibou-reproduire dise que tes tests passent.\n\n")
                if not ci_libre:
                    demande += "Ne change rien dans .forgejo/workflows : ce ticket ne parle pas de la CI.\n\n"
                demande += ((f"Sinon : le dépôt est déjà cloné dans /workspace/{depot} et chaque commande y démarre ; fais " if clone else
                             f"Sinon fais : forgejo-nouveau-depot {depot} (il clone le dépôt), puis ")
                            + f"une branche agent/{n}-<sujet>, le travail "
                            f"avec ses tests, git add et git commit, puis forgejo-pr \"<titre>\" \"<description>\" (il ajoute « Closes #{n} »).")
            oc(url, "POST", f"/session/{sid}/prompt", {"text": demande})
            terminer(url, sid, t0, "reject" if plan else "once", lire_plan if plan else lambda _: pr_du_ticket(depot, n))
            avis, depart = "", "$(git merge-base origin/main HEAD)"
            if not plan and pr_du_ticket(depot, n):
                if not ci_libre:
                    remettre_ci(nom, depot)
                avis = ci_de_la_base(nom, depot) if base else ""
                depart = dans(nom, "git rev-parse HEAD", depot)[1]

            def verte():   # une CI qui ne peut pas ouvrir la base ne se corrige pas dans le code
                return pr_du_ticket(depot, n) if avis.startswith("À faire") else corriger_ci(url, sid, t0, lambda: pr_du_ticket(depot, n), depot)

            if not plan:
                pr = verte()
            dernier = reponse(url, sid)
            if pr and base and PARLE_BASE.search(f"{t['title']}\n{corps}\n{fil}"):
                preuve = base_utilisee(nom, url, sid, t0, depot, base)
                verte()
            preuve = "\n\n".join(x for x in (preuve, avis) if x)
            if pr and not nuit and defaut(t):
                preuve = "\n\n".join(x for x in (preuve, reproduire(nom, url, sid, t0, depot)) if x)
                verte()
                try:
                    preuve = "\n\n".join(x for x in (preuve, filmer(nom, url, sid, t0, depot, pr["number"])) if x)
                except Exception as e:  # noqa: BLE001 : la correction est faite, le film n'est qu'un plus
                    print(f"{depot}#{n} : film non fait ({e.__class__.__name__}: {str(e)[:200]})")
            if pr:
                if not ci_libre:
                    remettre_ci(nom, depot, depart)
                citer_sources(nom, depot, pr["number"], trouvees)
    except Exception as e:  # noqa: BLE001
        dernier = dernier or f"{e.__class__.__name__}: {str(e)[:200]}"
    duree = int(time.time() - t0)
    pr = None if plan else pr_du_ticket(depot, n)
    ecrit = lire_plan(dernier) if plan else ""
    q = "" if pr or ecrit else questions(dernier)   # un plan rendu l'emporte sur ses questions
    if q:
        poser(depot, n, ids, ["hibou-questions"], ["hibou-en-cours", "hibou-plan"])
        commenter(depot, n, f"Avant de commencer, j'ai besoin de précisions :\n\n{q}\n\nRéponds ici, puis repose l'étiquette « {etiquette} ».")
        mesurer("questions", duree)
    elif ecrit:
        poser(depot, n, ids, ["hibou-plan-pret"], ["hibou-en-cours", "hibou-plan"])
        commenter(depot, n, f"{PLAN}\n\n{ecrit[:6000]}\n\n---\nCorrige-le en commentaire si besoin, puis pose l'étiquette « hibou » : "
                            "je code d'après ce plan et tes commentaires. « hibou-plan » de nouveau : je le refais.")
        mesurer("plan", duree)
    elif pr:
        ouverte(depot, n, ids, pr, qui, duree, f"\n\n{preuve}" if preuve else "")
        if preuve:
            commenter(depot, pr["number"], preuve)
    else:
        poser(depot, n, ids, ["hibou-echec"], ["hibou-en-cours", "hibou-plan"])
        extrait = "\n".join("> " + l for l in (dernier.strip() or "(aucun message)")[-800:].splitlines())
        commenter(depot, n, f"Je n'ai pas abouti (au bout de {duree_lisible(duree)}), {'aucun plan écrit' if plan else 'aucune pull request ouverte'}. "
                            f"Dernier message de l'agent :\n\n{extrait}\n\nPrécise le ticket puis repose l'étiquette « {etiquette} », ou traite-le avec ton instance OpenCode.")
        mesurer("echec", duree)
    print(f"{depot}#{n} : {'PR ' + pr['html_url'] if pr else 'plan' if plan else 'sans PR'} ({duree} s)")


PLAN = "**Plan proposé**"


def est_plan(c):
    return (c.get("user") or {}).get("login") == "hibou-dev" and (c.get("body") or "").startswith(PLAN)


# ─── Relectures (N803) ───────────────────────────────────────────────────────
def remarques(depot, n, vu, tout=False):
    """(remarques à traiter, repère à garder) : relectures envoyées par l'équipe dev après le repère, fils résolus exclus.

    tout : toutes les remarques encore ouvertes, celles du relecteur automatique comprises (étiquette posée sur la pull request).
    """
    base, liste, connus = f"/repos/{ORG}/{depot}/pulls/{n}/reviews", [], {}
    revue, commentaire = vu.get("revue", 0), vu.get("commentaire", 0)
    neuf = dict(vu)

    def ecoute(login):
        if login not in connus:
            connus[login] = login == "hibou-relecteur" if login in COMPTES else autorise(login)
        return connus[login] and (tout or login not in COMPTES)

    for r in api("GET", base + "?limit=100") or []:
        if r.get("state") not in ("COMMENT", "REQUEST_CHANGES", "APPROVED") or r.get("dismissed"):
            continue
        login = (r.get("user") or {}).get("login")
        neuf["revue"] = max(neuf.get("revue", 0), r["id"])
        texte = (r.get("body") or "").strip()
        # L'avis général du relecteur automatique (résumé, tests) n'est pas une remarque à corriger.
        if texte and login not in COMPTES and (tout or r["id"] > revue) and ecoute(login):
            liste.append({"revue": r["id"], "chemin": "", "ligne": 0, "qui": login, "texte": texte[:3000], "extrait": ""})
        if not r.get("comments_count"):
            continue
        for c in api("GET", f"{base}/{r['id']}/comments") or []:
            login = (c.get("user") or {}).get("login")
            neuf["commentaire"] = max(neuf.get("commentaire", 0), c["id"])
            if c.get("resolver") or not (tout or c["id"] > commentaire) or not ecoute(login):
                continue
            liste.append({"revue": r["id"], "chemin": c["path"], "ligne": c.get("position") or 0, "avant": c.get("original_position") or 0,
                          "qui": login, "texte": (c.get("body") or "").strip()[:3000], "extrait": "\n".join((c.get("diff_hunk") or "").splitlines()[-6:])})
    return liste[:20], neuf


def lire_reponses(texte):
    """{numéro: réponse} depuis les lignes « [1] Fait : … » du dernier message. Fonction pure, testée par autotest."""
    texte = re.sub(r"(?mi)^([\s>*#-]*)(?:Remarque\s*)?(\d+)\**\s*[.):]\s*(?=\**(?:Fait|Pas changé)\b)", r"\1[\2] ", texte or "")   # « 1. Fait : … » (N963)
    morceaux = re.split(r"(?m)^[\s>*#-]*\[(\d+)\](?:\*\*)?\s*:?\s*", texte)
    return {int(k): re.sub(r"\s*\n\s*\n.*", "", v, flags=re.S).strip()[:1000] for k, v in zip(morceaux[1::2], morceaux[2::2]) if v.strip()}


def demande_relecture(depot, pr, liste):
    points = []
    for i, r in enumerate(liste, 1):
        ou = f"`{r['chemin']}` ligne {r['ligne'] or r.get('avant')}" if r["chemin"] else "remarque générale"
        points.append(f"[{i}] {ou}, @{r['qui']} : {r['texte']}" + (f"\n```diff\n{r['extrait']}\n```" if r["extrait"] else ""))
    return (f"Ce dossier est la branche {pr['head']['ref']} de la pull request {ORG}/{depot}#{pr['number']} : « {pr['title']} ». "
            "Elle vient d'être relue. Traite chaque remarque :\n\n" + "\n\n".join(points) + "\n\n"
            "Pour chacune : corrige le code si elle est juste ; si c'est une question, ou si elle est fausse, ne change rien et explique pourquoi. "
            "Ne touche à rien d'autre. Lance les tests, puis git add, git commit et forgejo-pr (il met à jour cette pull request).\n\n"
            "Termine par une ligne par remarque, avec son numéro : « [1] Fait : <ce qui a changé> » ou « [1] Pas changé : <pourquoi> ».")


def relecture(depot, pr, liste, qui, ids):
    """L'agent reprend sa pull request d'après les remarques, puis répond dans chaque fil. Vrai s'il a pu répondre."""
    n, branche, t0 = pr["number"], pr["head"]["ref"], time.time()
    base = f"/repos/{ORG}/{depot}/pulls/{n}"
    poser(depot, n, ids, ["hibou-en-cours"], ["hibou"])
    avant, dernier, regle = pr["head"]["sha"], "", ""
    try:
        with instance(depot, n, qui) as (nom, url):
            ok, sortie = dans(nom, f"git clone -q --branch {shlex.quote(branche)} git@forge.{DOMAINE}:{ORG}/{depot}.git")
            if not ok:
                raise RuntimeError(f"branche non clonée : {sortie[-200:]}")
            sid = oc(url, "POST", "/session", {"title": f"Relecture {depot}#{n}", "location": {"directory": f"/workspace/{depot}"}, "permissions": SEUL})["id"]
            oc(url, "POST", f"/session/{sid}/prompt", {"text": demande_relecture(depot, pr, liste)})
            attendre(url, sid, t0)
            dernier = reponse(url, sid)
            # Un petit modèle oublie souvent la fin : ce qui est corrigé mais pas envoyé l'est ici (gitleaks compris, dans forgejo-pr).
            if dans(nom, f"[ -n \"$(git status --porcelain --untracked-files=no)\" ] || [ \"$(git rev-list --count {shlex.quote('origin/' + branche + '..HEAD')})\" -gt 0 ]", depot)[0]:
                dans(nom, "forgejo-pr 'Reprise après relecture'", depot)
            ci_libre = PARLE_CI.search("\n".join(r["chemin"] + " " + r["texte"] for r in liste))
            if api("GET", base)["head"]["sha"] != avant:
                corriger_ci(url, sid, t0, lambda: api("GET", base), depot)
            if not ci_libre:
                remettre_ci(nom, depot, avant)
            if any(r["qui"] not in COMPTES for r in liste):
                regle = lire_regle(oc(url, "POST", f"/session/{sid}/generate", {"prompt": DEMANDE_REGLE}))
    except Exception as e:  # noqa: BLE001
        dernier = dernier or f"{e.__class__.__name__}: {str(e)[:200]}"
    duree, sha = int(time.time() - t0), api("GET", base)["head"]["sha"]
    dites = lire_reponses(dernier)
    for i, r in enumerate(liste, 1):
        if r["chemin"] and i in dites:
            try:
                api("POST", f"{base}/reviews/{r['revue']}/comments", {"path": r["chemin"], "new_position": r["ligne"], "old_position": r["avant"], "body": dites[i]})
                del dites[i]
            except urllib.error.HTTPError as x:   # ligne disparue : la réponse part dans le bilan
                print(f"{depot}#{n} : réponse {i} refusée dans son fil (HTTP {x.code})")
    poser(depot, n, ids, [], ["hibou-en-cours", "hibou"])
    if sha == avant and not lire_reponses(dernier):
        extrait = "\n".join("> " + l for l in (dernier.strip() or "(aucun message)")[-800:].splitlines())
        commenter(depot, n, f"Je n'ai pas réussi à reprendre cette relecture (au bout de {duree_lisible(duree)}) : rien n'est changé. Dernier message de l'agent :\n\n"
                            f"{extrait}\n\nPrécise tes remarques puis pose l'étiquette « hibou » sur la pull request.")
        mesurer("echec", duree)
        return False
    bilan = f"Relecture reprise en {duree_lisible(duree)} : " + (f"corrigé dans {sha[:10]}, à relire." if sha != avant else "rien à changer dans le code.")
    reste = "\n".join(f"- {'@' + liste[i - 1]['qui'] + ' : ' if 0 < i <= len(liste) else ''}{v}" for i, v in sorted(dites.items()))
    muettes = [r for i, r in enumerate(liste, 1) if i not in lire_reponses(dernier)]
    if muettes:
        reste += ("\n" if reste else "") + "- Sans réponse de ma part, à vérifier : " + ", ".join(
            f"`{r['chemin']}:{r['ligne'] or r['avant']}`" if r["chemin"] else f"la remarque générale de @{r['qui']}" for r in muettes) + "."
    commenter(depot, n, bilan + ("\n\n" + reste if reste else ""))
    if regle:
        try:
            proposer_regle(depot, regle, n, qui)
        except Exception as x:  # noqa: BLE001 : la relecture est faite, la règle n'est qu'un plus
            print(f"{depot}#{n} : règle non proposée ({x.__class__.__name__})")
    mesurer("relecture", duree)
    print(f"{depot}#{n} : relecture reprise, {len(liste)} remarque(s) ({duree} s)")
    return True


# ─── Règles retenues (N804) ──────────────────────────────────────────────────
DEMANDE_REGLE = ("Relis les remarques que tu viens de traiter. L'une d'elles est-elle une règle durable, valable pour tout ce dépôt et pas seulement pour "
                 "cette pull request (style, outil, convention, chose à ne jamais faire) ? Si oui, réponds par une seule ligne « REGLE : » suivie "
                 "d'une phrase courte à l'impératif, compréhensible sans connaître cette pull request. Sinon, réponds « AUCUNE ».")
BRANCHE_REGLES, SECTION = "agent/regles", "## Règles retenues"


def lire_regle(rep):
    """Règle proposée par le modèle, sur une ligne, ou "". Fonction pure, testée par autotest."""
    texte = rep.get("text", "") if isinstance(rep, dict) else str(rep or "")
    m = re.search(r"(?im)^\W*R[EÈ]GLE[\s*_]*:\s*(.+)$", texte)
    regle = re.sub(r"\s+", " ", m.group(1)).strip(" *`_") if m else ""
    return regle if 15 <= len(regle) <= 240 and not regle.upper().startswith("AUCUNE") else ""


def ajouter_regle(texte, regle, n):
    """Fichier avec la règle au bout de « Règles retenues », ou None si elle y est déjà. Fonction pure, testée par autotest."""
    norme = lambda s: re.sub(r"\W+", " ", re.sub(r"\(#\d+\)\s*$", "", s)).strip().lower()
    if any(difflib.SequenceMatcher(None, norme(l), norme(regle)).ratio() > 0.8 for l in texte.splitlines()):
        return None
    ligne = f"- {regle} (#{n})"
    if SECTION not in texte:
        return (texte.rstrip() + "\n\n" if texte.strip() else "# Règles du projet\n\n") + f"{SECTION}\n\n{ligne}\n"
    avant, apres = texte.split(SECTION, 1)
    corps, titre, suite = apres.partition("\n## ")
    return f"{avant}{SECTION}{corps.rstrip()}\n{ligne}\n" + (f"\n## {suite}" if titre else "")


def proposer_regle(depot, regle, n, qui):
    """Une seule pull request de règles ouverte par dépôt, complétée au fil des relectures. Une personne la relit et la fusionne."""
    r = f"/repos/{ORG}/{depot}"
    princ = api("GET", r).get("default_branch") or "main"
    ouverte = next((p for p in api("GET", f"{r}/pulls?state=open&limit=50") or [] if p["head"]["ref"] == BRANCHE_REGLES), None)
    ref = BRANCHE_REGLES if ouverte else princ
    # L'agent lit AGENTS.md, sinon CLAUDE.md : en créer un à côté d'un CLAUDE.md ferait oublier ce dernier.
    fichier, texte, sha = "AGENTS.md", "", None
    for f in ("AGENTS.md", "CLAUDE.md"):
        try:
            c = api("GET", f"{r}/contents/{f}?ref={urllib.parse.quote(ref, safe='')}")
            fichier, texte, sha = f, base64.b64decode(c["content"]).decode(), c["sha"]
            break
        except urllib.error.HTTPError as x:
            if x.code != 404:
                raise
    neuf = ajouter_regle(texte, regle, n)
    if neuf is None:
        return
    if not ouverte:
        try:
            api("DELETE", f"{r}/branches/{urllib.parse.quote(BRANCHE_REGLES, safe='')}")   # reste d'une pull request fermée
        except urllib.error.HTTPError:
            pass
        api("POST", f"{r}/branches", {"new_branch_name": BRANCHE_REGLES, "old_branch_name": princ})
    api("PUT" if sha else "POST", f"{r}/contents/{fichier}", {"content": base64.b64encode(neuf.encode()).decode(), "branch": BRANCHE_REGLES,
        "message": f"{fichier} : règle retenue de la relecture #{n}", **({"sha": sha} if sha else {})})
    if not ouverte:
        ouverte = api("POST", f"{r}/pulls", {"head": BRANCHE_REGLES, "base": princ, "title": f"{fichier} : règles retenues des relectures",
            "body": f"Tirées des remarques de relecture, une ligne par règle avec sa pull request d'origine. L'agent les suivra dans tout le dépôt une fois "
                    f"fusionnées : corrige ou retire une ligne avant, si besoin.\n\nDemandé par @{qui}, via l'agent Hibou."})
    commenter(depot, n, f"J'ai retenu une règle pour ce dépôt : « {regle} » À relire dans {ouverte['html_url']}.")


def relectures(ids):
    """Une reprise au plus par passage. Vrai si l'agent a travaillé."""
    # Étiquette « hibou » posée sur une pull request : toutes les remarques ouvertes.
    for t in api("GET", f"/repos/issues/search?owner={ORG}&labels=hibou&state=open&type=pulls&limit=50") or []:
        depot, n = t["repository"]["name"], t["number"]
        if "hibou" not in {l["name"] for l in t.get("labels", [])}:
            continue
        qui, pr = demandeur(depot, n), api("GET", f"/repos/{ORG}/{depot}/pulls/{n}")
        refus = ("l'étiquette « hibou » est réservée à l'équipe dev" if not autorise(qui) else
                 "je ne reprends que les pull requests ouvertes par l'agent" if (pr.get("user") or {}).get("login") != "hibou-dev" else "")
        liste, neuf = ([], {}) if refus else remarques(depot, n, suivi().get(f"{depot}#{n}", {}), tout=True)
        if not liste:
            poser(depot, n, ids, [], ["hibou"])
            commenter(depot, n, f"Je ne reprends pas cette pull request : {refus or 'aucune remarque de relecture ouverte'}.")
            continue
        if f"{depot}#{n}" in suivi():
            noter_suivi(f"{depot}#{n}", neuf)
        relecture(depot, pr, liste, qui, ids)
        return True
    # Pull requests nées d'un ticket : chaque relecture envoyée est reprise d'office.
    for cle, vu in suivi().items():
        depot, n = cle.rsplit("#", 1)
        try:
            pr = api("GET", f"/repos/{ORG}/{depot}/pulls/{n}")
        except urllib.error.HTTPError as x:
            if x.code == 404:
                noter_suivi(cle, None)
            continue
        if pr.get("state") != "open":
            noter_suivi(cle, None)
            continue
        if pr.get("updated_at") == vu.get("maj"):
            continue
        liste, neuf = remarques(depot, pr["number"], vu)
        # Repère noté avant de travailler : une relecture qui échoue n'est pas rejouée toutes les deux minutes.
        noter_suivi(cle, {**neuf, "maj": "" if liste else pr["updated_at"]})
        if liste:
            relecture(depot, pr, liste, next(r["qui"] for r in liste), ids)
            return True
    return False


def main():
    import importlib.util
    sp = importlib.util.spec_from_file_location("suites", os.path.join(os.path.dirname(os.path.abspath(__file__)), "agent_suites.py"))
    suites = importlib.util.module_from_spec(sp); sp.loader.exec_module(suites)
    suites.a = sys.modules[__name__]
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))   # arrêt du service : le conteneur est retiré, le passage suivant le dit
    ids = etiquettes()
    if "hibou" not in ids:
        print("Étiquette « hibou » absente de l'organisation."); return 1
    # Reprise : un ticket resté « en cours » (forge redémarrée pendant le travail) est remis en file.
    for t in api("GET", f"/repos/issues/search?owner={ORG}&labels=hibou-en-cours&state=open&limit=50") or []:
        depot, n = t["repository"]["name"], t["number"]
        if subprocess.run(["docker", "ps", "-q", "-f", f"name=hibou-agent-{depot}-{n}-"], capture_output=True, text=True).stdout.strip():
            continue
        if t.get("pull_request"):
            poser(depot, n, ids, [], ["hibou-en-cours"])
            commenter(depot, n, "J'ai été interrompu pendant la reprise de cette relecture. Pose l'étiquette « hibou » ici pour que je recommence.")
        elif (t.get("user") or {}).get("login") == "hibou-dev":   # travail de nuit coupé : à une personne de dire s'il reprend
            poser(depot, n, ids, [], ["hibou-en-cours"])
            if not suites.parent(t):   # étape d'un ticket découpé : reprise au passage suivant
                commenter(depot, n, "J'ai été interrompu. Pose l'étiquette « hibou » pour que je reprenne.")
        else:
            poser(depot, n, ids, [] if {"hibou-plan", "hibou-decoupe", "hibou-solutions"} & {l["name"] for l in t["labels"]} else ["hibou"], ["hibou-en-cours"])
    if suites.fusions(ids):   # branche principale cassée : avant tout le reste
        return 0
    if relectures(ids):   # d'abord finir ce qui est commencé ; un seul travail par passage
        return 0
    if suites.suivantes(ids):
        return 0
    file = []
    for e in ("hibou", "hibou-plan", "hibou-decoupe", "hibou-solutions"):
        file += [(t["updated_at"], t["id"], t, e)
                 for t in api("GET", f"/repos/issues/search?owner={ORG}&labels={e}&state=open&type=issues&limit=50") or []
                 if e in {l["name"] for l in t.get("labels", [])}]
    if file:
        _, _, ticket, e = min(file, key=lambda x: x[:2])   # le plus ancien d'abord
        if e == "hibou-decoupe":
            suites.decouper(ticket, ids)
        elif e == "hibou-solutions":
            suites.comparer(ticket, ids)
        elif e == "hibou" and suites.etapes(ticket["repository"]["name"], ticket["number"]):
            suites.enchainer(ticket, ids)
        else:
            traiter(ticket, ids, e == "hibou-plan")
    return 0


if __name__ == "__main__":
    sys.exit(main())
