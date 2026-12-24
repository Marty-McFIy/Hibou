# Hibou : dossiers du chat partagés dans les équipes seulement (0.34.0, N536). Lancé au déploiement dans l'image d'Open WebUI :
# écrit dans /o une copie retouchée des trois fichiers en cause, montée ensuite à leur place, et /o/montages (leur liste).
#  1. Un dossier ne se partage qu'avec une équipe dont la personne fait partie (groupe « hibou:équipe »), contrôle fait par le serveur :
#     ni une autre équipe, ni une personne seule, ni l'organisation entière (groupe « hibou », sans « : »).
#  2. Par un dossier partagé, chacun ne lit que les documents auxquels il a lui-même droit.
# Texte attendu introuvable (autre version) : rien n'est écrit, et le partage reste fermé (voir amorcer_open_webui).
import os, py_compile, sys

RACINE = "/app/backend/open_webui/"
GRANTS = "    access_grants = normalize_access_grants(access_grants)\n    # Unsupported audiences"
IMPORT = "from open_webui.utils.access_control.files import get_owner_accessible_folder_files"
APPEL = "await get_owner_accessible_folder_files(folder)"
RETOUCHES = {
    "utils/access_control/__init__.py": [(GRANTS, """    access_grants = normalize_access_grants(access_grants)
    if resource_type == 'folder':  # Hibou : équipes de la personne seulement
        miennes = {g.id for g in await Groups.get_groups_by_member_id(user_id, db=db) if ':' in g.name}
        if any(g['principal_type'] != 'group' or g['principal_id'] not in miennes for g in access_grants):
            raise HTTPException(403, 'Tu ne peux partager un dossier qu’avec une de tes équipes.')
    # Unsupported audiences""")],
    "utils/middleware.py": [(IMPORT, IMPORT.replace("import ", "import get_accessible_folder_files, ")),
                            (APPEL, f"await get_accessible_folder_files({APPEL}, user)")],
    "retrieval/utils.py": [(IMPORT, IMPORT.replace("import ", "import get_accessible_folder_files, ")),
                           (APPEL, f"await get_accessible_folder_files({APPEL}, user)")],
}


def main():
    sortie = {}
    for f, rs in RETOUCHES.items():
        s = open(RACINE + f, encoding="utf-8").read()
        for a, b in rs:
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


if __name__ == "__main__":
    sys.exit(main())
