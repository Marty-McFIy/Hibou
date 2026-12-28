# Hibou : texte d'un PDF, pages scannées comprises (0.34.0, N534). Placé devant import.py et ranger.py, qui tournent dans le
# conteneur Open WebUI : même lecteur (rapidocr, modèles dans l'image, hors ligne) que les pièces jointes du chat.
import io

PAGE_VIDE = 40      # moins de caractères que cela sur une page : c'est une image, elle passe par la lecture optique


def lignes_ocr(boites):
    """[(x, y, hauteur, texte)] → texte, de haut en bas ; ce qui est à la même hauteur reste sur une ligne (tableaux).
    Fonction pure, testée par autotest."""
    lignes = []
    for x, y, h, t in sorted(boites, key=lambda b: b[1]):
        if lignes and abs(lignes[-1][0] - y) < 0.5 * max(h, lignes[-1][1]):
            lignes[-1][2].append((x, t))
        else:
            lignes.append((y, h, [(x, t)]))
    return "\n".join(" | ".join(t for _, t in sorted(m)) for _, _, m in lignes)


def lire_pdf(donnees, max_ocr=60):
    """→ (texte, nombre de pages lues par reconnaissance de caractères, nombre de pages scannées laissées de côté)."""
    import pypdf
    pages = []
    lu = pypdf.PdfReader(io.BytesIO(donnees))
    for p in lu.pages:
        try:
            pages.append(p.extract_text() or "")
        except Exception:  # noqa: BLE001  une page abîmée ne fait pas perdre les autres
            pages.append("")
    vides = [i for i, t in enumerate(pages) if len(t.strip()) < PAGE_VIDE]
    if vides:
        import numpy
        from rapidocr import RapidOCR
        try:
            import pypdfium2
            pdf = pypdfium2.PdfDocument(donnees)
        except ImportError:   # N905 : absent de l'image d'Open WebUI 0.14 ; l'image de chaque page scannée est lue par pypdf
            pdf = None
        # Deux cœurs : forge sert le chat pendant ce temps (environ 5 s par page).
        lecteur = RapidOCR(params={"Global.log_level": "error", "EngineConfig.onnxruntime.intra_op_num_threads": 2})
        for i in vides[:max_ocr]:
            if pdf is not None:
                page = pdf[i]
                # 200 points par pouce, 4000 pixels au plus : un plan A0 ne remplit pas la mémoire.
                image = page.render(scale=min(200 / 72, 4000 / max(page.get_size()))).to_pil().convert("RGB")
            else:
                try:
                    images = [x.image for x in lu.pages[i].images]
                except Exception:  # noqa: BLE001  image illisible : page laissée telle quelle
                    images = []
                if not images:
                    continue
                image = max(images, key=lambda x: x.width * x.height).convert("RGB")
                image.thumbnail((4000, 4000))
            r = lecteur(numpy.array(image))
            if r is not None and r.txts:
                b = [(min(p[0] for p in q), sum(p[1] for p in q) / 4, max(p[1] for p in q) - min(p[1] for p in q), t)
                     for q, t in zip(r.boxes.tolist(), r.txts)]
                pages[i] = (pages[i].strip() + "\n" + lignes_ocr(b)).strip()
    return "\n\n".join(pages), len(vides[:max_ocr]), len(vides[max_ocr:])


assert lignes_ocr([(300, 101, 20, "2.1"), (10, 100, 20, "Version"), (10, 140, 20, "Fin")]) == "Version | 2.1\nFin"
