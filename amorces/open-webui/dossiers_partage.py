# Hibou : dossiers du chat partagés dans les équipes seulement (0.34.0, N536). Lancé au déploiement dans l'image d'Open WebUI :
# écrit dans /o une copie retouchée des fichiers en cause, montée ensuite à leur place, et /o/montages (leur liste).
#  1. Un dossier ne se partage qu'avec une équipe dont la personne fait partie (groupe « hibou:équipe »), contrôle fait par le serveur :
#     ni une autre équipe, ni une personne seule, ni l'organisation entière (groupe « hibou », sans « : »).
#  2. Par un dossier partagé, chacun ne lit que les documents auxquels il a lui-même droit.
#  3. Souvenirs et recherches dans ses conversations restent à la personne (N752) : un souvenir rangé dans un dossier n'est lu que par
#     son auteur ; dans un dossier partagé, le chat ne s'en sert plus et ne fouille plus les autres conversations.
# Texte attendu introuvable (autre version) : rien n'est écrit, et le partage reste fermé (voir amorcer_open_webui).
import os, py_compile, sys

RACINE = "/app/backend/open_webui/"
GRANTS = "    access_grants = normalize_access_grants(access_grants)\n    # Unsupported audiences"
IMPORT = "from open_webui.utils.access_control.files import get_owner_accessible_folder_files"
APPEL = "await get_owner_accessible_folder_files(folder)"
OUTIL = "MESSAGE_REPLAY_KEYS = ("
HISTORIQUE = "        db_messages = await load_messages_from_db(chat_id, user_message_id, metadata['citation_source_ids'])\n"
CAPACITES = "    features = form_data.pop('features', None) or {}\n"
AUTEUR = "        if user is None or (message.get('user_id') or chat.user_id) != user.id:\n"
AIDES = '''

# Hibou (N752) : outils dont le résultat vient des souvenirs ou des autres conversations d'une personne.
OUTILS_PRIVES = {'recall_memories', 'search_memories', 'list_memories', 'list_memory_paths', 'read_memory_path', 'update_memory',
                 'search_chats', 'view_chat'}


def sans_prive(output):
    """Sortie d'un message sans les appels de ces outils ni leurs résultats."""
    if not isinstance(output, list):
        return output
    ids = {o.get('call_id') for o in output if o.get('type') == 'function_call' and o.get('name') in OUTILS_PRIVES}
    return [o for o in output if o.get('call_id') is None or o.get('call_id') not in ids]


async def dossier_partage(metadata):
    """Vrai si la conversation est dans un dossier partagé, directement ou par un dossier parent."""
    from open_webui.models.access_grants import AccessGrants
    from open_webui.models.chats import Chats
    from open_webui.models.folders import Folders
    from open_webui.utils.chat_id import is_saved_chat_id

    chat_id = metadata.get('chat_id')
    folder_id = await Chats.get_chat_folder_id(chat_id, None) if is_saved_chat_id(chat_id) else None
    folder_id, vus = folder_id or metadata.get('folder_id'), set()
    while folder_id and folder_id not in vus:
        vus.add(folder_id)
        if await AccessGrants.get_grants_by_resource('folder', folder_id):
            return True
        folder = await Folders.get_folder_by_id(folder_id)
        folder_id = folder.parent_id if folder else None
    return False
'''
FIN = None   # à la fin du fichier
RETOUCHES = {
    "utils/access_control/__init__.py": [(GRANTS, """    access_grants = normalize_access_grants(access_grants)
    if resource_type == 'folder':  # Hibou : équipes de la personne seulement
        miennes = {g.id for g in await Groups.get_groups_by_member_id(user_id, db=db) if ':' in g.name}
        if any(g['principal_type'] != 'group' or g['principal_id'] not in miennes for g in access_grants):
            raise HTTPException(403, 'Tu ne peux partager un dossier qu’avec une de tes équipes.')
    # Unsupported audiences"""), (FIN, AIDES)],
    "utils/middleware.py": [(IMPORT, IMPORT.replace("import ", "import get_accessible_folder_files, ")),
                            (APPEL, f"await get_accessible_folder_files({APPEL}, user)"),
                            (OUTIL, "from open_webui.utils.access_control import dossier_partage, sans_prive\n\n" + OUTIL),
                            (HISTORIQUE, HISTORIQUE + """        if db_messages and ((chat and chat.user_id != user.id) or await dossier_partage(metadata)):
            db_messages = [{**m, 'output': sans_prive(m['output'])} if m.get('output') else m for m in db_messages]
"""),
                            (CAPACITES, CAPACITES + """    if await dossier_partage(metadata):
        features = {**features, 'memory': False, 'dossier_partage': True}
""")],
    "utils/tools.py": [("    if is_builtin_tool_enabled('chats'):\n", "    if is_builtin_tool_enabled('chats') and not features.get('dossier_partage'):\n")],
    "routers/chats.py": [(AUTEUR, AUTEUR + """            if message.get('output'):
                from open_webui.utils.access_control import sans_prive

                message['output'] = sans_prive(message['output'])
""")],
    "routers/memories.py": [("        return await Memories.get_memories_by_folder_id(folder.id, db=db)\n",
                             "        return [m for m in await Memories.get_memories_by_folder_id(folder.id, db=db) if m.user_id == user.id]\n")],
    "models/memories.py": [("            return await self.get_memories_by_folder_id(folder_id, db=db)\n",
                            "            return [m for m in await self.get_memories_by_folder_id(folder_id, db=db) if m.user_id == user_id]\n"),
                           ("            condition = or_(condition, Memory.folder_id == folder_id)\n",
                            "            condition = or_(condition, and_(Memory.user_id == user_id, Memory.folder_id == folder_id))\n")],
    "retrieval/utils.py": [(IMPORT, IMPORT.replace("import ", "import get_accessible_folder_files, ")),
                           (APPEL, f"await get_accessible_folder_files({APPEL}, user)")],
}


def main():
    sortie = {}
    for f, rs in RETOUCHES.items():
        s = open(RACINE + f, encoding="utf-8").read()
        for a, b in rs:
            if a is FIN:
                s += b; continue
            if s.count(a) != 1:
                print(f"introuvable : {f}"); return 1
            s = s.replace(a, b)
        sortie[f] = s
    for f, s in sortie.items():
        nom = "/o/" + f.replace("/", "-")
        open(nom, "w", encoding="utf-8").write(s)
        py_compile.compile(nom, cfile="/tmp/essai.pyc", doraise=True)
    with open("/o/montages", "w") as m:
        m.writelines(f"{f.replace('/', '-')} {RACINE}{f}\n" for f in sortie)
    return 0


def autotest():
    g = {}
    exec(AIDES, g)
    prive = [{"type": "function_call", "name": "recall_memories", "call_id": "1"}, {"type": "function_call_output", "call_id": "1", "output": "secret"}]
    reste = [{"type": "function_call", "name": "publier", "call_id": "2"}, {"type": "function_call_output", "call_id": "2"}, {"type": "message"}]
    assert g["sans_prive"](prive + reste) == reste and g["sans_prive"](None) is None
    print("dossiers partagés : autotest réussi")


if __name__ == "__main__":
    sys.exit(autotest() if os.environ.get("HIBOU_AUTOTEST") else main())
