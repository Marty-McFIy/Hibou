"""
title: Lire une archive .zip
author: Hibou
version: 0.1.0
description: Une archive .zip jointe au chat est ouverte côté serveur : chaque fichier texte ou code est transmis à Hibou comme s'il avait été joint seul ; le reste est listé avec la raison.
"""
# 0.16.0 (#42) : Open WebUI ne lit pas les .zip. Bibliothèque standard seulement ; lire() est pure et testée par l'autotest.
# Garde-fous : archive, nombre de fichiers et taille décompressée plafonnés (bombe zip), chemins absolus ou « .. » refusés,
# fichiers chiffrés et sous-archives écartés. Rien n'est écrit sur le disque.
import inspect, io, zipfile

MAX_FICHIERS = 500
MAX_TOTAL = 50 * 1024 * 1024        # octets décompressés lus au plus, toute l'archive
MAX_FICHIER = 2 * 1024 * 1024       # un fichier texte au-delà est écarté
MAX_TEXTE = 200_000                 # caractères transmis au modèle au plus
ARCHIVES = (".zip", ".7z", ".rar", ".tar", ".gz", ".tgz", ".bz2", ".xz")
IGNORES = ("thumbs.db", ".ds_store", "desktop.ini")


def lire(donnees: bytes) -> tuple:
    """(lus [(chemin, texte)], ecartes [(chemin, raison)]) d'une archive zip. Fonction pure."""
    lus, ecartes, total, taille_texte = [], [], 0, 0
    with zipfile.ZipFile(io.BytesIO(donnees)) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        if len(infos) > MAX_FICHIERS:
            return [], [("(archive)", f"plus de {MAX_FICHIERS} fichiers")]
        for i in infos:
            nom = i.filename
            base = nom.replace("\\", "/").rsplit("/", 1)[-1].lower()
            parties = nom.replace("\\", "/").split("/")
            if nom.startswith(("/", "\\")) or ".." in parties or (len(nom) > 1 and nom[1] == ":"):
                ecartes.append((nom, "chemin refusé")); continue
            if base in IGNORES or base.startswith("._") or "__MACOSX" in parties:
                continue
            if i.flag_bits & 0x1:
                ecartes.append((nom, "chiffré")); continue
            if base.endswith(ARCHIVES):
                ecartes.append((nom, "archive dans l'archive")); continue
            if i.file_size > MAX_FICHIER:
                ecartes.append((nom, "trop gros")); continue
            if total + i.file_size > MAX_TOTAL:
                ecartes.append((nom, "archive trop grosse décompressée")); continue
            with z.open(i) as f:
                brut = f.read(MAX_FICHIER + 1)   # taille réelle bornée, même si l'en-tête ment
            total += len(brut)
            if len(brut) > MAX_FICHIER:
                ecartes.append((nom, "trop gros")); continue
            if b"\x00" in brut[:8192]:
                ecartes.append((nom, "pas du texte (à joindre seul)")); continue
            try:
                texte = brut.decode("utf-8")
            except UnicodeDecodeError:
                texte = brut.decode("cp1252", errors="replace")
            if taille_texte + len(texte) > MAX_TEXTE:
                ecartes.append((nom, "limite de texte atteinte")); continue
            taille_texte += len(texte)
            lus.append((nom, texte))
    return lus, ecartes


def consigne(nom_archive: str, lus: list, ecartes: list) -> str:
    """Texte joint à la demande : chaque fichier lu dans un bloc, puis ce qui a été écarté. Fonction pure."""
    blocs = "\n\n".join(f"Fichier « {n} » :\n````\n{t}\n````" for n, t in lus)
    reste = "\n".join(f"- {n} : {r}" for n, r in ecartes)
    return ("\n\n---\nContenu de l'archive « " + nom_archive + " » (ouverte par Hibou, " + str(len(lus)) + " fichier(s) lu(s)) :\n\n"
            + (blocs or "Aucun fichier texte.")
            + ("\n\nNon lus :\n" + reste + "\nSi la personne en a besoin, dis-lui de les joindre un par un." if reste else ""))


async def _att(x):
    return await x if inspect.isawaitable(x) else x


class Filter:
    async def inlet(self, body: dict, __user__: dict = None, __event_emitter__=None) -> dict:
        from open_webui.models.files import Files
        fichiers = body.get("files") or (body.get("metadata") or {}).get("files") or []
        messages = body.get("messages") or []
        dernier = next((m for m in reversed(messages) if m.get("role") == "user"), None)
        if not fichiers or not dernier:
            return body
        gardes, ajouts, n_lus = [], [], 0
        for f in fichiers:
            fid = (f.get("file") or {}).get("id") or f.get("id")
            info = await _att(Files.get_file_by_id(fid)) if fid else None
            nom = getattr(info, "filename", "") or f.get("name", "")
            if info is None or not nom.lower().endswith(".zip"):
                gardes.append(f); continue
            try:
                from open_webui.storage.provider import Storage
                with open(Storage.get_file(info.path), "rb") as h:
                    lus, ecartes = lire(h.read())
            except Exception as e:  # noqa: BLE001 — archive illisible : dite à la personne, pas d'arrêt
                lus, ecartes = [], [("(archive)", f"illisible ({type(e).__name__})")]
            ajouts.append(consigne(nom, lus, ecartes)); n_lus += len(lus)
        if not ajouts:
            return body
        if body.get("files") is not None:
            body["files"] = gardes
        if (body.get("metadata") or {}).get("files") is not None:
            body["metadata"]["files"] = gardes
        ajout = "".join(ajouts)
        c = dernier.get("content")
        if isinstance(c, list):
            c.append({"type": "text", "text": ajout})
        else:
            dernier["content"] = (c or "Résume le contenu de cette archive.") + ajout
        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": f"Archive lue : {n_lus} fichier(s).", "done": True}})
        return body
