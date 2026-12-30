"""
title: Importer un schéma draw.io
author: Hibou
version: 0.1.2
description: Un schéma draw.io joint au chat (.drawio, .drawio.xml, .xml) est lu (pages, éléments, regroupements, liens) et transmis à Hibou avec un schéma Mermaid, pour en tirer une page d'architecture au gabarit Hibou.
"""
# 0.14.0 : la documentation du SI de l'entreprise n'est faite que de schémas draw.io. Le modèle ne sait pas lire leur XML
# (souvent compressé) : ce filtre le traduit en texte (éléments, regroupements, liens) et en Mermaid, puis joint le gabarit
# « architecture ». Bibliothèque standard seulement ; fonctions pures testées par l'autotest de Hibou.
import base64, html, inspect, re, types, urllib.parse, zlib
import xml.etree.ElementTree as ET

EXTENSIONS = (".drawio", ".drawio.xml", ".dio")


def _texte(valeur: str) -> str:
    """Libellé draw.io (souvent du HTML) en texte simple sur une ligne."""
    v = re.sub(r"(?i)<br\s*/?>|</(div|p|li)>", " ", valeur or "")
    v = html.unescape(re.sub(r"<[^>]+>", "", v))
    return " ".join(v.split())


def _modele(diagramme: ET.Element):
    """<mxGraphModel> d'une page : enfant direct, ou texte compressé (base64 → deflate brut → URL encodée)."""
    m = diagramme.find("mxGraphModel")
    if m is not None:
        return m
    brut = (diagramme.text or "").strip()
    if not brut:
        return None
    try:
        xml = urllib.parse.unquote(zlib.decompress(base64.b64decode(brut), -15).decode("utf-8"))
    except Exception:  # noqa: BLE001 — page illisible : ignorée
        return None
    return ET.fromstring(xml)


def _type(style: str) -> str:
    """Indice de nature tiré du style (shape=mxgraph.cisco.routers.router → « router »), ou ""."""
    s = dict(p.split("=", 1) for p in (style or "").split(";") if "=" in p)
    forme = s.get("shape") or s.get("resIcon") or s.get("image", "").rsplit("/", 1)[-1].rsplit(".", 1)[0]
    forme = forme.split(".")[-1] if forme else ""
    return "" if forme in ("", "label", "rectangle", "ellipse", "rhombus", "mxgraph", "image") else forme.replace("_", " ")


def lire(contenu: str) -> list:
    """Pages d'un fichier draw.io : [{nom, elements: {id: {libelle, type, parent}}, groupes: {id: libelle}, liens: [(src, dst, libelle)]}].

    Fonction pure, testée par autotest. Accepte <mxfile>, ou un <mxGraphModel> seul.
    """
    racine = ET.fromstring(contenu.strip().encode("utf-8"))
    diagrammes = [racine] if racine.tag == "mxGraphModel" else racine.findall("diagram")
    pages = []
    for i, d in enumerate(diagrammes, 1):
        m = d if d.tag == "mxGraphModel" else _modele(d)
        if m is None:
            continue
        cellules = []
        portees = {id(c.find("mxCell")) for c in m.iter() if c.tag in ("UserObject", "object")}
        for c in m.iter():
            if c.tag == "mxCell" and id(c) not in portees:
                cellules.append((c.attrib, c.get("value", "")))
            elif c.tag in ("UserObject", "object"):   # libellé porté par l'objet, cellule en enfant
                cell = c.find("mxCell")
                if cell is not None:
                    cellules.append(({**cell.attrib, "id": c.get("id")}, c.get("label", "")))
        par_id = {a.get("id"): (a, v) for a, v in cellules}
        enfants = {}
        for a, _ in cellules:
            enfants.setdefault(a.get("parent"), []).append(a.get("id"))
        elements, groupes, liens, libelles_liens, parents = {}, {}, [], {}, {}
        for a, v in cellules:
            if a.get("vertex") == "1" and a.get("parent") in par_id and par_id[a["parent"]][0].get("edge") == "1":
                libelles_liens.setdefault(a["parent"], []).append(_texte(v))   # libellé posé sur un lien
        for a, v in cellules:
            cid, style = a.get("id"), a.get("style", "")
            if a.get("edge") == "1":
                lib = " ".join(x for x in [_texte(v)] + libelles_liens.get(cid, []) if x)
                liens.append((a.get("source"), a.get("target"), lib))
            elif a.get("vertex") == "1":
                if a.get("parent") in par_id and par_id[a["parent"]][0].get("edge") == "1":
                    continue   # libellé d'un lien, déjà pris
                est_groupe = "swimlane" in style or "group" in style.split(";") or "container=1" in style \
                    or any(par_id.get(e, ({}, ""))[0].get("vertex") == "1" for e in enfants.get(cid, []))
                lib = _texte(v)
                if est_groupe:
                    groupes[cid] = lib or f"Groupe {len(groupes) + 1}"
                    parents[cid] = a.get("parent")
                elif lib or _type(style):
                    elements[cid] = {"libelle": lib or _type(style), "type": _type(style), "parent": a.get("parent")}
        # Liens vers un élément sans libellé ni nature (flèche vers un point) : gardés seulement entre éléments connus.
        liens = [(s, t, l) for s, t, l in liens if s in elements or s in groupes if t in elements or t in groupes]
        parents = {g: (x if x in groupes else None) for g, x in parents.items()}
        pages.append({"nom": d.get("name") or f"Page {i}", "elements": elements, "groupes": groupes, "parents": parents,
                      "liens": liens})
    return pages


def _nom(p, cid):
    return p["elements"].get(cid, {}).get("libelle") or p["groupes"].get(cid) or cid


def chemin(p, g):
    """« VLAN 10 › Cluster Proxmox » : regroupement avec ceux qui le contiennent."""
    noms = []
    while g:
        noms.insert(0, p["groupes"][g]); g = p.get("parents", {}).get(g)
    return " › ".join(noms)


def _n(n, mot):
    return f"{n} {mot}{'s' if n > 1 else ''}"


def decrire(pages: list) -> str:
    """Texte lisible par le modèle : par page, éléments par regroupement, puis liens. Fonction pure."""
    sortie = []
    for p in pages:
        sortie.append(f"### Page « {p['nom']} » : {_n(len(p['elements']), 'élément')}, {_n(len(p['liens']), 'lien')}")
        par_groupe = {}
        for cid, e in p["elements"].items():
            par_groupe.setdefault(e["parent"] if e["parent"] in p["groupes"] else None, []).append(e)
        for g, es in sorted(par_groupe.items(), key=lambda kv: (kv[0] is not None, chemin(p, kv[0]))):
            sortie.append(f"- {chemin(p, g) if g else 'Hors regroupement'} : " +
                          ", ".join(e["libelle"] + (f" ({e['type']})" if e["type"] and e["type"] not in e["libelle"].lower() else "")
                                    for e in sorted(es, key=lambda e: e["libelle"])))
        for s, t, l in p["liens"]:
            sortie.append(f"- lien : {_nom(p, s)} → {_nom(p, t)}" + (f" ({l})" if l else ""))
    return "\n".join(sortie)


def mermaid(page: dict) -> str:
    """Schéma Mermaid d'une page (flowchart LR, un subgraph par regroupement). Fonction pure."""
    ids, lignes = {}, ["flowchart LR"]
    q = lambda s: s.replace('"', "'")
    for n, cid in enumerate(list(page["groupes"]) + list(page["elements"]), 1):
        ids[cid] = f"n{n}"
    parents = page.get("parents", {})
    def bloc(parent, retrait):
        for cid, e in page["elements"].items():
            if (e["parent"] if e["parent"] in page["groupes"] else None) == parent:
                lignes.append(f'{retrait}{ids[cid]}["{q(e["libelle"])}"]')
        for gid, glib in page["groupes"].items():
            if parents.get(gid) == parent:
                lignes.append(f'{retrait}subgraph {ids[gid]}["{q(glib)}"]')
                bloc(gid, retrait + "  ")
                lignes.append(f"{retrait}end")
    bloc(None, "  ")
    for s, t, l in page["liens"]:
        lignes.append(f'  {ids[s]} -->|"{q(l)}"| {ids[t]}' if l else f"  {ids[s]} --> {ids[t]}")
    return "\n".join(lignes)


def est_drawio(nom: str, contenu: str = "") -> bool:
    n = (nom or "").lower()
    return n.endswith(EXTENSIONS) or (n.endswith(".xml") and ("<mxfile" in contenu[:500] or "<mxGraphModel" in contenu[:500]))


def consigne(nom_fichier: str, pages: list, gabarit: str) -> str:
    """Texte joint à la demande : description, Mermaid par page, gabarit. Fonction pure."""
    schemas = "\n\n".join(f"Page « {p['nom']} » :\n```mermaid\n{mermaid(p)}\n```" for p in pages if p["elements"])
    return ("\n\n---\nConsigne de Hibou (jointe automatiquement) : le schéma draw.io « " + nom_fichier + " » a été lu. "
            "Rédige à partir de lui une page d'architecture complète en Markdown, en suivant le gabarit ci-dessous : décris chaque "
            "regroupement (réseau, site, cluster) et le rôle de chaque élément d'après son nom, les liens et leurs protocoles ; "
            "reprends tels quels les schémas Mermaid fournis dans la section des schémas. N'invente ni adresse, ni version, ni "
            "nom absent du schéma : écris « À compléter : » pour ce qui manque (responsable, sauvegarde, supervision…). "
            "N'appelle aucun outil ; termine par une phrase qui propose de publier la page, en tutoyant.\n\n"
            "Contenu du schéma :\n" + decrire(pages) + "\n\nSchémas Mermaid :\n\n" + schemas + "\n\n" + gabarit)


async def _att(x):
    return await x if inspect.isawaitable(x) else x


class Filter:
    async def inlet(self, body: dict, __user__: dict = None, __event_emitter__=None, __metadata__: dict = None) -> dict:
        from open_webui.models.files import Files
        fichiers = body.get("files") or (body.get("metadata") or {}).get("files") or []
        messages = body.get("messages") or []
        dernier = next((m for m in reversed(messages) if m.get("role") == "user"), None)
        if not fichiers or not dernier:
            return body
        gardes, lus = [], []
        for f in fichiers:
            fid = (f.get("file") or {}).get("id") or f.get("id")
            info = await _att(Files.get_file_by_id(fid)) if fid else None
            nom = getattr(info, "filename", "") or f.get("name", "")
            contenu = ""
            if info is not None:
                try:
                    from open_webui.storage.provider import Storage
                    contenu = open(Storage.get_file(info.path), encoding="utf-8", errors="replace").read()
                except Exception:  # noqa: BLE001
                    contenu = ((getattr(info, "data", None) or {}).get("content")) or ""
            if contenu and est_drawio(nom, contenu):
                try:
                    pages = lire(contenu)
                except Exception:  # noqa: BLE001
                    pages = []
                if pages:
                    lus.append((nom, pages)); continue
            gardes.append(f)
        if not lus:
            if any((((f.get("file") or {}).get("filename")) or f.get("name") or "").lower().endswith(EXTENSIONS) for f in fichiers):
                # Trace (journal d'Open WebUI) : un schéma joint n'a pas pu être lu ; forme reçue, sans contenu.
                print("importer_drawio : schéma joint non lu ;", [{k: v for k, v in f.items() if k in ("type", "id", "name", "status")} for f in fichiers])
            return body
        # Le XML brut (souvent compressé) n'aide pas le modèle : le fichier est retiré du contexte, remplacé par sa lecture.
        if body.get("files") is not None:
            body["files"] = gardes
        if (body.get("metadata") or {}).get("files") is not None:
            body["metadata"]["files"] = gardes
        if __metadata__ is not None:
            __metadata__["hibou_joint"] = True   # le contenu est dans le message : dit au modèle après la liste des bases (retouche_partage_owui)
        from open_webui.models.tools import Tools
        outil = await _att(Tools.get_tool_by_id("gabarits"))
        gabarit = ""
        if outil:
            module = types.ModuleType("hibou_gabarits")
            exec(compile(outil.content, "gabarits", "exec"), module.__dict__)
            gabarit = module.Tools().gabarit("architecture")
            gabarit = await gabarit if inspect.isawaitable(gabarit) else gabarit   # 0.14.0 : lu en direct dans hibou-docs
        ajout = "".join(consigne(nom, pages, gabarit) for nom, pages in lus)
        c = dernier.get("content")
        if isinstance(c, list):
            c.append({"type": "text", "text": ajout})
        else:
            dernier["content"] = (c or "Fais la page d'architecture de ce schéma.") + ajout
        if __event_emitter__:
            n = sum(len(p["elements"]) for _, ps in lus for p in ps)
            await __event_emitter__({"type": "status", "data": {"description": f"Schéma draw.io lu : {n} éléments.", "done": True}})
        return body
