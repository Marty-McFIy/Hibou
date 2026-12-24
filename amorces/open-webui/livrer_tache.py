"""
title: Livraison des tâches planifiées
author: Hibou
version: 0.1.0
description: Envoie le résultat d’une automatisation du chat en notification ou en ticket, selon la fin de son nom.
"""
# Les automatisations d’Open WebUI (demande à heure fixe) rangent leur réponse dans une conversation. Cette fonction d’événement la
# livre ailleurs quand le nom de l’automatisation le demande :
#   « Tickets en retard [notification] »        → ntfy, sujet des administrateurs
#   « Bilan du lundi [ticket hibou/suivi] »     → ticket dans ce dépôt
# Sans crochets, rien ne part. Une automatisation à livrer qui échoue le dit toujours par notification.
import re

import aiohttp
from pydantic import BaseModel, Field

ENVOI = re.compile(r"\[\s*(?:(notification)|ticket\s+([A-Za-z0-9][\w.-]{0,39}/[A-Za-z0-9][\w.-]{0,99}))\s*\]\s*$", re.I)


def destination(nom: str):
    """→ None, ("notification", None) ou ("ticket", "proprietaire/depot"). Fonction pure."""
    m = ENVOI.search(nom or "")
    return None if not m else ("notification", None) if m[1] else ("ticket", m[2])


def couper(texte: str, octets: int) -> str:
    """ntfy transforme en pièce jointe un message de plus de 4096 octets : coupé avant, au caractère près. Fonction pure."""
    b = texte.encode()
    return texte if len(b) <= octets else b[:octets].decode(errors="ignore").rstrip() + "…"


class Event:
    class Valves(BaseModel):
        ntfy_url: str = Field("", description="Serveur ntfy vu du chat (vide : pas de notifications).")
        sujet: str = Field("hibou", description="Sujet ntfy des administrateurs.")
        forgejo_url: str = Field("", description="Forgejo vu du chat.")
        jeton: str = Field("", description="Jeton de hibou-redac limité aux tickets.")
        chat_url: str = Field("", description="Adresse du chat pour les personnes.")

    def __init__(self):
        self.valves = self.Valves()

    async def envoyer(self, url: str, corps: dict, entetes: dict = None):
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as s:
            async with s.post(url, json=corps, headers=entetes or {}) as r:
                if r.status >= 300:
                    raise RuntimeError(f"code {r.status}")

    async def notifier(self, titre: str, texte: str, lien: str):
        if not self.valves.ntfy_url:
            raise RuntimeError("aucun serveur de notifications")
        await self.envoyer(self.valves.ntfy_url, {"topic": self.valves.sujet, "title": titre, "message": couper(texte, 3500),
                                                  "tags": ["owl"], **({"click": lien} if lien else {})})

    async def event(self, event: dict):
        if event.get("event") not in ("automation.run_completed", "automation.run_failed"):
            return
        d = event.get("data") or {}
        vers = destination(d.get("name"))
        if not vers:
            return
        titre = "Hibou · " + ENVOI.sub("", d["name"]).strip()
        lien = f"{self.valves.chat_url}/c/{d['chat_id']}" if d.get("chat_id") and self.valves.chat_url else ""
        if event["event"] == "automation.run_failed":
            await self.notifier(titre, f"La tâche a échoué : {d.get('error') or 'raison inconnue'}", lien)
            return
        from open_webui.models.chats import Chats

        chat = await Chats.get_chat_by_id(d.get("chat_id"))
        h = ((chat.chat if chat else None) or {}).get("history") or {}
        texte = ((h.get("messages") or {}).get(h.get("currentId")) or {}).get("content") or ""
        texte = re.sub(r"<details\b.*?</details>", "", texte, flags=re.S).strip()   # réflexion et appels d’outils
        if not texte:
            await self.notifier(titre, "La tâche a tourné, mais sa réponse est vide.", lien)
        elif vers[0] == "notification":
            await self.notifier(titre, texte, lien)
        else:
            try:
                await self.envoyer(f"{self.valves.forgejo_url.rstrip('/')}/api/v1/repos/{vers[1]}/issues", {"title": titre, "body": texte},
                                   {"Authorization": f"token {self.valves.jeton}"})
            except Exception as e:
                await self.notifier(titre, f"Ticket non créé dans {vers[1]} ({e}). Vérifie que le dépôt existe et que ses tickets sont ouverts. "
                                           "La réponse est dans le chat.", lien)
