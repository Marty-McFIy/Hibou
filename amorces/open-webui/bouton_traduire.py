"""
title: Traduire la réponse
author: Hibou
version: 0.2.1
description: Bouton sous chaque réponse du chat : traduction français ↔ anglais, Markdown, code et commandes gardés tels quels.
"""
# 0.14.0. La langue est devinée (mots courants) ; le texte part par sections, le code (blocs et `code`), les adresses
# et les clés de l'en-tête YAML sont mis de côté avant l'envoi au modèle et remis ensuite : le modèle ne peut pas les abîmer.
# Modèle : réglages de « Documenter un dépôt ». La traduction est ajoutée sous la réponse dans un bloc replié
# (remplacée à chaque clic), que le bouton « Publier » ignore.
import inspect
import re

import requests

PICTO = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
         "stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'><path d='M3 5h8M7 3v2M5 5c0 4 3 7 6 8'/>"
         "<path d='M10 5c-1 4-3 7-6 8'/><path d='M13 21l4-9 4 9M14.5 18h5'/></svg>")
FR = set("le la les un une des du de et est sont pour dans sur avec pas que qui ce cette il elle nous vous tu ton ta tes "
         "au aux en par ou mais donc plus si se sa son ses leur".split())
EN = set("the a an and is are for in on with not that which this it we you your to of by or but so if be its their "
         "from as at was were".split())
CONSIGNE = {
    "en": ("Translate the following French technical text into English. Keep the Markdown structure exactly (headings, lists, "
           "tables, bold, links). Tokens like ⟦0⟧ stand for code or addresses: copy them unchanged, in place. "
           "Answer with the translation only, no comment."),
    "fr": ("Traduis le texte technique anglais suivant en français, en tutoyant le lecteur. Garde exactement la structure "
           "Markdown (titres, listes, tableaux, gras, liens). Les marques comme ⟦0⟧ remplacent du code ou des adresses : "
           "recopie-les telles quelles, à leur place. Réponds par la traduction seule, sans commentaire."),
}
NOMS = {"en": "anglais", "fr": "français"}


def nettoyer(texte: str) -> str:
    """Comme bouton_publier : sans blocs repliés (outils, raisonnement, relecture, traduction) ni renvois aux sources."""
    texte = re.sub(r"<details\b.*?</details>", "", texte or "", flags=re.S)
    texte = re.sub(r"<think>.*?</think>", "", texte, flags=re.S)
    texte = re.sub(r" ?\[\d+(?:#\d+)?(?:,\s*\d+(?:#\d+)?)*\]", "", texte)
    return texte.strip()


def langue_cible(texte: str) -> str:
    """« en » pour un texte français, « fr » sinon. Fonction pure."""
    mots = re.findall(r"[a-zàâçéèêëîïôûùüœ']+", re.sub(r"```.*?```|`[^`]*`", " ", texte.lower(), flags=re.S))
    return "en" if sum(m in FR for m in mots) >= sum(m in EN for m in mots) else "fr"


def proteger(texte: str):
    """Remplace code, adresses et clés d'en-tête par ⟦n⟧ → (texte, morceaux). Fonction pure."""
    morceaux = []

    def garde(m):
        morceaux.append(m.group(0))
        return f"⟦{len(morceaux) - 1}⟧"
    motif = (r"```.*?```"                          # blocs de code
             r"|`[^`\n]+`"                          # code en ligne
             r"|<!--.*?-->"                         # consignes de gabarit
             r"|https?://[^\s)>\]]+"                # adresses
             r"|^(?:modele|date|sections|revue|auteur|statut|dossier):[^\n]*$"  # lignes d'en-tête à garder telles quelles
             r"|^(?:titre|public):"                 # clés d'en-tête dont la valeur se traduit
             r"|^---$")
    return re.sub(motif, garde, texte, flags=re.S | re.M), morceaux


def restaurer(texte: str, morceaux: list) -> str:
    """Remet les morceaux ; une marque perdue par le modèle est signalée à la fin. Fonction pure."""
    vus = set()

    def remet(m):
        i = int(m.group(1))
        vus.add(i)
        return morceaux[i] if i < len(morceaux) else m.group(0)
    texte = re.sub(r"⟦(\d+)⟧", remet, texte)
    perdus = [morceaux[i] for i in range(len(morceaux)) if i not in vus]
    if perdus:
        texte += "\n\n_Éléments non replacés par la traduction (à remettre à la main) :_\n\n" + "\n\n".join(perdus)
    return texte


def decouper(texte: str, taille: int = 6000) -> list:
    """Morceaux d'au plus ~taille caractères, coupés avant un titre ## quand c'est possible. Fonction pure."""
    parties = re.split(r"(?m)^(?=## )", texte)
    sortie, cours = [], ""
    for p in parties:
        if cours and len(cours) + len(p) > taille:
            sortie.append(cours)
            cours = ""
        cours += p
    if cours:
        sortie.append(cours)
    return sortie


def mise_en_forme(cible: str, traduction: str) -> str:
    """Bloc replié ajouté sous la réponse. Fonction pure. 0.15.0 : l'en-tête du document (--- … ---) est mis dans un bloc
    `yaml`, sinon le rendu Markdown lit ses lignes comme des titres soulignés (B151)."""
    traduction = re.sub(r"^---\n((?:(?!^---$).)*?)^---$", lambda m: "```yaml\n---\n" + m.group(1) + "---\n```",
                        traduction.strip(), count=1, flags=re.S | re.M)
    return f"\n\n<details>\n<summary>Traduction en {NOMS[cible]}</summary>\n\n{traduction.strip()}\n\n</details>"


class Action:
    actions = [{"id": "traduire", "name": "Traduire", "icon_url": PICTO}]

    async def action(self, body: dict, __user__: dict = None, __id__: str = None, __event_emitter__=None) -> dict:
        async def statut(texte, fini=True):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": texte, "done": fini}})

        messages = body.get("messages") or []
        message = next((m for m in messages if m.get("id") == body.get("id")), None) \
            or next((m for m in reversed(messages) if m.get("role") == "assistant"), None)
        if not message:
            return body
        texte = nettoyer(message.get("content", ""))
        if len(texte) < 20:
            await statut("Rien à traduire dans cette réponse.")
            return body
        cible = langue_cible(texte)
        await statut(f"Traduction en {NOMS[cible]}…", fini=False)
        from open_webui.models.functions import Functions
        v = Functions.get_function_valves_by_id("documenter_depot")
        v = (await v if inspect.isawaitable(v) else v) or {}
        if not v.get("llm_url"):
            await statut("Modèle non réglé (« Documenter un dépôt ») : traduction impossible.")
            return body
        protege, morceaux = proteger(texte)
        sortie = []
        try:
            for i, part in enumerate(decouper(protege), 1):
                r = requests.post(f"{v['llm_url'].rstrip('/')}/chat/completions", timeout=600,
                                  headers={"Authorization": f"Bearer {v.get('cle', '')}"},
                                  json={"model": v.get("modele", ""), "temperature": 0.1, "max_tokens": 4000,
                                        "chat_template_kwargs": {"enable_thinking": False},
                                        "messages": [{"role": "system", "content": CONSIGNE[cible]},
                                                     {"role": "user", "content": part}]})
                r.raise_for_status()
                sortie.append(re.sub(r"<think>.*?</think>", "", r.json()["choices"][0]["message"].get("content") or "", flags=re.S).strip())
        except Exception as x:  # noqa: BLE001
            await statut(f"Traduction interrompue ({x.__class__.__name__}).")
            return body
        ajout = mise_en_forme(cible, restaurer("\n\n".join(sortie), morceaux))
        message["content"] = re.sub(r"\n*<details>\n<summary>Traduction en .*?</details>", "", message.get("content", ""), flags=re.S) + ajout
        if __event_emitter__:
            await __event_emitter__({"type": "replace", "data": {"content": message["content"]}})
        await statut(f"Traduction en {NOMS[cible]} ajoutée sous la réponse.")
        return body
