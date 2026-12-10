"""
title: Gabarits de la documentation
author: Hibou
version: 1.2.0
description: Donne à l’assistant Hibou le gabarit d’un type de document (procédure, fiche technique, guide, architecture, décision) et ses règles d’écriture.
"""
# Fichier généré par generer-amorces.py depuis hibou-docs/templates : ne pas modifier à la main.
import datetime, json, unicodedata

GABARITS = json.loads('{"procedure": {"titre": "Procédure", "public": "les exploitants", "dossier": "procedures", "template": "---\\nmodele: procedure\\ntitre: Procédure\\npublic: exploitants\\nsections: [\\"Objet\\", \\"Prérequis\\", \\"Étapes\\", \\"Vérification\\", \\"Retour arrière\\"]\\n---\\n\\n# Titre du document\\n\\n## Objet\\n\\n<!-- Une ou deux phrases : ce que la procédure permet de faire et quand l’utiliser. -->\\n\\n## Prérequis\\n\\n<!-- Droits, accès, outils et état attendu du système avant de commencer. -->\\n\\n## Étapes\\n\\n<!-- Liste numérotée. Une action par étape, verbe à l’infinitif (« Vérifier… », « Lancer… »), avec la commande exacte et le résultat attendu. -->\\n\\n## Vérification\\n\\n<!-- Comment constater que l’opération a réussi. -->\\n\\n## Retour arrière\\n\\n<!-- Comment annuler, étape par étape, si quelque chose échoue. -->\\n"}, "fiche-technique": {"titre": "Fiche technique", "public": "l’équipe technique", "dossier": "fiches-techniques", "template": "---\\nmodele: fiche-technique\\ntitre: Fiche technique\\npublic: équipe technique\\nsections: [\\"Résumé\\", \\"Caractéristiques\\", \\"Configuration\\", \\"Exploitation\\", \\"Limites connues\\"]\\n---\\n\\n# Titre du document\\n\\n## Résumé\\n\\n<!-- Ce qu’est le composant, en trois phrases au plus. -->\\n\\n## Caractéristiques\\n\\n<!-- Tableau : versions, ressources, ports, dépendances. -->\\n\\n## Configuration\\n\\n<!-- Fichiers et paramètres importants, avec leurs valeurs par défaut. -->\\n\\n## Exploitation\\n\\n<!-- Démarrage, arrêt, journaux, supervision. -->\\n\\n## Limites connues\\n\\n<!-- Ce que le composant ne fait pas ou fait mal, et les contournements. -->\\n"}, "guide-utilisateur": {"titre": "Guide utilisateur", "public": "les utilisateurs", "dossier": "guides", "template": "---\\nmodele: guide-utilisateur\\ntitre: Guide utilisateur\\npublic: utilisateurs\\nsections: [\\"À quoi ça sert\\", \\"Premiers pas\\", \\"Tâches courantes\\", \\"Questions fréquentes\\", \\"Obtenir de l’aide\\"]\\n---\\n\\n# Titre du document\\n\\n## À quoi ça sert\\n\\n<!-- Le besoin couvert, sans jargon. -->\\n\\n## Premiers pas\\n\\n<!-- Accès, connexion et première action, avec captures si fournies. -->\\n\\n## Tâches courantes\\n\\n<!-- Une sous-section par tâche, en étapes courtes. -->\\n\\n## Questions fréquentes\\n\\n<!-- Questions et réponses brèves. -->\\n\\n## Obtenir de l’aide\\n\\n<!-- Qui contacter et quelles informations donner. -->\\n"}, "architecture": {"titre": "Document d’architecture", "public": "l’équipe technique", "dossier": "architecture", "template": "---\\nmodele: architecture\\ntitre: Document d’architecture\\npublic: équipe technique\\nsections: [\\"Contexte\\", \\"Vue d’ensemble\\", \\"Composants\\", \\"Flux\\", \\"Sécurité\\", \\"Décisions et alternatives\\"]\\n---\\n\\n# Titre du document\\n\\n## Contexte\\n\\n<!-- Le besoin, les contraintes et le périmètre. -->\\n\\n## Vue d’ensemble\\n\\n<!-- Un schéma Mermaid des composants et de leurs liens, puis une phrase de lecture. -->\\n\\n## Composants\\n\\n<!-- Un paragraphe par composant : rôle, technologie, hébergement. -->\\n\\n## Flux\\n\\n<!-- Les échanges principaux, avec un diagramme de séquence Mermaid si utile. -->\\n\\n## Sécurité\\n\\n<!-- Accès, secrets, cloisonnement. -->\\n\\n## Décisions et alternatives\\n\\n<!-- Les choix faits, les options écartées et pourquoi. -->\\n"}, "decision": {"titre": "Note de décision", "public": "l’équipe technique", "dossier": "decisions", "template": "---\\nmodele: decision\\ntitre: Note de décision\\npublic: équipe technique\\nsections: [\\"Contexte\\", \\"Options\\", \\"Décision\\", \\"Conséquences\\"]\\n---\\n\\n# Titre du document\\n\\n## Contexte\\n\\n<!-- La situation qui impose de décider. -->\\n\\n## Options\\n\\n<!-- Tableau des options avec avantages et inconvénients. -->\\n\\n## Décision\\n\\n<!-- L’option retenue, en une phrase. -->\\n\\n## Conséquences\\n\\n<!-- Ce qui change, ce qu’il faut faire ensuite. -->\\n"}}')
REGLES = 'Dans le document, les étapes et consignes sont à l’infinitif (« Vérifier l’espace libre ») et le texte ne s’adresse jamais au lecteur par « vous » ni « tu » (« Pour vérifier l’état, lancer… », pas « vous pouvez lancer… »).\n\nLa personne te donne un sujet, et parfois des notes, des captures ou des documents. Tu produis UN document Markdown complet qui suit exactement le gabarit ci-dessous :\n- recopie l’en-tête YAML (dont `modele`) en remplaçant seulement `titre`, et ajoute `date: {{CURRENT_DATE}}` (date du jour, ne l’invente pas) ;\n- garde toutes les sections `##`, dans le même ordre et avec les mêmes intitulés ;\n- remplace chaque consigne en commentaire `<!-- -->` par le contenu ; n’en laisse aucune ;\n- pour un schéma, utilise un bloc ```mermaid valide ;\n- si la personne demande un fichier (Word, PDF, PowerPoint, Excel), appelle l’outil exporter_document avec le document complet en Markdown et le format voulu ;\n- blocs de code : une ligne vide avant et après, et le langage indiqué (```bash, ```text) ; adresses entre chevrons <https://…> ou dans du code ;\n- n’invente ni commande, ni version, ni chiffre : si une information manque, écris « À compléter : » suivi de ce qu’il faut fournir.\n\nSi la personne fournit son propre gabarit (titres, sections, tableaux), suis le sien à la place du template ci-dessous : mêmes titres dans le même ordre, mêmes tableaux, mêmes règles d’écriture ; garde seulement `titre` et `date` dans l’en-tête YAML, sans `modele`. Ne rends jamais un gabarit vide : chaque section est remplie avec les faits donnés, ou porte « À compléter : ».\n\nAvant de rédiger, si le sujet est trop vague pour remplir les sections, pose au plus trois questions. Appuie-toi sur les documents des bases de connaissances (modèles Hibou, recommandations de sécurité) quand ils sont pertinents, et cite-les. Quand le document est prêt, demande à la personne, en la tutoyant, si elle veut le publier dans la documentation (« Veux-tu que je la publie dans la documentation ? »). Publie seulement après son accord explicite, avec l’outil publier_document et le chemin `docs/{dossier}/<nom-en-minuscules-sans-accent>.md`. Pour modifier un document déjà publié, lis-le d’abord (outil lire_document), puis propose la nouvelle version complète (outil mettre_a_jour_document). Ne nomme jamais tes outils dans tes réponses.\n\n'
SYNONYMES = {"fiche": "fiche-technique", "guide": "guide-utilisateur", "note": "decision", "note-de-decision": "decision",
             "document-d-architecture": "architecture", "dossier-d-architecture": "architecture", "mode-operatoire": "procedure"}


def normaliser(texte: str) -> str:
    t = unicodedata.normalize("NFKD", texte.lower().replace("’", " ").replace("'", " ")).encode("ascii", "ignore").decode()
    return "-".join(t.split())


async def en_direct(cle: str):
    """Gabarit de hibou-docs (templates/<type>.md) lu au moment de la demande (0.14.0) : une modification fusionnée sert tout
    de suite, sans mise à jour de forge. None si hibou-docs ne répond pas : le gabarit embarqué sert alors."""
    try:
        import base64, inspect, requests
        from open_webui.models.tools import Tools as OutilsOWUI
        v = OutilsOWUI.get_tool_valves_by_id("publier_forgejo")
        v = (await v if inspect.isawaitable(v) else v) or {}
        if not v.get("jeton"):
            return None
        r = requests.get(f"{v.get('forgejo_url', '').rstrip('/')}/api/v1/repos/{v.get('depot', 'hibou/hibou-docs')}/contents/templates/{cle}.md",
                         headers={"Authorization": f"token {v['jeton']}"}, timeout=10)
        return base64.b64decode(r.json().get("content") or "").decode() or None if r.ok else None
    except Exception:  # noqa: BLE001 — hors d'Open WebUI (autotest) ou forge injoignable
        return None


class Tools:
    async def gabarit(self, type_document: str) -> str:
        """
        Donne le gabarit à suivre pour rédiger ou reprendre un document de la documentation, avec ses règles et son dossier de publication.
        :param type_document: procedure, fiche-technique, guide-utilisateur, architecture ou decision.
        """
        cle = normaliser(type_document)
        cle = SYNONYMES.get(cle, cle)
        g = GABARITS.get(cle) or next((v for k, v in GABARITS.items() if k in cle or cle in k), None)
        if not g:
            return "Type inconnu. Types possibles : " + ", ".join(GABARITS) + ". Demande à la personne lequel convient."
        # {{CURRENT_DATE}} n'est remplacé par Open WebUI que dans les consignes système : ici, la date est écrite en clair, et déjà
        # dans l'en-tête du gabarit (le modèle oubliait la ligne ou inventait la date, 0.11.1).
        jour = datetime.date.today().isoformat()
        template = ((await en_direct(cle)) or g["template"]).replace("\ntitre: ", f"\ndate: {jour}\ntitre: ", 1)
        return (f"Gabarit « {g['titre']} » (pour {g['public']}).\n\n" + REGLES.replace("{dossier}", g["dossier"])
                + f"\nGabarit « {g['titre']} » :\n\n{template}").replace("{{CURRENT_DATE}}", jour)
