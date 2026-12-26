"""
title: Souvenirs utiles
author: Hibou
version: 0.2.3
description: Joint à la question les seuls souvenirs de la personne qui la concernent (recherche par sens, 500 jetons au plus, rien si rien n'est pertinent). « Souviens-toi que … » ajoute un souvenir ; « oublie que … » le retire. Interrupteur et liste : Réglages, Personnalisation, Mémoire.
"""
# #74. Open WebUI garde les souvenirs par personne (page Personnalisation → Mémoire pour les voir et les effacer) ; son injection
# d'origine joint tous les souvenirs « user » sans seuil : coupée au déploiement, comme la relecture automatique des conversations et
# les outils de mémoire du modèle. Ici : recherche par sens dans l'index de la mémoire, seuil, plafond en jetons.
# Les souvenirs sont cherchés à l'arrivée de la question (inlet) et joints au dernier moment, à ce que reçoit le modèle seulement
# (request) : après la recherche dans les documents, et sans toucher au début de la conversation, que le serveur garde en cache.
# Rien dans une conversation partagée (N752) ni pour une tâche planifiée, dont la réponse peut partir en ticket.
import logging
import math
import re
import unicodedata

from pydantic import BaseModel, Field

log = logging.getLogger(__name__)
MOTIF_RETENIR = re.compile(r"^\s*(souviens[- ]toi|rappelle[- ]toi|retiens)\s+(que|qu['’])\s*(.+)$", re.I | re.S)
MOTIF_OUBLIER = re.compile(r"^\s*oublie\s+(que|qu['’])\s*(.+)$", re.I | re.S)


def jetons(texte: str) -> int:
    """Estimation sans tokenizer : ~4 caractères par jeton en français, arrondi au-dessus."""
    return max(1, math.ceil(len(texte or "") / 4))


def choisir(notes, seuil: float = 0.45, plafond: int = 500):
    """notes : [(score, texte)] → souvenirs retenus, du plus pertinent au moins pertinent, sous le seuil exclus, total sous le
    plafond de jetons (un souvenir qui dépasse seul est sauté, pas coupé). Fonction pure."""
    out, total = [], 0
    for s, t in sorted(notes, key=lambda x: -x[0]):
        if s < seuil:
            break
        n = jetons(t)
        if total + n > plafond:
            continue
        out.append(t)
        total += n
    return out


def bloc(souvenirs) -> str:
    if not souvenirs:
        return ""
    return ("Ce que tu sais de la personne (souvenirs qu'elle t'a confiés, à n'utiliser que s'ils aident à répondre, sans les réciter) :\n"
            + "\n".join(f"- {s}" for s in souvenirs))


def demande(texte: str):
    """→ ("retenir", fait) | ("oublier", fait) | None. Fonction pure."""
    m = MOTIF_RETENIR.match(texte or "")
    if m:
        return "retenir", m.group(3).strip().rstrip(".")[:500]
    m = MOTIF_OUBLIER.match(texte or "")
    if m:
        return "oublier", m.group(2).strip().rstrip(".")[:500]
    return None


def normaliser(t: str) -> str:
    t = (t or "").lower().replace("’", "'").replace("œ", "oe")   # apostrophe des téléphones, gardée comme la droite
    return " ".join(unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().split())


def memoire_active(body: dict | None) -> bool:
    """Interrupteur de la personne (Réglages → Personnalisation → Mémoire), envoyé par le chat avec chaque question. Absent : coupé."""
    return bool(((body or {}).get("features") or {}).get("memory"))


RE_JOINTS = re.compile(r"\A\s*<attached_files>.*?</attached_files>\s*", flags=re.S)   # N778 : Open WebUI 0.14 met la liste des fichiers joints avant la question
# N922 : les filtres passés avant ajoutent leur consigne à la question ; gardée, elle fausserait la comparaison et entrerait dans le souvenir.
RE_AJOUTS = re.compile(r"\n\n---\n[^\n]*\(jointe? automatiquement.*\Z", flags=re.S)


def texte(message: dict) -> str:
    c = message.get("content")
    if isinstance(c, list):   # question avec image
        c = " ".join(p.get("text") or "" for p in c if isinstance(p, dict) and p.get("type") == "text")
    return RE_JOINTS.sub("", c) if isinstance(c, str) else ""


def joindre(messages: list, ajout: str) -> list:
    """Ajout à la fin de la dernière question, sur une copie, une seule fois (la suite d'un appel d'outil repasse ici). Fonction pure."""
    i = next((i for i in range(len(messages) - 1, -1, -1) if messages[i].get("role") == "user"), None)
    if not ajout or i is None or any(ajout in texte(m) for m in messages):
        return messages
    c = messages[i].get("content")
    c = c + [{"type": "text", "text": ajout}] if isinstance(c, list) else f"{c or ''}\n\n{ajout}"
    return [*messages[:i], {**messages[i], "content": c}, *messages[i + 1:]]


def scores(resultat):
    """Résultat de recherche d'Open WebUI → [(cosinus, texte)]. Chroma rend (1 + cos) / 2 : ramené au cosinus. Fonction pure."""
    docs = (getattr(resultat, "documents", None) or [[]])[0] or []
    dist = (getattr(resultat, "distances", None) or [[]])[0] or []
    return [(2 * float(d) - 1, str(t)) for t, d in zip(docs, dist) if t]


class Filter:
    class Valves(BaseModel):
        plafond_jetons: int = Field(default=500, description="Jetons de souvenirs joints au plus")
        seuil: float = Field(default=0.45, description="Pertinence minimale (cosinus)")

    def __init__(self):
        self.valves = self.Valves()

    async def inlet(self, body: dict, __user__: dict = None, __request__=None, __metadata__: dict = None) -> dict:
        try:
            __request__.state.hibou_souvenirs = await self.chercher(body, __user__, __request__, __metadata__ or {})
        except Exception:   # noqa: BLE001 : la mémoire ne doit jamais bloquer une réponse
            log.exception("Souvenirs : recherche impossible, réponse sans souvenir")
            if demande(texte(((body or {}).get("messages") or [{}])[-1])):   # sans cela, le modèle confirme un souvenir perdu
                __request__.state.hibou_souvenirs = "(La mémoire n'a pas répondu : rien n'a été retenu ni oublié. Dis-le en une phrase.)"
        return body

    async def request(self, body: dict, __request__=None) -> dict:
        body["messages"] = joindre(body.get("messages") or [], getattr(__request__.state, "hibou_souvenirs", ""))
        return body

    async def chercher(self, body, user, requete, metadata) -> str:
        """Texte à joindre à la question, vide le plus souvent."""
        msgs = body.get("messages") or []
        if metadata.get("automation_id") or not msgs or msgs[-1].get("role") != "user":
            return ""
        question = RE_AJOUTS.sub("", texte(msgs[-1]))
        d = demande(question)
        if not memoire_active(body):
            return ("(La mémoire de la personne est coupée : rien n'a été retenu ni oublié. Dis-le, et renvoie vers Réglages, "
                    "Personnalisation, Mémoire.)") if d else ""
        # Les routes de la mémoire vérifient la permission et tiennent l'index à jour.
        from open_webui.models.memories import Memories
        from open_webui.models.users import Users
        from open_webui.routers.memories import AddMemoryForm, QueryMemoryForm, add_memory, delete_memory_by_id, query_memory
        # Ajoutés par dossiers_partage.py (N752) et retouche_partage_owui (N195) ; absents : pas de souvenirs.
        from open_webui.utils.access_control import dossier_partage
        from open_webui.utils.middleware import conversation_partagee
        if await conversation_partagee(metadata.get("chat_id")) or await dossier_partage(metadata):
            return "(Dans une conversation partagée, tu ne retiens et n'oublies rien : dis-le en une phrase.)" if d else ""
        u = await Users.get_user_by_id(user["id"])
        if d and d[0] == "retenir":
            await add_memory(requete, AddMemoryForm(content=d[1], type="context"), u)
            return "(Souvenir enregistré : confirme-le en une phrase.)"
        miens = await Memories.get_chat_memories(u.id, None)   # ceux du compte, pas ceux d'un dossier
        if d:
            cible = normaliser(d[1])
            vises = [m for m in miens if len(cible) > 3 and cible in normaliser(m.content)]
            for m in vises:
                await delete_memory_by_id(m.id, requete, u)
            return ("(Souvenirs correspondants effacés : confirme-le en une phrase.)" if vises
                    else "(Aucun souvenir ne contient ces mots : dis-le, et renvoie vers Réglages, Personnalisation, Mémoire.)")
        if not miens:
            return ""
        r = await query_memory(requete, QueryMemoryForm(content=question, k=12), u)
        return bloc(choisir(scores(r), self.valves.seuil, self.valves.plafond_jetons))


if __name__ == "__main__":
    assert demande(texte({"content": "<attached_files>\n<file name=\"a.docx\"/>\n</attached_files>\n\nSouviens-toi que je suis en 2x8"}))   # N778
    # N922 : le résultat de la recherche dans la forge, joint avant ce filtre, reste hors de la question comparée et du souvenir.
    c = "Quel est le code ?\n\n---\nConsigne de Hibou (jointe automatiquement) : voici le résultat\n\nTickets : rien."
    assert RE_AJOUTS.sub("", c) == "Quel est le code ?" and RE_AJOUTS.sub("", "a\n\n---\nb") == "a\n\n---\nb"
    k = joindre([{"role": "user", "content": c}], "N")
    assert joindre(k, "N") == k   # une seule fois, même après une consigne
    assert choisir([(0.9, "a" * 400), (0.8, "b" * 1700), (0.7, "c" * 800), (0.3, "d")], 0.45, 500) == ["a" * 400, "c" * 800]
    assert choisir([(0.2, "x")]) == [] and bloc([]) == ""
    assert demande("Souviens-toi que je travaille sur le site de Lyon.") == ("retenir", "je travaille sur le site de Lyon")
    assert demande("oublie que j'aime le Python") == ("oublier", "j'aime le Python") and demande("Quel temps ?") is None
    assert demande("Note que le serveur est tombé, que faire ?") is None   # une question, pas un souvenir à garder
    assert normaliser("j’aime le Cœur") == normaliser("J'aime le coeur") == "j'aime le coeur"
    assert memoire_active({"features": {"memory": True}}) and not memoire_active({"features": {}}) and not memoire_active({})
    q = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}, {"role": "user", "content": "c"}, {"role": "tool", "content": "d"}]
    j = joindre(q, "N")
    assert j[2]["content"] == "c\n\nN" and q[2]["content"] == "c" and joindre(j, "N") == j and joindre(q, "") == q and joindre([], "N") == []
    assert joindre([{"role": "user", "content": [{"type": "text", "text": "c"}]}], "N")[0]["content"][-1]["text"] == "N"

    class R:
        documents, distances = [["a", "b", ""]], [[0.9, 0.6, 0.99]]
    assert [round(x, 2) for x, _ in scores(R())] == [0.8, 0.2] and scores(object()) == []
    print("souvenirs : autotest réussi")
