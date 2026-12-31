"""
title: Disponibilité des serveurs
author: Hibou
version: 0.35.1
description: Avant d’envoyer une question, vérifie que le serveur du modèle (doc ou dev) répond, et annonce l’attente quand d’autres demandes passent avant.
"""
# doc et dev peuvent être arrêtés séparément (maintenance, hôte unique). Sans ce filtre, le chat affiche une erreur de connexion
# brute (« Cannot connect to host … ») ou attend sans fin. Vérification courte (/health du serveur, 3 s), sans clé d’API.
# File de priorité : quand le modèle sert déjà quelqu’un, la personne voit combien de demandes passent avant la sienne,
# au lieu d’une attente muette ; le message disparaît dès que la réponse commence.
import datetime
import json
import re

import aiohttp
from pydantic import BaseModel, Field


JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def date_du_jour(maintenant: datetime.datetime) -> str:
    """N906 : le modèle ne connaît pas la date ; ajoutée en fin du dernier message (le début de la conversation reste en cache).
    Fonction pure."""
    m = maintenant
    return f"\n\n(Repère pour toi seul : nous sommes le {JOURS[m.weekday()]} {m.day} {MOIS[m.month - 1]} {m.year}, il est {m.hour} h {m.minute:02d}.)"


def texte_colle(question: str) -> bool:
    """N970 : « Traduis en anglais le texte ci-dessous… » : la demande porte tout ce qu'il faut. La date, ajoutée à la fin, était prise pour la suite du texte, et avec la
    liste des bases le 9B rendait le texte sans le traduire (4 fois sur 4). Fonction pure."""
    return bool(re.match(r"\s*(traduis|corrige|relis|résume|reformule|réécris)\b[^\n]*(ci-dessous|ci-après|texte suivant|:)", question or "", re.I))


assert texte_colle("Traduis en anglais le texte ci-dessous. Garde tout.\n\nX") and texte_colle("Corrige : il son la") and not texte_colle("Résume notre procédure de sauvegarde")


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
    textes = [c] if isinstance(c, str) else [str(x.get("text")) for x in c or [] if isinstance(x, dict)]
    if not ajout or any(ajout in x for x in textes):
        return
    if isinstance(c, list):
        p = next((x for x in c if isinstance(x, dict) and FIN_GABARIT in str(x.get("text"))), None)
        if p:
            p["text"] = avant_gabarit(p["text"], ajout)
        else:
            c.append({"type": "text", "text": ajout})
    elif isinstance(c, str):
        dernier["content"] = avant_gabarit(c, ajout) if FIN_GABARIT in c else c + ajout


FIN_GABARIT = "\n\n---\nÀ faire maintenant : "   # début de la consigne ferme de gabarit_auto (N900), qui doit rester la dernière ligne


def avant_gabarit(texte: str, ajout: str) -> str:
    """Ajout placé juste avant la consigne ferme du gabarit. Fonction pure."""
    i = texte.rindex(FIN_GABARIT)
    return texte[:i] + ajout + texte[i:]


SEUIL_DOSSIER = 0.35   # N907 : pertinence minimale d'un passage du dossier (recherche et reclassement déjà en place)


def passages_dossier(morceaux: list, seuil: float = SEUIL_DOSSIER, nombre: int = 4) -> str:
    """N907 : passages du dossier assez proches de la question, ajoutés au message ; vide sinon. Le modèle n'a plus à penser à
    appeler un outil (lecture automatique). Fonction pure."""
    bons = [m for m in morceaux if isinstance(m, dict) and m.get("content") and float(m.get("distance") or 0) >= seuil][:nombre]
    if not bons:
        return ""
    return ("\n\n(Passages des documents du dossier de cette conversation, lus par Hibou. Sers-t'en si la question les concerne et "
            "cite le document ; sinon, ignore-les sans en parler.)\n" + "\n".join(f"[{m.get('source') or 'document'}] {' '.join(str(m['content']).split())[:1500]}" for m in bons))


async def lire_dossier(question: str, entrees: list, request, user: dict) -> str:
    """Recherche de Open WebUI dans les seuls documents du dossier, avec les droits de la personne qui écrit."""
    if not (question and entrees and request and user):
        return ""
    try:
        from open_webui.tools.builtin import query_knowledge_files
        r = json.loads(await query_knowledge_files(question, count=8, __request__=request, __user__=user, __model_knowledge__=entrees))
    except Exception:  # noqa: BLE001  recherche indisponible : la question part sans passages
        return ""
    r = r if isinstance(r, list) else []
    ajout = passages_dossier(r)
    # Chiffres seulement : ni question, ni passage, ni nom de document.
    print("Hibou N907 : pertinences", sorted((round(float(m.get("distance") or 0), 3) for m in r if isinstance(m, dict)), reverse=True)[:8],
          "ajoutés", ajout.count("\n["), "caractères", len(ajout), flush=True)
    return ajout


def question_posee(body: dict) -> str:
    """Texte du dernier message de la personne. Fonction pure."""
    for m in reversed(body.get("messages") or []):
        if m.get("role") == "user":
            c = m.get("content")
            return c if isinstance(c, str) else " ".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
    return ""


class Filter:
    class Valves(BaseModel):
        serveurs: str = Field("{}", description="Préfixe du modèle → (nom, adresse) du serveur, en JSON (écrit par « hibou mettre-a-jour »).")

    def __init__(self):
        self.valves = self.Valves()
        self.annonces = {}   # réponse → message d’attente affiché au-dessus (N919 : redit après la recherche dans les connaissances)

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
            if __metadata__ is not None and texte_colle(question_posee(body)) and not body.get("files") and not __metadata__.get("files"):
                __metadata__["hibou_texte"] = True   # ni date (plus bas), ni liste des bases (retouche_partage_owui)
            dossier = await lire_dossier(question_posee(body), (__metadata__ or {}).get("folder_knowledge"), __request__, __user__)
            __request__.state.hibou_date = date_du_jour(heure_locale((__user__ or {}).get("timezone") or "")) + dossier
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
                devant, charge = 0, True
                try:
                    async with session.get(f"{url}/hibou/file", params={"modele": modele[len(prefixe):],
                                                                       "courriel": (__user__ or {}).get("email", "")}) as r:
                        j = await r.json(content_type=None)
                        devant, charge = int(j.get("devant", 0)), bool(j.get("charge", True))
                except Exception:  # noqa: BLE001 — serveur plus ancien : pas d’annonce
                    pass
        except Exception:  # noqa: BLE001
            raise Exception(f"Le serveur {nom} ne répond pas (arrêté, en maintenance ou en redémarrage). "
                            f"Réessaie dans quelques minutes ; si cela dure, préviens l’administrateur de Hibou.")
        if not charge and __event_emitter__:   # N917 : premier appel après un démarrage, lecture du modèle sur le disque
            texte = f"Le modèle se charge sur le serveur {nom} (une à trois minutes après un redémarrage). Ta réponse suit."
            await __event_emitter__({"type": "status", "data": {"description": texte, "done": False}})
            self.annonces[(__metadata__ or {}).get("message_id")] = texte
        elif devant and __event_emitter__:
            texte = "1 demande passe avant la tienne" if devant == 1 else f"{devant} demandes passent avant la tienne"
            texte = f"Serveur {nom} occupé : {texte}. Ta réponse suit."
            await __event_emitter__({"type": "status", "data": {"description": texte, "done": False}})
            self.annonces[(__metadata__ or {}).get("message_id")] = texte
        return body

    async def request(self, body: dict, __request__=None, __metadata__: dict = None, __event_emitter__=None) -> dict:
        if (__metadata__ or {}).get("hibou_document"):   # N780 : documents.py attend une réponse au format strict (noms à classer, zones numérotées)
            return body
        # N919 : Open WebUI masque l’état affiché après la recherche dans les connaissances du modèle (état « caché ») ;
        # « request » passe après elle : le message d’attente est redit ici.
        texte = self.annonces.get((__metadata__ or {}).get("message_id"))
        if texte and __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": texte, "done": False}})
        # N204 : après tous les « inlet ». Avant, la date entrait dans la question lue par les autres filtres (souvenir retenu, « Oublie que … »).
        if not (__metadata__ or {}).get("hibou_texte") or (__metadata__ or {}).get("hibou_reprise"):   # texte collé ou page à changer (N970, N971) : la date y serait recopiée
            dater(body, getattr(__request__.state, "hibou_date", ""))
        return body

    async def stream(self, event: dict, __metadata__: dict = None, __event_emitter__=None) -> dict:
        mid = (__metadata__ or {}).get("message_id")
        if mid in self.annonces and __event_emitter__:
            self.annonces.pop(mid, None)
            await __event_emitter__({"type": "status", "data": {"description": "", "done": True, "hidden": True}})
        return event


assert date_du_jour(datetime.datetime(2026, 12, 27, 9, 5)).endswith("nous sommes le dimanche 27 décembre 2026, il est 9 h 05.)")
for _c in ("Bonjour", [{"type": "text", "text": "Bonjour"}], "Bonjour" + FIN_GABARIT, [{"type": "text", "text": "Bonjour" + FIN_GABARIT}]):
    _b = {"messages": [{"role": "user", "content": _c}, {"role": "assistant", "content": ""}]}
    dater(_b, "\n\n(date)"); dater(_b, "\n\n(date)")
    assert str(_b["messages"][0]["content"]).count("(date)") == 1
for _m, _n in (({}, 1), ({"hibou_document": {"action": "anonymiser"}}, 0)):   # N780
    _b, _r = {"messages": [{"role": "user", "content": "Bonjour"}]}, type("R", (), {"state": type("S", (), {"hibou_date": "(date)"})})
    try:
        Filter().request(_b, _r, _m).send(None)
    except StopIteration:
        pass
    assert _b["messages"][0]["content"].count("(date)") == _n, _m
