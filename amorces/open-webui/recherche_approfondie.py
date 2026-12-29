"""
title: Recherche approfondie
author: Hibou
version: 0.2.1
description: Bouton sous la question : recherche en plusieurs étapes dans la documentation, le dépôt materiel et la forge (code et tickets), puis rapport sourcé, exportable avec les boutons d'export.
"""
# #75. Étapes : 1) le modèle découpe la question en 2 à 4 sous-questions ; 2) chacune est cherchée dans les bases de
# connaissances de la personne (documentation, Hibou · Matériel) et dans la forge (outil « rechercher_code », droits de la
# personne) ; 3) le modèle rédige un rapport qui ne cite que les extraits trouvés, numérotés [n] ; 4) liste des sources.
# Rien ne sort du site : mêmes modèles, mêmes bases, mêmes droits que le chat.
import itertools
import logging
import re

log = logging.getLogger(__name__)
PICTO = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
         "stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'><circle cx='10.5' cy='10.5' r='6.5'/><path d='M20 20l-4.8-4.8'/>"
         "<path d='M8 10.5h5M10.5 8v5'/></svg>")
MAX_SOUS = 4
MAX_EXTRAITS = 12


def sous_questions(texte: str, question: str):
    """Sortie du modèle (une sous-question par ligne, numérotée ou à puces) → 1 à 4 sous-questions, sans doublon ; la question
    elle-même si rien n'est lisible. Fonction pure."""
    vus, out = set(), []
    lignes = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", l).strip().strip("*").strip()
              for l in re.sub(r"<think>.*?</think>", "", texte or "", flags=re.S).splitlines()]
    if any(l.endswith("?") for l in lignes):   # « Voici les sous-questions : » n'en est pas une
        lignes = [l for l in lignes if l.endswith("?")]
    for l in lignes:
        if len(l) < 8 or not l.endswith("?") and len(l) > 200:
            continue
        k = l.lower()
        if k not in vus:
            vus.add(k); out.append(l[:200])
        if len(out) == MAX_SOUS:
            break
    return out or [question[:200]]


def alterner(par_question):
    """[[extraits de la question 1], [de la 2]…] → un extrait de chacune à tour de rôle : le plafond de numeroter ne prive aucune
    sous-question. Fonction pure."""
    return [e for tour in itertools.zip_longest(*par_question) for e in tour if e]


def numeroter(extraits):
    """[(source, texte)] → [(n, source, texte)] : doublons de texte retirés, même source = même numéro, 12 extraits au plus.
    Fonction pure."""
    nums, vus, out = {}, set(), []
    for src, txt in extraits:
        t = (txt or "").strip()
        if not t or t[:300] in vus:
            continue
        vus.add(t[:300])
        n = nums.setdefault(src, len(nums) + 1)
        out.append((n, src, t[:1500]))
        if len(out) == MAX_EXTRAITS:
            break
    return out


def contexte(numerotes) -> str:
    return "\n\n".join(f"[{n}] ({src})\n{t}" for n, src, t in numerotes)


def sources(numerotes) -> str:
    vus = {}
    for n, src, _ in numerotes:
        vus.setdefault(n, src)
    return "\n".join(f"{n}. {s}" for n, s in sorted(vus.items()))


def rapport(question: str, corps: str, numerotes, manques=()) -> str:
    """Rapport final : titre, corps rédigé, sources, ce qui n'a pas pu être consulté ; renvois [n] sans source correspondante retirés. Fonction pure."""
    connus = {n for n, _, _ in numerotes}
    corps = re.sub(r"\[(\d+)\]", lambda m: m.group(0) if int(m.group(1)) in connus else "", corps or "").strip()
    s = sources(numerotes)
    return f"## Recherche approfondie : {question.strip()[:120]}\n\n{corps or 'Rien de pertinent trouvé dans la documentation ni la forge.'}" \
           + (f"\n\n### Sources\n\n{s}" if s else "") \
           + (f"\n\n> Pas de réponse, à vérifier toi-même : {', '.join(sorted(manques))}." if manques else "")


def ajouter(reponse: str, rapport_: str) -> str:
    """Rapport sous la réponse, à la place du précédent. Fonction pure."""
    return re.sub(r"\n*---\n\n## Recherche approfondie : .*", "", reponse or "", flags=re.S).rstrip() + "\n\n---\n\n" + rapport_


class Action:
    actions = [{"id": "approfondir", "name": "Recherche approfondie", "icon_url": PICTO}]

    async def action(self, body: dict, __user__=None, __request__=None, __event_emitter__=None, __id__=None, **_):
        from open_webui.models.users import Users
        from open_webui.utils.chat import generate_chat_completion
        user = await Users.get_user_by_id(__user__["id"])   # API d'Open WebUI 0.13 : asynchrone
        msgs = body.get("messages") or []
        i = next((i for i, m in enumerate(msgs) if m.get("id") == body.get("id")), len(msgs) - 1)   # la réponse sous laquelle on clique
        question = next((m.get("content") for m in reversed(msgs[:i + 1]) if m.get("role") == "user"), None)
        if not question or msgs[i].get("role") != "assistant":
            return body
        modele = body.get("model")

        async def dire(t, fini=False):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": t, "done": fini}})

        async def demander(consigne, n=900):
            r = await generate_chat_completion(__request__, {"model": modele, "stream": False, "max_tokens": n,
                                                             "chat_template_kwargs": {"enable_thinking": False},
                                                             "messages": [{"role": "user", "content": consigne}]}, user)
            return r["choices"][0]["message"]["content"] if isinstance(r, dict) else ""

        await dire("Découpage de la question…")
        sq = sous_questions(await demander("Découpe cette question en 2 à 4 sous-questions de recherche, une par ligne, sans rien "
                                           f"d'autre :\n{question}", 300), question)
        par_question, manques = [], set()
        for k, q in enumerate(sq, 1):
            await dire(f"Recherche {k}/{len(sq)} : {q}")
            docs_q, forge_q = [], []
            try:
                from open_webui.retrieval.utils import query_collection
                from open_webui.models.knowledge import Knowledges
                bases = [b for b in await Knowledges.get_knowledge_bases()
                         if await Knowledges.check_access_by_user_id(b.id, user.id, "read")]   # droits de la personne
                r = await query_collection(__request__, collection_names=[b.id for b in bases], queries=[q],
                                           embedding_function=__request__.app.state.EMBEDDING_FUNCTION, k=4, user=user) if bases else {}
                for docs, metas in zip(r.get("documents", [[]]), r.get("metadatas", [[]])):
                    for d, m in zip(docs, metas):
                        docs_q.append((f"Documentation : {(m or {}).get('name') or (m or {}).get('source', '')}", d))
            except Exception:   # noqa: BLE001 : le rapport se fait avec le reste, et le dit
                log.exception("Recherche approfondie : documentation")
                manques.add("la documentation")
            try:
                from open_webui.models.tools import Tools as T
                outil = await T.get_tool_by_id("rechercher_code")
                if outil:
                    from open_webui.utils.plugin import load_tool_module_by_id
                    inst, _, _ = await load_tool_module_by_id("rechercher_code")
                    inst.valves = inst.Valves(**(await T.get_tool_valves_by_id("rechercher_code") or {}))   # clé du service
                    res = await inst.rechercher_code_et_tickets(q)
                    if "ne répond pas (" in res:
                        manques.add("la forge")
                    elif res and "aucun" not in res.lower()[:40] and not ("Code : rien trouvé." in res and "Tickets : rien trouvé." in res):
                        forge_q.append(("Forge : code et tickets", res))
            except Exception:   # noqa: BLE001
                log.exception("Recherche approfondie : forge")
                manques.add("la forge")
            par_question.append(forge_q + docs_q)
        num = numeroter(alterner(par_question))
        await dire("Rédaction du rapport…")
        corps = await demander("Rédige un rapport clair en français qui répond à la question, en t'appuyant UNIQUEMENT sur les extraits "
                               "ci-dessous ; cite chaque affirmation avec son numéro [n] ; dis ce qui manque.\n\n"
                               f"Question : {question}\n\nExtraits :\n{contexte(num)}", 2500) if num else ""
        msgs[i]["content"] = ajouter(msgs[i].get("content"), rapport(question, corps, num, manques))
        if __event_emitter__:
            await __event_emitter__({"type": "replace", "data": {"content": msgs[i]["content"]}})
        await dire("Rapport ajouté sous la réponse.", True)
        return body


if __name__ == "__main__":
    assert sous_questions("1. Quel VLAN pour l'impression ?\n- Quel switch porte le port Gi1/0/3 ?\n1. Quel VLAN pour l'impression ?\nok", "Q") \
        == ["Quel VLAN pour l'impression ?", "Quel switch porte le port Gi1/0/3 ?"]
    assert sous_questions("", "Ma question ?") == ["Ma question ?"]
    assert sous_questions("Voici les sous-questions :\n1. **Quel VLAN utiliser ?**\n2. Quel switch choisir ?", "Q") == ["Quel VLAN utiliser ?", "Quel switch choisir ?"]
    assert sous_questions("<think>Que veut-il savoir ?</think>\nLe VLAN des imprimantes", "Q") == ["Le VLAN des imprimantes"]
    # 4 sous-questions de 5 extraits : chacune arrive au rapport malgré le plafond de 12.
    quatre = numeroter(alterner([[(f"S{q}", f"{q}-{i}") for i in range(5)] for q in range(4)]))
    assert len(quatre) == 12 and [t.split("-")[0] for _, _, t in quatre].count("3") == 3 and alterner([]) == []
    n = numeroter([("A", "x" * 10), ("B", "y"), ("A", "z"), ("C", "x" * 10), ("D", "")])
    assert n == [(1, "A", "x" * 10), (2, "B", "y"), (1, "A", "z")]
    r = rapport("Q ?", "Selon [1] et [7].", n)
    assert "[1]" in r and "[7]" not in r and "### Sources\n\n1. A\n2. B" in r
    assert "Rien de pertinent" in rapport("Q", "", []) and "Pas de réponse" not in r
    assert rapport("Q", "", [], {"la forge"}).endswith("toi-même : la forge.")
    assert ajouter(ajouter("Réponse.", rapport("Q", "ancien", [])), rapport("Q", "neuf", [])) == ajouter("Réponse.", rapport("Q", "neuf", []))
    print("recherche approfondie : autotest réussi")
