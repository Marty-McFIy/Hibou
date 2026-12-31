"""
title: Relire la réponse
author: Hibou
version: 0.1.1
description: Bouton sous chaque réponse du chat : le document rédigé est relu avant publication (gabarit, consignes restantes, points à compléter, clarté), avec un avis comme celui du relecteur des pull requests.
"""
# 0.14.0. Deux temps : contrôles sûrs (sections du gabarit lu en direct dans hibou-docs, consignes <!-- -->, « À compléter »,
# en-tête), puis avis du modèle de relecture (réglages de « Documenter un dépôt » : même serveur que le relecteur des PR).
# L'avis est ajouté sous la réponse dans un bloc replié : le bouton « Publier » retire ces blocs avant de publier.
import base64
import inspect
import re
import types

import requests

PICTO = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
         "stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'><path d='M4 5h10M4 10h10M4 15h6'/>"
         "<circle cx='16.5' cy='15.5' r='3.5'/><path d='M19 18l2.5 2.5'/></svg>")
CONSIGNE = (
    "Tu es relecteur de documentation technique. Tu relis un document avant sa publication dans la documentation interne. "
    "Commence par « **Résumé** : » en une ou deux phrases (ce que dit le document, s'il est prêt à publier). Puis, s'il y en a, "
    "une liste de remarques « - **gravité** — section : remarque », gravité parmi bloquant, important ou mineur : bloquant = faux, "
    "dangereux ou inutilisable (commande destructrice sans précaution, étape manquante qui casse la procédure, contradiction) ; "
    "important = flou qui fera se tromper le lecteur, fait non vérifiable présenté comme sûr, vérification ou retour arrière absent ; "
    "mineur = style, ordre, formulation. Ne réécris pas le document, ne répète pas les contrôles déjà faits ci-dessous, "
    "n'invente pas de problème : si le document est bon, dis-le. En français, tutoie la personne, sans titre ni conclusion.")


def nettoyer(texte: str) -> str:
    """Comme bouton_publier : sans blocs repliés (outils, raisonnement, ancien avis) ni renvois aux sources."""
    texte = re.sub(r"<details\b.*?</details>", "", texte or "", flags=re.S)
    texte = re.sub(r"<think>.*?</think>", "", texte, flags=re.S)
    texte = re.sub(r" ?\[\d+(?:#\d+)?(?:,\s*\d+(?:#\d+)?)*\]", "", texte)
    return texte.strip()


def document(texte: str) -> str:
    """Le document de la réponse (depuis l'en-tête YAML « modele: »), sinon toute la réponse. Fonction pure."""
    m = re.search(r"^---\n(?:(?!^---$).)*?^modele:.*?^---$", texte, flags=re.S | re.M)
    return texte[m.start():].strip() if m else texte.strip()


def champ(doc: str, nom: str) -> str:
    e = re.match(r"---\n(.*?)\n---", doc, flags=re.S)
    m = re.search(rf"^{nom}:\s*(.+)$", e.group(1), flags=re.M) if e else None
    return m.group(1).strip().strip("\"'") if m else ""


def sections_gabarit(gabarit: str):
    m = re.search(r"^sections:\s*\[(.*)\]\s*$", gabarit, re.M)
    return [s.strip().strip("\"'") for s in m.group(1).split(",")] if m else re.findall(r"^##\s+(.+)$", gabarit, re.M)


def controles(doc: str, gabarit: str = "") -> list:
    """Remarques sûres, sans modèle : [(gravité, texte)]. Fonction pure, testée par autotest."""
    r = []
    apos = lambda t: t.replace("’", "'").strip().lower()
    if not champ(doc, "modele"):
        r.append(("important", "Pas d'en-tête Hibou (« modele », « titre ») : le bouton « Publier » ne saura pas où ranger le document."))
    elif not champ(doc, "titre"):
        r.append(("important", "En-tête sans « titre »."))
    if gabarit:
        presentes = {apos(t) for t in re.findall(r"^##\s+(.+?)\s*$", doc, re.M)}
        manque = [s for s in sections_gabarit(gabarit) if apos(s) not in presentes]
        if manque:
            r.append(("bloquant", "Sections du gabarit absentes : " + ", ".join(manque) + " (le contrôle de la documentation refusera la publication)."))
    n = len(re.findall(r"<!--", doc))
    if n:
        r.append(("bloquant", f"{n} consigne(s) du gabarit (<!-- … -->) encore dans le texte."))
    a = len(re.findall(r"À compléter", doc))
    if a:
        r.append(("important", f"{a} point(s) « À compléter » : à remplir avant publication, ou à laisser en connaissance de cause."))
    return r


def mise_en_forme(sures: list, avis_modele: str) -> str:
    """Bloc replié ajouté sous la réponse. Fonction pure, testée par autotest."""
    lignes = [f"- **{g}** — {t}" for g, t in sures]
    corps = ("**Contrôles** :\n" + "\n".join(lignes) + "\n\n" if lignes else "**Contrôles** : rien à signaler.\n\n") + (avis_modele or "").strip()
    pire = "bloquant" if any(g == "bloquant" for g, _ in sures) or "**bloquant**" in (avis_modele or "") else \
        "important" if lignes or "**important**" in (avis_modele or "") else "prêt"
    titre = {"bloquant": "Relecture : à corriger avant publication", "important": "Relecture : quelques points à revoir",
             "prêt": "Relecture : prêt à publier"}[pire]
    return f"\n\n<details>\n<summary>{titre}</summary>\n\n{corps}\n</details>"


class Action:
    actions = [{"id": "relire", "name": "Relire", "icon_url": PICTO}]

    async def action(self, body: dict, __user__: dict = None, __id__: str = None, __event_emitter__=None) -> dict:
        async def statut(texte, fini=True):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": texte, "done": fini}})

        messages = body.get("messages") or []
        message = next((m for m in messages if m.get("id") == body.get("id")), None) \
            or next((m for m in reversed(messages) if m.get("role") == "assistant"), None)
        if not message:
            return body
        doc = document(nettoyer(message.get("content", "")))
        if len(doc) < 80:
            await statut("Rien à relire dans cette réponse : demande d'abord un document.")
            return body
        await statut("Relecture du document…", fini=False)
        from open_webui.models.functions import Functions
        from open_webui.models.tools import Tools
        async def att(x):
            return await x if inspect.isawaitable(x) else x
        # Gabarit lu en direct dans hibou-docs (jeton de hibou-redac de l'outil de publication).
        gabarit = ""
        pv = await att(Tools.get_tool_valves_by_id("publier_forgejo")) or {}
        if champ(doc, "modele") and pv.get("jeton"):
            try:
                r = requests.get(f"{pv.get('forgejo_url', '').rstrip('/')}/api/v1/repos/{pv.get('depot', 'hibou/hibou-docs')}"
                                 f"/contents/templates/{champ(doc, 'modele')}.md", headers={"Authorization": f"token {pv['jeton']}"}, timeout=30)
                if r.ok:
                    gabarit = base64.b64decode(r.json().get("content") or "").decode()
            except requests.RequestException:
                pass
        sures = controles(doc, gabarit)
        v = await att(Functions.get_function_valves_by_id("documenter_depot")) or {}
        avis_modele = ""
        if v.get("llm_url"):
            deja = "\n".join(f"- {g} : {t}" for g, t in sures) or "aucun"
            try:
                r = requests.post(f"{v['llm_url'].rstrip('/')}/chat/completions", timeout=600, headers={"Authorization": f"Bearer {v.get('cle', '')}"},
                                  json={"model": v.get("modele", ""), "temperature": 0.2, "max_tokens": 1200,
                                        "chat_template_kwargs": {"enable_thinking": False},
                                        "messages": [{"role": "system", "content": CONSIGNE},
                                                     {"role": "user", "content": f"Contrôles déjà faits :\n{deja}\n\n"
                                                      + (f"Gabarit attendu :\n{gabarit}\n\n" if gabarit else "") + f"Document :\n\n{doc[:30000]}"}]})
                r.raise_for_status()
                avis_modele = re.sub(r"<think>.*?</think>", "", r.json()["choices"][0]["message"].get("content") or "", flags=re.S)
            except Exception as x:  # noqa: BLE001
                avis_modele = f"_Avis du modèle indisponible ({x.__class__.__name__}) : seuls les contrôles ci-dessus ont été faits._"
        else:
            avis_modele = "_Modèle de relecture non réglé (« Documenter un dépôt ») : seuls les contrôles ci-dessus ont été faits._"
        ajout = mise_en_forme(sures, avis_modele)
        # Un ancien avis est remplacé, pas empilé.
        message["content"] = re.sub(r"\n*<details>\n<summary>Relecture : .*?</details>", "", message.get("content", ""), flags=re.S) + ajout
        if __event_emitter__:
            await __event_emitter__({"type": "replace", "data": {"content": message["content"]}})
        await statut("Relecture faite : avis ajouté sous la réponse.")
        return body
