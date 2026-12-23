"""
title: Souvenirs utiles
author: Hibou
version: 0.26.0
description: Joint à la question les seuls souvenirs de la personne qui la concernent (recherche par sens, 500 jetons au plus, rien si rien n'est pertinent). « Souviens-toi que … » ajoute un souvenir ; « oublie que … » le retire. Interrupteur et liste : Réglages, Personnalisation, Mémoire.
"""
# 0.26.0 (#74). Open WebUI garde les souvenirs par personne (table memory, page Personnalisation → Mémoire pour les voir et
# les effacer) ; son injection d'origine joint les souvenirs sans seuil. Ici : score cosinus avec le modèle d'embeddings déjà
# servi pour la documentation, seuil, plafond en jetons, et rien quand la personne a coupé la mémoire.
import math
import re
import unicodedata

from pydantic import BaseModel, Field

MOTIF_RETENIR = re.compile(r"^\s*(souviens[- ]toi|rappelle[- ]toi|retiens|note)\s+(que|qu['’])\s*(.+)$", re.I | re.S)
MOTIF_OUBLIER = re.compile(r"^\s*oublie\s+(que|qu['’])\s*(.+)$", re.I | re.S)


def jetons(texte: str) -> int:
    """Estimation sans tokenizer : ~4 caractères par jeton en français, arrondi au-dessus."""
    return max(1, math.ceil(len(texte or "") / 4))


def cosinus(a, b) -> float:
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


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
    return ("Ce que tu sais de la personne (souvenirs qu'elle t'a confiés, à n'utiliser que s'ils aident à répondre) :\n"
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
    return " ".join(unicodedata.normalize("NFKD", (t or "").lower()).encode("ascii", "ignore").decode().split())


def memoire_active(user: dict) -> bool:
    """Interrupteur de la personne (Réglages → Personnalisation → Mémoire) ; absent : coupé."""
    ui = ((user or {}).get("settings") or {}).get("ui") or {}
    return bool(ui.get("memory"))


class Filter:
    class Valves(BaseModel):
        plafond_jetons: int = Field(default=500, description="Jetons de souvenirs joints au plus")
        seuil: float = Field(default=0.45, description="Pertinence minimale (cosinus)")

    def __init__(self):
        self.valves = self.Valves()

    async def inlet(self, body: dict, __user__: dict = None, __request__=None) -> dict:
        msgs = body.get("messages") or []
        if not msgs or msgs[-1].get("role") != "user" or not isinstance(msgs[-1].get("content"), str):
            return body
        try:
            from open_webui.models.memories import Memories
            from open_webui.models.users import Users
            u = Users.get_user_by_id(__user__["id"])
            if not memoire_active(u.model_dump() if u else {}):
                return body
            question = msgs[-1]["content"]
            d = demande(question)
            if d and d[0] == "retenir":
                Memories.insert_new_memory(__user__["id"], d[1])
                msgs[-1]["content"] = question + "\n\n(Souvenir enregistré : confirme-le en une phrase.)"
                return body
            liste = Memories.get_memories_by_user_id(__user__["id"]) or []
            if d and d[0] == "oublier":
                cible = normaliser(d[1])
                for m in liste:
                    if cible and cible in normaliser(m.content):
                        Memories.delete_memory_by_id_and_user_id(m.id, __user__["id"])
                msgs[-1]["content"] = question + "\n\n(Souvenirs correspondants effacés : confirme-le en une phrase.)"
                return body
            if not liste:
                return body
            emb = __request__.app.state.EMBEDDING_FUNCTION
            q = emb(question)
            notes = [(cosinus(q, emb(m.content)), m.content) for m in liste[-200:]]
            b = bloc(choisir(notes, self.valves.seuil, self.valves.plafond_jetons))
            if b:
                body["messages"] = [{"role": "system", "content": b}] + msgs
        except Exception:   # noqa: BLE001 : la mémoire ne doit jamais bloquer une réponse
            return body
        return body


if __name__ == "__main__":
    assert choisir([(0.9, "a" * 400), (0.8, "b" * 1700), (0.7, "c" * 800), (0.3, "d")], 0.45, 500) == ["a" * 400, "c" * 800]
    assert choisir([(0.2, "x")]) == [] and bloc([]) == ""
    assert demande("Souviens-toi que je travaille sur le site de Lyon.") == ("retenir", "je travaille sur le site de Lyon")
    assert demande("oublie que j'aime le Python") == ("oublier", "j'aime le Python") and demande("Quel temps ?") is None
    assert memoire_active({"settings": {"ui": {"memory": True}}}) and not memoire_active({})
    assert abs(cosinus([1, 0], [1, 0]) - 1) < 1e-9 and cosinus([0, 0], [1, 1]) == 0
    print("souvenirs : autotest réussi")
