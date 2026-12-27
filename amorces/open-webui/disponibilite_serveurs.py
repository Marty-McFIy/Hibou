"""
title: Disponibilité des serveurs
author: Hibou
version: 0.2.1
description: Avant d’envoyer une question, vérifie que le serveur du modèle (doc ou dev) répond, et annonce l’attente quand d’autres demandes passent avant.
"""
# doc et dev peuvent être arrêtés séparément (maintenance, hôte unique). Sans ce filtre, le chat affiche une erreur de connexion
# brute (« Cannot connect to host … ») ou attend sans fin. Vérification courte (/health du serveur, 3 s), sans clé d’API.
# File de priorité : quand le modèle sert déjà quelqu’un, la personne voit combien de demandes passent avant la sienne,
# au lieu d’une attente muette ; le message disparaît dès que la réponse commence.
import datetime
import json

import aiohttp
from pydantic import BaseModel, Field


JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def date_du_jour(maintenant: datetime.datetime) -> str:
    """N906 : le modèle ne connaît pas la date ; ajoutée en fin du dernier message (le début de la conversation reste en cache).
    Fonction pure."""
    m = maintenant
    return f"\n\n(Repère pour toi seul : nous sommes le {JOURS[m.weekday()]} {m.day} {MOIS[m.month - 1]} {m.year}, il est {m.hour} h {m.minute:02d}.)"


def heure_locale(fuseau: str) -> datetime.datetime:
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo(fuseau or "Europe/Paris"))
    except Exception:  # noqa: BLE001  fuseau inconnu : celui de Paris, puis l'heure du serveur
        try:
            from zoneinfo import ZoneInfo
            return datetime.datetime.now(ZoneInfo("Europe/Paris"))
        except Exception:  # noqa: BLE001
            return datetime.datetime.now()


def dater(body: dict, ajout: str) -> None:
    """Une seule fois : la suite d’un appel d’outil repasse ici."""
    dernier = next((m for m in reversed(body.get("messages") or []) if m.get("role") == "user"), None)
    c = (dernier or {}).get("content")
    if not ajout or ajout in str(c) or {"type": "text", "text": ajout} in (c if isinstance(c, list) else []):
        return
    if isinstance(c, list):
        c.append({"type": "text", "text": ajout})
    elif isinstance(c, str):
        dernier["content"] = c + ajout


def consigne_dossier(noms: list) -> str:
    """N907 : en mode d'outils natif, les documents d'un dossier ne sont qu'un outil que le modèle choisit d'appeler ; il ne
    l'appelait jamais. Fonction pure."""
    return ("\n\n(Consigne de Hibou : cette conversation est dans un dossier qui contient " + ", ".join(f"« {n} »" for n in noms)
            + ". Si la question peut porter sur ces documents, appelle tout de suite l'outil query_knowledge_files, sans l'annoncer, "
              "puis réponds en citant le document. Sinon, réponds normalement, sans chercher et sans parler du dossier.)")


async def noms_du_dossier(entrees: list) -> list:
    """Noms des documents et bases du dossier que la personne peut lire (liste déjà filtrée par Open WebUI et Hibou)."""
    noms = []
    for e in entrees or []:
        if not isinstance(e, dict):
            continue
        n = e.get("name")
        try:
            if not n and e.get("type") == "collection":
                from open_webui.models.knowledge import Knowledges
                k = Knowledges.get_knowledge_by_id(e["id"])
                k = await k if hasattr(k, "__await__") else k
                n = getattr(k, "name", None)
            elif not n and e.get("type") == "file":
                from open_webui.models.files import Files
                f = Files.get_file_by_id(e["id"])
                f = await f if hasattr(f, "__await__") else f
                n = getattr(f, "filename", None)
        except Exception:  # noqa: BLE001  nom illisible : le document est compté sans nom
            n = None
        noms.append(n or "un document")
    return list(dict.fromkeys(noms))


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
                    __event_emitter__=None, __request__=None) -> dict:
        if __request__ and not (__metadata__ or {}).get("task"):   # titres, suggestions, étiquettes : pas besoin de la date
            noms = await noms_du_dossier((__metadata__ or {}).get("folder_knowledge"))
            __request__.state.hibou_date = date_du_jour(heure_locale((__user__ or {}).get("timezone") or "")) + (consigne_dossier(noms) if noms else "")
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

    async def request(self, body: dict, __request__=None) -> dict:
        # N204 : après tous les « inlet ». Avant, la date entrait dans la question lue par les autres filtres (souvenir retenu, « Oublie que … »).
        dater(body, getattr(__request__.state, "hibou_date", ""))
        return body

    async def stream(self, event: dict, __metadata__: dict = None, __event_emitter__=None) -> dict:
        mid = (__metadata__ or {}).get("message_id")
        if mid in self.annonces and __event_emitter__:
            self.annonces.discard(mid)
            await __event_emitter__({"type": "status", "data": {"description": "", "done": True, "hidden": True}})
        return event


assert date_du_jour(datetime.datetime(2026, 12, 27, 9, 5)).endswith("nous sommes le dimanche 27 décembre 2026, il est 9 h 05.)")
for _c in ("Bonjour", [{"type": "text", "text": "Bonjour"}]):
    _b = {"messages": [{"role": "user", "content": _c}, {"role": "assistant", "content": ""}]}
    dater(_b, "\n\n(date)"); dater(_b, "\n\n(date)")
    assert str(_b["messages"][0]["content"]).count("(date)") == 1
