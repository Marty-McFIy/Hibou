"""
title: Exporter un document
author: Hibou
version: 0.6.5
description: Crée un fichier Word, PDF, PowerPoint, Excel ou Markdown à partir du texte rédigé et le propose au téléchargement dans le chat.
"""
# Hors ligne : python-docx, python-pptx et openpyxl sont dans l’image d’Open WebUI ; fpdf2 (PDF) est livré
# par le bundle dans /app/hibou-py. Le fichier appartient à la personne qui le demande : elle seule le voit.
import io, re, sys, unicodedata, uuid

sys.path.append("/app/hibou-py")

# Jetons de la charte Hibou. Document imprimé (Word, PDF) : thème Brume sur papier ; présentation : thème Nuit.
# Le code est un terminal : toujours nuit, dans les deux thèmes.
NUIT, BRUME, AMBRE = (0x0F, 0x14, 0x20), (0xE9, 0xE4, 0xD8), (0xF2, 0xB5, 0x44)
TEXTE_DOUX, FILET_FORT, ACCENT_FONCE = (0x4A, 0x54, 0x68), (0x78, 0x72, 0x62), (0x8A, 0x5F, 0x0A)   # thème Brume
PIERRE = (0x8A, 0x93, 0xA6)                                                                       # texte-doux Nuit
TITRE, TEXTE, CODE = "Fraunces", "Inter", "JetBrains Mono"
POLICES_CHARTE = "/app/backend/open_webui/static/hibou/"
# Modèles Word et PowerPoint (0.11.0) : modele.docx / modele.pptx = celui choisi à la préparation (entreprise ou style prêt à
# l’emploi), styles/<style>.docx|pptx = les quatre styles de Hibou. Absents : rendu de la charte ci-dessous, comme avant.
MODELES = "/app/hibou-modeles"
STYLES = ("hibou", "classique", "moderne", "sobre")
LIBELLES = {"procedure": "Procédure", "fiche-technique": "Fiche technique", "guide-utilisateur": "Guide utilisateur",
            "architecture": "Document d’architecture", "decision": "Décision d’architecture", "compte-rendu": "Compte rendu"}


CHARTES = MODELES + "/chartes"   # 0.16.0 (#44) : chartes d’entreprise, un dossier par charte avec charte.yaml (dépôt hibou-chartes)


def couleur(v, defaut):
    """« #C8102E » ou « C8102E » → (200, 16, 46) ; valeur absente ou mal écrite → défaut. Fonction pure."""
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(v or "").strip())
    return tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4)) if m else defaut


def lire_charte(yaml_texte: str, dossier: str = "") -> dict:
    """charte.yaml → jetons {NUIT, BRUME, AMBRE, TITRE, TEXTE, logo, polices}. Valeur absente : celle de Hibou. Fonction pure."""
    import os, yaml
    c = yaml.safe_load(yaml_texte) or {}
    col, pol = c.get("couleurs") or {}, c.get("polices") or {}
    dans = lambda f: os.path.normpath(os.path.join(dossier, f)) if f and not os.path.isabs(str(f)) and ".." not in str(f).replace("\\", "/").split("/") else ""
    return {"nom": str(c.get("nom") or os.path.basename(dossier)),
            "NUIT": couleur(col.get("sombre"), NUIT), "BRUME": couleur(col.get("clair"), BRUME),
            "AMBRE": couleur(col.get("principale"), AMBRE),
            "TITRE": str(pol.get("titre") or TITRE), "TEXTE": str(pol.get("texte") or TEXTE),
            "logo": dans(c.get("logo")), "logo_pdf": dans(c.get("logo_pdf") or c.get("logo")),
            "police_titre": dans(pol.get("titre_fichier")), "police_texte": dans(pol.get("texte_fichier"))}


def nom_charte(n: str) -> str:
    """Nom de dossier d’une charte : minuscules sans accents, tirets. Fonction pure."""
    n = unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", n).strip("-")


def charte(style: str):
    """Charte d’entreprise demandée par son nom (dossier ou champ nom), sinon None."""
    import os
    voulu = nom_charte(style)
    if not voulu or voulu in STYLES or not os.path.isdir(CHARTES):
        return None
    for d in sorted(os.listdir(CHARTES)):
        f = os.path.join(CHARTES, d, "charte.yaml")
        if os.path.isfile(f):
            try:
                ch = lire_charte(open(f, encoding="utf-8").read(), os.path.join(CHARTES, d))
            except Exception as e:   # YAML mal formé : message clair plutôt qu’un échec muet de l’outil
                if voulu == nom_charte(d):
                    raise ChartIllisible(f"{d}/charte.yaml est mal écrit ({e.__class__.__name__} : {str(e).splitlines()[0][:120]}). "
                                         "Corrige-le dans le dépôt hibou-chartes (modèle dans son README).")
                continue
            if voulu in (nom_charte(d), nom_charte(ch["nom"])):
                return ch
    return None


class ChartIllisible(Exception):
    pass


def charte_par_defaut():
    """0.22.0 : charte appliquée sans qu’on la nomme : celle marquée « defaut: true », ou la seule du dépôt. Sinon None."""
    import os, yaml
    ds = chartes_disponibles()
    for d in ds:
        try:
            if (yaml.safe_load(open(os.path.join(CHARTES, d, "charte.yaml"), encoding="utf-8")) or {}).get("defaut") is True:
                return charte(d)
        except yaml.YAMLError:
            continue
    return charte(ds[0]) if len(ds) == 1 else None


def chartes_sans_yaml() -> list:
    """Dossiers de hibou-chartes sans charte.yaml : la charte n’est pas utilisable, on le dit au lieu de l’ignorer."""
    import os
    return sorted(d for d in os.listdir(CHARTES) if not d.startswith(".") and os.path.isdir(os.path.join(CHARTES, d))
                  and not os.path.isfile(os.path.join(CHARTES, d, "charte.yaml"))) if os.path.isdir(CHARTES) else []


# ─── Charte jointe à la conversation (0.22.0) ──────────────────────────────────────────────────────────────────────────
# Guide de charte en PDF, Word ou PowerPoint, logo en image, polices : lus tels quels, sans passer par hibou-chartes.
EXT_CHARTE = (".pdf", ".docx", ".pptx", ".png", ".jpg", ".jpeg", ".svg", ".ttf", ".otf")
MOTS_CHARTE = re.compile(r"(?i)charte|graphi|brand|identit|logo|guide.?de.?style|style.?guide")


def est_charte(nom: str, texte: str = "") -> bool:
    """Fichier joint qui ressemble à une charte : par son nom, ou un document qui parle de charte graphique. Fonction pure."""
    n = (nom or "").lower()
    return n.endswith(EXT_CHARTE) and (bool(MOTS_CHARTE.search(n)) or n.endswith((".ttf", ".otf"))
                                       or bool(re.search(r"(?i)charte graphique|identité visuelle|brand guide", texte[:20000])))


def _lum(c) -> float:
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def _hexas_texte(t: str) -> list:
    """Couleurs écrites dans le guide : #C8102E, ou « RVB 200 16 46 » / « RGB 200, 16, 46 ». Fonction pure."""
    out = ["#" + h.upper() for h in re.findall(r"#([0-9A-Fa-f]{6})\b", t)]
    for r, g, b in re.findall(r"(?i)\b(?:RVB|RGB)\s*:?\s*\(?(\d{1,3})[\s,;/]+(\d{1,3})[\s,;/]+(\d{1,3})", t):
        if max(int(r), int(g), int(b)) <= 255:
            out.append("#%02X%02X%02X" % (int(r), int(g), int(b)))
    return out


def _famille(police: str) -> str:
    """« ABCDEF+Montserrat-Bold » → « Montserrat ». Fonction pure."""
    p = re.sub(r"^[A-Z]{6}\+", "", police or "").lstrip("/")
    return re.split(r"[-_,]", p)[0].strip()


def lire_guide(nom: str, donnees: bytes) -> dict:
    """Ce qu’un fichier joint apporte : texte, couleurs, polices, images (logo possible)."""
    import zipfile
    n = nom.lower()
    r = {"texte": "", "couleurs": [], "polices": [], "images": [], "fichiers_police": []}
    if n.endswith((".png", ".jpg", ".jpeg", ".svg")):
        r["images"].append((nom, donnees))
    elif n.endswith((".ttf", ".otf")):
        r["fichiers_police"].append((nom, donnees))
    elif n.endswith((".docx", ".pptx")):
        z = zipfile.ZipFile(io.BytesIO(donnees))
        xml = " ".join(z.read(f).decode("utf-8", "replace") for f in z.namelist() if f.endswith(".xml") and ("theme" in f or "document" in f or "slide" in f))
        r["texte"] = re.sub(r"<[^>]+>", " ", xml)
        theme = " ".join(z.read(f).decode("utf-8", "replace") for f in z.namelist() if "theme/theme" in f)
        for role in ("accent1", "dk2", "accent2"):
            m = re.search(rf"<a:{role}>\s*<a:srgbClr val=\"([0-9A-Fa-f]{{6}})\"", theme)
            if m:
                r["couleurs"].append("#" + m.group(1).upper())
        r["polices"] += [m for m in re.findall(r"<a:(?:major|minor)Font>\s*<a:latin typeface=\"([^\"]+)\"", theme) if m]
        r["images"] += [(f.rsplit("/", 1)[-1], z.read(f)) for f in z.namelist() if re.search(r"/media/.+\.(png|jpe?g)$", f, re.I)]
    elif n.endswith(".pdf"):
        from pypdf import PdfReader
        pdf = PdfReader(io.BytesIO(donnees))
        r["texte"] = "\n".join((pg.extract_text() or "") for pg in pdf.pages[:20])
        for pg in pdf.pages[:5]:
            for f in ((pg.get("/Resources") or {}).get("/Font") or {}).values():
                bf = str(f.get_object().get("/BaseFont", ""))
                if bf:
                    r["polices"].append(_famille(bf))
            try:
                r["images"] += [(im.name, im.data) for im in pg.images if im.name.lower().endswith((".png", ".jpg", ".jpeg"))]
            except Exception:   # image d’un codage non pris en charge : ignorée
                pass
    r["couleurs"] = _hexas_texte(r["texte"]) + r["couleurs"]
    return r


def couleurs_image(donnees: bytes) -> list:
    """Couleurs dominantes d’un logo (hors blanc, noir et gris). Pillow est dans l’image d’Open WebUI."""
    from PIL import Image
    im = Image.open(io.BytesIO(donnees)).convert("RGBA").resize((64, 64))
    vues = [(n, c[:3]) for n, c in (im.getcolors(64 * 64) or []) if c[3] > 128]
    vives = [(n, c) for n, c in vues if 30 < _lum(c) < 225 and max(c) - min(c) > 40]
    return ["#%02X%02X%02X" % c for n, c in sorted(vives, reverse=True)[:3]]


def charte_jointe(fichiers: list, cache: str) -> dict:
    """[(nom, octets)] des fichiers joints → charte (mêmes clés que lire_charte), fichiers rangés dans cache. None si rien d’utile."""
    import collections, hashlib, os
    lus = [(n, lire_guide(n, b)) for n, b in fichiers]
    couleurs = collections.Counter(c for _, r in lus for c in r["couleurs"])
    images = [i for _, r in lus for i in r["images"]]
    logo = sorted(images, key=lambda i: (("logo" not in i[0].lower()), -len(i[1]) if len(i[1]) < 2_000_000 else 0))[:1]
    if logo and not couleurs:
        try:
            couleurs.update(couleurs_image(logo[0][1]))
        except Exception:
            pass
    vives = [c for c, _ in couleurs.most_common() if 30 < _lum(couleur(c, (0, 0, 0))) < 225]
    sombres = [c for c, _ in couleurs.most_common() if _lum(couleur(c, (255, 255, 255))) <= 60]
    polices = [p for _, r in lus for p in r["polices"] if p and not re.search(r"(?i)symbol|wingding|dejavu", p)]
    fpol = [f for _, r in lus for f in r["fichiers_police"]]
    if not (vives or logo or polices or fpol):
        return None
    d = os.path.join(cache, hashlib.sha1(b"".join(b for _, b in fichiers)).hexdigest()[:16])
    os.makedirs(d, exist_ok=True)
    q = lambda v: '"' + str(v).replace('"', "'") + '"'
    y = ["nom: " + q(os.path.splitext(fichiers[0][0])[0][:60]), "# Lue par Hibou dans les fichiers joints au chat.", "couleurs:"]
    if vives:
        y.append("  principale: " + q(vives[0]))
    if sombres:
        y.append("  sombre: " + q(sombres[0]))
    y.append("polices:")
    gras = [f for f, _ in fpol if re.search(r"(?i)bold|black|semibold|gras", f)]
    for n, b in fpol:
        open(os.path.join(d, os.path.basename(n)), "wb").write(b)
    if polices:
        y.append("  titre: " + q(polices[0]))
        y.append("  texte: " + q(polices[1] if len(polices) > 1 else polices[0]))
    if fpol:
        y.append("  titre_fichier: " + q(os.path.basename((gras or [fpol[0][0]])[0])))
        y.append("  texte_fichier: " + q(os.path.basename(next((f for f, _ in fpol if f not in gras), fpol[0][0]))))
    if logo:
        ext = os.path.splitext(logo[0][0])[1].lower() or ".png"
        open(os.path.join(d, "logo" + ext), "wb").write(logo[0][1])
        y.append("logo: " + q("logo" + ext))
    texte = "\n".join(y) + "\n"
    open(os.path.join(d, "charte.yaml"), "w", encoding="utf-8").write(texte)
    ch = lire_charte(texte, d)
    ch["dossier"], ch["yaml"] = d, texte
    return ch


async def fichiers_joints(files=None, chat_id: str = "") -> list:
    """[(nom, octets)] des fichiers joints à la conversation qui ressemblent à une charte (message en cours et précédents)."""
    import inspect
    from open_webui.models.files import Files
    from open_webui.storage.provider import Storage
    att = lambda x: x if not inspect.isawaitable(x) else x
    vus, ids, exclus = set(), [], set()
    for f in files or []:
        ids.append((f.get("file") or {}).get("id") or f.get("id"))
    if chat_id:
        try:
            from open_webui.models.chats import Chats
            c = Chats.get_chat_by_id(chat_id)
            c = await c if inspect.isawaitable(c) else c
            # Seulement ce que la personne a joint : les exports de Hibou (Word, PDF) sont attachés à ses réponses et
            # portent sa propre charte, ils ne doivent pas s’y mêler (N122).
            for m in ((c.chat or {}).get("history") or {}).get("messages", {}).values() if c else []:
                if m.get("role") != "user":
                    exclus.update((f.get("file") or {}).get("id") or f.get("id") for f in (m.get("files") or []))
                    continue
                ids += [(f.get("file") or {}).get("id") or f.get("id") for f in (m.get("files") or [])]
        except Exception:
            pass
    out = []
    for i in ids:
        if not i or i in vus or i in exclus:
            continue
        vus.add(i)
        info = Files.get_file_by_id(i)
        info = await info if inspect.isawaitable(info) else info
        nom = getattr(info, "filename", "") or ""
        if not info or not nom.lower().endswith(EXT_CHARTE):
            continue
        try:
            b = open(Storage.get_file(info.path), "rb").read()
        except Exception:
            continue
        texte = ""
        if nom.lower().endswith((".pdf", ".docx", ".pptx")) and not MOTS_CHARTE.search(nom):
            try:
                texte = lire_guide(nom, b)["texte"]
            except Exception:
                continue
        if est_charte(nom, texte):
            out.append((nom, b))
    return out


def chartes_disponibles() -> list:
    import os
    return sorted(d for d in os.listdir(CHARTES) if os.path.isfile(os.path.join(CHARTES, d, "charte.yaml"))) if os.path.isdir(CHARTES) else []


def avec_charte(ch, rendu, titre, md):
    """Rendu avec les jetons de la charte à la place de ceux de Hibou. Le rendu est synchrone : aucun autre export ne s’intercale."""
    g = globals()
    garde = {k: g[k] for k in ("NUIT", "BRUME", "AMBRE", "TITRE", "TEXTE")}
    g.update({k: ch[k] for k in garde}); g["CHARTE_EN_COURS"] = ch
    try:
        return rendu(titre, md)
    finally:
        g.update(garde); g["CHARTE_EN_COURS"] = None


CHARTE_EN_COURS = None


def logo_charte(cle="logo"):
    import os
    ch = CHARTE_EN_COURS
    return ch[cle] if ch and ch.get(cle) and os.path.isfile(ch[cle]) else ""


def hexa(c):
    return "%02X%02X%02X" % c


def polices_pdf():
    """TTF des polices de la charte, convertis une fois depuis ses woff2 (fontTools + brotli, livrés par le bundle).
    Fraunces et Inter sont variables : on fige la taille optique et la graisse. Repli sur DejaVu si la conversion échoue."""
    import os
    cache = "/app/backend/data/cache/hibou-polices/"
    voulues = {"titre": "Fraunces-500.ttf", "texte": "Inter-400.ttf", "texte-gras": "Inter-600.ttf", "code": "JetBrainsMono-500.ttf"}
    try:
        if not all(os.path.exists(cache + f) for f in voulues.values()):
            from fontTools.ttLib import TTFont
            from fontTools.varLib import instancer
            os.makedirs(cache, exist_ok=True)
            for source, axes, cible in (("Fraunces-variable", {"wght": 500, "opsz": 24}, "Fraunces-500.ttf"), ("Inter-variable", {"wght": 400, "opsz": 14}, "Inter-400.ttf"),
                                        ("Inter-variable", {"wght": 600, "opsz": 14}, "Inter-600.ttf"), ("JetBrainsMono-500", {}, "JetBrainsMono-500.ttf")):
                f = TTFont(POLICES_CHARTE + source + ".woff2"); f.flavor = None
                if "fvar" in f:
                    noms = {a.axisTag for a in f["fvar"].axes}
                    f = instancer.instantiateVariableFont(f, {k: v for k, v in axes.items() if k in noms})
                f.save(cache + cible)
        return {k: cache + v for k, v in voulues.items()}
    except Exception:
        d = "/usr/share/fonts/truetype/dejavu/"
        return {"titre": d + "DejaVuSerif-Bold.ttf", "texte": d + "DejaVuSans.ttf", "texte-gras": d + "DejaVuSans-Bold.ttf", "code": d + "DejaVuSansMono.ttf"}


FORMATS = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "md": "text/markdown",
}


def blocs(md: str, titre: str = ""):
    """Markdown simple -> blocs (type, valeur) : titre, puce, numero, code, tableau, texte."""
    lignes = md.replace("\r\n", "\n").split("\n")
    if lignes and lignes[0].strip() == "---":  # en-tête YAML des documents Hibou : pas dans le fichier exporté
        fin = next((i for i, l in enumerate(lignes[1:], 1) if l.strip() == "---"), 0)
        lignes = lignes[fin + 1:]
    i, para = 0, []

    def vider():
        if para:
            yield ("texte", " ".join(para))
            para.clear()

    while i < len(lignes):
        l = lignes[i]
        if re.match(r"^\s*(`{3,}|~{3,})", l):
            yield from vider()
            j = i + 1
            while j < len(lignes) and not re.match(r"^\s*(`{3,}|~{3,})\s*$", lignes[j]):
                j += 1
            langue = l.strip().lstrip("`~").strip().lower()
            yield ("schema" if langue == "mermaid" else "code", "\n".join(lignes[i + 1:j]))
            i = j + 1
            continue
        if l.lstrip().startswith("|"):
            yield from vider()
            rangs = []
            while i < len(lignes) and lignes[i].lstrip().startswith("|"):
                cellules = [c.strip() for c in lignes[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cellules if c):
                    rangs.append(cellules)
                i += 1
            yield ("tableau", rangs)
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", l)
        if m and m.group(2).strip().lower() == titre.strip().lower():
            yield from vider()
            titre = ""   # une seule fois
        elif m:
            yield from vider()
            yield ("titre", (len(m.group(1)), m.group(2).strip()))
        elif re.match(r"^\s*[-*+]\s+", l):
            yield from vider()
            yield ("puce", re.sub(r"^\s*[-*+]\s+", "", l))
        elif re.match(r"^\s*\d+[.)]\s+", l):
            yield from vider()
            yield ("numero", re.sub(r"^\s*(\d+)[.)]\s+", r"\1. ", l))
        elif not l.strip():
            yield from vider()
        else:
            para.append(l.strip())
        i += 1
    yield from vider()


def segments(texte: str):
    """« **gras** » et « `code` » dans une ligne -> [(texte, gras, code)]."""
    for m in re.finditer(r"\*\*(.+?)\*\*|`([^`]+)`|([^*`]+|[*`])", texte):
        if m.group(1) is not None:
            yield m.group(1), True, False
        elif m.group(2) is not None:
            yield m.group(2), False, True
        else:
            yield m.group(3), False, False


def brut(texte: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*|`([^`]+)`", lambda m: m.group(1) or m.group(2), texte)


def entete(md: str) -> dict:
    """Champs de l’en-tête YAML d’un document Hibou (modele, titre, reference, version, valideur…). Fonction pure."""
    m = re.match(r"\s*---\s*\n(.*?)\n---", md, flags=re.S)
    return {k.strip().lower(): v.strip().strip("\"'") for k, v in re.findall(r"^([A-Za-z_]+):\s*(.*)$", m.group(1), flags=re.M)} if m else {}


RENDU_SCHEMAS = "http://rendu-schemas:8090/png"   # 0.16.0 (#45) : mermaid-cli de docs-builder, sur forge, hors ligne


def schema_png(source: str) -> bytes:
    """Image PNG d'un schéma Mermaid, ou b"" si le rendu échoue (le schéma reste alors en code)."""
    import urllib.request
    try:
        r = urllib.request.urlopen(urllib.request.Request(RENDU_SCHEMAS, data=source.encode(), method="POST"), timeout=60)
        png = r.read()
        return png if png.startswith(b"\x89PNG") else b""
    except Exception:  # noqa: BLE001
        return b""


def blocs_rendus(md: str, titre: str = "", rendu=None):
    """blocs(), avec chaque schéma Mermaid devenu ("image", png) ; rendu impossible : ("code", source)."""
    rendu = rendu or schema_png
    for genre, v in blocs(md, titre):
        if genre == "schema":
            png = rendu(v)
            yield ("image", png) if png else ("code", v)
        else:
            yield genre, v


def valeurs_modele(titre: str, md: str, auteur: str = "", aujourd_hui=None) -> dict:
    """Champs du contrat des modèles ({{TITRE}}…) d’après le titre, l’en-tête YAML et la personne. Fonction pure."""
    import datetime
    e = entete(md)
    jour = aujourd_hui or datetime.date.today()
    return {"TITRE": titre, "SOUS_TITRE": e.get("sous_titre") or LIBELLES.get(e.get("modele", ""), ""),
            "REFERENCE": e.get("reference", ""), "VERSION": e.get("version", "1.0"), "DATE": jour.strftime("%d/%m/%Y"),
            "AUTEUR": e.get("auteur") or auteur, "VALIDEUR": e.get("valideur", "")}


def modele(format: str, style: str = "") -> str:
    """Chemin du modèle à remplir : style demandé s’il existe, sinon celui de l’installation ; "" s’il n’y en a pas."""
    import os
    style = (style or "").strip().lower()
    for chemin in ([f"{MODELES}/styles/{style}.{format}"] if style in STYLES else []) + [f"{MODELES}/modele.{format}"]:
        if os.path.isfile(chemin):
            return chemin
    return ""


def remplacer_champs(paragraphes, valeurs):
    for p in paragraphes:
        if "{{" not in p.text:
            continue
        for r in p.runs:
            for k, v in valeurs.items():
                r.text = r.text.replace("{{%s}}" % k, v)
        if "{{" in p.text and p.runs:   # champ coupé entre deux morceaux : le paragraphe est réécrit dans le premier
            t = p.text
            for k, v in valeurs.items():
                t = t.replace("{{%s}}" % k, v)
            p.runs[0].text = t
            for r in p.runs[1:]:
                r.text = ""
        if "{{" in p.text:   # champ inconnu : laissé vide
            for r in p.runs:
                r.text = re.sub(r"\{\{[A-Z_]+\}\}", "", r.text)


def tous_paragraphes(conteneur):
    yield from conteneur.paragraphs
    for t in conteneur.tables:
        for ligne in t.rows:
            for c in ligne.cells:
                yield from tous_paragraphes(c)


def remplir_docx(chemin, titre, md, valeurs):
    """Contrat des modèles Word : champs {{…}} partout, document à la place du paragraphe {{CONTENU}}, styles du modèle."""
    from docx import Document
    doc = Document(chemin)
    st = [x.name for x in doc.styles]
    code = next((n for n in st if n.startswith("Code")), None)
    tableau = next((n for n in st if n.startswith("Tableau")), "Table Grid" if "Table Grid" in st else None)
    style = lambda n, defaut="Normal": n if n in st else defaut
    cible = next((p for p in doc.paragraphs if "{{CONTENU}}" in p.text), None)
    if cible is None:   # modèle sans {{CONTENU}} : document ajouté à la fin
        cible = doc.add_paragraph("{{CONTENU}}")

    def avant(el):
        cible._p.addprevious(el)

    def ecrire(p, texte):
        for t, gras, mono in segments(texte):
            r = p.add_run(t)
            r.bold = gras or None
            if mono:
                r.font.name = doc.styles[code].font.name if code else CODE
    morceaux = list(blocs_rendus(md, titre))
    # Sections en « ## » sous le titre du document (déjà sur la page de garde) : remontées en Titre 1.
    haut = min((v[0] for g, v in morceaux if g == "titre"), default=1)
    for genre, v in morceaux:
        if genre == "titre":
            p = doc.add_paragraph(brut(v[1]), style=style(f"Heading {min(v[0] - haut + 1, 3)}"))
        elif genre in ("texte", "puce", "numero"):
            p = doc.add_paragraph(style=style({"texte": "Normal", "puce": "List Bullet", "numero": "List Number"}[genre]))
            ecrire(p, re.sub(r"^\d+\.\s+", "", v) if genre == "numero" and "List Number" in st else v)
        elif genre == "code":
            for ligne in v.split("\n"):
                p = doc.add_paragraph(ligne, style=code or "Normal")
                avant(p._p)
            p = doc.add_paragraph()
        elif genre == "image":
            from docx.shared import Cm
            p = doc.add_paragraph()
            p.add_run().add_picture(io.BytesIO(v), width=Cm(16))
        elif genre == "tableau" and v:
            n = max(len(r) for r in v)
            t = doc.add_table(rows=len(v), cols=n)
            if tableau:
                t.style = doc.styles[tableau]
            for i, rang in enumerate(v):
                for j, c in enumerate(rang):
                    cel = t.cell(i, j)
                    cel.text = ""
                    ecrire(cel.paragraphs[0], c)
            avant(t._tbl)
            p = doc.add_paragraph()
        else:
            continue
        avant(p._p)
    cible._p.getparent().remove(cible._p)
    paragraphes = list(tous_paragraphes(doc))
    for sec in doc.sections:
        for hf in (sec.header, sec.footer, sec.first_page_header, sec.first_page_footer, sec.even_page_header, sec.even_page_footer):
            if not hf.is_linked_to_previous:
                paragraphes += list(tous_paragraphes(hf))
    remplacer_champs(paragraphes, valeurs)
    doc.core_properties.title, doc.core_properties.author, doc.core_properties.comments = titre, valeurs.get("AUTEUR", ""), ""
    sortie = io.BytesIO()
    doc.save(sortie)
    return sortie.getvalue()


def image_diapo(prs, d, png):
    """Image centrée sous le titre, à la plus grande taille qui tient. Zones de texte vides retirées."""
    from pptx.util import Emu
    from PIL import Image
    for ph in list(d.placeholders)[1:]:
        ph._element.getparent().remove(ph._element)
    l, h = Image.open(io.BytesIO(png)).size
    haut = Emu(int(prs.slide_height * 0.22)); dispo_l, dispo_h = int(prs.slide_width * 0.9), int(prs.slide_height * 0.72)
    k = min(dispo_l / l, dispo_h / h)
    d.shapes.add_picture(io.BytesIO(png), Emu(int((prs.slide_width - l * k) / 2)), haut, Emu(int(l * k)), Emu(int(h * k)))


def notes_diapo(diapo, genre, v) -> bool:
    """« > à dire » sous une diapositive : dans les notes du présentateur, pas à l’écran (N777)."""
    if genre != "texte" or not v.startswith(">"):
        return False
    t = diapo.notes_slide.notes_text_frame
    t.text = (t.text + "\n" + brut(re.sub(r"(^|\s)>\s*", " ", v)).strip()).strip()
    return True


def remplir_pptx(chemin, titre, md, valeurs):
    """Contrat des modèles PowerPoint : diapositives d’exemple retirées, « Titre » puis « Titre et contenu » par titre de niveau 1 ou 2."""
    from pptx import Presentation
    from pptx.oxml.ns import qn
    from pptx.util import Emu, Pt
    from lxml import etree
    prs = Presentation(chemin)
    style_tableau = next((e.text for d in prs.slides for e in d._element.iter(qn("a:tableStyleId"))), None)
    for d in list(prs.slides._sldIdLst):
        prs.part.drop_rel(d.rId)
        prs.slides._sldIdLst.remove(d)
    dispo = lambda noms, i: next((l for l in prs.slide_layouts if l.name in noms), prs.slide_layouts[i])
    titre_l, contenu_l = dispo(("Title Slide", "Titre"), 0), dispo(("Title and Content", "Titre et contenu"), 1)
    d = prs.slides.add_slide(titre_l)
    d.shapes.title.text = titre
    if len(d.placeholders) > 1:
        d.placeholders[1].text = " · ".join(x for x in (valeurs.get("SOUS_TITRE"), valeurs.get("DATE")) if x)
    sections, courante = [], None
    for genre, v in blocs_rendus(md, titre):
        if genre == "titre" and v[0] <= 2:
            courante = [brut(v[1]), []]
            sections.append(courante)
            continue
        if courante is None:
            courante = [titre, []]
            sections.append(courante)
        courante[1].append((genre, v))
    eclatees = []   # un schéma : sa propre diapositive, après celle de sa section
    for nom, contenu in sections:
        eclatees.append([nom, [(g, v) for g, v in contenu if g != "image"]])
        eclatees += [[nom, [("image_seule", v)]] for g, v in contenu if g == "image"]
    sections = eclatees
    for nom, contenu in sections:
        d = prs.slides.add_slide(contenu_l)
        d.shapes.title.text = nom
        if contenu and contenu[0][0] == "image_seule":
            image_diapo(prs, d, contenu[0][1])
            continue
        corps = d.placeholders[1] if len(d.placeholders) > 1 else None
        if corps is None:
            continue
        tf, premier = corps.text_frame, True
        tableaux = [v for g, v in contenu if g == "tableau" and v]
        for genre, v in contenu:
            if genre == "tableau" or notes_diapo(d, genre, v):
                continue
            lignes = v.split("\n")[:12] if genre == "code" else [v[1] if genre == "titre" else v]
            for l in lignes:
                p = tf.paragraphs[0] if premier else tf.add_paragraph()
                premier = False
                for t, gras, mono in ([(l, False, True)] if genre == "code" else segments(l)):
                    r = p.add_run()
                    r.text = t
                    r.font.bold = (gras or genre == "titre") or None
                    if mono:
                        r.font.name = "Consolas"
                if genre in ("code", "texte"):
                    etree.SubElement(p._p.get_or_add_pPr(), qn("a:buNone"))
                if genre == "code":
                    p.level = 1
                    for r in p.runs:
                        r.font.size = Pt(14)
        if tableaux:
            x, y, l, h = corps.left, corps.top, corps.width, corps.height
            if premier:
                corps._element.getparent().remove(corps._element)
            else:
                corps.height = Emu(int(h * 0.35)); y += int(h * 0.38); h = int(h * 0.6)
            t = tableaux[0]
            n = max(len(r) for r in t)
            gf = d.shapes.add_table(len(t), n, x, y, l, Emu(min(h, 420000 * len(t))))
            if style_tableau:
                gf.table._tbl.tblPr.find(qn("a:tableStyleId")).text = style_tableau
            for i, rang in enumerate(t):
                for j, c in enumerate(rang):
                    cel = gf.table.cell(i, j)
                    cel.text = brut(c)
                    for r in cel.text_frame.paragraphs[0].runs:
                        r.font.size = Pt(14)
    prs.core_properties.title, prs.core_properties.author, prs.core_properties.comments = titre, valeurs.get("AUTEUR", ""), ""
    sortie = io.BytesIO()
    prs.save(sortie)
    return sortie.getvalue()


def en_docx(titre, md):
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    def fond(element, couleur):  # trame d’un paragraphe ou d’une cellule
        pr = element.get_or_add_pPr() if hasattr(element, "get_or_add_pPr") else element.get_or_add_tcPr()
        shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), hexa(couleur)); pr.append(shd)

    doc = Document()
    doc.core_properties.title = titre
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size, normal.font.color.rgb = TEXTE, Pt(11), RGBColor(*NUIT)
    for nom in ("Title", "Heading 1", "Heading 2", "Heading 3", "Heading 4"):
        st = doc.styles[nom]
        st.font.name, st.font.color.rgb, st.font.bold = TITRE, RGBColor(*NUIT), True
    if logo_charte().lower().endswith((".png", ".jpg", ".jpeg")):
        from docx.shared import Cm
        doc.sections[0].header.paragraphs[0].add_run().add_picture(logo_charte(), height=Cm(1.5))
    doc.add_heading(titre, 0)
    for genre, v in blocs_rendus(md, titre):
        if genre == "titre":
            doc.add_heading(brut(v[1]), min(v[0], 4))
        elif genre in ("texte", "puce", "numero"):
            p = doc.add_paragraph(style={"texte": None, "puce": "List Bullet", "numero": None}[genre])
            for t, gras, code in segments(v):
                r = p.add_run(t)
                r.bold = gras
                if code:
                    r.font.name = CODE
        elif genre == "image":
            from docx.shared import Cm
            doc.add_paragraph().add_run().add_picture(io.BytesIO(v), width=Cm(16))
        elif genre == "code":  # terminal : nuit, texte brume
            p = doc.add_paragraph()
            fond(p._p, NUIT)
            r = p.add_run(v)
            r.font.name, r.font.size, r.font.color.rgb = CODE, Pt(9), RGBColor(*BRUME)
        elif genre == "tableau" and v:
            n = max(len(r) for r in v)
            t = doc.add_table(rows=len(v), cols=n)
            t.style = "Table Grid"
            for i, rang in enumerate(v):
                for j, c in enumerate(rang):
                    cel = t.cell(i, j)
                    cel.text = brut(c)
                    if i == 0:  # en-tête : accent, texte sur-accent
                        fond(cel._tc, AMBRE)
                        for r in cel.paragraphs[0].runs:
                            r.bold, r.font.color.rgb = True, RGBColor(*NUIT)
    sortie = io.BytesIO()
    doc.save(sortie)
    return sortie.getvalue()


def en_pdf(titre, md):
    from fpdf import FPDF
    from fpdf.fonts import FontFace
    import os
    pol = polices_pdf()
    ch = CHARTE_EN_COURS or {}
    for cle, f in (("titre", ch.get("police_titre")), ("texte", ch.get("police_texte"))):
        if f and os.path.isfile(f) and f.lower().endswith((".ttf", ".otf")):
            pol[cle] = f
            if cle == "texte":
                pol["texte-gras"] = f
    pdf = FPDF(format="A4")
    pdf.add_font("Titre", "", pol["titre"])
    pdf.add_font("Texte", "", pol["texte"]); pdf.add_font("Texte", "B", pol["texte-gras"])
    pdf.add_font("Code", "", pol["code"])
    pdf.set_title(titre)
    pdf.set_auto_page_break(True, 18)
    pdf.add_page()
    pdf.set_fill_color(*AMBRE)
    pdf.rect(0, 0, 210, 4, "F")
    for cle in ("logo_pdf", "logo"):   # SVG avec du texte dans une police inconnue de fpdf : repli sur le logo d'origine
        try:
            if logo_charte(cle):
                i = pdf.image(logo_charte(cle), x=160, y=8, w=35)
                pdf.set_y(12 + getattr(i, "rendered_height", 22))   # titre sous le logo, pas dessous
            break
        except Exception:
            continue
    pdf.set_font("Titre", "", 24)
    pdf.set_text_color(*NUIT)
    pdf.multi_cell(0, 11, titre, align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    for genre, v in blocs_rendus(md, titre):
        pdf.set_text_color(*NUIT)
        if genre == "titre":
            pdf.ln(3)
            pdf.set_font("Titre", "", {1: 18, 2: 15, 3: 13}.get(v[0], 12))
            pdf.multi_cell(0, 8, brut(v[1]), align="L", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        elif genre in ("texte", "puce", "numero"):
            pdf.set_font("Texte", "", 11)
            texte = re.sub(r"`([^`]+)`", r"\1", v)
            if genre != "texte":
                pdf.set_x(pdf.l_margin + 5)
                texte = ("• " if genre == "puce" else "") + texte
            pdf.multi_cell(0, 6, texte, markdown=True, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        elif genre == "image":
            pdf.ln(2)
            pdf.image(io.BytesIO(v), w=pdf.epw)
            pdf.ln(2)
        elif genre == "code":  # terminal : nuit, texte brume
            pdf.set_font("Code", "", 9)
            pdf.set_fill_color(*NUIT)
            pdf.set_text_color(*BRUME)
            pdf.multi_cell(0, 5.5, v, fill=True, padding=(2, 3), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
        elif genre == "tableau" and v:
            pdf.set_font("Texte", "", 9)
            pdf.set_fill_color(255, 255, 255)
            pdf.set_draw_color(*FILET_FORT)
            n = max(len(r) for r in v)
            with pdf.table(headings_style=FontFace(emphasis="BOLD", color=NUIT, fill_color=AMBRE)) as t:
                for rang in v:
                    ligne = t.row()
                    for c in rang + [""] * (n - len(rang)):
                        ligne.cell(brut(c))
            pdf.ln(2)
    return bytes(pdf.output())


def en_pptx(titre, md):
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Emu, Pt
    pres = Presentation()

    def diapo(gabarit, titre_diapo):  # thème Nuit : fond nuit, titres Fraunces brume, filet d’ambre
        d = pres.slides.add_slide(pres.slide_layouts[gabarit])
        d.background.fill.solid(); d.background.fill.fore_color.rgb = RGBColor(*NUIT)
        barre = d.shapes.add_shape(1, 0, 0, pres.slide_width, Emu(91440))
        barre.fill.solid(); barre.fill.fore_color.rgb = RGBColor(*AMBRE); barre.line.fill.background()
        if logo_charte().lower().endswith((".png", ".jpg", ".jpeg")):
            d.shapes.add_picture(logo_charte(), pres.slide_width - Emu(1600000), Emu(200000), height=Emu(500000))
        d.shapes.title.text = titre_diapo
        for r in d.shapes.title.text_frame.paragraphs[0].runs:
            r.font.name, r.font.color.rgb, r.font.bold = TITRE, RGBColor(*BRUME), True
        if len(d.placeholders) > 1:
            corps = d.placeholders[1].text_frame
            corps.text = ""
            for r in corps.paragraphs[0].runs:
                r.font.name, r.font.color.rgb = TEXTE, RGBColor(*PIERRE)
            return corps
        return None

    sous = diapo(0, titre)
    if sous is not None:
        sous.text = "Hibou"
        for r in sous.paragraphs[0].runs:
            r.font.name, r.font.color.rgb = TEXTE, RGBColor(*PIERRE)
    corps = None
    section = titre
    for genre, v in blocs_rendus(md, titre):
        if genre == "titre" and v[0] <= 2:
            corps = diapo(1, brut(v[1])); section = brut(v[1])
            continue
        if genre == "image":   # schéma : sa propre diapositive
            diapo(1, section)
            image_diapo(pres, pres.slides[-1], v)
            corps = None
            continue
        if corps is None:
            corps = diapo(1, titre)
        if notes_diapo(pres.slides[-1], genre, v):
            continue
        lignes = {"tableau": lambda: [" · ".join(brut(c) for c in r) for r in v],
                  "code": lambda: v.split("\n")[:12],
                  "titre": lambda: [brut(v[1])]}.get(genre, lambda: [brut(v)])()
        for t in lignes:
            p = corps.paragraphs[0] if not corps.paragraphs[0].text else corps.add_paragraph()
            p.text = t
            for r in p.runs:
                r.font.name = CODE if genre == "code" else TEXTE
                r.font.color.rgb = RGBColor(*(AMBRE if genre == "code" and t.lstrip().startswith("$") else BRUME))
                r.font.size = Pt(16 if genre == "code" else 20)
    sortie = io.BytesIO()
    pres.save(sortie)
    return sortie.getvalue()


# N954 : nombre écrit à la française, avec € ou %, donné à Excel comme un nombre. « 007 », « 06 12… », « 3.10 » et 16 chiffres ou plus restent du texte.
NOMBRE = re.compile(r"([-−]?)(\d{1,3}(?:[ \u00a0\u202f]\d{3})+|0|[1-9]\d*)(?:,(\d+))?(?:[ \u00a0\u202f]?([€%]))?")


def nombre(t: str):
    """→ (valeur, format Excel), ou (texte, None)."""
    m = NOMBRE.fullmatch(t.strip())
    entier, dec = (re.sub(r"\D", "", m[2]), m[3] or "") if m else ("", "")
    if not m or len(entier + dec) > 15:
        return t, None
    v = float(f"{entier}.{dec}") if dec else int(entier)
    v = round(v / 100, len(dec) + 2) if m[4] == "%" else v
    return -v if m[1] else v, ("#,##0" if len(entier) < len(m[2]) else "0") + ("." + "0" * len(dec) if dec else "") + {"€": ' "€"', "%": "%"}.get(m[4], "")


def en_xlsx(titre, md):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    wb.remove(wb.active)
    tableaux = [v for g, v in blocs(md) if g == "tableau" and v]
    if not tableaux:  # pas de tableau : une ligne par paragraphe
        tableaux = [[[brut(v if isinstance(v, str) else v[1])] for g, v in blocs(md) if g not in ("code", "schema")]]
    for k, rangs in enumerate(tableaux, 1):
        # Nom d’onglet : 31 caractères au plus, sans : / \\ ? * [ ] (refusés par Excel, openpyxl lève une erreur).
        onglet = re.sub(r"[\[\]:*?/\\]", " ", titre).strip()[:31].strip() or "Hibou"
        f = wb.create_sheet(f"Tableau {k}" if len(tableaux) > 1 else onglet)
        for i, rang in enumerate(rangs, 1):
            f.append([brut(c) for c in rang])
            for c in f[i][:len(rang)] if i > 1 else ():   # titres de colonnes : du texte
                c.value, format_ = nombre(str(c.value or ""))
                c.number_format = format_ or c.number_format
        for ligne in f.iter_rows():
            for c in ligne:
                c.font = Font(name=TEXTE, color=hexa(NUIT))
        for c in f[1]:  # en-tête : accent, texte sur-accent
            c.font = Font(name=TEXTE, bold=True, color=hexa(NUIT))
            c.fill = PatternFill("solid", fgColor=hexa(AMBRE))
        for col in f.columns:
            f.column_dimensions[col[0].column_letter].width = min(60, max(10, *(len(str(c.value or "")) + 2 for c in col)))
    sortie = io.BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


class Tools:
    def __init__(self):
        pass

    async def exporter_document(self, titre: str, contenu: str, type_fichier: str = "docx", style: str = "",
                                __user__: dict = {}, __event_emitter__=None, __files__: list = None,
                                __metadata__: dict = None) -> str:
        """
        Exporte un document dans un fichier à télécharger (PDF, Word, PowerPoint, Excel ou Markdown), attaché à la réponse.
        C’est le seul moyen de produire un fichier : appelle cet outil chaque fois que la personne demande un fichier,
        un export, un PDF, un Word, un .docx, une présentation ou un tableur.
        :param titre: Titre du document (aussi utilisé pour le nom du fichier).
        :param contenu: Le texte complet en Markdown : titres #, listes, tableaux |, blocs de code.
        :param type_fichier: pdf, docx, pptx, xlsx ou md.
        :param style: Laisse vide, sauf si la personne demande un style (hibou, classique, moderne, sobre) ou la charte de son entreprise par son nom.
        :return: Le lien de téléchargement, ou ce qui manque.
        """
        # Paramètre nommé type_fichier, pas format : « format » est un mot-clé de JSON Schema, et le modèle de doc (appel d’outils
        # natif) ignorait souvent l’outil (export 1 fois sur 5 à l’essai, 0.10.0).
        format = type_fichier
        from open_webui.models.files import FileForm, Files
        from open_webui.storage.provider import Storage

        format = format.lower().lstrip(".")
        if format not in FORMATS:
            return f"Format inconnu : {format}. Choisis parmi {', '.join(FORMATS)}."
        if not (__user__ or {}).get("id"):
            return "Je ne sais pas pour qui créer le fichier : relance depuis le chat."
        jointe = None
        if re.search(r"(?i)joint", style or ""):   # « avec la charte jointe » : c’est la charte du chat, pas un nom
            style = ""
        try:
            ch = charte(style) if format in ("docx", "pdf", "pptx") else None
            if style and nom_charte(style) not in STYLES and ch is None:
                sans = [d for d in chartes_sans_yaml() if nom_charte(d) == nom_charte(style)]
                if sans:
                    return (f"La charte {sans[0]} n’a pas de fichier charte.yaml : ajoute-le dans hibou-chartes/{sans[0]}/ "
                            "(couleurs, polices, logo ; modèle dans le README du dépôt), puis réessaie dans 5 minutes.")
                if chartes_disponibles():
                    return f"Charte inconnue : {style}. Chartes disponibles : {', '.join(chartes_disponibles())}."
                return f"Aucune charte n’est déposée dans hibou-chartes : je ne peux pas appliquer « {style} »."
            # Aucune charte nommée : modèle Word/PowerPoint de l’installation s’il existe, sinon la charte par défaut de l’entreprise.
            chemin_modele = modele(format, style) if format in ("docx", "pptx") and ch is None else ""
            if ch is None and nom_charte(style) not in STYLES and format in ("docx", "pdf", "pptx"):
                # Charte jointe au chat (guide PDF/Word/PowerPoint, logo, polices) : passe avant le modèle et la charte par défaut.
                joints = await fichiers_joints(__files__, (__metadata__ or {}).get("chat_id", ""))
                jointe = charte_jointe(joints, "/app/backend/data/cache/hibou-chartes-jointes") if joints else None
                if jointe:
                    ch, chemin_modele = jointe, ""
            if ch is None and not style and not chemin_modele and format in ("docx", "pdf", "pptx"):
                ch = charte_par_defaut()
            if ch is not None:
                donnees = avec_charte(ch, {"docx": en_docx, "pdf": en_pdf, "pptx": en_pptx}[format], titre, contenu)
            elif chemin_modele:   # modèle de l’entreprise ou style prêt à l’emploi
                valeurs = valeurs_modele(titre, contenu, (__user__ or {}).get("name", ""))
                donnees = (remplir_docx if format == "docx" else remplir_pptx)(chemin_modele, titre, contenu, valeurs)
            else:
                donnees = {"docx": en_docx, "pdf": en_pdf, "pptx": en_pptx, "xlsx": en_xlsx,
                           "md": lambda t, m: m.encode()}[format](titre, contenu)
        except ModuleNotFoundError as e:
            return f"Export {format} indisponible sur ce serveur ({e.name} absent du bundle)."
        except ChartIllisible as e:
            return f"Charte non appliquée : {e}"
        sans_accents = unicodedata.normalize("NFKD", titre).encode("ascii", "ignore").decode().lower()   # « Redémarrage » -> « redemarrage »
        nom = (re.sub(r"[^a-z0-9]+", "-", sans_accents).strip("-")[:60] or "document") + "." + format
        ident = str(uuid.uuid4())
        _, chemin = Storage.upload_file(io.BytesIO(donnees), f"{ident}_{nom}", {"OpenWebUI-User-Id": __user__["id"], "OpenWebUI-File-Id": ident})
        fichier = await Files.insert_new_file(__user__["id"], FileForm(id=ident, filename=nom, path=chemin, data={},
                                              meta={"name": nom, "content_type": FORMATS[format], "size": len(donnees)}))
        url = f"/api/v1/files/{fichier.id}/content"
        if __event_emitter__:
            await __event_emitter__({"type": "files", "data": {"files": [
                {"type": "file", "id": fichier.id, "url": f"/api/v1/files/{fichier.id}", "name": nom,
                 "size": len(donnees), "status": "uploaded", "file": fichier.model_dump()}]}})
        retour = f"Fichier prêt : [{nom}]({url}) ({len(donnees) // 1024 + 1} Ko). Il est attaché à cette réponse."
        if jointe:
            retour += ("\nCharte jointe appliquée (couleur " + hexa(jointe["AMBRE"]) + ", police " + jointe["TITRE"]
                       + (", logo" if jointe.get("logo") else "") + "). Pour l’utiliser d’office ensuite : bouton « Garder la charte » "
                       "sous la réponse (elle est proposée dans hibou-chartes, à relire puis fusionner).")
        return retour
