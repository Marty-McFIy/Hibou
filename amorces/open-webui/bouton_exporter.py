"""
title: Exporter la réponse
author: Hibou
version: 0.2.0
description: Boutons sous chaque réponse du chat : la réponse devient un fichier PDF, Word, PowerPoint ou Excel, attaché à la réponse.
"""
# Le modèle de doc (9B, appel d'outils natif) n'appelle l'outil d'export qu'une fois sur trois environ (essai, 0.10.0) :
# ces boutons ne dépendent pas du modèle. Ils réutilisent le code de l'outil « exporter_document » (mêmes rendus, même
# fichier attaché à la réponse, visible de la seule personne qui le demande).
import inspect
import re
import types

PICTO = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
         "stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'><path d='M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z'/>"
         "<path d='M14 3v5h5'/><text x='12' y='18' font-size='6' text-anchor='middle' fill='currentColor' stroke='none' font-family='sans-serif'>{}</text></svg>")


def nettoyer(texte: str) -> str:
    """Texte de la réponse sans ce que le chat ajoute : blocs repliés (appels d'outils, raisonnement), renvois aux sources."""
    texte = re.sub(r"<details\b.*?</details>", "", texte or "", flags=re.S)
    texte = re.sub(r"<think>.*?</think>", "", texte, flags=re.S)
    texte = re.sub(r" ?\[\d+(?:,\s*\d+)*\]", "", texte)
    return texte.strip()


def titre_de(texte: str) -> str:
    entete = re.match(r"---\s*\n(.*?)\n---", texte, flags=re.S)        # en-tête YAML des documents Hibou
    if entete:
        t = re.search(r"^titre:\s*(.+)$", entete.group(1), flags=re.M)
        if t:
            return t.group(1).strip().strip("\"'")
    t = re.search(r"^#{1,2}\s+(.+)$", texte, flags=re.M)
    if t:
        return t.group(1).strip()
    premiere = next((l.strip() for l in texte.splitlines() if l.strip()), "")
    return (premiere[:60].rstrip(" .:") or "Réponse Hibou")


class Action:
    actions = [
        {"id": "pdf", "name": "PDF", "icon_url": PICTO.format("PDF")},
        {"id": "docx", "name": "Word", "icon_url": PICTO.format("W")},
        {"id": "pptx", "name": "PowerPoint", "icon_url": PICTO.format("P")},   # une diapositive par titre
        {"id": "xlsx", "name": "Excel", "icon_url": PICTO.format("X")},        # un onglet par tableau, sinon une ligne par paragraphe
    ]

    async def action(self, body: dict, __user__: dict = None, __id__: str = None, __event_emitter__=None) -> dict:
        async def statut(texte, fini=True):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": texte, "done": fini}})

        type_fichier = __id__ if __id__ in ("pdf", "docx", "pptx", "xlsx") else "pdf"
        messages = body.get("messages") or []
        message = next((m for m in messages if m.get("id") == body.get("id")), None) \
            or next((m for m in reversed(messages) if m.get("role") == "assistant"), None)
        contenu = nettoyer((message or {}).get("content", ""))
        if not contenu:
            await statut("Rien à exporter dans cette réponse.")
            return body
        await statut(f"Création du fichier {type_fichier.upper()}…", fini=False)
        # Code de l'outil d'export, tel qu'installé dans Open WebUI (une seule source pour les rendus).
        from open_webui.models.tools import Tools
        outil = Tools.get_tool_by_id("exporter_document")
        if inspect.isawaitable(outil):
            outil = await outil
        if not outil:
            await statut("Export indisponible : l'outil « Exporter un document » n'est pas installé.")
            return body
        module = types.ModuleType("hibou_exporter_document")
        exec(compile(outil.content, "exporter_document", "exec"), module.__dict__)
        resultat = await module.Tools().exporter_document(titre_de(contenu), contenu, type_fichier,
                                                         __user__=__user__ or {}, __event_emitter__=__event_emitter__)
        await statut("Fichier attaché à la réponse." if resultat.startswith("Fichier prêt") else resultat)
        return body
