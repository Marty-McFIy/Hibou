"""
title: Gabarit automatique
author: Hibou
version: 0.9.1
description: Quand on demande à Hibou de rédiger une procédure, une fiche technique, un guide, un document d'architecture ou une note de décision, joint le bon gabarit à la demande ; « documente le dépôt X » lance la documentation du dépôt ; un gabarit collé dans la demande est appliqué tel quel ; une question sur le code ou les tickets reçoit le résultat de la recherche.
"""
# Le modèle de doc (9B, appel d'outils natif) oubliait une fois sur trois d'appeler l'outil « gabarit » (essai, 0.10.0) : il annonçait
# une recherche puis s'arrêtait. Ce filtre reconnaît la demande et joint lui-même le gabarit, pris dans l'outil « gabarits » installé
# (une seule source). Demande sans type clair (« reprends ce document ») : rien n'est joint, le modèle choisit ou demande.
import inspect
import re
import types
import unicodedata

VERBES = r"(redige|rediger|redaction|ecris|ecrire|ecrit|fais|faire|prepare|preparer|cree|creer|produis|produire|reprends|reprendre|" \
         r"transforme|transformer|mets?-en-forme|mettre-en-forme|propose|proposer|elabore|elaborer)"
TYPES = [  # (motif sur le texte normalisé, type de gabarit) : le plus précis d'abord
    (r"fiche(-| )technique", "fiche-technique"),
    (r"guide(-| )(utilisateur|d-utilisation|de-l-utilisateur)|manuel(-| )utilisateur", "guide-utilisateur"),
    (r"(document|dossier)(-| )d-architecture|architecture(-| )technique", "architecture"),
    (r"note(-| )de(-| )decision|decision(-| )d-architecture|\badr\b", "decision"),
    (r"procedure|mode(-| )operatoire", "procedure"),
]


def normaliser(texte: str) -> str:
    t = unicodedata.normalize("NFKD", (texte or "").lower().replace("’", "-").replace("'", "-")).encode("ascii", "ignore").decode()
    return "-".join(t.split())


def premiere_phrase(texte: str) -> str:
    """La demande elle-même : un texte collé à la suite (/resume, /corriger) peut contenir « rédige… procédure ».
    0.28.0 : sans les procédures choisies par « / » (<$procedure-x|Titre>), sinon « fais-le sur srv-1 » joignait un gabarit."""
    texte = re.sub(r"<[$/][a-z0-9_-]+\|[^>]*>", " ", texte or "")
    return re.split(r"[.?!\n]", texte.strip(), maxsplit=1)[0][:300]


assert premiere_phrase("<$procedure-x|Redémarrer ntfy ?> fais-le sur srv-1. Merci") == "fais-le sur srv-1"


def type_demande(texte: str):
    """Type de document à rédiger d'après la demande, ou None si ce n'est pas une demande de rédaction d'un type connu."""
    t = normaliser(premiere_phrase(texte))
    if not re.search(rf"(^|-){VERBES}(-|$)", t):
        return None
    for motif, type_doc in TYPES:
        if re.search(motif, t):
            return type_doc
    return None


def demande_documenter(texte: str) -> bool:
    """« Documente le dépôt X », « documenter le projet X », « fais la doc du repo X » (0.11.0)."""
    t = normaliser(premiere_phrase(texte))
    if re.match(r"(ou|comment|pourquoi|quand|qui|que|quel|quelle|quels|quelles|est-ce|existe|y-a)(-|$)", t):
        return False   # question sur la documentation existante, pas une demande
    action = re.search(r"(^|-)(documente|documenter|documentes|documentez)(-|$)", t) \
        or re.search(rf"(^|-){VERBES}-(la-|une-)?(doc|documentation)(-|$)", t)
    return bool(action and re.search(r"(^|-)(depot|repo|repository|projet)(-|$)", t))


def gabarit_fourni(texte: str) -> bool:
    """La demande contient son propre gabarit : au moins deux titres Markdown (# …), hors blocs de code (0.11.1).
    Hibou cherchait alors un gabarit dans la base de documentation, puis demandait confirmation au lieu de rédiger."""
    sans_code = re.sub(r"```.*?```", "", texte or "", flags=re.S)
    titres = list(re.finditer(r"(?m)^\s{0,3}#{1,6}\s+\S", sans_code))
    if len(titres) < 2:
        return False
    # Un document collé pour être repris a aussi des titres : il faut le mot « gabarit » (ou modèle, trame, plan…) avant le
    # premier titre, ou des consignes à remplir (<!-- -->).
    avant = normaliser(sans_code[:titres[0].start()])
    return bool(re.search(r"(^|-)(gabarit|modele|trame|template|canevas|structure|plan|squelette)(-|$|s-|s$)", avant)) or "<!--" in sans_code


CONSIGNE_GABARIT_FOURNI = ("\n\n---\nConsigne de Hibou (jointe automatiquement) : la personne fournit son propre gabarit. "
    "Rédige tout de suite le document complet dans cette réponse, en Markdown : mêmes titres, dans le même ordre, mêmes tableaux ; "
    "remplace chaque commentaire <!-- --> par le contenu demandé, sans en laisser. N'appelle aucun outil (ni recherche dans les bases, "
    "ni export, sauf si un fichier est explicitement demandé) et ne pose pas de question : si un fait manque, écris « À compléter : » "
    "et ce qu'il faut fournir. Après le document, une phrase propose de l'exporter ou de le publier, en tutoyant (« Veux-tu… »).")


async def documenter(demande: str, user, emetteur) -> str:
    """Même enchaînement que « Documenter un dépôt » (fonction documenter_depot : code et réglages lus dans Open WebUI)."""
    from open_webui.models.functions import Functions
    f = Functions.get_function_by_id("documenter_depot")
    f = await f if inspect.isawaitable(f) else f
    if not f or not getattr(f, "is_active", True):
        return ""
    v = Functions.get_function_valves_by_id("documenter_depot")
    v = (await v if inspect.isawaitable(v) else v) or {}
    module = types.ModuleType("hibou_documenter_depot")
    exec(compile(f.content, "documenter_depot", "exec"), module.__dict__)
    pipe = module.Pipe()
    pipe.valves = module.Pipe.Valves(**{k: x for k, x in v.items() if k in module.Pipe.Valves.model_fields})
    texte = await pipe.pipe({"messages": [{"role": "user", "content": demande}]}, __user__=user, __event_emitter__=emetteur)
    return (texte or "").strip().split("\n\n", 1)[0]


def demande_recherche(texte: str) -> bool:
    """Question sur le code ou les tickets (0.13.0) : « dans quel dépôt… », « existe-t-il un ticket… », « où est la fonction… ».
    Le 9B préférait chercher dans la base de documentation, puis demandait des mots-clés (essai : 2 appels sur 5)."""
    t = normaliser(premiere_phrase(texte))
    objet = re.search(r"(^|-)(ticket|tickets|issue|issues|depot|depots|repo|code|fichier|fonction|classe|methode|script|module)(-|$)", t)
    question = re.search(r"(^|-)(ou|quel|quelle|quels|quelles|existe|existe-t-il|y-a|est-ce|cherche|trouve|retrouve|montre)(-|$)", t) \
        or (texte or "").strip().endswith("?")
    return bool(objet and question)


async def rechercher(demande: str) -> str:
    """Résultat de l'outil « Rechercher dans le code et les tickets » (son code et sa clé, lus dans Open WebUI), ou ""."""
    from open_webui.models.tools import Tools
    o = Tools.get_tool_by_id("rechercher_code")
    o = await o if inspect.isawaitable(o) else o
    if not o:
        return ""
    v = Tools.get_tool_valves_by_id("rechercher_code")
    v = (await v if inspect.isawaitable(v) else v) or {}
    module = types.ModuleType("hibou_rechercher_code")
    exec(compile(o.content, "rechercher_code", "exec"), module.__dict__)
    outil = module.Tools()
    outil.valves = module.Tools.Valves(**{k: x for k, x in v.items() if k in module.Tools.Valves.model_fields})
    return await outil.rechercher_code_et_tickets(premiere_phrase(demande))


# N900 : rappel bref après le gabarit, là où le modèle lit en dernier : il répondait parfois par des questions au lieu du document.
CONSIGNE_FERME = ("\n\n---\nÀ faire maintenant : écris le document complet en une seule fois, en commençant par l'en-tête du gabarit. "
                  "Ne pose aucune question avant. Ce que la demande ou le fichier joint ne dit pas, écris « À compléter ».")
RE_JOINTS = re.compile(r"\A\s*<attached_files>.*?</attached_files>\s*", flags=re.S)   # N778 : Open WebUI 0.14 met la liste des fichiers joints avant la question


def texte_de(message: dict) -> str:
    c = message.get("content")
    if isinstance(c, list):
        c = " ".join(p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text")
    return RE_JOINTS.sub("", c or "")


# N133 : en-tête YAML d'un gabarit (« --- / modele: … / --- ») recopié par le modèle : Markdown en faisait de gros titres.
# Affiché comme un bloc yaml ; le texte enregistré (content) garde l'en-tête, que la publication lit.
RE_ENTETE = re.compile(r"(^|\n)---[ \t]*\n((?:[A-Za-z_][\w-]*:[^\n]*\n)+)---[ \t]*(?=\n|$)")


def entete_en_bloc(texte: str) -> str:
    return RE_ENTETE.sub(lambda m: m.group(1) + "```yaml\n" + m.group(2) + "```", texte, count=1)


assert entete_en_bloc("Voici :\n\n---\nmodele: procedure\ntitre: X\n---\n# X") == "Voici :\n\n```yaml\nmodele: procedure\ntitre: X\n```\n# X"
assert entete_en_bloc("a\n\n---\n\nb") == "a\n\n---\n\nb"


RE_ID_FICHIER = re.compile(r"\s*\(?\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b\)?")
RE_SOURCE = re.compile(r"Source : \[([^\]]+)\]\((https?://[^)\s]+)\)")


def ajouter_sources(reponse: str, sources: list) -> str:
    """Remplace l'appel du modèle à recopier les liens « Source : » (le 9B ne le fait pas) : les numéros [n] cités deviennent
    une ligne « Sources : » avec le lien de chaque section utilisée. Numérotation d'Open WebUI : un numéro par document distinct,
    dans l'ordre où les extraits arrivent."""
    if not sources or "Sources :" in reponse:
        return reponse
    docs, liens = [], {}
    for s in sources:
        metas = s.get("metadata") or []
        for i, d in enumerate(s.get("document") or []):
            m = metas[i] if i < len(metas) and isinstance(metas[i], dict) else {}
            cle = m.get("source") or m.get("file_id") or m.get("name") or (s.get("source") or {}).get("id") or str(len(docs))
            if cle not in liens:
                docs.append(cle); liens[cle] = []
            for t, u in RE_SOURCE.findall(d or ""):
                if (t, u) not in liens[cle]:
                    liens[cle].append((t, u))
    cites = []
    for g in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", reponse):
        for n in re.findall(r"\d+", g):
            if 0 < int(n) <= len(docs) and docs[int(n) - 1] not in cites:
                cites.append(docs[int(n) - 1])
    retenus = []
    for c in cites:
        for t, u in liens[c]:
            if "›" in t or len(liens[c]) == 1:   # sections plutôt que la page entière
                if (t, u) not in retenus:
                    retenus.append((t, u))
    if not retenus:
        return reponse
    return reponse.rstrip() + "\n\nSources : " + " · ".join(f"[{t}]({u})" for t, u in retenus[:6])


TITRES_GENERIQUES = {"", "procedure", "procédure", "mode operatoire", "mode opératoire", "titre", "a completer", "à compléter"}


def ajouter_alertes(demande: str, reponse: str) -> str:
    """Alerte → procédure (0.14.0) : la demande impose « alertes: [Nom] » ; ligne ajoutée à l'en-tête « modele: » de la
    réponse si le modèle l'a oubliée. 0.15.0 (B150) : titre resté générique (« Procédure ») → « Réagir à l'alerte Nom »,
    dans l'en-tête et dans le premier titre. Fonction pure."""
    m = re.search(r"alertes:\s*\[([A-Za-z][A-Za-z0-9_]*)\]", demande or "")
    e = re.search(r"^---\n(?:(?!^---$).)*?^modele:.*?^---$", reponse or "", flags=re.S | re.M)
    if not m or not e:
        return reponse
    nom = m.group(1)
    titre = f"Réagir à l'alerte {nom}"
    tete = e.group(0)
    if not re.search(r"^alertes:", tete, flags=re.M):
        tete = tete[:-3] + f"alertes: [{nom}]\n---"
    def generique(t):   # titre vide, « Procédure »… ou le seul nom de l'alerte (vu au navigateur)
        v = t.strip().strip("\"'").strip().rstrip(".").lower()
        return v in TITRES_GENERIQUES or v == nom.lower()
    t = re.search(r"^titre:(.*)$", tete, flags=re.M)
    if t is None:
        tete = tete[:-3] + f"titre: {titre}\n---"
    elif generique(t.group(1)):
        tete = tete[:t.start()] + f"titre: {titre}" + tete[t.end():]
    corps = reponse[e.end():]
    h = re.search(r"^# (.*)$", corps, flags=re.M)
    if h and generique(h.group(1)):
        corps = corps[:h.start()] + f"# {titre}" + corps[h.end():]
    return reponse[:e.start()] + tete + corps


class Filter:
    async def outlet(self, body: dict, __user__: dict = None) -> dict:
        messages = body.get("messages") or []
        demande = next((texte_de(m) for m in reversed(messages) if m.get("role") == "user"), "")
        if not messages or messages[-1].get("role") != "assistant":
            return body
        m = messages[-1]
        # La page affiche « output » (morceaux de la réponse) et non « content » : les deux sont modifiés.
        textes = [t for x in (m.get("output") or []) if isinstance(x, dict) and x.get("type") == "message"
                  for t in (x.get("content") or []) if isinstance(t, dict) and t.get("type") == "output_text"]
        if "alertes:" in demande:
            m["content"] = ajouter_alertes(demande, m.get("content") or "")
            for t in textes:
                t["text"] = ajouter_alertes(demande, t.get("text") or "")
        for t in textes:
            t["text"] = entete_en_bloc(t.get("text") or "")
        if m.get("sources"):
            # Identifiant interne de fichier recopié par le modèle après une citation : « (aa3baeb6-6bdc-…) ».
            m["content"] = RE_ID_FICHIER.sub("", m.get("content") or "")
            for t in textes:
                t["text"] = RE_ID_FICHIER.sub("", t.get("text") or "")
            avant = m.get("content") or ""
            apres = ajouter_sources(avant, m["sources"])
            if apres != avant:
                m["content"] = apres
                if textes and apres.startswith(avant.rstrip()):
                    textes[-1]["text"] = (textes[-1].get("text") or "").rstrip() + apres[len(avant.rstrip()):]
        return body

    async def inlet(self, body: dict, __user__: dict = None, __event_emitter__=None) -> dict:
        messages = body.get("messages") or []
        dernier = next((m for m in reversed(messages) if m.get("role") == "user"), None)
        # Documenter un dépôt : fait ici, sans attendre que le modèle pense à son outil (le 9B répondait « pas d'accès aux dépôts ») ;
        # le modèle n'a plus qu'à transmettre le résultat.
        if dernier and demande_documenter(texte_de(dernier)):
            resultat = await documenter(premiere_phrase(texte_de(dernier)), __user__, __event_emitter__)
            if resultat:
                dernier["content"] = ("Consigne de Hibou : la documentation demandée vient d'être faite. Transmets ce résultat à la "
                                      "personne tel quel, avec le lien, en une ou deux phrases, sans appeler d'outil :\n\n" + resultat)
                return body
        if dernier and gabarit_fourni(texte_de(dernier)):
            c = dernier.get("content")
            if isinstance(c, list):
                c.append({"type": "text", "text": CONSIGNE_GABARIT_FOURNI})
            else:
                dernier["content"] = (c or "") + CONSIGNE_GABARIT_FOURNI
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": "Ton gabarit est appliqué tel quel.", "done": True}})
            return body
        type_doc = type_demande(texte_de(dernier)) if dernier else None
        if not type_doc and dernier and demande_recherche(texte_de(dernier)):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": "Recherche dans le code et les tickets…", "done": False}})
            resultat = await rechercher(texte_de(dernier))
            if resultat:
                ajout = ("\n\n---\nConsigne de Hibou (jointe automatiquement) : voici le résultat de la recherche dans le code et les "
                         "tickets de Forgejo pour cette question. Réponds à partir de lui, avec ses liens, sans demander de mots-clés ; "
                         "s'il ne contient pas la réponse, dis-le simplement.\n\n" + resultat)
                c = dernier.get("content")
                if isinstance(c, list):
                    c.append({"type": "text", "text": ajout})
                else:
                    dernier["content"] = (c or "") + ajout
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": "Recherche dans le code et les tickets faite.", "done": True}})
            return body
        if not type_doc:
            return body
        from open_webui.models.tools import Tools
        outil = Tools.get_tool_by_id("gabarits")
        if inspect.isawaitable(outil):
            outil = await outil
        if not outil:
            return body
        module = types.ModuleType("hibou_gabarits")
        exec(compile(outil.content, "gabarits", "exec"), module.__dict__)
        gabarit = module.Tools().gabarit(type_doc)
        gabarit = await gabarit if inspect.isawaitable(gabarit) else gabarit   # 0.14.0 : lu en direct dans hibou-docs
        if gabarit.startswith("Type inconnu"):
            return body
        # Ajouté à la fin du message de la personne (un second message système serait refusé par le modèle de conversation de Qwen).
        ajout = ("\n\n---\nConsigne de Hibou (jointe automatiquement) : voici le gabarit à suivre, inutile de le demander. "
                 "Rédige le document complet dans le texte de cette réponse (pas de fichier : n'appelle l'export que si la personne a "
                 "demandé un fichier Word, PDF, PowerPoint ou Excel). Ne consulte la base de documentation que s'il te manque un fait, "
                 "et termine toujours par le document. Tutoie la personne (« Veux-tu… »), jamais « vous ».\n\n" + gabarit
                 + CONSIGNE_FERME)
        c = dernier.get("content")
        if isinstance(c, list):
            c.append({"type": "text", "text": ajout})
        else:
            dernier["content"] = (c or "") + ajout
        if __event_emitter__:
            titre = re.search(r"Gabarit « ([^»]+) »", gabarit)
            await __event_emitter__({"type": "status", "data": {"description": f"Gabarit « {titre.group(1) if titre else type_doc} » joint.",
                                                                "done": True}})
        return body
