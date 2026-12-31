"""
title: Documenter un dépôt
author: Hibou
version: 0.2.5
description: Lit un dépôt de l'organisation hibou et rédige sa fiche technique et son document d'architecture avec les gabarits de hibou-docs, puis ouvre une pull request à relire.
"""
# Modèle « Hibou · Documenter un dépôt » (0.11.0) : un enchaînement fixe, sans appel d'outil laissé au choix du modèle.
# La personne tape le nom d'un dépôt ; le code est lu par l'API de Forgejo (jeton de hibou-redac : lecture de tous les dépôts
# par l'équipe relecture, écriture dans hibou-docs seulement), le modèle de code rédige, la PR suit les règles du runner.
import base64
import datetime
import inspect
import re
import types

import requests
from pydantic import BaseModel, Field

DOCUMENTS = [("fiche-technique", "fiches-techniques", "Fiche technique"), ("architecture", "architecture", "Architecture")]
# Fichiers lus en premier : ils disent ce qu'est le projet et comment il tourne.
IMPORTANTS = re.compile(r"(^|/)(readme[^/]*|license[^/]*|package\.json|pyproject\.toml|setup\.(py|cfg)|requirements[^/]*\.txt|go\.mod|"
                        r"cargo\.toml|pom\.xml|build\.gradle[^/]*|composer\.json|gemfile|makefile|dockerfile[^/]*|"
                        r"(docker-)?compose[^/]*\.ya?ml|\.forgejo/workflows/[^/]+|\.github/workflows/[^/]+|[^/]*\.env\.exemple|[^/]*\.env\.example)$", re.I)
SOURCES = re.compile(r"\.(py|js|ts|tsx|jsx|go|rs|java|kt|cs|php|rb|sh|ps1|sql|ya?ml|toml|ini|conf|tf|c|h|cpp|hpp|vue|svelte)$", re.I)
IGNORES = re.compile(r"(^|/)(node_modules|vendor|dist|build|\.git|__pycache__|\.venv|venv|target|coverage|tests?/fixtures)(/|$)|"
                     r"(\.min\.js|\.lock|lock\.json|\.map)$", re.I)
BUDGET = 40000   # caractères de code envoyés au modèle (le reste : l'arborescence seule)


def noms_possibles(demande: str):
    """Mots de la demande qui peuvent être un nom de dépôt (« hibou/x », adresse, « x ») : le premier qui existe est pris.
    Fonction pure, testée par autotest."""
    t = (demande or "").strip()
    noms = [m.removesuffix(".git") for m in re.findall(r"(?:^|[\s/])hibou/([A-Za-z0-9._-]+)", t)]
    return noms + [m.removesuffix(".git") for m in re.findall(r"[A-Za-z0-9][A-Za-z0-9._-]*", t) if m not in ("hibou", "https", "http")]


def choisir_fichiers(chemins, tailles, budget=BUDGET):
    """Fichiers à lire, dans l'ordre : importants, puis sources les plus proches de la racine, dans le budget. Fonction pure."""
    retenus, total = [], 0
    candidats = [c for c in chemins if not IGNORES.search(c)]
    ordre = sorted((c for c in candidats if IMPORTANTS.search(c)), key=lambda c: c.count("/")) + \
        sorted((c for c in candidats if SOURCES.search(c) and not IMPORTANTS.search(c)), key=lambda c: (c.count("/"), tailles.get(c, 0)))
    for c in ordre:
        t = min(tailles.get(c, 0), 6000)
        if total + t > budget:
            continue
        retenus.append(c)
        total += t
    return retenus


def sections(gabarit: str):
    m = re.search(r"^sections:\s*\[(.*)\]\s*$", gabarit, re.M)
    return [s.strip().strip("\"'") for s in m.group(1).split(",")] if m else re.findall(r"^##\s+(.+)$", gabarit, re.M)


def garder_entete(ancien: str, nouveau: str, cles=("responsable", "revue")) -> str:
    """Reporte dans le nouveau document les champs posés à la main dans l'ancien (responsable, date de revue). Fonction pure."""
    m = re.match(r"^---\n(.*?)\n---\n", ancien or "", re.S)
    gardes = [l for l in (m.group(1).splitlines() if m else []) if l.split(":", 1)[0].strip() in cles and l.split(":", 1)[-1].strip()]
    return nouveau.replace("\n---\n", "\n" + "".join(g + "\n" for g in gardes) + "---\n", 1) if gardes else nouveau


def assembler(type_doc: str, titre: str, corps: str, attendues, source: str = "", date: str = "") -> str:
    """En-tête Hibou + corps du modèle, sections manquantes ajoutées « À compléter ». Fonction pure, testée par autotest."""
    corps = re.sub(r"<think>.*?</think>", "", corps or "", flags=re.S)
    corps = re.sub(r"^\s*```(?:markdown|md)?\s*\n(.*?)\n```\s*$", r"\1", corps.strip(), flags=re.S)   # réponse entourée d'un bloc
    corps = re.sub(r"^---\n.*?\n---\n", "", corps, flags=re.S)
    corps = re.sub(r"<!--\s*(À compléter\b.*?)\s*-->", r"\1", corps, flags=re.S)   # un manque écrit en commentaire reste visible
    corps = re.sub(r"\s*<!--.*?-->", "", corps, flags=re.S)
    corps = re.sub(r"^#\s+.*\n", "", corps.lstrip(), count=1)   # titre remis par l'en-tête
    apos = lambda t: t.replace("’", "'").strip().lower()
    for s in attendues:
        # « Vue d'ensemble » (apostrophe droite, casse différente) : même section, renommée au titre exact du gabarit,
        # que le contrôle des sections du runner exige.
        m = next((m for m in re.finditer(r"^##\s+(.+?)\s*$", corps, re.M) if apos(m.group(1)) == apos(s)), None)
        if m is None:
            corps += f"\n\n## {s}\n\nÀ compléter."
        elif m.group(1) != s:
            corps = corps[:m.start()] + f"## {s}" + corps[m.end():]
    corps = re.sub(r"^(## .+?)\s*(?=^## |\Z)", r"\1\n\nÀ compléter.\n\n", corps, flags=re.M)   # partie vide : un titre seul passait pour fini (N986)
    # source : dépôt et commit lus (inventaire vivant, 0.12.0) ; la fiche est refaite quand le code change.
    extra = (f"source: {source}\n" if source else "") + (f"documente_le: {date}\n" if date else "")
    # Titre entre guillemets : « Fiche technique : x » contient « : », refusé par YAML sans eux (runner en échec).
    entre = '"' + titre.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return f"---\nmodele: {type_doc}\ntitre: {entre}\n{extra}---\n\n# {titre}\n\n{corps.strip()}\n"


class Pipe:
    class Valves(BaseModel):
        llm_url: str = Field("", description="Adresse OpenAI du serveur de code (dev), sinon de doc")
        cle: str = Field("", description="Clé du serveur de modèles")
        modele: str = Field("", description="Modèle qui lit le code et rédige")

    def __init__(self):
        self.valves = self.Valves()

    def pipes(self):
        return [{"id": "documenter", "name": "Hibou · Documenter un dépôt"}]

    async def pipe(self, body: dict, __user__: dict = None, __event_emitter__=None) -> str:
        async def statut(texte, fini=False):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": texte, "done": fini}})

        demande = next((m.get("content") for m in reversed(body.get("messages") or []) if m.get("role") == "user"), "") or ""
        if isinstance(demande, list):
            demande = " ".join(p.get("text", "") for p in demande if isinstance(p, dict))
        # Code et réglages de l'outil de publication : jeton de hibou-redac, adresse de Forgejo, mise en forme du runner.
        from open_webui.models.tools import Tools
        outil, valves = Tools.get_tool_by_id("publier_forgejo"), Tools.get_tool_valves_by_id("publier_forgejo")
        outil = await outil if inspect.isawaitable(outil) else outil
        valves = await valves if inspect.isawaitable(valves) else valves
        if not outil or not (valves or {}).get("jeton"):
            return "Documentation indisponible : l'outil « Publier dans Forgejo » n'est pas réglé (hibou configurer)."
        module = types.ModuleType("hibou_publier_forgejo")
        exec(compile(outil.content, "publier_forgejo", "exec"), module.__dict__)
        forge = valves.get("forgejo_url", "").rstrip("/")
        entetes = {"Authorization": f"token {valves['jeton']}"}

        def api(methode, chemin, **kw):
            r = requests.request(methode, f"{forge}/api/v1{chemin}", headers=entetes, timeout=60, **kw)
            r.raise_for_status()
            return r.json() if r.content else {}

        def arbre_complet(base):
            """Toutes les entrées : Forgejo rend 1000 entrées au plus par page (N879)."""
            r, page = [], 1
            while True:
                x = api("GET", f"{base}?recursive=true&per_page=1000&page={page}")
                r += x.get("tree") or []
                if not x.get("truncated") or not x.get("tree"):
                    return r
                page += 1

        depots, page = [], 1
        while lot := api("GET", f"/repos/search?limit=50&sort=updated&page={page}").get("data", []):   # 50 dépôts au plus par page
            depots += [d["name"] for d in lot if d.get("owner", {}).get("login") == "hibou"]
            page += 1
        possibles = noms_possibles(demande)
        nom = next((n for n in possibles if n in depots), next((n for n in possibles if n.lower() in map(str.lower, depots)), ""))
        nom = next((d for d in depots if d.lower() == nom.lower()), nom)
        if nom not in depots:
            nom = possibles[-1] if possibles else ""
            proches = [d for d in depots if nom and nom.lower() in d.lower()]
            liste = ", ".join(proches or [d for d in depots if d not in ("hibou-docs", "hibou-infra", "hibou-eval")][:20])
            return (("Je ne trouve pas le dépôt « " + nom + " ». ") if nom else "Donne-moi le nom du dépôt à documenter. ") + \
                (f"Dépôts de l'organisation hibou : {liste}." if liste else "")
        await statut(f"Lecture du dépôt {nom}…")
        info = api("GET", f"/repos/hibou/{nom}")
        branche = info.get("default_branch") or "main"
        try:
            commit = api("GET", f"/repos/hibou/{nom}/branches/{requests.utils.quote(branche, safe='')}").get("commit", {}).get("id", "")
        except requests.HTTPError:
            commit = ""
        inventaire = demande.strip().lower().startswith("inventaire vivant")
        ref = requests.utils.quote(commit or branche, safe="")   # une branche peut contenir « / »
        arbre = arbre_complet(f"/repos/hibou/{nom}/git/trees/{ref}")
        fichiers = [e["path"] for e in arbre if e.get("type") == "blob"]
        tailles = {e["path"]: e.get("size", 0) for e in arbre if e.get("type") == "blob"}
        lus = []
        for chemin in choisir_fichiers(fichiers, tailles):
            try:
                brut = base64.b64decode(api("GET", f"/repos/hibou/{nom}/contents/{requests.utils.quote(chemin)}?ref={ref}").get("content") or "")
                lus.append(f"### {chemin}\n```\n{brut.decode('utf-8', 'replace')[:6000]}\n```")
            except requests.HTTPError:
                continue
        contexte = (f"Dépôt : hibou/{nom}\nDescription : {info.get('description') or 'aucune'}\nBranche : {branche}\n\n"
                    "Arborescence :\n" + "\n".join(f"- {f}" for f in fichiers[:300] if not IGNORES.search(f)) + "\n\nFichiers lus :\n\n" + "\n\n".join(lus))
        resultats = []
        for type_doc, dossier, libelle in DOCUMENTS:
            await statut(f"Rédaction : {libelle.lower()} de {nom}…")
            try:
                gabarit = base64.b64decode(api("GET", f"/repos/{valves.get('depot', 'hibou/hibou-docs')}/contents/templates/{type_doc}.md").get("content") or "").decode()
            except requests.HTTPError:
                return f"Gabarit {type_doc} introuvable dans hibou-docs (templates/{type_doc}.md)."
            attendues = sections(gabarit)
            consigne = (
                "Tu es rédacteur technique. Tu écris en français, de façon claire et impersonnelle, la documentation d'un dépôt de code "
                "à partir de son contenu. Règles : suis exactement les sections du gabarit, dans l'ordre, en titres de niveau 2 (##) ; "
                "remplace chaque consigne <!-- … --> par le contenu demandé ; n'invente rien : une information absente du code s'écrit "
                "« À compléter : » suivi de ce qu'il faut préciser ; cite les fichiers et commandes entre accents graves ; "
                "un schéma Mermaid simple (graph TD, identifiants sans accents ni espaces) seulement s'il est demandé. "
                "Réponds par le document seul, sans en-tête YAML ni titre de niveau 1.")
            try:
                r = requests.post(f"{self.valves.llm_url.rstrip('/')}/chat/completions", timeout=1800,
                                  headers={"Authorization": f"Bearer {self.valves.cle}"},
                                  json={"model": self.valves.modele, "temperature": 0.2, "max_tokens": 4096,
                                        "chat_template_kwargs": {"enable_thinking": False},
                                        "messages": [{"role": "system", "content": consigne},
                                                     {"role": "user", "content": f"Gabarit ({libelle}) :\n\n{gabarit}\n\n{contexte}"}]})
                r.raise_for_status()
                corps = r.json()["choices"][0]["message"].get("content") or ""
            except Exception as e:  # noqa: BLE001
                return f"Le modèle de rédaction ne répond pas ({e.__class__.__name__}) : réessaie dans un moment."
            titre = f"{libelle} : {nom}"
            source = f"hibou/{nom}@{commit}" if commit else ""
            resultats.append((f"docs/{dossier}/{nom.lower()}.md", titre, module.normaliser(
                assembler(type_doc, titre, corps, attendues, source, datetime.date.today().isoformat()))))
        # Une pull request pour les deux documents ; un document déjà publié est remplacé (nouvelle version à relire).
        await statut("Ouverture de la pull request…")
        depot_docs = valves.get("depot", "hibou/hibou-docs")
        auteur, courriel = (__user__ or {}).get("name") or "inconnu", (__user__ or {}).get("email") or ""
        personne = re.sub(r"[^a-z0-9-]", "-", (courriel.split("@")[0] or auteur).lower()).strip("-") or "inconnu"
        if inventaire:
            personne = "inventaire"
        nouvelle = f"redaction/{personne[:30]}/documenter-{nom.lower()[:40]}" + datetime.datetime.now().strftime("-%Y%m%d%H%M%S")
        creee = False
        try:
            api("POST", f"/repos/{depot_docs}/branches", json={"new_branch_name": nouvelle, "old_branch_name": "main"})
            creee = True
            for chemin, titre, contenu in resultats:
                donnees = {"branch": nouvelle, "message": f"Documentation de {nom} : {titre}",
                           "content": base64.b64encode(contenu.encode()).decode(),
                           **({"author": {"name": auteur, "email": courriel}} if courriel else {})}
                try:
                    ancien = api("GET", f"/repos/{depot_docs}/contents/{chemin}?ref=main")
                    sha = ancien.get("sha")
                    # Responsable et date de revue posés à la main : gardés d'une version à l'autre.
                    garde = garder_entete(base64.b64decode(ancien.get("content") or "").decode("utf-8", "replace"), contenu)
                    if garde != contenu:
                        donnees["content"] = base64.b64encode(garde.encode()).decode()
                    api("PUT", f"/repos/{depot_docs}/contents/{chemin}", json={**donnees, "sha": sha})
                except requests.HTTPError:
                    api("POST", f"/repos/{depot_docs}/contents/{chemin}", json=donnees)
            pr = api("POST", f"/repos/{depot_docs}/pulls", json={
                "head": nouvelle, "base": "main", "title": f"Documentation du dépôt {nom}",
                "body": f"Rédigée par Hibou ({self.valves.modele}) à partir du code de hibou/{nom} (branche {branche}"
                        f"{', commit ' + commit[:10] if commit else ''}), "
                        + (f"mise à jour par l'inventaire vivant : {demande.strip()}. " if inventaire else f"demandée par {auteur}. ") +
                        "Les « À compléter » sont à remplir ; rien n'est inventé. Le runner vérifie le style, les sections et les schémas."})
        except requests.HTTPError as e:
            try:   # pas de branche vide laissée dans hibou-docs ; déjà là, c'est celle d'une autre proposition (N952)
                creee and api("DELETE", f"/repos/{depot_docs}/branches/{requests.utils.quote(nouvelle, safe='')}")
            except requests.RequestException:
                pass
            return f"Forgejo a refusé la publication ({e.response.status_code if e.response is not None else e}). Documents rédigés :\n\n" + \
                "\n\n".join(c for _, _, c in resultats)
        await statut(f"Pull request ouverte : {pr.get('html_url')}", fini=True)
        manque = sum(c.count("À compléter") for _, _, c in resultats)
        return (f"J'ai documenté **hibou/{nom}** ({len(lus)} fichiers lus) : pull request [n° {pr.get('number')}]({pr.get('html_url')}), "
                f"à relire puis fusionner. {manque} point(s) « À compléter » à remplir.\n\n" +
                "\n\n---\n\n".join(c.split("---\n", 2)[-1].strip() for _, _, c in resultats))
