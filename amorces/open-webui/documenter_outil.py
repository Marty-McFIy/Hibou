"""
title: Documenter un dépôt (outil de Hibou)
author: Hibou
version: 0.1.0
description: Permet à l’assistant Hibou de lancer « Documenter un dépôt » : même enchaînement fixe que le modèle du sélecteur (lecture du code, fiche technique et architecture, pull request dans hibou-docs).
"""
# L'outil ne fait que passer le nom du dépôt à la fonction « documenter_depot » (son code et ses réglages, lus dans Open WebUI) :
# une seule mise en œuvre, le modèle ne choisit que le dépôt.
import inspect, types


async def _attendre(x):
    return await x if inspect.isawaitable(x) else x


def resume(texte: str) -> str:
    """Premier paragraphe de la réponse de la fonction (lien de la pull request), sans les documents complets."""
    tete = (texte or "").strip().split("\n\n", 1)[0]
    return tete + "\n\nDonne ce résultat à la personne tel quel, avec le lien, sans recopier les documents."


class Tools:
    async def documenter_depot(self, depot: str, __user__: dict = None, __event_emitter__=None) -> str:
        """
        Documente un dépôt de code de l'organisation hibou dans Forgejo : lit son code, rédige sa fiche technique et son document d'architecture d'après les gabarits, et ouvre une pull request dans hibou-docs. À utiliser quand la personne demande de documenter un dépôt ou un projet de code.
        :param depot: nom du dépôt à documenter, tel que la personne l'a donné (par exemple « modele-projet »).
        """
        from open_webui.models.functions import Functions
        fonction = await _attendre(Functions.get_function_by_id("documenter_depot"))
        if not fonction or not getattr(fonction, "is_active", True):
            return "La fonction « Documenter un dépôt » n'est pas installée ou est désactivée (hibou mettre-a-jour forge)."
        reglages = await _attendre(Functions.get_function_valves_by_id("documenter_depot")) or {}
        module = types.ModuleType("hibou_documenter_depot")
        exec(compile(fonction.content, "documenter_depot", "exec"), module.__dict__)
        pipe = module.Pipe()
        pipe.valves = module.Pipe.Valves(**{k: v for k, v in reglages.items() if k in module.Pipe.Valves.model_fields})
        texte = await pipe.pipe({"messages": [{"role": "user", "content": depot}]}, __user__=__user__, __event_emitter__=__event_emitter__)
        return resume(texte)
