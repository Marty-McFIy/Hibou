"""
title: Publier la réponse
author: Hibou
version: 0.1.2
description: Bouton sous chaque réponse du chat : le document rédigé par Hibou part dans la documentation (hibou-docs) par une pull request à relire.
"""
# Comme pour l'export (bouton_exporter), le 9B n'appelle pas toujours l'outil de publication : ce bouton ne dépend pas du modèle.
# Il réutilise le code et les réglages (jeton de hibou-redac, dépôt) de l'outil « publier_forgejo » installé : une seule source
# pour les règles de publication (chemin, en-tête YAML, consignes de template restantes, branche au nom de la personne).
# Chaque fonction d'Open WebUI est un module isolé : nettoyer() est recopiée de bouton_exporter (mêmes cas, même autotest).
import inspect
import re
import types
import unicodedata

PICTO = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
         "stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'><circle cx='6' cy='6' r='2.2'/><circle cx='6' cy='18' r='2.2'/>"
         "<circle cx='18' cy='12' r='2.2'/><path d='M6 8.2v7.6'/><path d='M8 6h4a4 4 0 0 1 4 4v0'/></svg>")

# Types de documents publiables (champ « modele » de l'en-tête) ; mêmes clés que DOSSIERS dans publier_forgejo.
TYPES = {"procedure": "procedures", "fiche-technique": "fiches-techniques", "guide-utilisateur": "guides",
         "architecture": "architecture", "decision": "decisions"}


def nettoyer(texte: str) -> str:
    """Texte de la réponse sans ce que le chat ajoute : blocs repliés (appels d'outils, raisonnement), renvois aux sources."""
    texte = re.sub(r"<details\b.*?</details>", "", texte or "", flags=re.S)
    texte = re.sub(r"<think>.*?</think>", "", texte, flags=re.S)
    texte = re.sub(r" ?\[\d+(?:#\d+)?(?:,\s*\d+(?:#\d+)?)*\]", "", texte)
    return texte.strip()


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
            suite = corps[clotures[i].end():].strip("\n")   # hors du document : après « *** », où « Publier » s'arrête
            corps = corps[:clotures[i].start()] + (f"\n***\n\n{suite}" if suite else "")
            break
        i += 2
    return texte[:debut.start()] + corps


_doc = "---\nmodele: procedure\n---\n# X\n\n```mermaid\nA\n```\n\n```\nls\n```\n\n## Fin\n"
for _avant, _apres in (("Voici :\n\n```markdown\n" + _doc + "```\n\nVeux-tu la publier ?", "Voici :\n\n" + _doc + "\n***\n\nVeux-tu la publier ?"), ("```\n" + _doc + "```", _doc),
                       ("````md\n" + _doc + "````\n", _doc), ("```markdown\n" + _doc, _doc), (_doc, _doc), ("```markdown\n" + _doc + "```\n\n```bash\nls\n```", _doc + "\n***\n\n```bash\nls\n```"),
                       ("```markdown\n# Sans modèle\n```", "```markdown\n# Sans modèle\n```"),
                       *((f"Voici.\n\n---\n\n```{_l}\n{_f}date: 1\nmodele: x\nsections:\n  - A\n{_f}```\n\n# X\n\n```sh\nls\n```\n", "Voici.\n\n---\n\n---\ndate: 1\nmodele: x\nsections:\n  - A\n---\n\n# X\n\n```sh\nls\n```\n")
                         for _l in ("yaml", "") for _f in ("", "---\n"))):
    assert sans_bloc(_avant) == _apres, (_avant, sans_bloc(_avant))


A_LA_PERSONNE = re.compile(r"(?i)\b(?:tu|je|dis-moi|voulez-vous|souhaitez-vous|n['’]hésite\w*)\b|\bj['’]|\?\Z|^(?:ce|cette|le|la) (?:document|procédure|fiche|guide|page)\b.*\b(?:prête?|publiée?|exportée?)\b")


def extraire_document(texte: str) -> str:
    """Le document Hibou contenu dans la réponse : d'un en-tête YAML (avec « modele: ») jusqu'à la fin, sans la phrase
    d'introduction du modèle (« Voici la procédure : ») ni un bloc de code qui l'entourerait. "" s'il n'y en a pas.
    Fonction pure, testée par autotest."""
    texte = sans_bloc(texte)
    entete = re.search(r"^---\n(?:(?!^---$).)*?^modele:.*?^---$", texte, flags=re.S | re.M)
    if not entete:
        return ""
    doc = re.split(r"\n+\*\*\*\n", texte[entete.start():])[0].rstrip()   # la suite est dite à la personne (N985)
    # Phrases de fin adressées à la personne (« Veux-tu que je le publie ? ») : retirées. Tout autre texte reste, même après un filet (N985).
    doc = re.sub(r"\n\n+---\Z", "", doc)
    while (m := re.search(r"\n\n+(?![#|>`*-]|\d+\.)([^\n]+(?:\n[^\n]+)*)\Z", doc)) and len(m[1]) < 400 and A_LA_PERSONNE.search(m[1]):
        doc = re.sub(r"\n\n+---\Z", "", doc[:m.start()].rstrip())
    if not re.search(r"^# ", re.sub(r"^```.*?^```", "", doc, flags=re.S | re.M), flags=re.M) and champ(doc, "titre"):   # titre oublié par le modèle : sinon la page porte son nom de fichier
        doc = re.sub(r"\A(---\n.*?\n---)\n*", lambda e: f"{e[1]}\n\n# {champ(doc, 'titre')}\n\n", doc, count=1, flags=re.S).rstrip()
    return doc + "\n"


def champ(doc: str, nom: str) -> str:
    entete = re.match(r"---\n(.*?)\n---", doc, flags=re.S)
    m = re.search(rf"^{nom}:\s*(.+)$", entete.group(1), flags=re.M) if entete else None
    return m.group(1).strip().strip("\"'") if m else ""


def chemin_de(doc: str) -> str:
    """docs/<dossier du type>/<titre en minuscules, sans accent>.md ; "" si le type est inconnu. Fonction pure, testée par autotest."""
    dossier = TYPES.get(champ(doc, "modele"))
    titre = champ(doc, "titre") or (re.search(r"^#\s+(.+)$", doc, flags=re.M) or [None, ""])[1]
    nom = unicodedata.normalize("NFKD", titre).encode("ascii", "ignore").decode().lower()
    nom = re.sub(r"[^a-z0-9]+", "-", nom).strip("-")[:60].strip("-")
    return f"docs/{dossier}/{nom}.md" if dossier and nom else ""


def sans_consignes(doc: str) -> str:
    """Le document sans les consignes du gabarit (<!-- … -->) que le modèle a laissées au-dessus de son texte (N937). Fonction pure."""
    doc = re.sub(r"[ \t]*<!--.*?-->[ \t]*\n?", "", doc, flags=re.S)
    return re.sub(r"\n{3,}", "\n\n", doc)


def sections_vides(doc: str) -> list:
    """Titres « ## » restés sans texte une fois les consignes retirées : le modèle n'a pas rempli ces parties. Fonction pure."""
    parts = re.split(r"^(##+ .+)$", sans_consignes(doc), flags=re.M)
    return [parts[i].lstrip("# ").strip() for i in range(1, len(parts) - 1, 2) if not parts[i + 1].strip()]


def verdict(doc: str) -> str:
    """Pourquoi ce texte ne peut pas être publié tel quel ; "" s'il peut l'être. Fonction pure, testée par autotest."""
    if not doc:
        return ("Pas de document Hibou dans cette réponse (en-tête « modele », « titre » absent). Demande d'abord le document, "
                "par exemple avec /procedure, puis publie-le.")
    if champ(doc, "modele") not in TYPES:
        return f"Type de document inconnu (« {champ(doc, 'modele') or 'aucun'} ») : seuls {', '.join(TYPES)} se publient."
    if not chemin_de(doc):
        return "Le document n'a pas de titre : ajoute « titre: » à son en-tête."
    corps = re.sub(r"^---\n.*?^---$", "", sans_consignes(doc), count=1, flags=re.S | re.M)
    if not re.search(r"^(?!#)\S", corps, flags=re.M):
        return "Le document n'a que ses titres (le gabarit n'est pas rempli) : demande à Hibou de le rédiger, puis publie."
    vides = sections_vides(doc) if "<!--" in doc else []
    if vides:
        return (f"Partie{'s' if len(vides) > 1 else ''} du gabarit pas remplie{'s' if len(vides) > 1 else ''} : "
                f"{', '.join('« ' + v + ' »' for v in vides)}. Demande à Hibou de la compléter, puis publie.")
    return ""


class Action:
    actions = [{"id": "publier", "name": "Publier", "icon_url": PICTO}]

    async def action(self, body: dict, __user__: dict = None, __id__: str = None, __event_emitter__=None) -> dict:
        async def statut(texte, fini=True):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": texte, "done": fini}})

        async def avis(genre, texte):
            if __event_emitter__:
                await __event_emitter__({"type": "notification", "data": {"type": genre, "content": texte}})

        messages = body.get("messages") or []
        message = next((m for m in messages if m.get("id") == body.get("id")), None) \
            or next((m for m in reversed(messages) if m.get("role") == "assistant"), None)
        doc = extraire_document(nettoyer((message or {}).get("content", "")))
        refus = verdict(doc)
        if refus:
            await statut(refus)
            await avis("warning", refus)
            return body
        doc = sans_consignes(doc)   # consignes laissées au-dessus d'un texte rempli : retirées, pas un motif de refus (N937)
        await statut("Publication dans la documentation…", fini=False)
        from open_webui.models.tools import Tools
        outil, valves = Tools.get_tool_by_id("publier_forgejo"), Tools.get_tool_valves_by_id("publier_forgejo")
        outil = await outil if inspect.isawaitable(outil) else outil
        valves = await valves if inspect.isawaitable(valves) else valves
        if not outil:
            await statut("Publication indisponible : l'outil « Publier dans Forgejo » n'est pas installé.")
            return body
        module = types.ModuleType("hibou_publier_forgejo")
        exec(compile(outil.content, "publier_forgejo", "exec"), module.__dict__)
        t = module.Tools()
        t.valves = t.Valves(**(valves or {}))   # jeton de hibou-redac et dépôt, tels que réglés par « hibou configurer »
        resultat = await t.publier_document(champ(doc, "titre"), chemin_de(doc), doc, __user__=__user__ or {})
        if resultat.startswith("Ce fichier existe déjà"):   # document déjà publié : nouvelle version, par une PR à relire
            resultat = await t.mettre_a_jour_document(champ(doc, "titre"), chemin_de(doc), doc,
                                                      "Nouvelle version publiée depuis le chat (bouton « Publier »).", __user__=__user__ or {})
        lien = re.search(r"https?://\S+", resultat)
        if resultat.startswith("J’ai ouvert la pull request") and lien:
            await statut(f"Pull request ouverte : {lien.group(0)}")
            await avis("success", ("Document déjà publié : nouvelle version proposée, " if "mise à jour" in resultat else "Pull request ouverte, ")
                       + f"à relire puis fusionner : {lien.group(0)}")
        else:
            await statut(resultat)
            await avis("warning", resultat)
        return body
