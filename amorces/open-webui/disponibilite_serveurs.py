"""
title: Disponibilité des serveurs
author: Hibou
version: 0.1.0
description: Avant d’envoyer une question, vérifie que le serveur du modèle (doc ou dev) répond ; sinon, un message clair au lieu d’une erreur technique.
"""
# doc et dev peuvent être arrêtés séparément (maintenance, hôte unique). Sans ce filtre, le chat affiche une erreur de connexion
# brute (« Cannot connect to host … ») ou attend sans fin. Vérification courte (/health du serveur, 3 s), sans clé d’API.
import json

import aiohttp
from pydantic import BaseModel, Field


class Filter:
    class Valves(BaseModel):
        serveurs: str = Field("{}", description="Préfixe du modèle → (nom, adresse) du serveur, en JSON (écrit par « hibou mettre-a-jour »).")

    def __init__(self):
        self.valves = self.Valves()

    def serveur(self, modele: str):
        serveurs = json.loads(self.valves.serveurs or "{}")
        # Le préfixe le plus long qui convient (« dev. » avant le préfixe vide de doc).
        for prefixe in sorted(serveurs, key=len, reverse=True):
            if modele.startswith(prefixe):
                return serveurs[prefixe]
        return None

    async def inlet(self, body: dict, __model__: dict = None) -> dict:
        modele = ((__model__ or {}).get("info") or {}).get("base_model_id") or (__model__ or {}).get("id") or body.get("model") or ""
        s = self.serveur(modele)
        if not s:
            return body
        nom, url = s
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3)) as session:
                async with session.get(f"{url.rstrip('/')}/health") as r:
                    if r.status < 500:
                        return body
        except Exception:  # noqa: BLE001
            pass
        raise Exception(f"Le serveur {nom} ne répond pas (arrêté, en maintenance ou en redémarrage). "
                        f"Réessaie dans quelques minutes ; si cela dure, préviens l’administrateur de Hibou.")
