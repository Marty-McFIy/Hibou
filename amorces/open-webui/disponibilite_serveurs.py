"""
title: Disponibilité des serveurs
author: Hibou
version: 0.2.0
description: Avant d’envoyer une question, vérifie que le serveur du modèle (doc ou dev) répond, et annonce l’attente quand d’autres demandes passent avant.
"""
# doc et dev peuvent être arrêtés séparément (maintenance, hôte unique). Sans ce filtre, le chat affiche une erreur de connexion
# brute (« Cannot connect to host … ») ou attend sans fin. Vérification courte (/health du serveur, 3 s), sans clé d’API.
# File de priorité : quand le modèle sert déjà quelqu’un, la personne voit combien de demandes passent avant la sienne,
# au lieu d’une attente muette ; le message disparaît dès que la réponse commence.
import json

import aiohttp
from pydantic import BaseModel, Field


class Filter:
    class Valves(BaseModel):
        serveurs: str = Field("{}", description="Préfixe du modèle → (nom, adresse) du serveur, en JSON (écrit par « hibou mettre-a-jour »).")

    def __init__(self):
        self.valves = self.Valves()
        self.annonces = set()   # réponses au-dessus desquelles un message d’attente est affiché

    def serveur(self, modele: str):
        serveurs = json.loads(self.valves.serveurs or "{}")
        # Le préfixe le plus long qui convient (« dev. » avant le préfixe vide de doc).
        for prefixe in sorted(serveurs, key=len, reverse=True):
            if modele.startswith(prefixe):
                return prefixe, serveurs[prefixe]
        return None

    async def inlet(self, body: dict, __model__: dict = None, __user__: dict = None, __metadata__: dict = None,
                    __event_emitter__=None) -> dict:
        modele = ((__model__ or {}).get("info") or {}).get("base_model_id") or (__model__ or {}).get("id") or body.get("model") or ""
        s = self.serveur(modele)
        if not s:
            return body
        prefixe, (nom, url) = s
        url = url.rstrip("/")
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3)) as session:
                async with session.get(f"{url}/health") as r:
                    if r.status >= 500:
                        raise OSError(r.status)
                devant = 0
                try:
                    async with session.get(f"{url}/hibou/file", params={"modele": modele[len(prefixe):],
                                                                       "courriel": (__user__ or {}).get("email", "")}) as r:
                        devant = int((await r.json(content_type=None)).get("devant", 0))
                except Exception:  # noqa: BLE001 — serveur plus ancien : pas d’annonce
                    pass
        except Exception:  # noqa: BLE001
            raise Exception(f"Le serveur {nom} ne répond pas (arrêté, en maintenance ou en redémarrage). "
                            f"Réessaie dans quelques minutes ; si cela dure, préviens l’administrateur de Hibou.")
        if devant and __event_emitter__:
            texte = "1 demande passe avant la tienne" if devant == 1 else f"{devant} demandes passent avant la tienne"
            await __event_emitter__({"type": "status", "data": {"description": f"Serveur {nom} occupé : {texte}. Ta réponse suit.", "done": False}})
            self.annonces.add((__metadata__ or {}).get("message_id"))
        return body

    async def stream(self, event: dict, __metadata__: dict = None, __event_emitter__=None) -> dict:
        mid = (__metadata__ or {}).get("message_id")
        if mid in self.annonces and __event_emitter__:
            self.annonces.discard(mid)
            await __event_emitter__({"type": "status", "data": {"description": "", "done": True, "hidden": True}})
        return event
