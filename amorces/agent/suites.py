"""Hibou : ce que l'agent par étiquette fait autour d'un ticket ou d'une fusion. Chargé par agent.py, sous le même verrou.

- « hibou-decoupe » (N813) : un gros ticket devient deux à huit petits tickets ; « hibou » les lance ensuite dans l'ordre, le suivant après la fusion du précédent.
- « hibou-solutions » (N817) : trois solutions écrites l'une après l'autre, départagées par les tests ; une seule pull request.
- Fusion qui casse la branche principale (N811) : une pull request d'annulation, avec la cause ; une personne décide.
- Nouvelle étiquette de version (N812) : notes rédigées d'après les pull requests fusionnées.
« a » est le module agent.py, donné au chargement.
"""
import json, os, re, shlex, time, urllib.error, urllib.parse, urllib.request

a = None
DECOUPAGE = "**Découpage proposé**"
EXCLUS = re.compile(r"^(hibou-|modele-)")
VERSION = re.compile(r"^v?\d+(\.\d+)+")


def demander(texte, maxi=1500):
    """Une réponse du modèle de dev, sans outil ni raisonnement (mêmes réglages que le relecteur), ou "" s'il ne répond pas."""
    try:
        c = json.load(open("/srv/hibou/opencode.json"))
        r = c["providers"]["hibou"]["settings"]
        corps = {"model": c["model"].split("/", 1)[1], "temperature": 0.2, "max_tokens": maxi, "chat_template_kwargs": {"enable_thinking": False},
                 "messages": [{"role": "user", "content": texte}]}
        q = urllib.request.Request(r["baseURL"] + "/chat/completions", json.dumps(corps).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {r['apiKey']}"})
        with urllib.request.urlopen(q, timeout=900) as f:
            return (json.load(f)["choices"][0]["message"].get("content") or "").strip()
    except Exception as x:  # noqa: BLE001 : le travail se termine sans le texte du modèle
        print(f"modèle de dev : pas de réponse ({x.__class__.__name__})")
        return ""


# ─── Gros ticket découpé (N813) ──────────────────────────────────────────────
def lire_etapes(texte):
    """[(titre, corps)] depuis « ### 1. Titre » ; [] s'il n'y en a pas de deux à huit. Fonction pure, testée par autotest."""
    # Titre, sinon ligne en gras : le modèle ne garde pas toujours la forme demandée (N963).
    for forme in (r"(?m)^#{1,6}\s*\**(?:[ÉE]tape\s*)?\d+\s*[.):—–-]\s*(.+)$", r"(?m)^\*\*(?:[ÉE]tape\s*)?\d+\s*[.):—–-]\s*(.+?)\*\*\s*:?\s*$", r"(?m)^\d+[.)]\s*\*\*(.+?)\*\*\s*:?\s*$"):
        m = re.split(forme, texte or "")
        e = [(t.strip(" *`:"), c.strip()) for t, c in zip(m[1::2], m[2::2]) if t.strip(" *`:")]
        if 2 <= len(e) <= 8:
            return e
    return []


def etapes(depot, n):
    """Numéros des tickets du dernier découpage de ce ticket, dans l'ordre."""
    com = [c for c in a.api("GET", f"/repos/{a.ORG}/{depot}/issues/{n}/comments") or []
           if (c.get("user") or {}).get("login") == "hibou-dev" and (c.get("body") or "").startswith(DECOUPAGE)]
    return [int(x) for x in re.findall(r"(?m)^\d+\. #(\d+)", com[-1]["body"])] if com else []


def parent(t):
    """Numéro du gros ticket dont celui-ci est une étape, ou None."""
    m = re.search(r"(?m)^Étape \d+ sur \d+ de #(\d+)\.$", t.get("body") or "")
    return int(m.group(1)) if m and (t.get("user") or {}).get("login") == "hibou-dev" else None


def noms(t):
    return {l["name"] for l in t.get("labels") or []}


def decouper(t, ids):
    depot, n, t0 = t["repository"]["name"], t["number"], time.time()
    qui = a.accepte(depot, n, ids, "hibou-decoupe")
    if not qui:
        return
    base = f"/repos/{a.ORG}/{depot}/issues"
    a.poser(depot, n, ids, ["hibou-en-cours"], [e for e in a.ETATS if e != "hibou-decoupe"])
    a.commenter(depot, n, f"Je m'en occupe, à la demande de @{qui}. Je reviens ici avec un découpage en petits tickets, sans toucher au code.")
    dernier = ""
    try:
        with a.instance(depot, n, qui) as (nom, url):
            ok, sortie = a.dans(nom, f"git clone -q git@forge.{a.DOMAINE}:{a.ORG}/{depot}.git")
            if not ok:
                raise RuntimeError(f"dépôt non cloné : {sortie[-200:]}")
            sid = a.oc(url, "POST", "/session", {"title": f"Découpage {depot}#{n}", "location": {"directory": f"/workspace/{depot}"}, "agent": "plan", "permissions": a.LECTURE})["id"]
            fil = "\n\n".join(f"@{(c.get('user') or {}).get('login', '?')} : {(c.get('body') or '').strip()[:1500]}"
                              for c in (a.api("GET", f"{base}/{n}/comments") or [])[-10:] if not (c.get("body") or "").startswith("Je m'en occupe"))
            a.oc(url, "POST", f"/session/{sid}/prompt", {"text":
                f"Le ticket n° {n} du dépôt {a.ORG}/{depot} est trop gros pour une seule pull request : « {t['title']} ».\n\n{(t.get('body') or '').strip()[:6000]}\n\n"
                + (f"Échanges dans le ticket :\n\n{fil}\n\n" if fil else "")
                + f"Tout le projet est dans /workspace/{depot} : ne cherche rien ailleurs. Lis le code concerné, sans rien modifier, puis découpe-le en deux à huit étapes. Chaque étape donne une pull request courte, qui marche et se teste seule, "
                "et s'appuie sur les étapes d'avant déjà fusionnées. Réponds seulement par les étapes, dans l'ordre, sous cette forme :\n\n"
                "### 1. <titre court, à l'infinitif>\n<ce qui change, dans quels fichiers réels, et le test qui le prouvera ; six lignes au plus>\n\n### 2. <…>\n\n"
                "Si le ticket tient en une seule pull request, réponds « UNE SEULE ». S'il est trop flou, réponds par une ligne « QUESTIONS : » suivie de tes questions."})
            a.terminer(url, sid, t0, "reject", lire_etapes)
            dernier = a.reponse(url, sid)
    except Exception as e:  # noqa: BLE001
        dernier = dernier or f"{e.__class__.__name__}: {str(e)[:200]}"
    duree, liste, q = int(time.time() - t0), lire_etapes(dernier), a.questions(dernier)
    if liste:
        for k in etapes(depot, n):   # découpage refait : les tickets que personne n'a commencés sont remplacés
            v = a.api("GET", f"{base}/{k}")
            if v["state"] == "open" and not noms(v):
                a.commenter(depot, k, f"Remplacé par le nouveau découpage de #{n}.")
                a.api("PATCH", f"{base}/{k}", {"state": "closed"})
        neufs = [a.api("POST", base, {"title": titre[:200], "body": f"{corps[:4000]}\n\nÉtape {i} sur {len(liste)} de #{n}."})["number"] for i, (titre, corps) in enumerate(liste, 1)]
        a.commenter(depot, n, f"{DECOUPAGE}\n\n" + "\n".join(f"{i}. #{k} {titre}" for i, (k, (titre, _)) in enumerate(zip(neufs, liste), 1))
                    + "\n\n---\nCorrige ces tickets, ou ferme ceux dont tu ne veux pas, puis pose l'étiquette « hibou » ici : je les traite dans cet ordre, "
                    "une pull request chacun, le suivant une fois le précédent fusionné. « hibou-decoupe » de nouveau : je recommence le découpage.")
        a.poser(depot, n, ids, ["hibou-plan-pret"], ["hibou-en-cours", "hibou-decoupe"])
        a.mesurer("decoupe", duree)
    elif q or re.search(r"UNE SEULE", dernier):
        a.poser(depot, n, ids, ["hibou-questions"], ["hibou-en-cours", "hibou-decoupe"])
        a.commenter(depot, n, f"Avant de découper, j'ai besoin de précisions :\n\n{q}\n\nRéponds ici, puis repose l'étiquette « hibou-decoupe »." if q else
                    "Ce ticket tient en une seule pull request. Pose l'étiquette « hibou » pour que je le traite, ou « hibou-plan » pour lire un plan d'abord.")
        a.mesurer("questions", duree)
    else:
        a.poser(depot, n, ids, ["hibou-echec"], ["hibou-en-cours", "hibou-decoupe"])
        a.commenter(depot, n, "Je n'ai pas réussi à découper ce ticket. Dernier message de l'agent :\n\n" + "\n".join("> " + l for l in (dernier.strip() or "(aucun message)")[-800:].splitlines()))
        a.mesurer("echec", duree)
    print(f"{depot}#{n} : {len(liste)} étape(s) ({duree} s)")


def enchainer(t, ids):
    """« hibou » posée sur un ticket découpé : ses étapes sont traitées aux passages suivants."""
    depot, n = t["repository"]["name"], t["number"]
    if a.accepte(depot, n, ids, "hibou"):
        a.poser(depot, n, ids, ["hibou-suite"], [e for e in a.ETATS if e != "hibou-suite"])
        a.commenter(depot, n, "Je traite les étapes dans l'ordre. Chaque pull request attend ta fusion avant la suivante ; retire « hibou-suite » pour m'arrêter.")


def suivantes(ids):
    """La prochaine étape d'un ticket découpé, si la précédente est fusionnée. Vrai si l'agent a travaillé."""
    for t in a.api("GET", f"/repos/issues/search?owner={a.ORG}&labels=hibou-suite&state=open&type=issues&limit=50") or []:
        depot, n = t["repository"]["name"], t["number"]
        if "hibou-suite" not in noms(t):
            continue
        ouvertes = [v for k in etapes(depot, n) for v in [a.api("GET", f"/repos/{a.ORG}/{depot}/issues/{k}")] if v["state"] == "open"]
        if not ouvertes:
            a.poser(depot, n, ids, ["hibou-fait"], ["hibou-suite"])
            a.commenter(depot, n, "Toutes les étapes sont terminées. Ferme ce ticket s'il ne reste rien à faire.")
            continue
        if noms(ouvertes[0]) & {*a.ETATS, "hibou-en-cours"}:   # pull request à relire, questions ou échec : à une personne
            continue
        a.traiter({**ouvertes[0], "repository": {"name": depot}}, ids, confie=a.demandeur(depot, n) or "hibou-dev")
        return True
    return False


# ─── Plusieurs solutions (N817) ──────────────────────────────────────────────
PISTES = ["Cherche le plus petit changement qui règle le ticket.",
          "Cherche la solution la plus simple à relire et à faire évoluer, quitte à réorganiser le code que tu touches.",
          "Commence par les cas limites : écris leurs tests, puis le code qui les fait passer."]


def meilleure(notes):
    """Indice de la meilleure solution, ou None si aucune ne passe ses tests. Fonction pure, testée par autotest.

    notes : [{tests, neufs, croises, lignes}] : ses tests passent, elle en ajoute, tests des autres réussis, lignes changées.
    """
    bonnes = [(x["neufs"] > 0, x["croises"], -x["lignes"], -i) for i, x in enumerate(notes) if x["tests"]]
    return -max(bonnes)[3] if bonnes else None


def comparer(t, ids):
    depot, n, debut = t["repository"]["name"], t["number"], time.time()
    qui = a.accepte(depot, n, ids, "hibou-solutions")
    if not qui:
        return
    a.poser(depot, n, ids, ["hibou-en-cours"], [e for e in a.ETATS if e != "hibou-solutions"])
    a.commenter(depot, n, f"Je m'en occupe, à la demande de @{qui} : {len(PISTES)} solutions l'une après l'autre, puis une pull request avec celle qui réussit le mieux les tests. "
                          "C'est environ trois fois plus long qu'un ticket ordinaire.")
    notes, pr, erreur, tableau = [], None, "", ""
    try:
        with a.instance(depot, n, qui) as (nom, url):
            sessions = []
            for i, piste in enumerate(PISTES, 1):
                d, t0 = f"s{i}/{depot}", time.time()
                ok, sortie = a.dans(nom, f"mkdir -p s{i} && git clone -q git@forge.{a.DOMAINE}:{a.ORG}/{depot}.git {shlex.quote(d)} && git -C {shlex.quote(d)} checkout -q -b agent/{n}-solution "
                                         f"&& printf '%s\\n' .venv/ node_modules/ __pycache__/ .pytest_cache/ target/ bin/ obj/ >> {shlex.quote(d)}/.git/info/exclude")
                if not ok:
                    raise RuntimeError(f"dépôt non cloné : {sortie[-200:]}")
                # Rien ne part vers la forge avant la comparaison : ces refus passent après les réglages de l'agent.
                sid = a.oc(url, "POST", "/session", {"title": f"Ticket {depot}#{n}, solution {i}", "location": {"directory": f"/workspace/{d}"},
                                                     "permissions": a.SEUL + [{"action": "shell", "resource": r, "effect": "deny"} for r in ("git push*", "forgejo-pr*")]})["id"]
                a.oc(url, "POST", f"/session/{sid}/prompt", {"text":
                    f"Ce dossier est le dépôt {a.ORG}/{depot}, sur la branche agent/{n}-solution. Traite le ticket n° {n} : « {t['title']} ».\n\n{(t.get('body') or '').strip()[:4000]}\n\n"
                    f"{piste}\n\nTravaille seulement ici, avec les tests qui prouvent ton travail. Lance hibou-tests, puis git add et git commit. N'ouvre pas de pull request et ne pousse rien. "
                    "Finis par trois lignes : ce que tu as changé et pourquoi."})
                a.attendre(url, sid, t0)
                a.dans(nom, "git add -A && git -c core.hooksPath=/dev/null commit -qm 'Fin du travail'", d)   # travail non commité : gardé pour la comparaison
                sessions.append(sid)
            neufs = [a.dans(nom, "git -c core.quotePath=false diff --name-only --diff-filter=A origin/main...HEAD", f"s{i}/{depot}")[1].splitlines() for i in range(1, len(PISTES) + 1)]
            tests = [[f for f in l if re.search(r"(^|/)test_[^/]*\.py$|_test\.(py|go)$|[._-](test|spec)\.\w+$|Tests?\.\w+$", f)] for l in neufs]
            for i in range(len(PISTES)):
                d = f"s{i + 1}/{depot}"
                lignes = sum(int(x) for x in re.findall(r"(?m)^(\d+)\t", a.dans(nom, "git diff --numstat origin/main...HEAD", d)[1]))
                x = {"lignes": lignes, "neufs": len(tests[i]), "croises": 0, "sur": sum(1 for j, l in enumerate(tests) if l and j != i), "tests": lignes > 0 and a.lancer(nom, "hibou-tests", d, 900)[0] == 0}
                for j in range(len(PISTES)):   # les tests écrits par les autres, sur une copie de celle-ci
                    if x["tests"] and j != i and tests[j]:
                        autre = f"/workspace/s{j + 1}/{depot}"
                        copie = " && ".join(f"mkdir -p $(dirname {shlex.quote(f)}) && cp {shlex.quote(autre + '/' + f)} {shlex.quote(f)}" for f in tests[j])
                        py = " ".join(shlex.quote(f) for f in tests[j] if f.endswith(".py"))
                        x["croises"] += a.lancer(nom, f"rm -rf /tmp/croise && cp -a . /tmp/croise && cd /tmp/croise && {copie} && hibou-tests {py}", d, 900)[0] == 0
                notes.append(x)
            k = meilleure(notes)
            tableau = "| Solution | Ses tests | Tests des autres réussis | Lignes ajoutées |\n| --- | --- | --- | --- |\n" + "\n".join(
                f"| {i + 1}. {PISTES[i].split(',')[0].rstrip('.')}{' (retenue)' if i == k else ''} | {'réussis' if x['tests'] else 'échec' if x['lignes'] else 'rien de fait'} | {x['croises']} sur {x['sur']} | {x['lignes']} |"
                for i, x in enumerate(notes))
            if k is not None:
                d = f"s{k + 1}/{depot}"
                if not a.PARLE_CI.search(f"{t['title']}\n{t.get('body') or ''}"):
                    a.remettre_ci(nom, d)
                corps = f"{a.reponse(url, sessions[k])[-1500:]}\n\nSolution retenue parmi {len(PISTES)} :\n\n{tableau}\n\nCloses #{n}"
                ok, sortie = a.dans(nom, f"forgejo-pr {shlex.quote(t['title'])} {shlex.quote(corps)}", d)
                if not ok:
                    raise RuntimeError(f"pull request non ouverte : {sortie[-300:]}")
                pr = a.corriger_ci(url, sessions[k], time.time(), lambda: a.pr_du_ticket(depot, n), depot)
    except Exception as e:  # noqa: BLE001
        erreur = f"{e.__class__.__name__}: {str(e)[:300]}"
    duree, pr = int(time.time() - debut), a.pr_du_ticket(depot, n) or pr
    a.poser(depot, n, ids, [], ["hibou-solutions"])
    if pr:
        a.ouverte(depot, n, ids, pr, qui, duree, f"\n\n{tableau}", "solutions")
    else:
        a.poser(depot, n, ids, ["hibou-echec"], ["hibou-en-cours"])
        a.commenter(depot, n, f"Aucune solution retenue (au bout de {a.duree_lisible(duree)})." + (f"\n\n{tableau}" if tableau else "") + (f"\n\nErreur : {erreur}" if erreur else ""))
        a.mesurer("echec", duree)
    print(f"{depot}#{n} : {'PR ' + pr['html_url'] if pr else 'aucune solution'} ({duree} s)")


# ─── Après une fusion (N811) et à chaque version (N812) ──────────────────────
def fusions(ids):
    """Suit la branche principale et les versions de chaque projet. Vrai si l'agent a travaillé dans un conteneur."""
    fichier, travail = os.path.join(a.ETAT, "fusions.json"), False
    try:
        etat = json.load(open(fichier))
    except (OSError, ValueError):
        etat = {}

    def garder():
        json.dump(etat, open(fichier + ".tmp", "w")); os.replace(fichier + ".tmp", fichier)

    depots, page = [], 1
    while lot := a.api("GET", f"/orgs/{a.ORG}/repos?limit=50&page={page}"):
        depots += [r for r in lot if not (r.get("archived") or r.get("template") or r.get("empty") or EXCLUS.match(r["name"]))]
        page += 1
    for r in depots:
        depot = r["name"]
        neuf = depot not in etat
        vu = etat.setdefault(depot, {"sha": "", "tag": ""})
        try:
            # Lues à chaque passage (N926) : une étiquette posée depuis la page de la forge ou par l'API ne change pas « updated_at », seul un git push le fait.
            tags = [x["name"] for x in a.api("GET", f"/repos/{a.ORG}/{depot}/tags?limit=50") or [] if VERSION.match(x["name"])]
            tag = tags[0] if tags else ""
            if vu.get("maj") == r["updated_at"] and not vu.get("attend") and tag == vu["tag"]:
                continue
            princ = r.get("default_branch") or "main"
            sha = a.api("GET", f"/repos/{a.ORG}/{depot}/branches/{urllib.parse.quote(princ, safe='')}")["commit"]["id"]
            if neuf:   # projet découvert : on part d'ici, sans revenir sur le passé
                vu |= {"sha": sha, "tag": tag, "maj": r["updated_at"]}
                garder(); continue
            if tag != vu["tag"]:
                vu["tag"] = tag; garder()   # noté d'abord : un échec n'est pas rejoué toutes les deux minutes
                if tag:   # vide : étiquette retirée, ou projet refait sous le même nom
                    notes_de_version(depot, tag, tags[1] if len(tags) > 1 else "")
            if sha != vu["sha"]:
                if vu.get("attend", {}).get("sha") != sha:
                    vu["attend"] = {"sha": sha, "depuis": int(time.time())}
                fini, echecs = ci_finie(depot, sha)
                if not fini and time.time() - vu["attend"]["depuis"] < 3600:
                    garder(); continue
                vu["sha"] = sha; vu.pop("attend"); garder()
                if echecs:
                    travail = annuler(depot, princ, sha, echecs) or travail
            else:
                vu.pop("attend", None)
            vu["maj"] = r["updated_at"]; garder()
        except Exception as x:  # noqa: BLE001 : un projet en échec n'arrête pas les autres
            print(f"{depot} : suivi des fusions en échec ({x.__class__.__name__}: {str(x)[:200]})")
        if travail:
            return True
    return False


def ci_finie(depot, sha):
    """(CI terminée, [(tâche, fin du journal)] en échec). Les tâches de sécurité et de fiche ne prouvent pas qu'une fusion a cassé le projet."""
    base, echecs = f"/repos/{a.ORG}/{depot}/actions", []
    runs = (a.api("GET", f"{base}/runs?head_sha={sha}") or {}).get("workflow_runs") or []
    if not runs or any(r.get("status") in ("waiting", "running", "blocked", "queued", "pending", "unknown") for r in runs):
        return False, []
    for r in runs:
        for j in a.api("GET", f"{base}/runs/{r['id']}/jobs") or []:
            if j.get("status") == "failure" and j.get("name") not in ("securite", "fiche"):
                q = urllib.request.Request(f"{a.API}{base}/jobs/{j['id']}/logs", headers=a.H)
                with urllib.request.urlopen(q, timeout=60) as f:
                    echecs.append((j["name"], f.read().decode(errors="replace")[-3000:]))
    return True, echecs


def annuler(depot, princ, sha, echecs):
    """La fusion a-t-elle cassé les tests ? Rejoués ici avant et après elle. Si oui, pull request d'annulation. Rien n'est écrit sur la branche principale."""
    try:
        pr = a.api("GET", f"/repos/{a.ORG}/{depot}/commits/{sha}/pull")
    except urllib.error.HTTPError as x:
        if x.code != 404:
            raise
        return False   # commit sans pull request
    n, t0 = pr["number"], time.time()
    branche = f"hibou/annuler-{n}"
    if pr["head"]["ref"].startswith("hibou/annuler-"):
        a.commenter(depot, n, "Les tests échouent aussi après cette annulation : à regarder par une personne.")
        return False
    with a.instance(depot, n, "hibou-dev") as (nom, _):
        ok, sortie = a.dans(nom, f"git clone -q git@forge.{a.DOMAINE}:{a.ORG}/{depot}.git && cd {shlex.quote(depot)} && git checkout -q {sha}")
        if not ok:
            raise RuntimeError(f"dépôt non cloné : {sortie[-200:]}")
        apres, journal = a.lancer(nom, "hibou-tests", depot, 900)
        avant = a.lancer(nom, f"git clean -qfdx && git checkout -qf {sha}^1 && hibou-tests", depot, 900)[0] if apres not in (0, 3, 124) else 0
        if apres in (0, 3) or avant not in (0, 3) or apres == 124:
            a.commenter(depot, n, f"Après cette fusion, la tâche « {echecs[0][0]} » échoue sur `{princ}`, mais " + (
                "les mêmes tests passent quand je les rejoue : échec passager, ou propre à la CI. " if apres in (0, 3) else
                "les tests n'ont pas fini à temps chez moi. " if apres == 124 else "les tests échouaient déjà avant elle. ") + "Je n'annule rien.")
            return True
        parents = a.dans(nom, f"git rev-list --parents -n 1 {sha} | wc -w", depot)[1]
        ok, sortie = a.dans(nom, f"git checkout -qfB {branche} origin/{shlex.quote(princ)} && git revert --no-edit {'-m 1 ' if parents == '3' else ''}{sha}", depot)
        if not ok:
            a.commenter(depot, n, f"Cette fusion casse les tests de `{princ}`, et je n'ai pas pu préparer son annulation (conflit avec des changements plus récents).")
            return True
        diff = a.dans(nom, f"git show --format= {'-m --first-parent ' if parents == '3' else ''}{sha} | head -c 20000", depot)[1]
        cause = demander("Une pull request a cassé les tests de la branche principale. Dis en français, en trois phrases au plus : la ligne ou le changement en cause, pourquoi le test échoue, "
                         f"et la correction à faire. Si tu n'es pas sûr, dis-le.\n\nPull request : {pr['title']}\n\n```diff\n{diff}\n```\n\nFin des tests :\n\n```\n{journal[-4000:]}\n```", 500)
        corps = (f"La fusion de #{n} casse les tests de `{princ}` : ils passent juste avant elle et échouent juste après, rejoués dans un conteneur neuf.\n\n"
                 + (f"**Cause probable :** {cause}\n\n" if cause else "")
                 + f"Fusionne cette pull request pour revenir en arrière, ou ferme-la si tu préfères corriger directement.\n\n<details><summary>Fin des tests</summary>\n\n```\n{journal[-2500:].replace('```', '')}\n```\n\n</details>")
        ok, sortie = a.dans(nom, f"HIBOU_UTILISATEUR= forgejo-pr {shlex.quote(f'Annuler #{n} : ' + pr['title'])} {shlex.quote(corps)}", depot)
        lien = re.search(r"https?://\S+/pulls/\d+", sortie)
        a.commenter(depot, n, f"Cette fusion casse les tests de `{princ}`. " + (f"Annulation prête à relire : {lien.group(0)}." if lien else "Je n'ai pas pu ouvrir l'annulation.") + (f"\n\n**Cause probable :** {cause}" if cause else ""))
        a.mesurer("annulation" if lien else "echec", int(time.time() - t0))
        print(f"{depot}#{n} : fusion à annuler, {lien.group(0) if lien else 'pull request refusée : ' + sortie[-200:]}")
    return True


def notes(prs, texte):
    """Notes de version : celles du modèle, sans les numéros qu'il invente et avec ceux qu'il oublie. Fonction pure, testée par autotest.

    prs : [(numéro, titre)] ; texte : réponse du modèle, une ligne « - … (#12) » par changement, sous des titres « ### ».
    """
    titres, lignes, vus = dict(prs), [], set()
    for l in (texte or "").splitlines():
        l = l.rstrip()
        if re.match(r"\s*[-*] ", l):
            cites = {int(x) for x in re.findall(r"#(\d+)", l)}
            if not cites or not cites <= set(titres) or cites <= vus:
                continue
            vus |= cites; lignes.append("- " + l.strip()[2:].strip())
        elif l.startswith("#"):
            lignes.append("### " + l.strip("# *"))
    while True:   # titres restés vides
        garder = [l for i, l in enumerate(lignes) if not l.startswith("###") or (i + 1 < len(lignes) and not lignes[i + 1].startswith("###"))]
        if garder == lignes:
            break
        lignes = garder
    reste = [f"- {t} (#{n})" for n, t in prs if n not in vus]
    if reste:
        lignes += (["### Aussi dans cette version"] if lignes else ["### Changements"]) + reste
    return "\n".join(("\n" + l + "\n") if l.startswith("###") else l for l in lignes).strip()


def notes_de_version(depot, tag, precedent):
    """Page de version créée ou complétée ; une page déjà rédigée n'est jamais touchée."""
    r, page = f"/repos/{a.ORG}/{depot}", None
    try:
        page = a.api("GET", f"{r}/releases/tags/{urllib.parse.quote(tag, safe='')}")
    except urllib.error.HTTPError as x:
        if x.code != 404:
            raise
    if page and (page.get("body") or "").strip():
        return
    fusionnees = [p for p in a.api("GET", f"{r}/pulls?state=closed&sort=recentupdate&limit=200") or [] if p.get("merged") and p.get("merge_commit_sha")]
    ref = lambda x: urllib.parse.quote(x, safe="")
    commits = {c["sha"] for c in (a.api("GET", f"{r}/compare/{ref(precedent)}...{ref(tag)}") or {}).get("commits") or []} if precedent else None
    if commits is None:   # première version : tout ce qui est fusionné avant l'étiquette
        commits = {c["sha"] for i in range(1, 21) for c in a.api("GET", f"{r}/commits?sha={ref(tag)}&limit=50&page={i}&stat=false&verification=false&files=false") or []}
    prs = sorted((p["number"], re.sub(r"\s+", " ", p["title"])) for p in fusionnees if p["merge_commit_sha"] in commits)
    textes = {p["number"]: (p.get("body") or "").split("Demandé par @")[0].strip()[:600] for p in fusionnees}
    if not prs:
        return
    rep = demander(f"Écris les notes de la version {tag} du projet {depot}, pour les personnes qui l'utilisent. En français simple, d'après ces pull requests seulement :\n\n"
                   + "\n\n".join(f"#{k} {titre}\n{textes[k]}" for k, titre in prs[-60:])
                   + "\n\nRéponds seulement par des titres « ### Nouveautés », « ### Corrections », « ### À savoir avant de mettre à jour » (seulement ceux qui servent), avec sous chacun "
                   "une ligne « - ce qui change pour la personne (#numéro) » par changement. Une phrase courte par ligne, sans nom de fichier ni de fonction.")
    corps = notes(prs, rep) + "\n\n<sub>Rédigé par Hibou d'après les pull requests fusionnées" + (f" depuis {precedent}" if precedent else "") + ". Corrige ce texte si besoin : il ne sera pas réécrit.</sub>"
    if page:
        a.api("PATCH", f"{r}/releases/{page['id']}", {"body": corps})
    else:
        a.api("POST", f"{r}/releases", {"tag_name": tag, "name": tag, "body": corps, "prerelease": "-" in tag})
    a.mesurer("notes", 0)
    print(f"{depot} : notes de {tag} rédigées ({len(prs)} pull request(s))")
