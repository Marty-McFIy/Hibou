"""
title: Gabarit automatique
author: Hibou
version: 0.1.0
description: Quand on demande à Hibou de rédiger une procédure, une fiche technique, un guide, un document d'architecture ou une note de décision, joint le bon gabarit à la demande.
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


def type_demande(texte: str):
    """Type de document à rédiger d'après la demande, ou None si ce n'est pas une demande de rédaction d'un type connu."""
    t = normaliser(texte)
    if not re.search(rf"(^|-){VERBES}(-|$)", t):
        return None
    for motif, type_doc in TYPES:
        if re.search(motif, t):
            return type_doc
    return None


def texte_de(message: dict) -> str:
    c = message.get("content")
    if isinstance(c, list):
        return " ".join(p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text")
    return c or ""


class Filter:
    async def inlet(self, body: dict, __event_emitter__=None) -> dict:
        messages = body.get("messages") or []
        dernier = next((m for m in reversed(messages) if m.get("role") == "user"), None)
        type_doc = type_demande(texte_de(dernier)) if dernier else None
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
        if gabarit.startswith("Type inconnu"):
            return body
        # Ajouté à la fin du message de la personne (un second message système serait refusé par le modèle de conversation de Qwen).
        ajout = ("\n\n---\nConsigne de Hibou (jointe automatiquement) : voici le gabarit à suivre, inutile de le demander. "
                 "Rédige le document complet dans cette réponse. Ne consulte la base de documentation que s'il te manque un fait, "
                 "et termine toujours par le document.\n\n" + gabarit)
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
