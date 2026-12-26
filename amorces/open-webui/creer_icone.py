"""
title: Créer une icône
author: Hibou
version: 0.2.0
description: Génère une icône avec ComfyUI (carte d’images de doc), la détoure, la ramène aux couleurs de la charte et la vectorise en SVG.
"""
# Hors ligne : Pillow et numpy sont dans l’image d’Open WebUI ; vtracer (vectorisation) est livré par le bundle dans
# /app/hibou-py. Stable Diffusion 1.5 ignore souvent le fond demandé : le fond est retiré quel que soit sa couleur.
import io, json, random, re, sys, time, unicodedata, urllib.request, uuid

sys.path.append("/app/hibou-py")

from pydantic import BaseModel, Field

# Jetons de la charte Hibou (hibou-jetons.css).
CHARTE = {"nuit": (0x0F, 0x14, 0x20), "ambre": (0xF2, 0xB5, 0x44), "brume": (0xE9, 0xE4, 0xD8), "pierre": (0x8A, 0x93, 0xA6)}
NEGATIF = ("text, letters, watermark, signature, blurry, noisy, deformed, photo, realistic, 3d render, frame, border, "
           "gradient, shadow, texture, pattern, busy background, many objects, multiple objects, grid, sheet, set of icons, "
           "collage, repeated, tiled, sticker sheet, scene, landscape")


def masque_fond(a, tolerance=60):
    """Pixels du fond (True) : zone reliée aux bords, proche de la couleur médiane des bords. a : tableau h×w×3."""
    import numpy as np
    a = a.astype(np.int16)
    bord = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    proche = np.abs(a - np.median(bord, axis=0)).sum(axis=2) < tolerance
    m = np.zeros(proche.shape, bool)
    m[0], m[-1], m[:, 0], m[:, -1] = proche[0], proche[-1], proche[:, 0], proche[:, -1]
    while True:  # remplissage depuis les bords, par dilatations successives
        n = m.copy()
        n[1:] |= m[:-1]; n[:-1] |= m[1:]; n[:, 1:] |= m[:, :-1]; n[:, :-1] |= m[:, 1:]
        n &= proche
        if (n == m).all():
            return m
        m = n


def objets(fond, pas=4, seuil=0.02):
    """Nombre d’objets séparés d’une taille notable (plus de 2 % de l’image), sur le masque réduit. Fonction pure, testée par autotest."""
    import numpy as np
    s = ~fond[::pas, ::pas]
    h, w = s.shape
    vu, n = np.zeros_like(s), 0
    for y0, x0 in zip(*np.nonzero(s)):
        if vu[y0, x0]:
            continue
        pile, taille = [(y0, x0)], 0
        vu[y0, x0] = True
        while pile:
            y, x = pile.pop(); taille += 1
            for v, u in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= v < h and 0 <= u < w and s[v, u] and not vu[v, u]:
                    vu[v, u] = True; pile.append((v, u))
        n += taille > seuil * h * w
    return n


def note(fond):
    """Qualité d’une proposition : bords bien dégagés, sujet ni minuscule ni collé aux bords, un seul objet. Plus haut = mieux.

    Stable Diffusion 1.5 rend souvent une planche de plusieurs icônes : chaque objet de plus coûte 0,3 (essai, 0.10.0).
    """
    import numpy as np
    bords = np.concatenate([fond[0], fond[-1], fond[:, 0], fond[:, -1]]).mean()
    sujet = 1 - fond.mean()
    return bords - (0 if 0.08 <= sujet <= 0.6 else 0.5) - 0.3 * min(max(objets(fond) - 1, 0), 3)


def kmoyennes(pixels, k, tours=12):
    """k couleurs représentatives (k-moyennes, départ k-means++ à graine fixe) : une petite zone contrastée (yeux, bec)
    garde sa couleur, là où la coupe médiane la fondait dans la couleur dominante."""
    import numpy as np
    rng = np.random.default_rng(0)
    p = pixels.astype(np.float32)
    if len(p) > 20000:
        p = p[rng.choice(len(p), 20000, replace=False)]
    centres = [p[rng.integers(len(p))]]
    for _ in range(1, k):
        d = np.min([((p - c) ** 2).sum(axis=1) for c in centres], axis=0)
        centres.append(p[rng.choice(len(p), p=d / d.sum())] if d.sum() > 0 else p[rng.integers(len(p))])
    c = np.array(centres)
    for _ in range(tours):
        lab = np.argmin(((p[:, None, :] - c[None]) ** 2).sum(axis=2), axis=1)
        c = np.array([p[lab == i].mean(axis=0) if (lab == i).any() else c[i] for i in range(k)])
    return c


def couleurs_proches(couleurs, palette):
    """Chaque couleur ramenée à la plus proche de la palette (distance pondérée par la perception)."""
    def d(c, p):
        return 2 * (c[0] - p[0]) ** 2 + 4 * (c[1] - p[1]) ** 2 + 3 * (c[2] - p[2]) ** 2
    return [min(palette, key=lambda p: d(c, p)) for c in couleurs]


def vectoriser(png, nb_couleurs=3, charte=True, taille=512):
    """PNG → (SVG, aperçu PNG détouré). Fonction pure (sans réseau), testée par l’autotest."""
    import numpy as np
    from PIL import Image
    import vtracer
    im = Image.open(io.BytesIO(png)).convert("RGB")
    a = np.asarray(im)
    fond = masque_fond(a)
    ys, xs = np.where(~fond)
    if len(xs) == 0:
        raise ValueError("image vide : aucun sujet distinct du fond")
    marge = 8
    x0, x1, y0, y1 = max(xs.min() - marge, 0), min(xs.max() + marge, a.shape[1] - 1), max(ys.min() - marge, 0), min(ys.max() + marge, a.shape[0] - 1)
    a, fond = a[y0:y1 + 1, x0:x1 + 1], fond[y0:y1 + 1, x0:x1 + 1]
    # Couleurs calculées sur le sujet seul : le fond ne prend pas de place dans la palette.
    centres = kmoyennes(a[~fond], nb_couleurs)
    indices = np.argmin(((a[:, :, None, :].astype(np.float32) - centres[None, None]) ** 2).sum(axis=3), axis=2)
    pal = centres.round().astype(np.uint8)
    if charte:
        pal = np.array(couleurs_proches([tuple(int(v) for v in c) for c in pal], list(CHARTE.values())), dtype=np.uint8)
    rgb = pal[indices]
    rgba = np.dstack([rgb, np.where(fond, 0, 255).astype(np.uint8)])
    # Carré, sujet centré, à la taille voulue.
    h, w = rgba.shape[:2]; c = max(h, w)
    carre = np.zeros((c, c, 4), np.uint8); carre[(c - h) // 2:(c - h) // 2 + h, (c - w) // 2:(c - w) // 2 + w] = rgba
    img = Image.fromarray(carre, "RGBA").resize((taille, taille), Image.Resampling.NEAREST)
    cfg = vtracer.Config(hierarchical="stacked", mode="spline", filter_speckle=12, color_precision=8, layer_difference=8,
                         corner_threshold=60, length_threshold=4.0, path_precision=2,
                         palette=["#%02X%02X%02X" % tuple(int(v) for v in p) for p in np.unique(pal, axis=0)])
    svg = vtracer.convert_pixels(img.tobytes(), taille, taille, cfg)
    apercu = io.BytesIO(); img.save(apercu, "PNG")
    return svg, apercu.getvalue()


def comfy(url, prompt, modele, taille, graine, attente=180):
    """Une image PNG de ComfyUI (même workflow que la génération d’images du chat)."""
    l, h = (int(v) for v in taille.split("x"))
    wf = {"3": {"class_type": "KSampler", "inputs": {"seed": graine, "steps": 25, "cfg": 7.5, "sampler_name": "dpmpp_2m", "scheduler": "karras",
                                                     "denoise": 1, "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]}},
          "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": modele}},
          "5": {"class_type": "EmptyLatentImage", "inputs": {"width": l, "height": h, "batch_size": 1}},
          "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 1]}},
          "7": {"class_type": "CLIPTextEncode", "inputs": {"text": NEGATIF, "clip": ["4", 1]}},
          "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
          "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "hibou-icone", "images": ["8", 0]}}}
    if modele.startswith("z_image"):   # Z-Image-Turbo : trois fichiers, 8 pas, pas de « à éviter » (graphe de workflow_image, script hibou)
        wf["3"]["inputs"].update(steps=8, cfg=1, sampler_name="res_multistep", scheduler="simple", model=["12", 0])
        wf["6"]["inputs"]["clip"], wf["8"]["inputs"]["vae"] = ["10", 0], ["11", 0]
        wf.update({"4": {"class_type": "UNETLoader", "inputs": {"unet_name": modele, "weight_dtype": "default"}},
                   "5": {"class_type": "EmptySD3LatentImage", "inputs": wf["5"]["inputs"]},
                   "7": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["6", 0]}},
                   "10": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
                   "11": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
                   "12": {"class_type": "ModelSamplingAuraFlow", "inputs": {"shift": 3, "model": ["4", 0]}}})
    req = urllib.request.Request(url + "/prompt", json.dumps({"prompt": wf}).encode(), {"Content-Type": "application/json"})
    pid = json.load(urllib.request.urlopen(req, timeout=30))["prompt_id"]
    fin = time.time() + attente
    while time.time() < fin:
        hist = json.load(urllib.request.urlopen(f"{url}/history/{pid}", timeout=30))
        if pid in hist and hist[pid].get("outputs"):
            img = hist[pid]["outputs"]["9"]["images"][0]
            return urllib.request.urlopen(f"{url}/view?filename={urllib.request.quote(img['filename'])}&type=output", timeout=30).read()
        time.sleep(1)
    raise TimeoutError("ComfyUI n’a pas rendu l’image à temps")


def nom_fichier(sujet):
    s = unicodedata.normalize("NFKD", sujet).encode("ascii", "ignore").decode().lower()
    return "icone-" + (re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40] or "hibou")


class Tools:
    class Valves(BaseModel):
        comfyui_url: str = Field("", description="Adresse de ComfyUI sur doc (http://<doc>:8188)")
        modele: str = Field("v1-5-pruned-emaonly.safetensors", description="Fichier du modèle d’images")
        taille: str = Field("512x512", description="Taille de génération")
        propositions: int = Field(3, description="Images générées ; la plus nette est gardée")

    def __init__(self):
        self.valves = self.Valves()

    async def creer_icone(self, sujet: str, nb_couleurs: int = 3, couleurs_charte: bool = True,
                          __user__: dict = {}, __event_emitter__=None) -> str:
        """
        Crée une icône vectorielle (SVG) et son aperçu PNG, à télécharger dans le chat.
        :param sujet: Le sujet de l’icône, en anglais et en quelques mots (ex. « owl », « padlock with shield », « server rack »).
        :param nb_couleurs: Nombre de couleurs de l’icône (2 à 4).
        :param couleurs_charte: Vrai pour les couleurs de la charte Hibou (nuit, ambre, brume, pierre), faux pour garder celles de l’image.
        :return: Les liens de téléchargement, ou ce qui manque.
        """
        from open_webui.models.files import FileForm, Files
        from open_webui.storage.provider import Storage
        if not self.valves.comfyui_url:
            return "La génération d’images n’est pas installée sur ce serveur (pas de carte d’images sur doc)."
        if not __user__.get("id"):
            return "Je ne sais pas pour qui créer le fichier : relance depuis le chat."
        nb = max(2, min(int(nb_couleurs or 3), 4))
        prompt = (f"a single flat vector icon of {sujet.strip()}, one object only, simple bold shapes, {nb} solid colors, centered, "
                  "isolated on plain white background, minimalist logo style, clean edges")

        async def etat(texte, fini=False):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": texte, "done": fini}})

        meilleure, score = None, -9
        import numpy as np
        from PIL import Image
        for i in range(max(1, self.valves.propositions)):
            await etat(f"Proposition {i + 1} sur {self.valves.propositions}…")
            try:
                png = comfy(self.valves.comfyui_url.rstrip("/"), prompt, self.valves.modele, self.valves.taille, random.randrange(2 ** 31))
            except Exception as x:
                await etat("ComfyUI ne répond pas", True)
                return f"ComfyUI ne répond pas ({x.__class__.__name__}) : le serveur doc est peut-être arrêté."
            s = note(masque_fond(np.asarray(Image.open(io.BytesIO(png)).convert("RGB"))))
            if s > score:
                meilleure, score = png, s
        await etat("Détourage et vectorisation…")
        try:
            svg, apercu = vectoriser(meilleure, nb, couleurs_charte)
        except Exception as x:
            await etat("Vectorisation impossible", True)
            return f"Vectorisation impossible ({x}). Relance avec un sujet plus simple."
        base, liens, fichiers = nom_fichier(sujet), [], []
        for donnees, ext, mime in ((svg.encode(), "svg", "image/svg+xml"), (apercu, "png", "image/png")):
            ident, nom = str(uuid.uuid4()), f"{base}.{ext}"
            _, chemin = Storage.upload_file(io.BytesIO(donnees), f"{ident}_{nom}", {"OpenWebUI-User-Id": __user__["id"], "OpenWebUI-File-Id": ident})
            f = await Files.insert_new_file(__user__["id"], FileForm(id=ident, filename=nom, path=chemin, data={},
                                                                     meta={"name": nom, "content_type": mime, "size": len(donnees)}))
            liens.append((nom, f"/api/v1/files/{f.id}/content"))
            fichiers.append({"type": "file", "id": f.id, "url": f"/api/v1/files/{f.id}", "name": nom, "size": len(donnees),
                             "status": "uploaded", "file": f.model_dump()})
        if __event_emitter__:
            await __event_emitter__({"type": "files", "data": {"files": fichiers}})
        await etat("Icône prête", True)
        (n_svg, u_svg), (n_png, u_png) = liens
        return (f"Icône prête : [{n_svg}]({u_svg}) (vectorielle, {len(svg) // 1024 + 1} Ko) et [{n_png}]({u_png}) (aperçu). "
                f"Aperçu : ![icône]({u_png}). Montre l’aperçu à la personne et propose de relancer pour d’autres propositions.")
