"""
title: Rechercher dans le code et les tickets (outil de Hibou)
author: Hibou
version: 0.2.0
description: Cherche des mots dans le code des dépôts de l'organisation (branche principale) et dans les tickets de Forgejo, avec des liens directs.
"""
# Le travail est fait par le service hibou-recherche sur forge (git grep sur les dépôts en lecture seule, tickets par l'API) :
# l'outil ne fait que l'appeler et mettre le résultat en forme.
import asyncio, functools, json, urllib.parse, urllib.request

from pydantic import BaseModel, Field


def en_fil(f):
    """Open WebUI 0.14 n’accepte que des méthodes asynchrones. Le travail (appels réseau bloquants) part dans un fil : sinon tout le
    chat attendrait la réponse."""
    @functools.wraps(f)
    async def g(*a, **k):
        return await asyncio.to_thread(f, *a, **k)
    return g


def mettre_en_forme(r: dict) -> str:
    """Résultat du service en Markdown, avec un lien par fichier et par ticket. Fonction pure, testée par autotest."""
    forge, morceaux = r.get("forge", "").rstrip("/"), []
    if not r.get("termes"):
        return "Aucun mot utile à chercher : demande des mots précis (nom de fonction, de service, message d'erreur)."
    morceaux.append(f"Mots cherchés : {', '.join(r['termes'])}.")
    if r.get("code"):
        morceaux.append("Code (branche principale) :")
        for f in r["code"]:
            n0 = f["lignes"][0][0] if f["lignes"] else 1
            lien = f"{forge}/hibou/{f['depot']}/src/branch/{urllib.parse.quote(f['branche'])}/{urllib.parse.quote(f['chemin'])}#L{n0}"
            extraits = " ; ".join(f"l. {n} : `{t.replace('`', ' ')}`" for n, t in f["lignes"])
            morceaux.append(f"- [{f['depot']} · {f['chemin']}]({lien}) — {extraits}")
    elif "erreur_code" not in r:
        morceaux.append("Code : rien trouvé.")
    if r.get("tickets"):
        morceaux.append("Tickets :")
        for t in r["tickets"]:
            morceaux.append(f"- [{t['depot']} #{t['numero']} — {t['titre']}]({t['lien']}) ({'ouvert' if t['etat'] == 'open' else 'fermé'})")
    elif "erreur_tickets" not in r:
        morceaux.append("Tickets : rien trouvé.")
    if "erreur_code" in r or "erreur_tickets" in r:
        morceaux.append("Une partie de la recherche n'a pas répondu ; le reste est ci-dessus.")
    morceaux.append("Cite les fichiers et les tickets avec leur lien ; n'invente rien qui n'est pas dans ces résultats.")
    return "\n".join(morceaux)


class Tools:
    class Valves(BaseModel):
        url: str = Field("http://hibou-recherche:8091", description="Adresse du service de recherche sur forge.")
        cle: str = Field("", description="Clé partagée avec le service (donnée par « hibou mettre-a-jour forge »).")

    def __init__(self):
        self.valves = self.Valves()

    @en_fil
    def rechercher_code_et_tickets(self, termes: str) -> str:
        """
        Cherche dans le code de tous les dépôts de l'organisation (branche principale) et dans les tickets de Forgejo. À utiliser quand la personne demande où se trouve quelque chose dans le code, quel projet fait quoi, si un problème a déjà un ticket, ou pour relier une question à du code ou à un ticket existant.
        :param termes: deux à quatre mots précis à chercher (nom de fonction, de fichier, de service, mot d'un message d'erreur), sans phrase.
        """
        q = urllib.parse.urlencode({"termes": termes})
        r = urllib.request.Request(f"{self.valves.url}/chercher?{q}", headers={"X-Hibou-Cle": self.valves.cle})
        try:
            with urllib.request.urlopen(r, timeout=60) as f:
                return mettre_en_forme(json.loads(f.read()))
        except Exception as x:  # noqa: BLE001
            return f"La recherche dans le code et les tickets ne répond pas ({x.__class__.__name__}) : dis-le à la personne."
