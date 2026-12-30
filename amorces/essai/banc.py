"""Banc automatique (N920) : met une version à jour, l’essaie, la photographie, revient en arrière, puis rend un compte rendu.

Lancé par « hibou banc », qui a déjà vérifié que cette machine est un banc déclaré. Phrase de passe sur l’entrée standard.
Un échec n’arrête pas la suite : une mise à jour ratée laisse sa VM telle quelle, les essais continuent, et tous les défauts arrivent
dans un seul compte rendu. Le retour arrière est toujours tenté, mais la garde est refaite
juste avant la mise à jour et juste avant lui : un essai dure des heures, une personne a pu arriver entre-temps.

  banc.py <commande hibou> <bundle> <dossier du compte rendu> <version> <VM de cet hôte> <étapes>
"""
import ast
import contextlib
import datetime
import glob
import io
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

ETAPES = {"avant": "État de départ", "maj": "Mise à jour", "diagnostic": "Diagnostic", "essai": "Essai complet",
          "versions": "Essais de chaque version", "captures": "Captures", "retour": "Retour arrière"}
MOTS = {"OK": "ok", "ATTENTION": "attention", "ÉCHEC": "echec", "SAUTÉ": "saute"}
LIGNE = re.compile(r"^\s{2}(OK|ATTENTION|ÉCHEC|SAUTÉ)\s+(.+?)(?: \((.*)\))?\s*$")
VERSIONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "versions")


def lire(sortie):
    """Sortie d’une commande hibou → ([(état, libellé, détail)], {mesure: valeur}). Fonction pure.
    Deux formes : les lignes lisibles de « diagnostic » et « essai », et « R<TAB>… », « M<TAB>… » de l’étape interne."""
    resultats, mesures = [], {}
    for l in sortie.splitlines():
        c = l.split("\t")
        if c[0] == "R" and len(c) >= 3:
            resultats.append((c[1] if c[1] in MOTS.values() else "echec", c[2], c[3] if len(c) > 3 else ""))
        elif c[0] == "M" and len(c) == 3:
            mesures[c[1]] = c[2]
        elif m := LIGNE.match(l):
            resultats.append((MOTS[m[1]], m[2], m[3] or ""))
    return resultats, mesures


def comparer(avant, apres, exact):
    """Contenu de la forge (contenu.py lire) avant et après → [(état, libellé, détail)]. Une mise à jour peut ajouter, jamais retirer ;
    après un retour arrière, tout est comme avant. Fonction pure."""
    out = []
    for base in ("forgejo", "chat"):
        a, b = (avant or {}).get(base), (apres or {}).get(base)
        nom = "Forgejo" if base == "forgejo" else "chat"
        if not a:
            continue
        if not b or "erreur" in a or "erreur" in b:
            out.append(("echec", f"Contenu de {nom}", "illisible"))
            continue
        moins = [f"{k} : {a[k]} avant, {b[k]} après" for k in a if b.get(k, 0) < a[k]]
        plus = [f"{k} : {a[k]} avant, {b[k]} après" for k in a if b.get(k, 0) > a[k]]
        if moins:
            out.append(("echec", f"Contenu de {nom} : des données manquent", ", ".join(moins)))
        elif plus and exact:
            out.append(("attention", f"Contenu de {nom} : plus qu’avant", ", ".join(plus)))
        else:
            out.append(("ok", f"Contenu de {nom} gardé", ", ".join(f"{k} : {b[k]}" for k in a)))
    return out


def liste(dossier, constante):
    """{version: MANUEL ou COMMANDES}, lus dans les fichiers d’essais sans les exécuter."""
    r = {}
    for f in sorted(glob.glob(f"{dossier}/*.py")):
        nom = os.path.basename(f)[:-3]
        if nom.startswith("_"):
            continue
        r[nom] = []
        with open(f, encoding="utf-8") as x:
            for n in ast.parse(x.read()).body:
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == constante:
                    r[nom] = ast.literal_eval(n.value)
    return r


def duree(s):
    return f"{s:.0f} s" if s < 90 else f"{s / 60:.0f} min"


def rapport(version, etapes, mesures, manuel, debut, fin):
    """etapes : [(titre, secondes, [(état, libellé, détail)])] ; mesures : {nom: {"avant": v, "apres": v}} → Markdown. Fonction pure."""
    tous = [(t, *r) for t, _, rs in etapes for r in rs]
    n = {e: sum(x[1] == e for x in tous) for e in MOTS.values()}
    out = [f"# Hibou {version} : essai au banc du {debut:%d/%m/%Y à %H:%M}", "",
           ("**Réussi**" if not n["echec"] else f"**{n['echec']} défaut(s)**")
           + f" : {n['ok']} contrôles bons, {n['attention']} à regarder, {n['saute']} sauté(s), en {duree((fin - debut).total_seconds())}."]
    for etat, titre in (("echec", "Défauts"), ("attention", "À regarder")):
        if n[etat]:
            out += ["", f"## {titre}", ""] + [f"- **{lib}** ({t.lower()}){f' : {det}' if det else ''}" for t, e, lib, det in tous if e == etat]
    out += ["", "## Reste à essayer à la main", ""]
    for v, liste in manuel.items():
        out += [f"- {x}" + ("" if v == "commun" else f" ({v})") for x in liste]
    if version not in manuel:
        out.append(f"- Tout ce que la {version} apporte : elle n’a pas de fichier d’essais (`amorces/essai/versions/{version}.py`).")
    out += ["", "## Étapes", "", "| Étape | Durée | Bons | À regarder | Défauts |", "|---|---:|---:|---:|---:|"]
    out += [f"| {t} | {duree(s)} | " + " | ".join(str(sum(r[0] == e for r in rs)) for e in ("ok", "attention", "echec")) + " |" for t, s, rs in etapes]
    if mesures:
        out += ["", "## Mesures", "", "| Mesure | Avant | Après |", "|---|---:|---:|"]
        out += [f"| {k} | {v.get('avant', '')} | {v.get('apres', '')} |" for k, v in mesures.items()]
    out += ["", "## Contrôles bons", ""] + [f"- {lib}{f' ({det})' if det else ''}" for _, e, lib, det in tous if e == "ok"]
    sautes = [f"- {lib}{f' ({det})' if det else ''}" for _, e, lib, det in tous if e == "saute"]
    return "\n".join(out + (["", "## Sautés", ""] + sautes if sautes else [])) + "\n"


class Banc:
    def __init__(self, hibou, bundle, dossier, version, roles, etapes, phrase):
        self.hibou, self.bundle, self.dossier, self.version = hibou, bundle, dossier, version
        self.roles, self.choix, self.phrase = roles, etapes, phrase
        self.faites, self.mesures, self.debut = [], {}, datetime.datetime.now()
        self.a_revenir = [] if "maj" in etapes else list(roles)   # interrompu avant la mise à jour : l’instantané présent est plus ancien
        self.etat = os.path.join(os.path.dirname(dossier.rstrip("/")), "etat-avant.json")   # gardé d’un passage à l’autre

    def commande(self, *a, entree=(), heures=3):
        """Lance hibou, garde tout dans journaux/ → (code, sortie). Une commande bloquée est arrêtée, avec ce qu’elle a lancé."""
        journal = os.path.join(self.dossier, "journaux", f"{len(os.listdir(self.dossier + '/journaux')) + 1:02d}-{'-'.join(a[:2])}.txt".replace("/", "_"))
        env = {**os.environ, "NO_COLOR": "1", "HIBOU_IMBRIQUE": "1", "HIBOU_RETOUR_AUTO": "non", "HIBOU_SAUTER": "verif",
               "HIBOU_BANC_AVANT": "1" if "avant" in self.choix else "0"}
        with open(journal, "w+", encoding="utf-8", errors="replace") as j:
            p = subprocess.Popen([self.hibou, *a], stdin=subprocess.PIPE, stdout=j, stderr=subprocess.STDOUT, env=env, start_new_session=True)
            try:
                p.communicate("".join(f"{x}\n" for x in entree).encode(), timeout=heures * 3600)
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as e:
                os.killpg(p.pid, signal.SIGTERM)
                p.wait()
                j.write(f"\nArrêté par le banc ({e.__class__.__name__}).\n")
                if isinstance(e, KeyboardInterrupt):
                    j.seek(0)
                    e.sortie = j.read()
                    raise
            j.seek(0)
            return p.returncode, j.read()

    def derniere(self, sortie):
        """La cause, telle que hibou la dit : ligne « Erreur … », sinon la dernière ligne."""
        l = [x.strip() for x in sortie.splitlines() if x.strip()]
        return next((x[7:].strip() for x in reversed(l) if x.startswith("Erreur ")), l[-1] if l else "aucune sortie")[:300]

    def interne(self, phase, moment="apres"):
        code, sortie = self.commande("banc-suite", self.bundle, phase, self.dossier, entree=[self.phrase], heures=6)   # l’agent de code prend son temps
        r, m = lire(sortie)
        for k, v in m.items():
            self.mesures.setdefault(k, {})[moment] = v
        if code or (not r and phase != "etat"):
            r.append(("echec", f"Étape « {phase} » interrompue", self.derniere(sortie)))
        return r, sortie

    def contenu(self):
        _, sortie = self.interne("etat")
        return next((json.loads(l) for l in sortie.splitlines() if l.startswith('{"forgejo"')), None)

    def avant(self):
        r, _ = self.interne("avant", "avant")
        c = self.contenu()
        with open(self.etat, "w", encoding="utf-8") as f:
            json.dump(c, f)
        return r + [("ok", "Contenu de la forge relevé", "") if c else ("echec", "Contenu de la forge illisible", "")]

    def comparaison(self, exact):
        try:
            with open(self.etat, encoding="utf-8") as f:
                reference = json.load(f)
        except (OSError, ValueError):
            reference = None
        if not reference:
            return [("attention", "Contenu non comparé", "l’étape « avant » n’a pas été faite")]
        ancien = [] if "avant" in self.choix else [
            ("attention", f"Contenu comparé au relevé du {datetime.datetime.fromtimestamp(os.path.getmtime(self.etat)):%d/%m à %H h %M}",
             "étape « avant » pas faite dans ce passage : un compte ou un dépôt retiré depuis ce relevé sort en défaut")]
        return ancien + comparer(reference, self.contenu(), exact)

    def garde(self):
        """Raison de ne pas toucher aux VM, vide si c’est bien le banc. Forge muette : admis, une mise à jour ratée l’arrête, et « hibou banc »
        l’a reconnue au départ."""
        code, sortie = self.commande("banc-suite", self.bundle, "garde", self.dossier)
        raison = self.derniere(sortie) if code else ""
        return "" if raison.startswith("La forge ne répond pas") else raison

    def maj(self):
        r, self.a_revenir = [], []
        for role in self.roles:
            t = time.time()
            try:
                code, sortie = self.commande("mettre-a-jour", role, self.bundle, entree=[self.phrase])
            except KeyboardInterrupt as e:
                code, sortie, coupe = 1, e.sortie, e
            else:
                coupe = None
            if "Instantané pris" in sortie:   # sinon l’instantané présent est celui d’une mise à jour plus ancienne
                self.a_revenir.append(role)
            if coupe:
                raise coupe
            # Sans retour automatique, un contrôle final raté est annoncé sans code d’erreur.
            rate = code or "Pas de retour automatique" in sortie
            r.append(("echec", f"Mise à jour de {role}", self.derniere(sortie) if code else next(l.strip() for l in sortie.splitlines() if "Pas de retour automatique" in l))
                     if rate else ("ok", f"Mise à jour de {role}", duree(time.time() - t)))
            if rate:   # l’état de la panne, avant que la suite ne le change
                self.commande("diagnostic", "--panne", self.bundle)
        return r + self.comparaison(False)

    def controles(self, commande):
        code, sortie = self.commande(commande, self.bundle, entree=[self.phrase])
        r, _ = lire(sortie)
        if not r or (code and not any(x[0] == "echec" for x in r)):
            r.append(("echec", f"hibou {commande} interrompu", self.derniere(sortie)))
        return r

    def diagnostic(self):
        return self.controles("diagnostic")

    def essai(self):
        return self.controles("essai") if "forge" in self.roles else [("saute", "Essai complet", "forge est sur un autre hôte")]

    def versions(self):
        r = self.interne("apres")[0]
        for libelle, args, motif in (c for cs in liste(VERSIONS, "COMMANDES").values() for c in cs):
            code, sortie = self.commande(*(a.replace("{bundle}", self.bundle) for a in args), entree=[self.phrase])
            r.append(("ok", libelle, "") if not code and re.search(motif, sortie) else ("echec", libelle, self.derniere(sortie)))
        return r

    def captures(self):
        return self.interne("captures")[0]

    def retour(self):
        r = []
        for role in reversed(self.roles):   # forge en dernier : son chat retrouve doc et dev déjà revenus
            if role not in self.a_revenir:
                r.append(("attention", f"Retour de {role} non fait", "pas d’instantané pris pendant ce passage : l’état d’avant n’est pas connu"))
                continue
            t = time.time()
            code, sortie = self.commande("revenir", role, self.bundle, entree=["revenir"])
            r.append(("echec", f"Retour de {role}", self.derniere(sortie)) if code else ("ok", f"Retour de {role}", duree(time.time() - t)))
        for essai in range(6):   # les services et les modèles mettent quelques minutes à repartir
            d = self.diagnostic()
            rates = [x for x in d if x[0] == "echec"]
            if not rates:
                break
            time.sleep(60)
        r.append(("echec", "Diagnostic après le retour", " ; ".join(x[1] for x in rates)) if rates else ("ok", "Diagnostic après le retour", f"{len(d)} contrôles"))
        return r + self.comparaison(True)

    def etape(self, nom):
        t = time.time()
        print(f"  {ETAPES[nom]}…", flush=True)
        try:
            raison = self.garde() if nom in ("maj", "retour") else ""
            r = [("echec", f"{ETAPES[nom]} : arrêt par sécurité", raison)] if raison else getattr(self, nom)()
        except Exception as e:  # noqa: BLE001 : un défaut du banc lui-même se lit dans le compte rendu
            r = [("echec", f"{ETAPES[nom]} : le banc s’est trompé", f"{e.__class__.__name__}: {e}")]
        self.faites.append((ETAPES[nom], time.time() - t, r))
        n = [sum(x[0] == e for x in r) for e in ("ok", "attention", "echec")]
        print(f"    {n[0]} bon(s), {n[1]} à regarder, {n[2]} défaut(s), {duree(time.time() - t)}", flush=True)
        self.ecrire()   # à chaque étape : une coupure ne perd rien

    def ecrire(self):
        manuel = liste(VERSIONS, "MANUEL")
        with open(os.path.join(self.dossier, "brut.md"), "w", encoding="utf-8") as f:
            f.write(rapport(self.version, self.faites, self.mesures, manuel, self.debut, datetime.datetime.now()))

    def lancer(self):
        try:
            for nom in ETAPES:
                if nom in self.choix and nom != "retour":
                    self.etape(nom)
        except KeyboardInterrupt:
            print("  Interrompu.", flush=True)
            self.faites.append(("Interruption", 0, [("echec", "Essai interrompu", "au clavier")]))
        if "retour" in self.choix:
            self.etape("retour")
        rates = [x for x in self.interne("menage")[0] if x[0] == "echec"]
        if rates:
            self.faites.append(("Ménage", 0, rates))
        self.ecrire()
        return 1 if any(x[0] == "echec" for _, _, r in self.faites for x in r) else 0


def essai_garde():
    """« hibou » simulé : une VM ne revient en arrière que si la garde passe et si son instantané date de ce passage."""
    def tour(etapes, garde=(0, ""), maj=(0, "Instantané pris."), coupe=""):
        faites = []

        class Faux(Banc):
            def commande(self, *a, **_):
                faites.append(a[0])
                if a[0] == coupe:
                    e = KeyboardInterrupt()
                    e.sortie = maj[1]
                    raise e
                return garde if "garde" in a else maj if a[0] == "mettre-a-jour" else (0, "  OK        x")

            def avant(self):
                if coupe == "avant":
                    raise KeyboardInterrupt
                return []

            def comparaison(self, exact):
                return []
            contenu = ecrire = lambda self: None
        with contextlib.redirect_stdout(io.StringIO()):
            Faux("h", "b", "/x/y", "9", ["forge"], etapes, "").lancer()
        return faites.count("mettre-a-jour"), faites.count("revenir")
    neuf = (1, "\n  Erreur  Des comptes sont apparus depuis la déclaration du banc : carole.")
    assert tour(["avant", "maj", "retour"]) == (1, 1) and tour(["retour"]) == (0, 1)
    assert tour(["maj", "retour"], garde=neuf) == (0, 0) and tour(["retour"], garde=neuf) == (0, 0)
    assert tour(["maj", "retour"], garde=(1, "  Erreur  La forge ne répond pas : x")) == (1, 1)
    assert tour(["maj", "retour"], maj=(1, "  Erreur  pas d’instantané")) == (1, 0)
    assert tour(["avant", "maj", "retour"], coupe="avant") == (0, 0)   # Ctrl-C avant la mise à jour
    assert tour(["maj", "retour"], coupe="mettre-a-jour") == (1, 1) and tour(["maj", "retour"], maj=(1, "x"), coupe="mettre-a-jour") == (1, 0)


def autotest():
    r, m = lire("  OK        VM forge en marche, joignable\n  ÉCHEC     Open WebUI ne répond pas (HTTP 502 (Caddy))\nR\tok\tSouvenirs : retenir\t\nR\tbizarre\tx\ty\nM\tPremier mot du chat (s)\t1.4\nbla OK bla\n  SAUTÉ     Partage (non installé)\n  ATTENTION Disque à 90 %")
    assert r == [("ok", "VM forge en marche, joignable", ""), ("echec", "Open WebUI ne répond pas", "HTTP 502 (Caddy)"), ("ok", "Souvenirs : retenir", ""),
                 ("echec", "x", "y"), ("saute", "Partage", "non installé"), ("attention", "Disque à 90 %", "")] and m == {"Premier mot du chat (s)": "1.4"}, (r, m)
    a = {"forgejo": {"comptes": 4, "depots": 8}, "chat": {"comptes": 4, "conversations": 20}}
    b = {"forgejo": {"comptes": 4, "depots": 9}, "chat": {"comptes": 4, "conversations": 12}}
    assert [x[0] for x in comparer(a, b, False)] == ["ok", "echec"] and [x[0] for x in comparer(a, b, True)] == ["attention", "echec"]
    assert [x[0] for x in comparer(a, a, True)] == ["ok", "ok"] and comparer(a, None, True)[0][0] == "echec" and comparer({"forgejo": {"comptes": 1}, "chat": None}, a, False)[0][0] == "ok"
    d = datetime.datetime(2026, 1, 1)
    t = rapport("9.9.9", [("Diagnostic", 100, r)], {"x": {"avant": "1"}}, {"commun": ["regarder"]}, d, d)
    assert "**2 défaut(s)**" in t and "## Défauts" in t and "- regarder\n" in t and "pas de fichier d’essais" in t and "| Diagnostic | 2 min | 2 | 1 | 2 |" in t, t
    essai_garde()
    with tempfile.TemporaryDirectory() as t:   # N848 : relevé d’un passage précédent, annoncé
        for etapes, attendu in ((["avant", "maj"], ["ok", "ok"]), (["maj"], ["attention", "ok", "ok"])):
            x = Banc("h", "b", t + "/passage", "9", ["forge"], etapes, "")
            x.contenu = lambda: a
            with open(x.etat, "w", encoding="utf-8") as f:
                json.dump(a, f)
            assert [e for e, _, _ in x.comparaison(False)] == attendu, etapes
    assert liste(VERSIONS, "MANUEL")["commun"], "liste des essais à la main vide"
    for _, args, motif in (c for cs in liste(VERSIONS, "COMMANDES").values() for c in cs):
        assert args and re.compile(motif), args
    with open(os.path.join(VERSIONS, "_outils.py"), encoding="utf-8") as f:   # seuls, le reste du fichier attend le compte administrateur
        g = {"derniere": {}, "bruts": {"m": "1 = R\tok\tfaux"}, "statuts": {}}
        exec(compile(ast.Module([n for n in ast.parse(f.read()).body if getattr(n, "name", "") in ("taux", "garder")], []), "_outils.py", "exec"), g)
    for bons, attendu in ((5, "5 fois sur 5"), (4, "4 fois sur 5 ; ratés : non"), (3, "3 fois sur 5 ; ratés : non | non ; il en faut 4")):
        suite = iter([True] * bons + [False] * (5 - bons))

        def modele():
            assert next(suite), "non"
        try:
            assert g["taux"](modele)() == attendu and bons >= 4
        except AssertionError as e:
            assert bons < 4 and str(e) == attendu, (bons, e)
    g["derniere"].update(aid="m", demande="Remplis", outils=[], texte="R\tok\tremplie")   # réponse d’un essai raté : gardée une fois, jamais lue comme un résultat
    with contextlib.redirect_stdout(io.StringIO()) as s:
        g["garder"]("Word"), g["garder"]("Word")
    assert s.getvalue().count("remplie") == 1 and "1 = R" in s.getvalue() and lire(s.getvalue()) == ([], {}), s.getvalue()
    print("banc automatique : autotest réussi")


if __name__ == "__main__":
    if os.environ.get("HIBOU_AUTOTEST"):
        autotest()
        sys.exit(0)
    hibou, bundle, dossier, version, roles, etapes = sys.argv[1:7]
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    sys.exit(Banc(hibou, bundle, dossier, version, roles.split(), etapes.split(","), sys.stdin.readline().rstrip("\n")).lancer())
