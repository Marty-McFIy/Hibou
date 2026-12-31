"""
title: Gabarit automatique
author: Hibou
version: 0.35.4
description: Quand on demande à Hibou de rédiger une procédure, une fiche technique, un guide, un document d'architecture ou une note de décision, joint le bon gabarit à la demande ; « documente le dépôt X » lance la documentation du dépôt ; un gabarit collé dans la demande est appliqué tel quel ; une question sur le code ou les tickets reçoit le résultat de la recherche ; « fais-en un ticket dans X » donne un lien vers le ticket prérempli.
"""
# Le modèle de doc (9B, appel d'outils natif) oubliait une fois sur trois d'appeler l'outil « gabarit » (essai, 0.10.0) : il annonçait
# une recherche puis s'arrêtait. Ce filtre reconnaît la demande et joint lui-même le gabarit, pris dans l'outil « gabarits » installé
# (une seule source). Demande sans type clair (« reprends ce document ») : rien n'est joint, le modèle choisit ou demande.
import inspect
import os
import re
import types
import unicodedata
import urllib.parse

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


# Ticket à partir de la conversation (N771) : Hibou l'écrit, la personne le crée elle-même sur la forge, avec son compte.
VERBES_TICKET = r"(fais|faire|cree|creer|ouvre|ouvrir|prepare|preparer|redige|rediger|ecris|ecrire|mets|mettre|transforme|transformer)"


DEBUT_TICKET = r"\s*(?:(?:peux[- ]tu|tu peux|pourrais[- ]tu|tu pourrais|il faut|il faudrait|merci de|s'il te plait|stp|ok|maintenant|alors|et|puis)[ ,]+)*(?:(?:me |m'|en |nous |moi )+)?"


def demande_ticket(texte: str):
    """None, ou le dépôt visé : « hibou/outils », « equipe/depot », "" s'il n'est pas dit. Fonction pure, testée par autotest."""
    ligne = next((l for l in re.sub(r"<[$/][a-z0-9_-]+\|[^>]*>", " ", texte or "").splitlines() if l.strip()), "")[:600]
    t = unicodedata.normalize("NFKD", re.sub(r"[«»\"`]", " ", ligne.lower().replace("’", "'"))).encode("ascii", "ignore").decode()
    for t in re.split(r"[.?!:;]\s+", re.sub(r" {2,}", " ", t)):   # « Merci, ça marche ! Fais-en un ticket dans outils »
        # Le verbe ouvre la phrase : « écris un script qui crée un ticket » n'est pas une demande de ticket.
        m = re.match(rf"{DEBUT_TICKET}{VERBES_TICKET}([- ](moi|en|m'en|nous))*( (un|une|le)( nouveau| nouvelle)?| [^,]{{1,40}} (en|dans un|dans une)) (ticket|issue)\b(?P<apres>.*)", t)
        if not m or re.search(r"\b(script|programme|code|page|procedure|guide|fonction|courriel|mail)\b", t[:m.start("apres")]):
            continue
        apres = m["apres"]
        nom = r"([a-z0-9][\w.-]*(?:/[a-z0-9][\w.-]*)?)"
        d = re.search(rf"\b(?:dans|sur|pour|du|de) (?:le |la )?(?:depot|projet|repo) {nom}", apres) or re.search(rf"\bdans {nom}", apres) \
            or re.search(rf"\b(?:sur|pour) {nom}(?= *(?:$|,|stp|s'il))", apres)
        depot = d[1].rstrip(".-") if d else ""
        if depot in {"", "le", "la", "les", "l", "un", "une", "ce", "cet", "cette", "ca", "cela", "mon", "ma", "notre", "de", "du", "des", "depot", "projet", "repo", "forgejo", "forge"}:
            return ""
        return depot if "/" in depot else "hibou/" + depot
    return None


CONSIGNE_TICKET = ("\n\n---\nConsigne de Hibou (jointe automatiquement) : écris le ticket dans cette réponse, sans appeler d'outil, à partir de "
    "la conversation. Première ligne : « # » suivi d'un titre court qui dit le problème ou le besoin. Puis « ## Constat » (faits, messages "
    "exacts), « ## Attendu » (ce qui doit changer pour que ce soit réglé), et « ## Déjà essayé » seulement si la conversation en parle. N'invente rien, ne recopie aucun mot de passe ni "
    "jeton. Rien avant le titre, rien après la dernière section, aucun lien pour créer le ticket.")
# Lien ajouté par Hibou, ou inventé par le modèle : retiré avant d'écrire le bon, et avant de relire la conversation (jetons perdus).
RE_LIEN_TICKET = re.compile(r"\n*^.*\]\([^)\s]*/issues/new[^)\s]*\).*$", flags=re.M)
CONSIGNE_DEPOT = ("\n\n---\nConsigne de Hibou (jointe automatiquement) : le dépôt n'est pas indiqué. N'écris pas encore le ticket et n'appelle "
    "aucun outil : demande en une phrase dans quel dépôt le créer, avec l'exemple « Fais-en un ticket dans nom-du-depot ».")


# Quiz (N776) : écrit dans un bloc que le panneau Créations transforme en questions à cocher (creations.js, lireQuiz).
VERBES_SUPPORT = r"\b(fais|faire|cree|creer|prepare|preparer|genere|generer|ecris|ecrire|redige|rediger|propose|proposer|tire|tirer|transforme|transformer|veux|voudrais|donne)\b"


def commande(texte: str, objets: str) -> str:
    """Objet demandé dans la première ligne (« Merci ! Fais-en un quiz »), ou "" ; un script ou une page à écrire n'en est pas un."""
    ligne = next((l for l in (texte or "").splitlines() if l.strip()), "")[:600]
    for p in re.split(r"[.?!:;]\s+", ligne):
        m = re.search(VERBES_SUPPORT + rf"(.{{0,40}}?)\b({objets})\b", normaliser(p))
        if m and not re.search(r"\b(script|programme|code|page|application|site|outil|resume)\b|\b(sur|dans|de|du)(-(le|la|les|l|un|une|cette))?-$", m[2]):
            return m[3]
    return ""


def demande_quiz(texte: str) -> bool:
    return bool(commande(texte, "quiz|quizz|qcm|questionnaire-a-choix"))


CONSIGNE_QUIZ = ("\n\n---\nConsigne de Hibou (jointe automatiquement) : écris le quiz dans cette réponse, à partir du document joint ou cité, sinon de la "
    "conversation ; n'invente aucun fait. Huit questions si la personne n'en dit pas le nombre, sur ce qu'il faut savoir faire ou éviter. Donne un titre avec ##, "
    "puis un seul bloc de code « quiz » avec une ligne vide entre deux questions. Forme exacte (exemple à ne pas reprendre) :\n\n```quiz\nOù rend-on un badge "
    "visiteur ?\n+ À l'accueil\n- Au vestiaire\n- Dans la boîte aux lettres\n> Article 3 : le badge revient à l'accueil avant 19 h.\n\nQui prévenir si un badge est "
    "perdu ?\n+ Le gardien\n- Le service achats\n- Personne\n> Article 5.\n```\n\nPour chaque question : d'abord « + » et la seule bonne réponse, telle que le "
    "document la donne ; ensuite « - » et deux ou trois réponses fausses mais crédibles ; enfin « > » et l'explication courte, avec l'étape ou la partie du document. "
    "Une seule ligne « + » par question. Après le bloc, une seule phrase : le quiz s'ouvre à côté de la conversation.")


# Supports tirés de documents (N777) : présentation, jointe en PowerPoint une fois écrite, et fiche de révision.
def demande_support(texte: str) -> str:
    """« presentation », « fiche » ou "". Fonction pure, testée par autotest."""
    o = commande(texte, "presentation|diaporama|diapos|diapositives|powerpoint|fiche-de-revisions?|fiche-memo|aide-memoire")
    return "" if not o else "fiche" if o.startswith(("fiche", "aide")) else "presentation"


CONSIGNE_SUPPORT = {
    "presentation": "\n\n---\nConsigne de Hibou (jointe automatiquement) : écris la présentation dans cette réponse, sans appeler d'outil d'export ; le fichier "
        "PowerPoint est joint tout seul. Première ligne : « # » et le titre. Puis « ## » et un titre qui dit l'idée pour chaque diapositive, huit au plus sauf demande "
        "contraire. Sous chaque titre : trois à cinq puces de douze mots au plus, ou un petit tableau ; puis une ligne « > » : deux ou trois phrases complètes que "
        "l'orateur dit à la salle pour expliquer les puces (le pourquoi, le risque, un exemple du document), puis le nom du document entre parenthèses. Dernière "
        "diapositive : ce qu'on attend de la salle. N'invente ni chiffre ni fait. Rien après.",
    "fiche": "\n\n---\nConsigne de Hibou (jointe automatiquement) : écris une fiche de révision qui tient sur une page, dans cette réponse. « # » et le titre, puis "
        "« ## L'essentiel » (trois phrases), « ## À savoir » (puces : le terme en gras, puis sa définition ou sa valeur exacte), « ## À faire, dans l'ordre » (étapes "
        "numérotées, s'il y en a), « ## Pièges » (erreurs à éviter dites dans les documents), « ## Pour vérifier » (trois questions, chacune suivie de « → » et de sa réponse). Retire une "
        "section vide. N'invente ni chiffre ni fait : ce qui n'est pas dans les documents n'y est pas."}


def lien_ticket(reponse: str, depot: str, forge: str, taille: int = 6000) -> str:
    """Lien vers le formulaire de ticket de la forge, titre et texte remplis ; "" sans titre. Fonction pure, testée par autotest."""
    texte = re.sub(r"<details\b.*?</details>", "", reponse or "", flags=re.S)
    texte = re.sub(r"\A\s*`{3,}\w*\n(.*?)\n`{3,}\s*\Z", r"\1", texte, flags=re.S)   # ticket donné dans un bloc de code
    m = re.search(r"^#{1,3} +(.+?)\s*#*$", texte, flags=re.M)
    if not m or not forge:
        return ""
    titre, corps = m[1].strip("* "), texte[m.end():].strip()
    adresse = f"{forge}/{depot}/issues/new?title={urllib.parse.quote(titre[:200], safe='')}&body="
    # Adresse bornée : une personne pas encore connectée passe par un cookie de 4 à 8 ko pour revenir au formulaire.
    fin, reste = "", corps
    while len(urllib.parse.quote(reste + fin, safe="")) > taille:
        reste, fin = reste[:int(len(reste) * .9)], "\n\n(suite dans la conversation)"
    return adresse + urllib.parse.quote(reste + fin, safe="")


def depot_ticket(messages: list) -> str:
    """Dépôt du ticket écrit par la dernière réponse : demandé à l'instant, ou ticket déjà proposé que la personne fait corriger."""
    depot = demande_ticket(next((texte_de(m) for m in reversed(messages) if m.get("role") == "user"), ""))
    if depot is None and re.match(r"\s*# ", (messages[-1].get("content") or "")):
        avant = next((m.get("content") or "" for m in reversed(messages[:-1]) if m.get("role") == "assistant"), "")
        depot = (re.search(r"\[Ouvrir ce ticket dans ([\w./-]+)\]", avant) or [None, None])[1]
    return depot or ""


def ajouter_lien_ticket(depot: str, reponse: str, forge: str) -> str:
    if not depot:
        return reponse
    reponse = RE_LIEN_TICKET.sub("", reponse)
    lien = lien_ticket(reponse, depot, forge)
    return f"{reponse.rstrip()}\n\n[Ouvrir ce ticket dans {depot}]({lien}) : connecte-toi d’abord à la forge, relis-le, puis crée-le." if lien else reponse


async def outil_hibou(ident: str):
    """Outil de Hibou prêt à servir (son code et ses réglages, lus dans Open WebUI), ou None."""
    from open_webui.models.tools import Tools
    o = Tools.get_tool_by_id(ident)
    o = await o if inspect.isawaitable(o) else o
    if not o:
        return None
    v = Tools.get_tool_valves_by_id(ident)
    v = (await v if inspect.isawaitable(v) else v) or {}
    module = types.ModuleType(f"hibou_{ident}")
    exec(compile(o.content, ident, "exec"), module.__dict__)
    outil = module.Tools()
    outil.valves = module.Tools.Valves(**{k: x for k, x in v.items() if k in module.Tools.Valves.model_fields})
    return outil


async def rechercher(demande: str) -> str:
    """Résultat de l'outil « Rechercher dans le code et les tickets », ou ""."""
    outil = await outil_hibou("rechercher_code")
    return await outil.rechercher_code_et_tickets(premiere_phrase(demande)) if outil else ""


# N971 : « Mets à jour docs/x.md » : le 9B cherchait la page dans les bases, qui n'en ont que des extraits, ou se disait sans accès (2 fois sur 4).
# La page est lue ici ; le modèle n'a plus qu'à la changer. Rejointe quand la personne donne son accord au message suivant.
RE_PAGE = re.compile(r"(?<![\w/])docs/[a-z0-9][a-z0-9/_-]*\.md\b|https?://docs\.[^/\s)]+/([a-z0-9][a-z0-9/_-]*[a-z0-9])/?")
RE_CHANGER = re.compile(r"(?i)\b(mets?|mettre|modifi\w*|corrig\w*|chang\w*|remplac\w*|ajout\w*|complét\w*|actualis\w*|enlèv\w*|supprim\w*|retir\w*)\b")


def page_a_changer(textes: list) -> tuple:
    """Messages de la personne, dans l'ordre → (chemin de la page à changer, accord déjà donné), ou ("", False). Fonction pure."""
    def page(t):
        p = RE_PAGE.search(t)
        question = re.match(r"(?i)\s*(que|quel|qui|où|ou|comment|pourquoi|quand|est-ce|y a)", t)
        return (f"docs/{p[1]}.md" if p[1] else p[0]) if p and not question and RE_CHANGER.search(t) else ""
    if not textes:
        return "", False
    if page(textes[-1]):
        return page(textes[-1]), bool(re.search(r"(?i)\b(propose|publie|enregistre)|tout de suite|directement", textes[-1]))
    if len(textes) > 1 and len(textes[-1]) < 200 and re.match(r"(?i)\s*(oui|ok|d.accord|vas-y|parfait|c.est bon|propose|publie)\b", textes[-1]) and page(textes[-2]):
        return page(textes[-2]), True
    return "", False


def consigne_page(chemin: str, page: str, accord: bool) -> str:
    return (f"\n\n---\nPage publiée `{chemin}`, en entier et à jour (inutile de la relire) :\n\n<page>\n{page.strip()}\n</page>\n\nÀ faire maintenant : change dans cette page ce que la personne a demandé, rien d'autre. "
            + ("Appelle tout de suite l'outil mettre_a_jour_document avec le titre, le chemin `" + chemin + "` et la page entière, sans les balises <page>, puis donne le lien de la pull request."
               if accord else "Montre seulement les lignes qui changent, avant et après, puis demande : « Veux-tu que je la propose ? ». N'appelle aucun outil."))


# N900 : rappel bref après le gabarit, là où le modèle lit en dernier : il répondait parfois par des questions au lieu du document.
CONSIGNE_FERME = ("\n\n---\nÀ faire maintenant : écris le document complet en une seule fois, en commençant par l'en-tête du gabarit. "
                  "Ne pose aucune question avant. Ce que la demande ou le fichier joint ne dit pas, écris « À compléter ».")
# Document joint à reprendre (N985) : même règle que l'import en masse. Sans elle, ce qui n'a pas de place dans le gabarit disparaissait.
CONSIGNE_REPRISE = (" Le fichier joint est à reprendre en entier : chaque étape, commande, valeur, durée, date, nom et numéro de téléphone. "
                    "Ce qui n'a pas de place dans le gabarit va dans la partie la plus proche. « À compléter » seulement si le fichier ne le dit pas.")
RE_REPRISE = re.compile(r"(?is)\b(?:repren|remet|met[st]|conver|transform|adapt|pass|rang)\w*\b.{0,60}\b(?:documents?|fichiers?|word|pdf|notes?|textes?|pi[eè]ces?|proc[ée]dures?|gabarit)\b")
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
    # Document déjà dans un bloc de code : un bloc de plus à l'intérieur fermerait le premier (N971).
    return RE_ENTETE.sub(lambda m: m[0] if m.string[:m.start()].count("```") % 2 else m.group(1) + "```yaml\n" + m.group(2) + "```", texte, count=1)


assert entete_en_bloc("Voici :\n\n---\nmodele: procedure\ntitre: X\n---\n# X") == "Voici :\n\n```yaml\nmodele: procedure\ntitre: X\n```\n# X"
assert entete_en_bloc("a\n\n---\n\nb") == "a\n\n---\n\nb"
assert entete_en_bloc("```markdown\n---\ntitre: X\n---\n# X\n```") == "```markdown\n---\ntitre: X\n---\n# X\n```"


RE_ID_FICHIER = re.compile(r"\s*\(?\b(?<!/)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b\)?")
assert RE_ID_FICHIER.sub("", "vu (aa3baeb6-6bdc-4c0d-8033-45cf83eea322)") == "vu"
assert "aa3baeb6" in RE_ID_FICHIER.sub("", "![x](/api/v1/files/aa3baeb6-6bdc-4c0d-8033-45cf83eea322/content)")   # N772 : une adresse reste entière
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


def ajouter_reutilisable(demande: str, reponse: str) -> str:
    """Commande « /en-procedure » : la ligne « reutilisable: oui » demandée est ajoutée à l'en-tête si le modèle l'a oubliée."""
    e = re.search(r"^---\n(?:(?!^---$).)*?^modele:\s*procedure.*?^---$", reponse or "", flags=re.S | re.M)
    if "reutilisable: oui" not in (demande or "") or not e:
        return reponse
    ajout = "" if re.search(r"^reutilisable:", e[0], flags=re.M) else "reutilisable: oui\n"
    if "description:" in demande and not re.search(r"^description:", e[0], flags=re.M):   # demandée aussi, souvent oubliée (N945)
        objet = re.search(r"^##\s*Objet\s*\n+\s*(.+?[.!?])(?:\s|$)", reponse[e.end():], flags=re.M)
        if objet:
            phrase = " ".join(objet[1].replace('"', "'").split())
            ajout += "description: " + (f'"{phrase}"' if re.search(r": | #|^\W", phrase) else phrase) + "\n"   # « : » couperait l'en-tête YAML
    return reponse[:e.end() - 3] + ajout + "---" + reponse[e.end():] if ajout else reponse


CREATIONS = ((r"sch[ée]mas?|diagrammes?", re.compile(r"^```mermaid\n.*?\n```", re.S | re.M)), (r"tableaux?", re.compile(r"(?:^\|.*\|[ \t]*(?:\n|\Z)){3,}", re.M)))


CHAMP = r"(?:[A-Za-z_][\w-]*:[^\n]*|[ \t]+[^\n]*|- [^\n]*)\n"
RE_ENTETE_BLOC = re.compile(rf"^(`{{3,}}|~{{3,}})[a-z]*[ \t]*\n(?:---[ \t]*\n)?((?:{CHAMP})*?modele:[^\n]*\n(?:{CHAMP})*)(?:---[ \t]*\n)?\1[ \t]*$", re.M)


def sans_bloc(texte: str) -> str:
    """Document entier mis dans un bloc de code par le modèle : le bloc est ôté. Un schéma ou des commandes dans le document
    ont leurs propres blocs, et le premier fermait celui du document : page coupée là (N977). En-tête seul en bloc ```yaml, avec ou
    sans filets (N932, N979) : remis entre filets, sinon aucune correction ne reconnaît le document. Fonction pure."""
    texte = texte or ""
    e = RE_ENTETE_BLOC.search(texte)
    if e and not re.search(rf"^---\n(?:{CHAMP})*?modele:", texte[:e.start()], flags=re.M):
        return texte[:e.start()] + "---\n" + e[2] + "---" + texte[e.end():]
    debut = re.search(r"^(`{3,})(?:markdown|md)?[ \t]*\n(?=---\n(?:(?!^---$).)*?^modele:)", texte, flags=re.S | re.M)
    if not debut:
        return texte
    clotures = [c for c in re.finditer(r"^(`{3,})([^`\n]*)$\n?", texte[debut.end():], flags=re.M) if len(c[1]) >= len(debut[1])]
    corps, i = texte[debut.end():], 0
    while i < len(clotures):
        suivante = clotures[i + 1] if i + 1 < len(clotures) else None
        if not clotures[i][2].strip() and (suivante is None or suivante[2].strip()):   # seule, et rien à fermer ensuite : fin du document
            suite = corps[clotures[i].end():].strip("\n")   # « Veux-tu que je la publie ? » : après un filet, hors du document
            corps = corps[:clotures[i].start()] + (f"\n---\n\n{suite}" if suite else "")
            break
        i += 2
    return texte[:debut.start()] + corps


_doc = "---\nmodele: procedure\n---\n# X\n\n```mermaid\nA\n```\n\n```\nls\n```\n\n## Fin\n"
for _avant, _apres in (("Voici :\n\n```markdown\n" + _doc + "```\n\nVeux-tu la publier ?", "Voici :\n\n" + _doc + "\n---\n\nVeux-tu la publier ?"), ("```\n" + _doc + "```", _doc),
                       ("````md\n" + _doc + "````\n", _doc), ("```markdown\n" + _doc, _doc), (_doc, _doc), ("```markdown\n" + _doc + "```\n\n```bash\nls\n```", _doc + "\n---\n\n```bash\nls\n```"),
                       ("```markdown\n# Sans modèle\n```", "```markdown\n# Sans modèle\n```"),
                       *((f"Voici.\n\n---\n\n```{_l}\n{_f}date: 1\nmodele: x\nsections:\n  - A\n{_f}```\n\n# X\n\n```sh\nls\n```\n", "Voici.\n\n---\n\n---\ndate: 1\nmodele: x\nsections:\n  - A\n---\n\n# X\n\n```sh\nls\n```\n")
                         for _l in ("yaml", "") for _f in ("", "---\n"))):
    assert sans_bloc(_avant) == _apres, (_avant, sans_bloc(_avant))


def reprendre_creations(demande: str, precedentes: list, reponse: str) -> str:
    """« Une fiche avec ce schéma et ce tableau » : ce que le modèle a oublié est repris de la conversation, à la fin de la première section.
    « Tel quel » : un schéma changé est remis comme avant. Fonction pure."""
    entete = RE_DOCUMENT.search(reponse or "")
    if not entete:
        return reponse
    for nom, motif in CREATIONS:
        if not re.search(rf"(?i)(?<!sans )\b(?:ce|ces|cette|mon|le|les)\s+(?:{nom})\b", (demande or "").split("\n---\n")[0]):
            continue
        ancien = next((b[-1].strip() for b in (motif.findall(x) for x in reversed(precedentes)) if b), "")
        actuel = motif.search(reponse, entete.end())
        tel_quel = re.search(r"(?i)\btel(?:le)?s? quel", demande)
        if ancien and actuel and tel_quel and not ancien.startswith("```"):
            # Un document a plusieurs tableaux : celui à remettre est celui qui a les mêmes lignes (première colonne). Aucun : il manque.
            cases = lambda t, n: {re.sub(r"[\s*]", "", "|".join(l.strip().strip("|").split("|")[:n])) for l in t.strip().splitlines()[2:]}   # noqa: E731
            actuel = max(motif.finditer(reponse, entete.end()), key=lambda t: (len(cases(t[0], 1) & cases(ancien, 1)), cases(ancien, None) <= cases(t[0], None)))
            if not cases(actuel[0], 1) & cases(ancien, 1):
                actuel = None
        if ancien and not actuel:
            titres = [t.start() for t in re.finditer(r"^## ", reponse, flags=re.M)]
            i = titres[1] if len(titres) > 1 else len(reponse)
            reponse = reponse[:i].rstrip() + "\n\n" + ancien + "\n\n" + reponse[i:]
        elif ancien and tel_quel and actuel[0].strip() != ancien:
            reponse = reponse[:actuel.start()] + ancien + "\n" * actuel[0].endswith("\n") + reponse[actuel.end():]
    return reponse


def lignes_perdues(texte, page):
    """Lignes de l'original dont un nombre ou un identifiant (« 4821 », « PX-21 ») n'est nulle part dans la page. Fonction pure, testée par autotest."""
    plat = lambda x: re.sub(r"[\s*`\\\\]", "", x).lower()
    page = plat(page)
    return [l.strip() for l in dict.fromkeys(texte.splitlines())
            if any(len(v) > 1 and plat(v) not in page for v in (x.strip(".:/-,;") for x in re.findall(r"[\w.,:/@-]*\d[\w.,:/@-]*", l)))]


def signaler_pertes(original: str, reponse: str) -> str:
    """Document repris d'un fichier : ce qui n'y est plus est dit à la personne, après le document (« Publier » ne le prend pas). Fonction pure."""
    if not original or not RE_DOCUMENT.search(reponse or ""):
        return reponse
    perdues = lignes_perdues(original, reponse)
    return reponse if not perdues else (reponse.rstrip() + "\n\n---\n\n**Peut-être oublié** : un nombre ou un nom de ces lignes de ton fichier n'est pas dans le document.\n\n"
                                        + "\n".join(f"- {l.lstrip('-*•# ')[:200]}" for l in perdues[:20]) + (f"\n- … et {len(perdues) - 20} autre(s) ligne(s)" if len(perdues) > 20 else ""))


def montrer_manques(_, reponse: str) -> str:
    """Consignes du gabarit laissées en commentaire : elles ne se voient ni dans le chat ni sur le site, et le manque passe inaperçu.
    « À compléter » est écrit en clair ; une partie qui n'a que sa consigne la reçoit en « À compléter : … » ; les autres partent. Fonction pure."""
    e = RE_DOCUMENT.search(reponse or "")
    if not e:
        return reponse
    codes = []   # un commentaire dans un bloc de code (XML, HTML) fait partie de l'exemple
    corps = re.sub(r"^[ \t]*```.*?^[ \t]*```[ \t]*$", lambda c: codes.append(c[0]) or f"\0{len(codes) - 1}\0", reponse[e.end():], flags=re.S | re.M)
    parts = re.split(r"^(#{2,} .+)$", re.sub(r"<!--\s*(À compléter\b.*?)\s*-->", r"\1", corps, flags=re.S), flags=re.M)
    for i in range(2, len(parts), 2):
        consigne = re.search(r"<!--\s*(.*?)\s*-->", parts[i], flags=re.S)
        if consigne and consigne[1]:
            reste = re.sub(r"[ \t]*<!--.*?-->[ \t]*\n?", "", parts[i], flags=re.S)
            vide = not re.sub(r"^(?:-{3,}|Veux-tu .*)$", "", reste, flags=re.M).strip() and not (i + 1 < len(parts) and parts[i + 1].startswith("###") and parts[i - 1].startswith("## "))
            parts[i] = f"\n\nÀ compléter : {consigne[1][0].lower()}{consigne[1][1:]}\n\n{reste.lstrip()}" if vide else re.sub(r"\n{3,}", "\n\n", reste)
    return reponse[:e.end()] + re.sub(r"\0(\d+)\0", lambda c: codes[int(c[1])], "".join(parts))


RE_DOCUMENT = re.compile(r"^---\n(?:(?!^---$).)*?^modele:.*?^---$", re.S | re.M)
FORGE = os.environ.get("WEBUI_URL", "").rstrip("/").replace("://chat.", "://forge.", 1)


async def texte_joint(fichiers: list, user: dict) -> str:
    """Texte des fichiers joints par la personne, tel qu'Open WebUI l'a lu."""
    from open_webui.models.files import Files
    textes = []
    for f in fichiers or []:
        info = Files.get_file_by_id(f["id"]) if f.get("type") == "file" and f.get("id") else None
        info = await info if inspect.isawaitable(info) else info
        if info is not None and info.user_id == (user or {}).get("id"):
            textes.append((info.data or {}).get("content") or "")
    return "\n".join(textes)[:200000]


class Filter:
    async def outlet(self, body: dict, __user__: dict = None, __event_emitter__=None, __metadata__: dict = None) -> dict:
        original = (__metadata__ or {}).pop("hibou_reprise", "")
        messages = body.get("messages") or []
        demande = next((texte_de(m) for m in reversed(messages) if m.get("role") == "user"), "")
        if not messages or messages[-1].get("role") != "assistant":
            return body
        m = messages[-1]
        # La page affiche « output » (morceaux de la réponse) et non « content » : les deux sont modifiés.
        textes = [t for x in (m.get("output") or []) if isinstance(x, dict) and x.get("type") == "message"
                  for t in (x.get("content") or []) if isinstance(t, dict) and t.get("type") == "output_text"]
        if demande_support(demande) == "presentation":
            await self.joindre_presentation(m, textes, __user__, __event_emitter__)
        if "alertes:" in demande:
            m["content"] = ajouter_alertes(demande, m.get("content") or "")
            for t in textes:
                t["text"] = ajouter_alertes(demande, t.get("text") or "")
        depot = depot_ticket(messages)
        precedentes = [texte_de(x) for x in messages[:-1] if x.get("role") == "assistant"]
        # Le document s'affiche comme un document, sauf si la personne veut son code.
        deballer = lambda d, x: x if re.search(r"(?i)\b(?:markdown|bruts?|bloc de code)\b", d.split("\n---\n")[0]) else sans_bloc(x)   # noqa: E731
        for corriger in (deballer, ajouter_reutilisable, montrer_manques, lambda d, x: reprendre_creations(d, precedentes, x), lambda _, x: ajouter_lien_ticket(depot, x, FORGE),
                         lambda _, x: signaler_pertes(original, x)):
            m["content"] = corriger(demande, m.get("content") or "")
            for t in textes[-1:]:
                t["text"] = corriger(demande, t.get("text") or "")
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

    async def joindre_presentation(self, m: dict, textes: list, user: dict, emetteur):
        """La présentation écrite dans la réponse, en PowerPoint au modèle de l'installation, par l'outil d'export."""
        contenu = m.get("content") or ""
        titre = re.search(r"^# +(.+)$", contenu, flags=re.M)
        if not titre or len(re.findall(r"^## ", contenu, flags=re.M)) < 2 or "](/api/v1/files/" in contenu:
            return   # une question en retour, ou un fichier déjà fait par le modèle
        try:
            from open_webui.models.tools import Tools
            outil = Tools.get_tool_by_id("exporter_document")
            outil = await outil if inspect.isawaitable(outil) else outil
            module = types.ModuleType("hibou_exporter")
            exec(compile(outil.content, "exporter_document", "exec"), module.__dict__)
            retour = await module.Tools().exporter_document(titre[1].strip(), contenu[titre.start():], "pptx", __user__=user, __event_emitter__=emetteur)
        except Exception as e:   # noqa: BLE001 : la réponse reste, avec son bouton d'export
            print(f"gabarit_auto : présentation non jointe ({type(e).__name__} : {e})")
            retour = "Le fichier PowerPoint n’a pas pu être fait : essaie le bouton d’export sous cette réponse."
        m["content"] = contenu.rstrip() + "\n\n" + retour
        if textes:
            textes[-1]["text"] = (textes[-1].get("text") or "").rstrip() + "\n\n" + retour

    async def inlet(self, body: dict, __user__: dict = None, __event_emitter__=None, __metadata__: dict = None) -> dict:
        messages = body.get("messages") or []
        for m in messages:
            if m.get("role") == "assistant" and isinstance(m.get("content"), str):
                m["content"] = RE_LIEN_TICKET.sub("", m["content"])
        if (__metadata__ or {}).get("hibou_document"):      # N889 : documents.py passe avant et a déjà donné sa consigne au modèle
            return body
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
        depot = demande_ticket(texte_de(dernier)) if dernier else None
        chemin, accord = page_a_changer([texte_de(m) for m in messages if m.get("role") == "user"]) if depot is None else ("", False)
        outil = await outil_hibou("publier_forgejo") if chemin else None
        page = await outil.lire_document(chemin) if outil else ""
        if page and not re.match(r"Chemin refusé|Ce document n.existe pas|Forgejo a refusé", page):   # refus : le modèle répond comme avant
            ajout, c = consigne_page(chemin, page, accord), dernier.get("content")
            if __metadata__ is not None:
                __metadata__["hibou_texte"] = True   # sans la liste des bases (N970) : avec elle, il y cherchait la page et se disait sans accès
            if isinstance(c, list):
                c.append({"type": "text", "text": ajout})
            else:
                dernier["content"] = (c or "") + ajout
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": f"Page lue dans la documentation : {chemin}", "done": True}})
            return body
        quiz = depot is None and dernier and demande_quiz(texte_de(dernier))
        support = depot is None and not quiz and dernier and demande_support(texte_de(dernier))
        if depot is not None or quiz or support:
            ajout, c = CONSIGNE_SUPPORT[support] if support else CONSIGNE_QUIZ if quiz else CONSIGNE_TICKET if depot else CONSIGNE_DEPOT, dernier.get("content")
            if isinstance(c, list):
                c.append({"type": "text", "text": ajout})
            else:
                dernier["content"] = (c or "") + ajout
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
        original = await texte_joint(body.get("files"), __user__) if RE_REPRISE.search(premiere_phrase(texte_de(dernier))) else ""
        if original:
            ajout += CONSIGNE_REPRISE
            if __metadata__ is not None:
                __metadata__.update(hibou_reprise=original, hibou_texte=True)   # sans la liste des bases : il y cherchait le document déjà joint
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
