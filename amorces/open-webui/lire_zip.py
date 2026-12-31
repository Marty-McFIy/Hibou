"""
title: Lire une archive .zip
author: Hibou
version: 0.3.1
description: Une archive .zip jointe au chat est ouverte côté serveur : chaque fichier texte ou code est transmis à Hibou comme s'il avait été joint seul ; le reste est listé avec la raison. « Range cette charte » la dépose dans hibou-chartes par pull request.
"""
# 0.16.0 (#42) : Open WebUI ne lit pas les .zip. Bibliothèque standard seulement ; lire() est pure et testée par l'autotest.
# Garde-fous : archive, nombre de fichiers et taille décompressée plafonnés (bombe zip), chemins absolus ou « .. » refusés,
# fichiers chiffrés et sous-archives écartés. Rien n'est écrit sur le disque.
import base64, hashlib, collections, inspect, io, re, unicodedata, zipfile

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


# 0.22.0 : toute extension est acceptée. Un fichier texte (.log, .conf, .yaml, .ps1, .sql, sans extension…) est lu comme
# du texte par Open WebUI ; les formats ci-dessous ont leur lecteur. Un autre binaire était lu comme du texte : du charabia
# envoyé au modèle, sans rien dire. Il est maintenant retiré de la demande et signalé.
LISIBLES = {"pdf", "docx", "doc", "xlsx", "xls", "pptx", "ppt", "odt", "ods", "odp", "epub", "msg", "eml", "rtf", "csv", "tsv",
            "html", "htm", "xml", "md", "txt", "json", "png", "jpg", "jpeg", "gif", "webp", "bmp", "tif", "tiff", "svg",
            "drawio", "dio", "zip"}


def binaire(debut: bytes) -> bool:
    """Contenu non textuel : octet nul, ou plus de 30 % d'octets de contrôle hors tabulation et sauts de ligne. Fonction pure."""
    if not debut:
        return False
    if b"\x00" in debut:
        return True
    try:
        debut.decode("utf-8")
        return False
    except UnicodeDecodeError as e:
        if e.start >= len(debut) - 4:   # caractère coupé en fin d'extrait
            return False
    controle = sum(1 for o in debut if o < 32 and o not in (9, 10, 12, 13))
    return controle / len(debut) > 0.3


CHARTE_MAX = 300 * 1024 * 1024    # une charte garde ses sources lourdes (.ai, .eps, .dwg) : plafond à part


def demande_charte(texte: str, nom_archive: str = ""):
    """Nom de la charte si la demande est de la ranger (« range cette charte », « ajoute la charte ACME »), sinon None. Pure."""
    t = (texte or "").strip()
    if not re.search(r"(?i)\b(range|ranger|ajoute|ajouter|enregistre|enregistrer|d[ée]pose|d[ée]poser|importe|importer|garde|garder)\b.*\bcharte", t):
        return None
    m = re.search(r"(?i)\bcharte(?:\s+graphique)?(?:\s+(?:de|d['’]|du|nomm[ée]e|appel[ée]e))?\s*[«\"]?\s*([A-Za-zÀ-ÿ0-9][\wÀ-ÿ .&'’-]{0,40}?)\s*[»\"]?\s*[.!?]?$", t)
    nom = m.group(1).strip() if m else ""
    if not nom or nom.lower() in ("cette", "ma", "la", "notre", "graphique", "d'entreprise", "de l'entreprise"):
        nom = re.sub(r"(?i)\.zip$", "", nom_archive or "").replace("_", " ").strip()
        nom = re.sub(r"(?i)^charte(\s+graphique)?\s+", "", nom).strip() or "Entreprise"
    return nom


def dossier(nom: str) -> str:
    n = unicodedata.normalize("NFKD", nom or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", n).strip("-") or "entreprise"


def fichiers_charte(donnees: bytes) -> tuple:
    """({chemin: octets}, ecartes) : tous les fichiers de la charte, tous formats, chemins sûrs, racine commune retirée. Pure."""
    garde, ecartes, total = {}, [], 0
    with zipfile.ZipFile(io.BytesIO(donnees)) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        if len(infos) > 5 * MAX_FICHIERS:
            return {}, [("(archive)", f"plus de {5 * MAX_FICHIERS} fichiers")]
        for i in infos:
            nom = i.filename.replace("\\", "/")
            parties = nom.split("/")
            base = parties[-1].lower()
            if nom.startswith("/") or ".." in parties or (len(nom) > 1 and nom[1] == ":"):
                ecartes.append((nom, "chemin refusé")); continue
            if base in IGNORES or base.startswith("._") or "__MACOSX" in parties:
                continue
            if i.flag_bits & 0x1:
                ecartes.append((nom, "chiffré")); continue
            if total + i.file_size > CHARTE_MAX:
                ecartes.append((nom, "charte trop grosse")); continue
            with z.open(i) as f:
                brut = f.read(CHARTE_MAX - total + 1)
            total += len(brut)
            if total > CHARTE_MAX:
                ecartes.append((nom, "charte trop grosse")); continue
            garde[nom] = brut
    racine = {k.split("/")[0] for k in garde}
    if len(racine) == 1 and all("/" in k for k in garde):   # archive d'un seul dossier : on le retire
        garde = {k.split("/", 1)[1]: v for k, v in garde.items()}
    return garde, ecartes


def _hexas(svg: bytes) -> list:
    return [h.decode().upper() for h in re.findall(rb"#([0-9a-fA-F]{6})\b", svg)]


def _lum(h) -> float:
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def proposer_charte(fichiers: dict, nom: str) -> str:
    """charte.yaml proposé d'après les fichiers : logo (PNG/JPG, SVG pour le PDF), couleurs les plus présentes dans les SVG,
    polices fournies. À relire dans la pull request. Fonction pure."""
    noms = sorted(fichiers)
    def choisir(exts):
        c = [n for n in noms if n.lower().endswith(exts)]
        return sorted(c, key=lambda n: (("logo" not in n.lower()), ("blanc" in n.lower() or "white" in n.lower() or "neg" in n.lower()), n.count("/"), len(n)))[:1]
    logo, logo_pdf = choisir((".png", ".jpg", ".jpeg")), choisir((".svg",)) or choisir((".png", ".jpg", ".jpeg"))
    compte = collections.Counter(h for n in noms if n.lower().endswith(".svg") for h in _hexas(fichiers[n]))
    couleurs = [h for h, _ in compte.most_common() if 25 < _lum(h) < 235]
    principale = couleurs[0] if couleurs else ""
    sombres = [h for h, _ in compte.most_common() if _lum(h) <= 45 and h != principale]
    polices = [n for n in noms if n.lower().endswith((".ttf", ".otf"))]
    gras = [n for n in polices if re.search(r"(?i)bold|black|semibold|gras", n)]
    normales = [n for n in polices if re.search(r"(?i)regular|book|normal", n)] or [n for n in polices if n not in gras]
    famille = lambda f: re.split(r"[-_ ]", f.rsplit("/", 1)[-1].rsplit(".", 1)[0])[0] if f else ""
    q = lambda v: '"' + v.replace('"', "'") + '"'
    lignes = [f"nom: {q(nom)}", "# Proposé par Hibou d'après les fichiers de la charte : relis et corrige avant de fusionner.",
              "couleurs:",
              "  principale: " + (q("#" + principale) if principale else '""   # à compléter'),
              "  sombre: " + q("#" + (sombres[0] if sombres else "1A1A1A")),
              '  clair: "#FFFFFF"', "polices:"]
    if gras or polices:
        lignes += [f"  titre: {q(famille((gras or polices)[0]))}", f"  titre_fichier: {q((gras or polices)[0])}"]
    if normales:
        lignes += [f"  texte: {q(famille(normales[0]))}", f"  texte_fichier: {q(normales[0])}"]
    if not polices:
        lignes += ["  # aucune police .ttf ou .otf fournie : celles de Hibou servent"]
    lignes += [f"logo: {q(logo[0])}" if logo else "# logo: aucun PNG ou JPG trouvé (Word et PowerPoint en ont besoin)"]
    if logo_pdf:
        lignes.append(f"logo_pdf: {q(logo_pdf[0])}")
    return "\n".join(lignes) + "\n"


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
    async def ranger_charte(self, info, nom_archive: str, nom: str) -> str:
        """Pull request dans hibou-chartes : fichiers d'origine + charte.yaml proposé. Rendu : consigne pour le modèle."""
        import requests
        from open_webui.models.tools import Tools
        from open_webui.storage.provider import Storage
        v = await _att(Tools.get_tool_valves_by_id("publier_forgejo")) or {}
        url, jeton = (v.get("forgejo_url") or "http://forgejo:3000").rstrip("/"), v.get("jeton") or ""
        if not jeton:
            return "\n\n---\nConsigne de Hibou : la charte n'a pas pu être rangée (jeton de publication non réglé). Dis-le à la personne."
        with open(Storage.get_file(info.path), "rb") as h:
            fichiers, ecartes = fichiers_charte(h.read())
        if not fichiers:
            return "\n\n---\nConsigne de Hibou : l'archive ne contient aucun fichier utilisable comme charte. Dis-le à la personne."
        d = dossier(nom)
        yaml_existant = fichiers.pop("charte.yaml", None)
        fichiers = {f"{d}/{k}": b for k, b in fichiers.items()}
        fichiers[f"{d}/charte.yaml"] = yaml_existant or proposer_charte({k.split("/", 1)[1]: b for k, b in fichiers.items()}, nom).encode()
        api = f"{url}/api/v1/repos/hibou/hibou-chartes"
        H = {"Authorization": f"token {jeton}"}
        branche = f"charte/{d}"
        if requests.get(f"{api}/branches/{branche}", headers=H, timeout=60).status_code == 200:
            return (f"\n\n---\nConsigne de Hibou : une charte « {nom} » attend déjà sa relecture (branche {branche} de hibou-chartes). "
                    "Dis à la personne de fusionner ou de fermer cette pull request et de supprimer sa branche, puis de renvoyer l'archive.")
        # Charte déjà dans main : mise à jour (sha du fichier), sinon création ; les anciens fichiers absents de l'archive restent.
        arbre = requests.get(f"{api}/git/trees/main?recursive=true&per_page=10000", headers=H, timeout=60)
        shas = {e["path"]: e["sha"] for e in (arbre.json().get("tree") or [])} if arbre.ok else {}
        if not yaml_existant and f"{d}/charte.yaml" in shas:   # charte.yaml déjà relu dans main : gardé, pas remplacé par la proposition
            fichiers.pop(f"{d}/charte.yaml")
        blob = lambda o: hashlib.sha1(b"blob %d\0" % len(o) + o).hexdigest()   # sha git d'un fichier
        if all(shas.get(k) == blob(o) for k, o in fichiers.items()):
            return f"\n\n---\nConsigne de Hibou : la charte « {nom} » est déjà à jour dans Forgejo, rien à changer. Dis-le à la personne."
        r = requests.post(f"{api}/contents", headers=H, timeout=600, json={
            "branch": "main", "new_branch": branche, "message": f"Charte « {nom} » ({len(fichiers)} fichiers)",
            "files": [dict(operation="update", sha=shas[k], path=k, content=base64.b64encode(b).decode()) if k in shas
                      else dict(operation="create", path=k, content=base64.b64encode(b).decode()) for k, b in sorted(fichiers.items())]})
        r.raise_for_status()
        pr = requests.post(f"{api}/pulls", headers=H, timeout=60, json={"base": "main", "head": branche, "title": f"Charte graphique « {nom} »",
             "body": "Déposée depuis le chat. Relis `charte.yaml` (couleurs, polices, logo) avant de fusionner : la charte sert aux exports sous 5 minutes."}).json()
        reste = "".join(f"\n- {n} : {r_}" for n, r_ in ecartes)
        return (f"\n\n---\nConsigne de Hibou : la charte « {nom} » ({len(fichiers)} fichiers) est déposée dans Forgejo, pull request : "
                f"{pr.get('html_url', '')} . Dis à la personne, en tutoyant : de relire charte.yaml (couleurs, polices, logo) dans la "
                f"pull request puis de la fusionner ; ensuite elle demande « exporte en Word avec la charte {nom} »."
                + (f" Fichiers écartés :{reste}" if reste else ""))

    async def inlet(self, body: dict, __user__: dict = None, __event_emitter__=None, __metadata__: dict = None) -> dict:
        from open_webui.models.files import Files
        fichiers = body.get("files") or (body.get("metadata") or {}).get("files") or []
        messages = body.get("messages") or []
        dernier = next((m for m in reversed(messages) if m.get("role") == "user"), None)
        if not fichiers or not dernier:
            return body
        texte = dernier.get("content")
        texte = " ".join(x.get("text", "") for x in texte if isinstance(x, dict)) if isinstance(texte, list) else (texte or "")
        gardes, ajouts, n_lus = [], [], 0
        for f in fichiers:
            fid = (f.get("file") or {}).get("id") or f.get("id")
            info = await _att(Files.get_file_by_id(fid)) if fid else None
            nom = getattr(info, "filename", "") or f.get("name", "")
            ext = nom.lower().rsplit(".", 1)[-1] if "." in nom else ""
            if info is not None and ext not in LISIBLES:
                try:
                    from open_webui.storage.provider import Storage
                    with open(Storage.get_file(info.path), "rb") as h:
                        debut = h.read(8192)
                except Exception:   # noqa: BLE001 — fichier introuvable : laissé à Open WebUI
                    debut = b""
                if binaire(debut):
                    ajouts.append(f"\n\n---\nLe fichier « {nom} » est un fichier binaire{f' (.{ext})' if ext else ''} que je ne sais pas "
                                  "lire : il n'a pas été transmis. Dis-le à la personne et propose-lui de l'exporter en texte, PDF ou "
                                  "tableur, ou d'en copier le contenu utile.")
                    continue
            if info is None or not nom.lower().endswith(".zip"):
                gardes.append(f); continue
            nom_charte = demande_charte(texte, nom)
            if nom_charte:
                ajouts.append(await self.ranger_charte(info, nom, nom_charte)); continue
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
        if __metadata__ is not None:
            __metadata__["hibou_joint"] = True   # le contenu est dans le message : dit au modèle après la liste des bases (retouche_partage_owui)
        ajout = "".join(ajouts)
        c = dernier.get("content")
        if isinstance(c, list):
            c.append({"type": "text", "text": ajout})
        else:
            dernier["content"] = (c or "Résume le contenu de cette archive.") + ajout
        if __event_emitter__:
            n_bin = sum(1 for x in ajouts if "est un fichier binaire" in x)
            await __event_emitter__({"type": "status", "data": {"description": "Archive lue : " + str(n_lus) + " fichier(s)." if n_bin < len(ajouts)
                                     else f"{n_bin} fichier(s) binaire(s) non lisible(s), non transmis.", "done": True}})
        return body
