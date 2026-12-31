"""
title: Exporter la réponse
author: Hibou
version: 0.3.2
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
    texte = re.sub(r" ?\[\d+(?:#\d+)?(?:,\s*\d+(?:#\d+)?)*\]", "", texte)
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
        # 0.22.0 : la charte jointe au chat (guide PDF, Word, logo, polices) proposée dans hibou-chartes, pour servir d’office.
        {"id": "charte", "name": "Garder la charte", "icon_url": PICTO.format("C")},
    ]

    async def garder_charte(self, module, body, statut):
        import base64, hashlib, os, requests
        from open_webui.models.tools import Tools
        joints = await module.fichiers_joints(body.get("files"), body.get("chat_id", ""))
        if not joints:
            await statut("Aucune charte jointe à cette conversation (guide PDF, Word ou PowerPoint, logo, polices).")
            return
        ch = module.charte_jointe(joints, "/app/backend/data/cache/hibou-chartes-jointes")
        if not ch:
            await statut("Je n’ai trouvé ni couleur, ni police, ni logo dans les fichiers joints.")
            return
        v = Tools.get_tool_valves_by_id("publier_forgejo")
        v = (await v if inspect.isawaitable(v) else v) or {}
        url, jeton = (v.get("forgejo_url") or "http://forgejo:3000").rstrip("/"), v.get("jeton") or ""
        if not jeton:
            await statut("Charte non rangée : jeton de publication non réglé (hibou configurer).")
            return
        d = module.nom_charte(ch["nom"]) or "charte"
        fichiers = {f"{d}/{n}": b for n, b in joints}   # fichiers d’origine, gardés avec la charte
        for f in os.listdir(ch["dossier"]):
            fichiers[f"{d}/{f}"] = open(os.path.join(ch["dossier"], f), "rb").read()
        api, H, branche = f"{url}/api/v1/repos/hibou/hibou-chartes", {"Authorization": f"token {jeton}"}, f"charte/{d}"
        if requests.get(f"{api}/branches/{branche}", headers=H, timeout=60).status_code == 200:
            await statut(f"Une charte « {ch['nom']} » attend déjà sa relecture dans hibou-chartes (branche {branche}).")
            return
        arbre = requests.get(f"{api}/git/trees/main?recursive=true&per_page=10000", headers=H, timeout=60)
        shas = {e["path"]: e["sha"] for e in (arbre.json().get("tree") or [])} if arbre.ok else {}
        r = requests.post(f"{api}/contents", headers=H, timeout=600, json={
            "branch": "main", "new_branch": branche, "message": f"Charte « {ch['nom']} » (jointe dans le chat)",
            "files": [dict(operation="update", sha=shas[k], path=k, content=base64.b64encode(b).decode()) if k in shas
                      else dict(operation="create", path=k, content=base64.b64encode(b).decode()) for k, b in sorted(fichiers.items())]})
        r.raise_for_status()
        pr = requests.post(f"{api}/pulls", headers=H, timeout=60, json={"base": "main", "head": branche,
             "title": f"Charte graphique « {ch['nom']} »",
             "body": "Jointe dans le chat. Relis `charte.yaml` (couleurs, polices, logo) ; ajoute `defaut: true` pour qu’elle "
                     "s’applique sans qu’on la nomme, puis fusionne : elle sert aux exports sous 5 minutes."}).json()
        await statut(f"Charte proposée dans hibou-chartes : pull request {pr.get('number', '')}, à relire puis fusionner.")

    async def action(self, body: dict, __user__: dict = None, __id__: str = None, __event_emitter__=None) -> dict:
        async def statut(texte, fini=True):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": texte, "done": fini}})

        if __id__ == "charte":
            from open_webui.models.tools import Tools
            outil = Tools.get_tool_by_id("exporter_document")
            outil = await outil if inspect.isawaitable(outil) else outil
            module = types.ModuleType("hibou_exporter_document")
            exec(compile(outil.content, "exporter_document", "exec"), module.__dict__)
            try:
                await self.garder_charte(module, body, statut)
            except Exception as e:   # noqa: BLE001 : dit dans le chat plutôt qu’un échec muet
                await statut(f"Charte non rangée : {type(e).__name__}.")
            return body
        type_fichier = __id__ if __id__ in ("pdf", "docx", "pptx", "xlsx") else "pdf"
        messages = body.get("messages") or []
        message = next((m for m in messages if m.get("id") == body.get("id")), None) \
            or next((m for m in reversed(messages) if m.get("role") == "assistant"), None)
        contenu = nettoyer((message or {}).get("content", ""))
        if not contenu:
            await statut("Rien à exporter dans cette réponse.")
            return body
        await statut(f"Création du fichier {type_fichier.upper()}…", fini=False)
        # Document Hibou : lui seul part dans le fichier, sans « Voici… », l'en-tête ni « Veux-tu… » (N977). Même extraction que « Publier ».
        from open_webui.models.functions import Functions
        publier = Functions.get_function_by_id("bouton_publier")
        publier = await publier if inspect.isawaitable(publier) else publier
        if publier:
            module = types.ModuleType("hibou_bouton_publier")
            exec(compile(publier.content, "bouton_publier", "exec"), module.__dict__)
            contenu = module.extraire_document(contenu) or contenu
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
                                                         __user__=__user__ or {}, __event_emitter__=__event_emitter__,
                                                         __metadata__={"chat_id": body.get("chat_id", "")})
        await statut("Fichier attaché à la réponse." if resultat.startswith("Fichier prêt") else resultat)
        return body
