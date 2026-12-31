#!/usr/bin/env python3
"""Hibou · Code avec ou sans sous-agents : mêmes petits projets, contrôles cachés, réussite, durée et jetons (N808).

Trois organisations :
- seul : un agent, sans sous-agent ;
- natif : les deux sous-agents livrés avec OpenCode, « explore » (cherche) et « general » (travail à part) ; le réglage d'aujourd'hui ;
- specialises : les mêmes, plus « verificateur », qui relit le travail avec un œil neuf avant la fin.
« agents.py comparer » se lance sur forge, en root (« hibou evaluer agents ») : une instance jetable de l'agent par essai, sans jeton de la forge.
« agents.py reglages » et « agents.py consignes » écrivent l'organisation choisie (HIBOU_AGENTS) dans les réglages de tout le monde.
"""
import argparse, csv, datetime, importlib.util, json, os, pathlib, subprocess, sys, tempfile, time

ICI = pathlib.Path(__file__).resolve().parent
ORGANISATIONS = ("seul", "natif", "specialises")
VERIFICATEUR = {
    "mode": "subagent",
    "description": "Contrôle un travail terminé avec un œil neuf : compare la demande d'origine au code, cherche les oublis et lance les tests. Ne modifie rien.",
    "system": "Tu contrôles un travail que tu n'as pas fait. On te donne la demande d'origine et le dossier du projet.\n"
              "Lis `git status`, `git diff` et les fichiers neufs. Reprends la demande point par point et cherche chaque point dans le code. Cherche ensuite les "
              "appels ou les fichiers restés à l'ancienne forme, les cas limites (vide, zéro, valeur absente, doublon) et les règles du projet (AGENTS.md). "
              "Lance les tests, et de courts essais avec `python3 -c` ou l'équivalent.\nNe modifie aucun fichier. Ne propose aucune amélioration hors de la demande.\n"
              "Réponds seulement par la liste de ce qui manque ou de ce qui est faux : fichier, ligne, ce que tu as vu, ce qu'il faut. S'il n'y a rien : « Rien à corriger. »",
    "permissions": [{"action": a, "resource": "*", "effect": "deny"} for a in ("edit", "write", "subagent")]}
CONSIGNES = """
## Sous-agents
- Avant de dire que le travail est fini, et avant `forgejo-pr`, confie-le au sous-agent `verificateur` : la demande d'origine mot pour mot et le dossier du projet. Attends sa réponse, corrige ce qui est vraiment faux ou oublié, puis termine. Une seule vérification par demande.
- Une question qui oblige à lire beaucoup de fichiers : confie-la à `explore`. Le reste, fais-le toi-même.
"""


SANS_SOUS_AGENT = {"action": "subagent", "resource": "*", "effect": "deny"}


def organiser(reglages, nom):
    """Réglages OpenCode pour l'organisation voulue. Fonction pure, testée par autotest."""
    r = json.loads(json.dumps(reglages))
    r.get("agents", {}).pop("verificateur", None)   # réglages en service : peut-être déjà ceux d'une autre organisation
    if SANS_SOUS_AGENT in r.get("permissions", []):
        r["permissions"].remove(SANS_SOUS_AGENT)
    if nom == "seul":
        r["permissions"] = r.get("permissions", []) + [SANS_SOUS_AGENT]
    elif nom == "specialises":
        r.setdefault("agents", {})["verificateur"] = VERIFICATEUR
    return r


def consignes(nom):
    return CONSIGNES if nom == "specialises" else ""


def verdict(mesures):
    """(organisation à retenir, raison). mesures : {nom: [(réussi, secondes, jetons)]}. Fonction pure, testée par autotest.

    Il faut deux essais réussis de plus que « natif » pour changer : un seul d'écart peut venir du hasard. À égalité, la plus rapide,
    si elle gagne au moins un cinquième du temps.
    """
    bilan = {n: (sum(x[0] for x in m), sum(x[1] for x in m)) for n, m in mesures.items() if m}
    if "natif" not in bilan or len({len(m) for m in mesures.values()}) != 1:
        return None, "mesure incomplète"
    meilleur = max(bilan, key=lambda n: (bilan[n][0], n == "natif", -bilan[n][1]))
    if bilan[meilleur][0] >= bilan["natif"][0] + 2:
        return meilleur, f"{bilan[meilleur][0]} essais réussis contre {bilan['natif'][0]}"
    pareils = [n for n in bilan if bilan[n][0] >= bilan["natif"][0]]
    rapide = min(pareils, key=lambda n: bilan[n][1])
    if bilan[rapide][1] <= 0.8 * bilan["natif"][1]:
        return rapide, f"autant de réussite, {bilan[rapide][1]:.0f} s au lieu de {bilan['natif'][1]:.0f} s"
    return "natif", "aucune autre ne fait nettement mieux"


def essai(a, dossier, tache):
    """Une tâche, une organisation : (réussi, secondes, jetons, sous-agents lancés, remarque)."""
    t0 = time.monotonic()
    with a.instance("essai", tache.name, "essai", reglages=dossier) as (nom, url):
        subprocess.run(["docker", "cp", "-q", f"{tache}/projet", f"{nom}:/workspace/projet"], check=True)
        subprocess.run(["docker", "exec", "-u", "0", nom, "chown", "-R", "1000:1000", "/workspace/projet"], check=True)
        a.dans(nom, "git init -q -b main && git add -A && git -c user.name=essai -c user.email=essai@localhost commit -qm Départ", "projet")
        sid = a.oc(url, "POST", "/session", {"title": tache.name, "location": {"directory": "/workspace/projet"}, "permissions": a.SEUL})["id"]
        a.oc(url, "POST", f"/session/{sid}/prompt", {"text": (tache / "demande.md").read_text(encoding="utf-8")
             + "\nTravaille dans ce dossier et laisse tes changements en place : ni branche, ni pull request, ni dépôt à créer. Personne ne répondra à une question."})
        a.attendre(url, sid, time.time())
        duree = time.monotonic() - t0
        sessions = a.oc(url, "GET", "/session?limit=100") or []
        jetons = sum(s["tokens"]["input"] + s["tokens"]["output"] + s["tokens"]["reasoning"] + s["tokens"]["cache"]["read"] for s in sessions)
        subprocess.run(["docker", "cp", "-q", f"{tache}/verifier.py", f"{nom}:/tmp/verifier.py"], check=True)   # après coup : l'agent ne l'a jamais vu
        ok, sortie = a.dans(nom, "PYTHONPATH=. timeout 60 python3 -B /tmp/verifier.py", "projet")
        return ok, duree, jetons, sum(1 for s in sessions if s.get("parentID")), "" if ok else (sortie.splitlines() or ["échec"])[-1][:200]


def comparer(o):
    sp = importlib.util.spec_from_file_location("agent", o.agent); a = importlib.util.module_from_spec(sp); sp.loader.exec_module(a)
    a.DUREE = o.duree
    base, texte = json.loads(pathlib.Path(o.reglages, "opencode.json").read_text()), pathlib.Path(o.reglages, "AGENTS.md").read_text()
    texte = texte.replace(CONSIGNES, "")
    noms, taches = o.organisations.split(","), sorted(t for t in (ICI / "taches/agent").iterdir() if not o.taches or t.name[:2] in o.taches.split(","))
    sortie = ICI / "resultats" / datetime.date.today().isoformat(); sortie.mkdir(parents=True, exist_ok=True)
    fichier, mesures = sortie / f"agents-{datetime.datetime.now():%H%M%S}.csv", {n: [] for n in noms}
    with tempfile.TemporaryDirectory(prefix="hibou-eval.") as d, fichier.open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["tour", "tache", "organisation", "reussi", "secondes", "jetons", "sous_agents", "remarque"])
        for n in noms:
            r = pathlib.Path(d, n); (r / "ssh").mkdir(parents=True)   # ni clé ni jeton : rien ne part vers la forge
            (r / "opencode.json").write_text(json.dumps(organiser(base, n))); (r / "AGENTS.md").write_text(texte + consignes(n))
            (r / "opencode.env").write_text("FORGEJO_URL=\nFORGEJO_ORG=\nFORGEJO_TOKEN=\n")
        os.chmod(d, 0o755)
        for tour in range(1, o.tours + 1):
            for t in taches:
                for n in noms:   # les organisations se suivent sur la même tâche : une carte occupée gêne les trois pareil
                    try:
                        ok, s, j, sa, rem = essai(a, os.path.join(d, n), t)
                    except Exception as x:  # noqa: BLE001 : un essai cassé compte comme raté, la suite continue
                        ok, s, j, sa, rem = False, o.duree, 0, 0, f"{x.__class__.__name__}: {str(x)[:150]}"
                    mesures[n].append((ok, s, j)); w.writerow([tour, t.name, n, int(ok), round(s), j, sa, rem]); f.flush()
                    print(f"  {t.name:<14} {n:<12} {'réussi' if ok else 'raté  '} {s:5.0f} s {j:>8} jetons, {sa} sous-agent(s) {rem}", flush=True)
    print()
    for n, m in mesures.items():
        print(f"  {n:<12} {sum(x[0] for x in m)}/{len(m)} réussis, {sum(x[1] for x in m) / len(m):.0f} s et {sum(x[2] for x in m) / len(m):.0f} jetons en moyenne")
    choix, raison = verdict(mesures)
    print(f"\n  À retenir : {choix or 'rien'} ({raison}). Détail : {fichier}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0]); s = p.add_subparsers(dest="quoi", required=True)
    c = s.add_parser("comparer")
    c.add_argument("--organisations", default=",".join(ORGANISATIONS)); c.add_argument("--taches", default="", help="numéros, ex. 01,04")
    c.add_argument("--tours", type=int, default=3); c.add_argument("--duree", type=int, default=900, help="secondes par essai, au plus")
    c.add_argument("--reglages", default="/srv/hibou"); c.add_argument("--agent", default="/usr/local/lib/hibou/agent_etiquette.py")
    r = s.add_parser("reglages"); r.add_argument("nom", choices=ORGANISATIONS)   # entrée et sortie standard
    t = s.add_parser("consignes"); t.add_argument("nom", choices=ORGANISATIONS)
    o = p.parse_args()
    if o.quoi == "comparer":
        comparer(o)
    elif o.quoi == "reglages":
        json.dump(organiser(json.load(sys.stdin), o.nom), sys.stdout, indent=2, ensure_ascii=False)
    else:
        sys.stdout.write(consignes(o.nom))


if __name__ == "__main__":
    main()
