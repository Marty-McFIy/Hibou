"""Hibou pour LibreOffice (#79) : menu « Hibou » de Writer, de Calc et d'Impress. La boîte de dialogue garde les contrôles et le thème de LibreOffice."""
import re, threading, uno, unohelper
from com.sun.star.awt import XActionListener, XCallback, XTopWindowListener
from com.sun.star.awt.MessageBoxType import INFOBOX
from com.sun.star.beans import PropertyValue
from com.sun.star.datatransfer import DataFlavor, XTransferable
from com.sun.star.task import XJobExecutor

import hibou_client as h
import hibou_gestes as g

NOM = "fr.hibou.Demander"
MAX_CELLULES = 20000


class Clic(unohelper.Base, XActionListener):
    def __init__(self, f):
        self.f = f

    def actionPerformed(self, e):
        self.f()

    def disposing(self, e):
        pass


class Rappel(unohelper.Base, XCallback):
    def __init__(self, f):
        self.f = f

    def notify(self, d):
        self.f()


class Fermeture(unohelper.Base, XTopWindowListener):
    def __init__(self, f):
        self.f = f

    def windowClosing(self, e):
        self.f()

    def windowOpened(self, e): pass
    def windowClosed(self, e): pass
    def windowMinimized(self, e): pass
    def windowNormalized(self, e): pass
    def windowActivated(self, e): pass
    def windowDeactivated(self, e): pass
    def disposing(self, e): pass


class Texte(unohelper.Base, XTransferable):
    def __init__(self, t):
        self.t, self.f = t, DataFlavor("text/plain;charset=utf-16", "Texte", uno.getTypeByName("string"))

    def getTransferData(self, f):
        return self.t

    def getTransferDataFlavors(self):
        return (self.f,)

    def isDataFlavorSupported(self, f):
        return f.MimeType == self.f.MimeType


def lire_calc(doc):
    s = doc.CurrentController.getSelection()
    if not s or not hasattr(s, "getRangeAddress"):   # plusieurs plages à la fois, dessin…
        return ""
    a, c = s.getRangeAddress(), s.getSpreadsheet().createCursor()
    c.gotoEndOfUsedArea(False)
    fin = c.getRangeAddress()   # colonne entière : seulement la partie remplie
    lignes, formules, n = [], [], 0
    for y in range(a.StartRow, min(a.EndRow, fin.EndRow) + 1):
        ligne = []
        for x in range(a.StartColumn, min(a.EndColumn, fin.EndColumn) + 1):
            k = s.getSpreadsheet().getCellByPosition(x, y)
            ligne.append(k.getString())
            if k.getString() or k.getFormula():
                f = k.FormulaLocal
                adresse = k.AbsoluteName.rsplit(".", 1)[-1].replace("$", "")
                formules.append((f.startswith("="), f"{adresse} : {f} → {k.getString()}" if f.startswith("=") else f"{adresse} : {k.getString()}"))
            n += 1
        lignes.append("\t".join(ligne))
        if n > MAX_CELLULES:
            break
    return "\n".join(t for _, t in formules) if any(f for f, _ in formules) else "\n".join(lignes).strip("\n")


# --- Un document ouvert. extrait() : ce que la personne a sélectionné ; lire() numérote ce que Hibou voit ; appliquer() relit d'abord et refuse si le document a changé entre-temps ;
#     aller(repère) montre un passage cité dans une réponse (MOTIF le reconnaît). ---
STYLES = {"titre": "Title", "titre1": "Heading 1", "titre2": "Heading 2", "titre3": "Heading 3", "normal": "Text body", "citation": "Quotations", "puces": "Text body", "numeros": "Text body"}
LISTES = {"puces": "List 1", "numeros": "Numbering 123"}
CHANGE = "Le document a changé depuis la proposition. Redemande à Hibou."
E = uno.Enum
TAILLE, POINT, BOITE = "com.sun.star.awt.Size", "com.sun.star.awt.Point", "com.sun.star.awt.Rectangle"


def proprietes(**p):
    return tuple(PropertyValue(k, 0, v, E("com.sun.star.beans.PropertyState", "DIRECT_VALUE")) for k, v in p.items())


def tous(collection):
    e = collection.createEnumeration()
    while e.hasMoreElements():
        yield e.nextElement()


class Writer:
    genre, separateur, ailleurs, MOTIF = "document", "", "", r"\[§(\d+)\]"
    agir, quoi, reperes, sans = "Que doit changer Hibou dans le document ?", "le document entier", "le numéro du paragraphe, par exemple [§12]", "Le document est vide. Écris d'abord un texte, puis demande à Hibou."

    def __init__(self, job, doc):
        self.job, self.doc, self.limite, self.note = job, doc, h.reglages()["limite"], ""
        s = doc.CurrentController.getSelection()
        self.selection = [s.getByIndex(i) for i in range(s.getCount())] if s and s.supportsService("com.sun.star.text.TextRanges") else []
        if not any(x.getString() for x in self.selection):
            self.selection = []

    def extrait(self):
        return "\n".join(x.getString() for x in self.selection).strip("\n")

    def morceaux(self):
        """Paragraphes et tableaux de la sélection, sinon du document, dans l'ordre."""
        t, o, attente, avant, dedans = self.doc.Text, [], [], False, [x.TextTable.Name for x in self.selection if x.TextTable]
        for p in tous(t):
            if p.supportsService("com.sun.star.text.TextTable"):
                if not self.selection or p.Name in dedans:
                    o.append(p)
                elif avant:   # entre deux paragraphes sélectionnés
                    attente.append(p)
            elif p.supportsService("com.sun.star.text.Paragraph"):
                avant = not self.selection or any(self.touche(t, p, s) for s in self.selection)
                o += [*attente, p] if avant else []
                attente = []
        return o

    @staticmethod
    def touche(t, p, s):
        try:   # compareRegionStarts(a, b) : 1 si a commence avant b
            return t.compareRegionStarts(p.getStart(), s.getEnd()) > 0 and t.compareRegionEnds(p.getEnd(), s.getStart()) < 0 or t.compareRegionStarts(p.getStart(), s.getStart()) == 0
        except Exception:   # sélection dans un tableau, un cadre ou une note
            return False

    @staticmethod
    def est_tableau(p):
        return p.supportsService("com.sun.star.text.TextTable")

    def texte(self, p):
        """Texte du paragraphe, sans ce que le suivi des modifications a barré : getString() le rend aussi."""
        if not self.barre:
            return p.getString()
        o, hors = [], False
        for x in tous(p):
            if x.TextPortionType == "Redline":
                hors = x.IsStart if x.RedlineType == "Delete" else hors
            elif not hors:
                o.append(x.getString())
        return "".join(o)

    def cellules(self, t):
        """Contenu d'un tableau, None si des cellules sont fusionnées ou coupées."""
        n, m = t.Rows.Count, t.Columns.Count
        if len(t.getCellNames()) != n * m:
            return None
        return [[t.getCellByPosition(x, y).getString() for x in range(m)] for y in range(n)]

    def commentaires_ouverts(self):
        tout = [f for f in tous(self.doc.TextFields) if f.supportsService("com.sun.star.text.textfield.Annotation")]
        lie = lambda f: getattr(f, "ParentName", "")
        o = []
        for f in tout:
            if lie(f) or f.Resolved:
                continue
            a = f.getAnchor()
            try:
                c = a.getText().createTextCursorByRange(a)
                c.gotoStartOfParagraph(False)
                c.gotoEndOfParagraph(True)
                n = next((x["n"] for x in self.lignes if x["texte"] == c.getString()), None)
            except Exception:
                n = None
            if n or not self.selection:
                o.append({"auteur": f.Author, "texte": f.Content, "champ": f, "n": n, "sur": a.getString(), "reponses": [f"{r.Author} : {r.Content}" for r in tout if f.Name and lie(r) == f.Name]})
        return sorted(o, key=lambda x: x["n"] or 0)

    def lire(self):
        noms, self.lignes, self.tables, self.tableaux, o, taille = {v: k for k, v in STYLES.items() if k not in LISTES}, [], [], [], [], 0
        rouges = list(tous(self.doc.Redlines)) if self.doc.Redlines else []
        self.barre = any(r.RedlineType == "Delete" for r in rouges)
        ps = self.morceaux()
        for p in ps:
            if self.est_tableau(p):
                v, k = self.cellules(p), len(self.tables) + 1
                self.tables.append(p)
                self.tableaux.append(v or [])   # cellules fusionnées : lu, pas modifié
                o += [f"Tableau T{k} :", *(f"T{k} ligne {i} | {' | '.join(l)}" for i, l in enumerate(v, 1))] if v else [f"Tableau T{k}, à cellules fusionnées, à ne pas modifier : " + " | ".join(p.getCellByName(n).getString() for n in p.getCellNames())]
                taille += sum(map(len, o[-len(v or [0]):]))
                continue
            t = self.texte(p)
            taille += len(t) + 20
            if taille > self.limite:
                break
            style = "liste" if p.NumberingStyleName and p.NumberingIsNumber and not p.ParaStyleName.startswith(("Heading", "Title")) else noms.get(p.ParaStyleName, "normal" if p.ParaStyleName == "Standard" else "autre")
            self.lignes.append({"n": len(self.lignes) + 1, "style": style, "texte": t})
            o.append(f"[{len(self.lignes)}|{style}] {t}")
        if not self.tables and not any(x["texte"].strip() for x in self.lignes):
            raise h.Erreur("La sélection n'est pas dans le texte principal du document." if self.selection else self.sans)
        self.commentaires = self.commentaires_ouverts()
        if self.commentaires:
            o += ["", "Commentaires :"] + [f"C{i}{', paragraphe ' + str(x['n']) if x['n'] else ''}, de {x['auteur']}, sur « {g.court(x['sur'], 200)} » : {x['texte']}" + "".join(f" ; réponse de {r}" for r in x["reponses"]) for i, x in enumerate(self.commentaires, 1)]
        if rouges and not self.selection:
            o += ["", "Modifications suivies, pas encore acceptées :"]
            for r in rouges[:300]:
                try:
                    c = r.RedlineStart.getText().createTextCursorByRange(r.RedlineStart)
                    c.gotoRange(r.RedlineEnd, True)
                    if c.getString().strip():
                        o.append(f"{ {'Insert': 'ajout', 'Delete': 'suppression'}.get(r.RedlineType, 'mise en forme')} de {r.RedlineAuthor} : « {g.court(c.getString(), 300)} »")
                except Exception:   # ligne de tableau, début et fin dans deux textes différents
                    pass
        n = sum(not self.est_tableau(p) for p in ps)
        self.note = f"Document long : Hibou n'a lu que les {len(self.lignes)} premiers paragraphes. Sélectionne une partie pour la suite." if len(self.lignes) < n else "Seule ta sélection est concernée." if self.selection else ""
        return "\n".join(o)

    def aller(self, r):
        ps = [p for p in self.morceaux() if not self.est_tableau(p)]
        if 0 < int(r) <= len(ps):
            self.doc.CurrentController.select(ps[int(r) - 1])

    def gestes(self, plan):
        return g.document(plan, self.lignes, self.commentaires, self.tableaux)

    def appliquer(self, gestes, suivi=None):
        tout, t = self.morceaux(), self.doc.Text
        ps, tables = [p for p in tout if not self.est_tableau(p)], [p for p in tout if self.est_tableau(p)]
        if len(ps) < len(self.lignes) or any(self.texte(p) != x["texte"] for p, x in zip(ps, self.lignes)) or any(len(tables) < a["t"] or self.cellules(tables[a["t"] - 1]) != self.tableaux[a["t"] - 1] for a in gestes if "t" in a):
            raise h.Erreur(CHANGE)
        avant = self.doc.RecordChanges
        if suivi is not None:
            self.doc.RecordChanges = suivi
        try:
            self.faire(gestes, ps, tables, t)
        finally:
            self.doc.RecordChanges = avant

    def faire(self, gestes, ps, tables, t):
        apres = {}

        def styler(p, style, premier=True):
            p.ParaStyleName = STYLES[style]
            p.NumberingStyleName = LISTES.get(style, "")
            if style == "numeros":
                p.ParaIsNumberingRestart = premier   # chaque liste numérotée repart à 1

        def portee(p, i, long):
            """Curseur sur long caractères à partir du i-ième : une ancre de commentaire compte pour un pas, pas pour un caractère."""
            c = t.createTextCursorByRange(p.getStart())
            for but in (i, long):
                c.collapseToEnd()
                while len(c.getString()) < but and c.goRight(but - len(c.getString()), True):
                    pass
            return c

        def remplacer(p, neuf):
            """Seulement les mots qui changent : la mise en forme et les commentaires du reste sont gardés."""
            vieux = p.getString()
            if self.texte(p) != vieux:   # des mots barrés s'y mêlent
                return p.setString(neuf)
            a, b = re.findall(r"\S+\s*|\s+", vieux), re.findall(r"\S+\s*|\s+", neuf)
            i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            j = next((k for k, (x, y) in enumerate(zip(a[i:][::-1], b[i:][::-1])) if x != y), min(len(a), len(b)) - i)
            debut = len("".join(a[:i]))
            portee(p, debut, len("".join(a[i:len(a) - j]))).setString("".join(b[i:len(b) - j]))

        def ajouter(n, contenu):
            c = apres.get(n) or t.createTextCursorByRange(ps[n - 1].getEnd() if n else ps[0].getStart())
            t.insertControlCharacter(c, 0, False)   # coupe le paragraphe ; le curseur passe dans la suite
            if n not in apres and n == 0:
                c.goLeft(1, False)
            elif n not in apres:   # l'objet du paragraphe coupé a suivi le curseur : on reprend l'original
                o = t.createTextCursorByRange(c)
                o.goLeft(1, False)
                ps[n - 1] = o.createEnumeration().nextElement()
            c.setString(contenu)
            c.collapseToEnd()
            apres[n] = c
            return c

        def tableau(p, lignes):
            """Juste avant le paragraphe vide p."""
            x = self.doc.createInstance("com.sun.star.text.TextTable")
            x.initialize(len(lignes), len(lignes[0]))
            t.insertTextContent(p.getStart(), x, False)
            x.setDataArray(tuple(tuple(r) for r in lignes))
            x.RepeatHeadline = True
            for c in range(len(lignes[0])):
                k = x.getCellByPosition(c, 0)
                k.createTextCursor().ParaStyleName = "Table Heading"

        def retirer(p):
            try:
                p.dispose()
            except Exception:   # dernier paragraphe : Writer en garde toujours un
                p.setString("")

        def noter(ou, texte, sur, **p):
            f = self.doc.createInstance("com.sun.star.text.textfield.Annotation")
            f.Author, f.Content = self.job.nom(), texte
            for k, v in p.items():
                if v and hasattr(f, k):   # ancien LibreOffice sans fil de discussion : un commentaire de plus au même endroit
                    setattr(f, k, v)
            ou.getText().insertTextContent(ou, f, sur)

        for a in gestes:   # avant tout remplacement : le commentaire se pose sur le texte lu
            if a["type"] == "commenter":
                p = ps[a["n"] - 1]
                x = a["extrait"] or p.getString()
                noter(portee(p, p.getString().index(x), len(x)), a["texte"], True)
            elif a["type"] == "repondre":
                f = self.commentaires[a["c"] - 1]["champ"]
                noter(f.getAnchor().getEnd(), a["texte"], False, ParentName=getattr(f, "Name", ""))
        for a in gestes:
            if a["type"] == "style":
                for i, n in enumerate(a["n"]):
                    styler(ps[n - 1], a["style"], i == 0)
            elif a["type"] == "aligner":
                for n in a["n"]:
                    ps[n - 1].ParaAdjust = E("com.sun.star.style.ParagraphAdjust", {"gauche": "LEFT", "centre": "CENTER", "droite": "RIGHT", "justifie": "BLOCK"}[a["sens"]])
            elif a["type"] == "remplacer":
                remplacer(ps[a["n"] - 1], a["texte"])
            elif a["type"] == "inserer":
                styler(ajouter(a["apres_n"], a["texte"]), a["style"])
            elif a["type"] == "inserer_tableau":
                p = ajouter(a["apres_n"], "")
                styler(p, "normal")
                tableau(p, a["lignes"])
            elif a["type"] == "cellule":
                tables[a["t"] - 1].getCellByPosition(a["c"] - 1, a["l"] - 1).setString(a["texte"])
            elif a["type"] == "ligne_tableau":
                x = tables[a["t"] - 1]
                x.Rows.insertByIndex(x.Rows.Count, 1)
                for c, v in enumerate(a["valeurs"]):
                    x.getCellByPosition(c, x.Rows.Count - 1).setString(v)
        for a in gestes:   # après les remplacements : l'extrait est cherché dans le texte en place, le dernier s'il reste un texte barré devant
            if a["type"] == "accent":
                p = ps[a["n"] - 1]
                i = p.getString().rfind(a["extrait"]) if self.doc.RecordChanges else p.getString().find(a["extrait"])
                if i >= 0:
                    nom, v = {"gras": ("CharWeight", 150.0), "italique": ("CharPosture", E("com.sun.star.awt.FontSlant", "ITALIC")), "souligne": ("CharUnderline", 1), "surligne": ("CharBackColor", 0xFFFF00)}[a["effet"]]
                    setattr(portee(p, i, len(a["extrait"])), nom, v)
        for a in gestes:
            if a["type"] == "tableau":
                p = ps[a["de"] - 1]
                p.setString("")
                styler(p, "normal")
                tableau(p, a["lignes"])
                for n in range(a["de"], a["a"] + 1):
                    retirer(ps[n - 1])
            elif a["type"] == "supprimer":
                retirer(ps[a["n"] - 1])


class Calc:
    """Formules lues et écrites avec les noms anglais et « ; », la notation de l'interface de LibreOffice ; la feuille les affiche dans la langue de la personne."""
    genre, separateur, ailleurs, MOTIF = "cellules", ";", "$'Nom de la feuille'.A1", r"\[((?:[^\[\]!]+!)?\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?)\]"
    agir, quoi, reperes, sans = "Que doit faire Hibou dans le classeur ?", "le classeur entier", "la cellule, par exemple [B12], ou [Ventes!B12] pour une autre feuille", "Le classeur est vide."

    def __init__(self, job, doc):
        self.job, self.doc, self.feuille, self.note = job, doc, doc.CurrentController.ActiveSheet, ""
        s = doc.CurrentController.getSelection()
        self.zone = s.getRangeAddress() if s and hasattr(s, "getRangeAddress") else None

    def extrait(self):
        z = self.zone
        return "" if z and (z.StartColumn, z.StartRow) == (z.EndColumn, z.EndRow) else lire_calc(self.doc)   # une seule cellule : la question porte sur le classeur

    def lire(self):
        z, self.reste, self.note = self.zone, 5000, ""
        partie = z and (z.StartColumn, z.StartRow) != (z.EndColumn, z.EndRow)
        fs = [self.doc.Sheets.getByIndex(i) for i in range(self.doc.Sheets.Count)]
        self.feuilles, cachees = [f.Name for f in fs if f.IsVisible], sum(not f.IsVisible for f in fs)
        choix = self.nom(self.feuille.getCellByPosition(z.StartColumn, z.StartRow)) + ":" + self.nom(self.feuille.getCellByPosition(min(z.EndColumn, 16383), z.EndRow)) if z else "aucune"
        o = self.lire_feuille(self.feuille, f"Feuille ouverte « {self.feuille.Name} », sélection : {choix}", z if partie else None)
        for f in fs if not partie else ():
            if f.IsVisible and f.Name != self.feuille.Name:
                o += self.lire_feuille(f, f"\nFeuille « {f.Name} »")
        if cachees:
            self.note += f" {f'{cachees} feuilles masquées' if cachees > 1 else 'Une feuille masquée'} : Hibou ne les lit pas."
        self.note = self.note.strip()
        return "\n".join(o)

    def lire_feuille(self, feuille, titre, z=None):
        c, o = feuille.createCursor(), []
        c.gotoEndOfUsedArea(False)
        f = c.getRangeAddress()
        x0, y0, x1, y1 = (z.StartColumn, z.StartRow, min(z.EndColumn, f.EndColumn), min(z.EndRow, f.EndRow)) if z else (0, 0, f.EndColumn, f.EndRow)
        large = max(1, x1 - x0 + 1)
        fin = min(y1, y0 + max(1, self.reste // large) - 1)
        self.reste = max(0, self.reste - large * (fin - y0 + 1))
        for y in range(y0, fin + 1):
            for x in range(x0, x1 + 1):
                k = feuille.getCellByPosition(x, y)
                if k.getFormula():
                    o.append(f"{self.nom(k)} : {k.getFormula()} → {k.getString()}" if k.getFormula().startswith("=") else f"{self.nom(k)} : {k.getString()}")
        if fin < y1:
            titre += f" ({y1 + 1} lignes, début seulement)"
            self.note = "Grand classeur : Hibou n'en a lu que le début. Sélectionne la partie utile."
        return [titre, *(o or ["Aucune cellule remplie."])]

    @staticmethod
    def nom(k):
        return k.AbsoluteName.rsplit(".", 1)[-1].replace("$", "")

    def aller(self, r):
        nom, _, plage = r.rpartition("!")
        f = self.doc.Sheets.getByName(nom.strip("'")) if nom else self.feuille
        self.doc.CurrentController.setActiveSheet(f)
        self.doc.CurrentController.select(f.getCellRangeByName(plage))

    def plage(self, a):
        return self.doc.Sheets.getByName(a["feuille"]).getCellRangeByPosition(a["x"], a["y"], a["x"] + a["l"] - 1, a["y"] + a["h"] - 1)

    def gestes(self, plan):
        o, ecartes = g.cellules(plan, self.feuilles, self.feuille.Name)
        n = len(o)
        o = [a for a in o if a.get("regle") not in ("echelle", "barres")]   # LibreOffice ne sait pas annuler un dégradé posé par une extension
        for a in o:   # ce que chaque plage contient déjà : montré avant, vérifié au moment d'écrire ; une feuille créée par le plan est encore vide
            if a["type"] in ("ecrire", "trier") and a["feuille"] in self.feuilles:
                a["vu"] = self.plage(a).getFormulaArray()
                v = [x for r in a["vu"] for x in r if x]
                if a["type"] == "ecrire":
                    a["avant"] = f"{len(v)} cellules déjà remplies : {' ; '.join(v[:5])}…" if len(v) > 5 else " ; ".join(v)
            if a["type"] == "croise" and a["feuille"] in self.feuilles:
                titres = [self.plage(a).getCellByPosition(x, 0).getString() for x in range(a["l"])]
                manque = [x for x in (a["lignes"], a["colonnes"], a["valeurs"]) if x and x not in titres]
                if manque:
                    raise h.Erreur(f"Tableau croisé impossible : {a['plage']} n'a pas de colonne « {manque[0]} ». Précise la plage et les titres.")
        return o, ecartes + n - len(o)

    def appliquer(self, gestes, suivi=None):
        if any("vu" in a and self.plage(a).getFormulaArray() != a["vu"] for a in gestes):
            raise h.Erreur(CHANGE.replace("Le document", "La feuille"))
        for a in gestes:
            getattr(self, "nouvelle" if a["type"] == "feuille" else a["type"])(a)

    def couleur(self, nom, genre="couleurs"):
        return int(self.job.reglages["agir"]["cellules"][genre][nom], 16)

    def ecrire(self, a):
        p, c = self.plage(a), a["contenu"]
        if str(c).startswith("="):   # « Ventes!A1 », la notation d'Excel, est comprise aussi
            c = re.sub(r"\"(?:[^\"]|\"\")*\"|('[^']+'|\w+)!(?=\$?[A-Z])", lambda m: f"${m[1]}." if m[1] else m[0], c, flags=re.I)
        un = p.getCellByPosition(0, 0)
        un.setFormula(str(c))
        jetons = un.getTokens() if str(c).startswith("=") else None   # jetons relatifs : la formule suit chaque cellule
        for y in range(a["h"]):   # une à une : setFormulaArray échappe à l'annulation (Ctrl+Z)
            for x in range(a["l"]):
                k = p.getCellByPosition(x, y)
                k.setTokens(jetons) if jetons else k.setFormula(str(c))

    def nouvelle(self, a):
        self.doc.Sheets.insertNewByName(a["nom"], self.doc.Sheets.Count)

    def format(self, a):
        p = self.plage(a)
        if "gras" in a:
            p.CharWeight = 150.0 if a["gras"] else 100.0
        if "italique" in a:
            p.CharPosture = E("com.sun.star.awt.FontSlant", "ITALIC" if a["italique"] else "NONE")
        if "fond" in a:
            p.CellBackColor = -1 if a["fond"] == "aucun" else self.couleur(a["fond"])
        if "encre" in a:
            p.CharColor = self.couleur(a["encre"], "encres")
        if "aligner" in a:
            p.HoriJustify = E("com.sun.star.table.CellHoriJustify", {"gauche": "LEFT", "centre": "CENTER", "droite": "RIGHT"}[a["aligner"]])
        if "nombre" in a:
            f, us = self.doc.NumberFormats, uno.createUnoStruct("com.sun.star.lang.Locale", "en", "US", "")
            code = self.job.reglages["agir"]["cellules"]["nombres"][a["nombre"]]
            n = f.queryKey(code, us, False)
            p.NumberFormat = f.addNew(code, us) if n < 0 else n

    def trier(self, a):
        s = uno.createUnoStruct("com.sun.star.table.TableSortField")
        s.Field, s.IsAscending = a["cle"], a["croissant"]
        d = proprietes(ContainsHeader=a["titres"], IsSortColumns=False, BindFormatsToContent=True, SortFields=uno.Any("[]com.sun.star.table.TableSortField", (s,)))
        uno.invoke(self.plage(a), "sort", (uno.Any("[]com.sun.star.beans.PropertyValue", d),))

    def filtrer(self, a):
        b, z = self.doc.DatabaseRanges, self.plage(a).getRangeAddress()
        coins = lambda r: (r.Sheet, r.StartColumn, r.StartRow, r.EndColumn, r.EndRow)
        d = next((x for x in (b.getByIndex(i) for i in range(b.Count)) if coins(x.getDataArea()) == coins(z)), None)
        if d is None:
            nom = next(f"Hibou_{i}" for i in range(1, 10000) if not b.hasByName(f"Hibou_{i}"))
            b.addNewByName(nom, z)
            d = b.getByName(nom)
        d.AutoFilter = True
        q, champ = d.getFilterDescriptor(), uno.createUnoStruct("com.sun.star.sheet.TableFilterField3")
        champ.Field, champ.Operator, valeurs = a["cle"], 2, []   # 2 : EMPTY < NOT_EMPTY < EQUAL
        for t in a["valeurs"]:
            v = uno.createUnoStruct("com.sun.star.sheet.FilterFieldValue")
            v.StringValue, v.FilterType = t, 1
            valeurs.append(v)
        champ.Values = tuple(valeurs)
        q.ContainsHeader = True
        q.setFilterFields3((champ,))
        d.refresh()

    def regle(self, a):
        styles, nom = self.doc.StyleFamilies.getByName("CellStyles"), f"Hibou {a['fond']}"
        if not styles.hasByName(nom):
            styles.insertByName(nom, self.doc.createInstance("com.sun.star.style.CellStyle"))
            styles.getByName(nom).CellBackColor = self.couleur(a["fond"])
        p, texte = self.plage(a), isinstance(a["valeur"], str)
        if a["regle"] == "contient":
            signe, v = "FORMULA", f'ISNUMBER(SEARCH("{a["valeur"]}";{self.nom(p.getCellByPosition(0, 0))}))'
        else:
            signe, v = {"superieur": "GREATER", "inferieur": "LESS", "egal": "EQUAL"}[a["regle"]], f'"{a["valeur"]}"' if texte else str(a["valeur"])
        c = p.ConditionalFormat
        c.addNew(proprietes(Operator=E("com.sun.star.sheet.ConditionOperator", signe), Formula1=v, StyleName=nom, SourcePosition=p.getCellByPosition(0, 0).getCellAddress()))
        p.ConditionalFormat = c

    def liste(self, a):
        p = self.plage(a)
        v = p.Validation
        v.Type, v.ShowList = E("com.sun.star.sheet.ValidationType", "LIST"), 1
        v.ShowErrorMessage = True
        v.setFormula1(";".join(f'"{x}"' for x in a["valeurs"]))
        p.Validation = v

    def inserer(self, a):
        f = self.doc.Sheets.getByName(a["feuille"])
        f.Rows.insertByIndex(a["y"], a["nombre"]) if a["quoi"] == "lignes" else f.Columns.insertByIndex(a["x"], a["nombre"])

    def graphique(self, a):
        f, p = self.doc.Sheets.getByName(a["feuille"]), self.plage(a)
        pris = {n for i in range(self.doc.Sheets.Count) for n in self.doc.Sheets.getByIndex(i).Charts.getElementNames()}   # un nom sert une fois dans tout le classeur
        nom = next(x for x in (f"Hibou {i}" for i in range(1, 10000)) if x not in pris)
        # À droite des données ; première ligne en légende, première colonne en étiquettes si elle porte du texte.
        z = uno.createUnoStruct(BOITE, p.Position.X + p.Size.Width + 800, p.Position.Y, 13000, 8000)
        etiquettes = a["l"] > 1 and p.getCellByPosition(0, a["h"] - 1).getType().value == "TEXT"
        titres = p.getCellByPosition(a["l"] - 1, 0).getType().value == "TEXT"
        f.Charts.addNewByName(nom, z, (p.getRangeAddress(),), titres, etiquettes)
        c = f.Charts.getByName(nom).getEmbeddedObject()
        genre = {"colonnes": "BarDiagram", "barres": "BarDiagram", "courbes": "LineDiagram", "secteurs": "PieDiagram"}[a["forme"]]
        c.setDiagram(c.createInstance(f"com.sun.star.chart.{genre}"))
        if a["forme"] == "barres":
            c.getDiagram().Vertical = True
        c.HasMainTitle = bool(a["nom"])
        if a["nom"]:
            c.getTitle().String = a["nom"]

    def croise(self, a):
        s = self.doc.Sheets
        nom = next(x for x in (f"Croisé {i}" for i in range(1, 10000)) if not s.hasByName(x))
        s.insertNewByName(nom, s.Count)
        t = s.getByName(nom).getDataPilotTables()
        d = t.createDataPilotDescriptor()
        d.setSourceRange(self.plage(a).getRangeAddress())
        d.ShowFilterButton = False
        for champ, sens in ((a["lignes"], "ROW"), (a["colonnes"], "COLUMN"), (a["valeurs"], "DATA")):
            if champ:
                x = d.getDataPilotFields().getByName(champ)
                x.Orientation = E("com.sun.star.sheet.DataPilotFieldOrientation", sens)
                if sens == "DATA":
                    x.Function = E("com.sun.star.sheet.GeneralFunction", {"somme": "SUM", "nombre": "COUNT", "moyenne": "AVERAGE"}[a["calcul"]])
        t.insertNewByName("Hibou", s.getByName(nom).getCellByPosition(0, 2).getCellAddress(), d)


class Impress:
    """Impress n'inscrit dans son historique (Ctrl+Z) ni un texte changé par une extension, ni une diapositive ajoutée : defaire() s'en charge, tant que la boîte est ouverte."""
    genre, separateur, ailleurs, MOTIF = "diapos", "", "", r"\[D(\d+)\]"
    agir, quoi, reperes, sans = "Que doit faire Hibou dans la présentation ?", "la présentation entière", "le numéro de la diapositive, par exemple [D3]", "La présentation est vide."

    def __init__(self, job, doc):
        self.job, self.doc, self.limite, self.note = job, doc, h.reglages()["limite"], ""
        self.textes, self.neuves = [], []

    def extrait(self):
        s = self.doc.CurrentController.getSelection()
        if s is None:
            return ""
        return s.getString() if hasattr(s, "getString") else "\n".join(s.getByIndex(i).getString() for i in range(s.getCount()) if hasattr(s.getByIndex(i), "getString"))

    @staticmethod
    def zones(d):
        titre = lambda f: f.ShapeType.endswith("TitleTextShape")
        return sorted((f for f in d if hasattr(f, "getString") and (f.getString().strip() or f.ShapeType.startswith("com.sun.star.presentation.") and f.ShapeType.endswith(("TitleTextShape", "OutlinerShape", "SubtitleShape")))), key=lambda f: not titre(f))

    def lire(self):
        o, self.pages, n = [], [], self.doc.DrawPages.Count
        for i, d in enumerate(self.doc.DrawPages, 1):
            zs = self.zones(d)
            self.pages.append({"textes": [z.getString() for z in zs]})
            o += [f"Diapositive {i}", *(f"[{i}.{k}|{'titre' if z.ShapeType.endswith('TitleTextShape') else 'texte'}] {z.getString()}" for k, z in enumerate(zs, 1))]
            for f in d:
                if f.ShapeType.endswith("TableShape"):
                    m = f.Model
                    o += ["Tableau, à ne pas modifier :", *("| " + " | ".join(m.getCellByPosition(x, y).getString() for x in range(m.ColumnCount)) for y in range(m.RowCount))]
            if sum(map(len, o)) > self.limite:
                break
        self.note = f"Longue présentation : Hibou n'a lu que les {len(self.pages)} premières diapositives." if len(self.pages) < n else ""
        return "\n".join(o)

    def aller(self, r):
        if 0 < int(r) <= self.doc.DrawPages.Count:
            self.doc.CurrentController.setCurrentPage(self.doc.DrawPages.getByIndex(int(r) - 1))

    def gestes(self, plan):
        return g.diapos(plan, self.pages)

    def appliquer(self, gestes, suivi=None):
        D, c = self.doc.DrawPages, self.doc.CurrentController
        ds = list(D)
        zones = [self.zones(d) for d in ds[:len(self.pages)]]
        if [[z.getString() for z in x] for x in zones] != [p["textes"] for p in self.pages]:
            raise h.Erreur(CHANGE.replace("Le document", "La présentation"))
        self.textes, self.neuves, suite = [], [], {}

        def placer(d, n):
            """Met d après la diapositive n du départ, et après celles déjà mises là."""
            voisin = suite.get(n) or (ds[n - 1] if n else None)
            but = lambda: (voisin.Number if voisin.Number < d.Number else voisin.Number - 1) + 1 if voisin else 1
            for _ in range(D.Count):
                if d.Number == but():
                    break
                c.setCurrentPage(d)
                self.job.ordre(c.Frame, "MovePageDown" if d.Number < but() else "MovePageUp")
            suite[n] = d

        def neuve(a, forme):
            avant = suite.get(a["apres_n"]) or ds[max(a["apres_n"], 1) - 1]
            d = D.insertNewByIndex(avant.Number - 1)   # juste après, avec le même modèle
            self.neuves.append(d)
            d.Layout = forme
            placer(d, a["apres_n"])
            zs = self.zones(d)
            zs[0].setString(a["nom"])
            return d, zs

        def poser(d, genre, x, y, l, h_):
            f = self.doc.createInstance(genre)
            f.Position, f.Size = uno.createUnoStruct(POINT, int(x), int(y)), uno.createUnoStruct(TAILLE, int(l), int(h_))
            d.add(f)
            return f

        def libre(z):
            return z.Position.X, z.Position.Y + z.Size.Height + 600, z.Size.Width

        for a in gestes:
            t = a["type"]
            if t == "remplacer":
                z = zones[a["d"] - 1][a["z"] - 1]
                self.textes.append((z, z.getString()))
                z.setString(a["texte"])
            elif t == "ajouter":   # mises en page d'Impress : 1 titre et contenu, 19 titre seul
                _, zs = neuve(a, 1 if a["points"] else 19)
                if a["points"]:
                    zs[1].setString("\n".join(a["points"]))
                    for p in tous(zs[1]):
                        p.NumberingLevel = 0   # premier niveau du modèle, avec sa puce
            elif t == "tableau":
                d, zs = neuve(a, 19)
                x, y, l = libre(zs[0])
                f = poser(d, "com.sun.star.drawing.TableShape", x, y, l, 900 * len(a["lignes"]))
                modeles = self.doc.StyleFamilies.getByName("table")
                f.TableTemplate = modeles.getByName("default") if modeles.hasByName("default") else modeles.getByIndex(0)
                f.UseFirstRowStyle = f.UseBandingRowStyle = True
                m = f.Model
                m.Rows.insertByIndex(0, len(a["lignes"]) - 1) if len(a["lignes"]) > 1 else None
                m.Columns.insertByIndex(0, len(a["lignes"][0]) - 1) if len(a["lignes"][0]) > 1 else None
                for i in range(m.ColumnCount):
                    m.Columns.getByIndex(i).Width = l // m.ColumnCount
                for j, r in enumerate(a["lignes"]):
                    for i, v in enumerate(r):
                        m.getCellByPosition(i, j).setString(v)
            elif t == "schema":
                d, zs = neuve(a, 19)
                x, y, l = libre(zs[0])
                w = l / len(a["etapes"])
                for i, v in enumerate(a["etapes"]):
                    f = poser(d, "com.sun.star.drawing.CustomShape", x + i * w, y + 2000, w * 1.04, 3500)
                    f.CustomShapeGeometry = proprietes(Type="chevron" if i else "pentagon-right")
                    f.TextWordWrap, f.TextAutoGrowHeight = True, False
                    f.Size = uno.createUnoStruct(TAILLE, int(w * 1.04), 3500)
                    f.TextVerticalAdjust = E("com.sun.star.drawing.TextVerticalAdjust", "CENTER")
                    f.setString(v)
                    f.ParaAdjust = E("com.sun.star.style.ParagraphAdjust", "CENTER")
                    f.CharHeight = 16 if len(a["etapes"]) < 5 else 12
        for a in gestes:
            if a["type"] == "deplacer":
                placer(ds[a["d"] - 1], a["apres_n"])
        for a in gestes:
            if a["type"] == "supprimer":
                D.remove(ds[a["d"] - 1])

    def defaire(self):
        for d in self.neuves:
            self.doc.DrawPages.remove(d)
        for z, t in reversed(self.textes):
            z.setString(t)
        self.textes, self.neuves = [], []


CONSIGNES = "\n\nConsignes habituelles de la personne, à suivre quand elles s'appliquent : "


class Demander(unohelper.Base, XJobExecutor):
    def __init__(self, ctx):
        self.ctx, self.sm = ctx, ctx.ServiceManager

    def service(self, nom):
        return self.sm.createInstanceWithContext(nom, self.ctx)

    def ordre(self, cadre, nom):
        self.service("com.sun.star.frame.DispatchHelper").executeDispatch(cadre, f".uno:{nom}", "", 0, ())

    def nom(self):
        """Nom de la personne dans LibreOffice, pour signer un commentaire."""
        c = self.service("com.sun.star.configuration.ConfigurationProvider").createInstanceWithArguments("com.sun.star.configuration.ConfigurationAccess", proprietes(nodepath="/org.openoffice.UserProfile/Data"))
        return " ".join(filter(None, (c.getByName("givenname"), c.getByName("sn")))) or "Hibou"

    def trigger(self, action):
        doc = self.service("com.sun.star.frame.Desktop").getCurrentComponent()
        genre = Writer if doc.supportsService("com.sun.star.text.TextDocument") else Calc if doc.supportsService("com.sun.star.sheet.SpreadsheetDocument") else Impress
        if action == "consignes":
            return Consignes(self, doc, genre.genre).montrer()
        try:
            client = h.Client()
            self.reglages, agir = client.r, action == "agir"
            if agir and not client.r["agir"]:
                raise h.Erreur(client.r["sans_agir"])
            cible, a = genre(self, doc), next((x for x in client.r["actions"] if x["id"] == action), None)
            texte = "" if agir else cible.extrait()
            entier = not texte.strip()
            if entier:   # rien de sélectionné : la demande porte sur le document entier
                try:
                    texte = cible.lire()
                except h.Erreur:
                    if agir or a:
                        raise
        except h.Erreur as e:
            return self.dire(doc, str(e))
        Boite(self, doc, client, cible, texte, entier, a, agir).montrer()

    def dire(self, doc, texte):
        f = doc.CurrentController.Frame.ContainerWindow
        f.getToolkit().createMessageBox(f, INFOBOX, 1, "Hibou", texte).execute()


class Fenetre:
    """Boîte de dialogue de LibreOffice, construite contrôle par contrôle."""

    def ouvrir(self, job, doc, titre, large, haut):
        self.job, self.doc = job, doc
        self.m = job.service("com.sun.star.awt.UnoControlDialogModel")
        for k, v in {"Width": large, "Height": haut, "Title": titre, "Sizeable": False, "Closeable": True}.items():
            setattr(self.m, k, v)

    def poser(self, genre, nom, x, y, w, hh, **p):
        c = self.m.createInstance(f"com.sun.star.awt.UnoControl{genre}Model")
        for k, v in {"PositionX": x, "PositionY": y, "Width": w, "Height": hh, **p}.items():
            setattr(c, k, v)
        self.m.insertByName(nom, c)

    def relier(self, clics):
        self.d = d = self.job.service("com.sun.star.awt.UnoControlDialog")
        d.setModel(self.m)
        for nom, f in clics.items():
            if d.getControl(nom):
                d.getControl(nom).addActionListener(Clic(f))
        d.createPeer(self.job.service("com.sun.star.awt.Toolkit"), self.doc.CurrentController.Frame.ContainerWindow)


class Consignes(Fenetre):
    """« Mes consignes » : écrites une fois par la personne, jointes à chaque demande faite depuis ce logiciel."""

    def __init__(self, job, doc, genre):
        self.genre = genre
        self.ouvrir(job, doc, "Mes consignes pour Hibou", 260, 130)
        self.poser("FixedText", "etq", 8, 8, 244, 18, Label="Jointes à chaque demande faite d'ici. Exemple : vouvoie le lecteur, phrases courtes.", MultiLine=True)
        self.poser("Edit", "texte", 8, 28, 244, 74, MultiLine=True, VScroll=True, Text=h.consignes(genre), TabIndex=0)
        self.poser("Button", "garder", 140, 108, 60, 15, Label="Enregistrer", DefaultButton=True)
        self.poser("Button", "fermer", 206, 108, 46, 15, Label="Annuler")
        self.relier({"garder": self.garder, "fermer": lambda: self.d.endExecute()})

    def garder(self):
        try:
            h.consignes(self.genre, self.d.getControl("texte").getText())
            self.d.endExecute()
        except OSError:
            self.m.etq.Label = "Impossible d'enregistrer : ton dossier de réglages refuse l'écriture."

    def montrer(self):
        self.d.execute()
        self.d.dispose()


class Boite(Fenetre):
    """Une demande, sa réponse, et quoi en faire. L'attente est dans un fil à part ; l'écran n'est touché que par le fil principal (AsyncCallback)."""

    def __init__(self, job, doc, client, cible, texte, entier, action, agir):
        self.cible, self.agir, self.plan, self.cites = cible, agir, [], []   # agir : le plan est montré, puis appliqué ; sinon une simple question
        self.client, self.texte, self.entier, self.action = client, texte, entier, action
        self.reponse, self.lien, self.coupe, self.occupe = "", "", threading.Event(), False
        self.ouverte, self.fait = True, False
        writer = isinstance(cible, Writer)
        seule = writer and not agir and len(cible.selection) == 1   # plusieurs passages à la fois : on ne sait pas lequel remplacer
        self.ouvrir(job, doc, "Agir avec Hibou" if agir else "Demander à Hibou", 300, 236)
        extrait = " ".join(texte.split())
        dit = "Aucune sélection : la question est posée seule." if not extrait else f"Rien de sélectionné : Hibou lit {cible.quoi}. {cible.note}" if entier else "Sélection : " + (extrait[:170] + "…" if len(extrait) > 170 else extrait)
        self.poser("FixedText", "sel", 8, 8, 284, 18, Label=f"Hibou propose, tu vérifies, puis tu appliques. {cible.note}" if agir else dit, MultiLine=True)
        self.poser("FixedText", "etq", 8, 30, 284, 10, Label=cible.agir if agir else "Ta demande")
        self.poser("Edit", "demande", 8, 41, 218, 15, Text=action["libelle"] if action else "", TabIndex=0)
        self.poser("Button", "envoyer", 230, 41, 62, 15, Label="Demander", DefaultButton=True, TabIndex=1)
        self.poser("FixedText", "etat", 8, 62, 284, 10, Label="")
        self.poser("Edit", "rep", 8, 74, 284, 118 if agir and writer else 132, MultiLine=True, ReadOnly=True, VScroll=True, TabIndex=2)
        if agir and writer:
            self.poser("CheckBox", "suivi", 8, 197, 284, 12, Label="Garder les changements visibles (suivi des modifications)", State=int(doc.RecordChanges))
        x, clics = 8, {"envoyer": self.lancer, "appliquer": self.appliquer, "defaire": self.defaire, "remplacer": self.remplacer, "inserer": self.inserer, "copier": self.copier, "voir": self.voir, "chat": self.ouvrir_chat, "fermer": self.fermer}
        for nom, mot, large, utile in (("appliquer", "Appliquer", 46, agir), ("defaire", "Revenir en arrière", 70, agir and hasattr(cible, "defaire")), ("remplacer", "Remplacer", 44, seule and action and action.get("remplace")), ("inserer", "Insérer", 36, writer and not agir),
                                       ("copier", "Copier", 34, not agir), ("voir", "Voir le passage", 58, entier and not agir and extrait and not (action and writer)), ("chat", "Ouvrir dans le chat", 72, True), ("fermer", "Fermer", 38, True)):
            if utile:
                self.poser("Button", nom, 254 if nom == "fermer" else x, 214, large, 15, Label=mot, Enabled=nom == "fermer")
                x += large + 3
        self.relier(clics)
        self.d.addTopWindowListener(Fermeture(self.fermer))
        self.fil = job.service("com.sun.star.awt.AsyncCallback")

    def montrer(self):
        if self.action:
            self.lancer()
        self.d.execute()
        self.ouverte = False
        self.coupe.set()
        self.d.dispose()

    def fermer(self):
        self.coupe.set()
        self.d.endExecute()

    def ecran(self, f):
        """f() dans le fil principal, si la boîte est encore ouverte."""
        self.fil.addCallback(Rappel(lambda: f() if self.ouverte else None), None)

    def lancer(self):
        if self.occupe:   # le même bouton arrête
            self.coupe.set()
            return
        q = self.d.getControl("demande").getText().strip()
        if not q:
            return
        demande = self.action["demande"] if self.action and q == self.action["libelle"] else q
        self.occupe = True
        self.coupe.clear()
        self.m.envoyer.Label, self.m.etat.Label, self.m.rep.Text = "Arrêter", "Hibou réfléchit…", ""
        self.boutons(False)
        forme = consigne = None
        perso = h.consignes(self.cible.genre)
        if perso:
            demande += CONSIGNES + perso
        if self.entier and self.texte and not self.agir:
            demande += f"\n\nQuand tu t'appuies sur un passage du document, indique où entre crochets : {self.cible.reperes}."
        if self.agir:
            try:
                self.texte = self.cible.lire()   # le document a pu changer depuis la demande précédente
            except h.Erreur as e:
                return self.fin("", "", str(e))
            a = self.client.r["agir"][self.cible.genre]
            consigne = a["consigne"].replace("{separateur}", self.cible.separateur).replace("{ailleurs}", self.cible.ailleurs)
            forme = {"model": "hibou-agir", "response_format": {"type": "json_schema", "json_schema": {"name": self.cible.genre, "schema": a["schema"]}}}
        threading.Thread(target=self.travail, args=(self.client.composer(demande, self.texte, consigne), forme), daemon=True).start()

    def travail(self, question, forme):
        try:
            partiel = (lambda t: None) if forme else (lambda t: t and self.ecran(lambda: self.afficher(t, "Hibou écrit…")))
            r, lien = self.client.demander(question, partiel, self.coupe.is_set, forme)
            self.ecran(lambda: self.fin(r, lien))
        except h.Erreur as e:
            m = str(e)
            self.ecran(lambda: self.fin("", "", m))
        except Exception as e:   # jamais une boîte figée sur « Hibou réfléchit… »
            m = f"L'extension a rencontré une erreur ({type(e).__name__}). Ferme cette fenêtre, puis recommence."
            self.ecran(lambda: self.fin("", "", m))

    def afficher(self, t, etat):
        self.m.rep.Text, self.m.etat.Label = h.lisible(t), etat

    def fin(self, r, lien, erreur=""):
        self.reponse, self.lien, self.occupe = r, lien, False
        self.m.envoyer.Label = "Demander"
        if self.agir and r and not erreur:
            return self.proposer()
        self.cites = list(dict.fromkeys(re.findall(self.cible.MOTIF, r)))
        self.afficher(r, erreur or ("Réponse arrêtée." if self.coupe.is_set() else "Réponse prête." if r else "Hibou n'a rien répondu. Reformule ta demande."))
        self.boutons(bool(r))

    def proposer(self):
        plan, ecartes, note = g.lire(self.reponse), 0, ""
        if self.coupe.is_set() or plan is None:
            self.plan, resume = [], ""
            etat = "Réponse arrêtée." if self.coupe.is_set() else "Hibou n'a pas trouvé comment faire. Précise ta demande, ou fais-la en plusieurs fois."
        else:
            try:
                self.plan, ecartes = self.cible.gestes(plan)
            except h.Erreur as e:
                self.plan = []
                return self.afficher("", str(e))
            resume = str(plan.get("resume") or "")
            etat = "Rien n'est changé pour l'instant. Vérifie, puis applique." if self.plan else "Rien à changer."
            if ecartes:
                note = f"\n\nPropositions écartées, hors du document ou non permises : {ecartes}."
        self.m.rep.Text, self.m.etat.Label = (resume + "\n\n" + g.montrer(self.plan)).strip() + note, etat
        self.boutons(bool(self.plan))
        self.m.chat.Enabled = bool(self.lien)

    def appliquer(self):
        if self.fait:
            return
        u, erreur = self.doc.getUndoManager(), ""
        avant = u.getAllUndoActionTitles()
        u.enterUndoContext("Hibou")   # une seule annulation (Ctrl+Z)
        try:
            self.cible.appliquer(self.plan, bool(self.d.getControl("suivi").getState()) if self.m.hasByName("suivi") else None)
        except h.Erreur as e:
            erreur = str(e)
        except Exception as e:
            erreur = f"LibreOffice a refusé un des changements ({type(e).__name__}) : rien n'a été changé."
        finally:
            u.leaveUndoContext()
        self.inscrit = len(u.getAllUndoActionTitles()) > len(avant) or u.getAllUndoActionTitles()[:1] == ("Hibou",) and avant[:1] != ("Hibou",)
        if erreur:
            self.defaire()   # tout ou rien
        elif not hasattr(self.cible, "defaire"):
            return self.fermer()
        self.boutons(False)
        self.m.etat.Label = erreur or "Appliqué. Vérifie, puis ferme. Après, Ctrl+Z ne défera pas tout."
        self.fait = not erreur
        if self.m.hasByName("defaire"):
            self.m.defaire.Enabled = self.fait
        self.m.envoyer.Enabled = not self.fait
        self.m.chat.Enabled = bool(self.lien)

    def defaire(self):
        if self.inscrit:
            self.doc.getUndoManager().undo()
        if hasattr(self.cible, "defaire"):
            self.cible.defaire()
            self.m.defaire.Enabled = self.fait = False
            self.m.envoyer.Enabled = True
        self.m.etat.Label = "Remis comme avant."
        self.boutons(bool(self.plan))

    def voir(self):
        """Montre le passage cité ; le clic suivant montre le suivant."""
        r = self.cites.pop(0)
        self.cites.append(r)
        try:
            self.cible.aller(r)
            self.m.etat.Label = f"Passage {r}" + (f", {len(self.cites)} passages cités : clique encore pour le suivant." if len(self.cites) > 1 else ".")
        except Exception:
            self.m.etat.Label = "Ce passage n'est plus là. Redemande à Hibou."

    def boutons(self, oui):
        for nom in ("appliquer", "remplacer", "inserer", "copier"):
            if self.m.hasByName(nom):
                self.m.getByName(nom).Enabled = oui
        if self.m.hasByName("voir"):
            self.m.voir.Enabled = oui and bool(self.cites)
        self.m.chat.Enabled = bool(self.lien) and oui

    def ecrire(self, f):
        u = self.doc.getUndoManager()
        u.enterUndoContext("Hibou")   # une seule annulation (Ctrl+Z)
        try:
            f(self.doc.CurrentController.getSelection().getByIndex(0), h.a_poser(self.reponse).replace("\n", "\r"))   # « \r » : paragraphe ; « \n » : simple saut de ligne
        finally:
            u.leaveUndoContext()
        self.fermer()

    def remplacer(self):
        self.ecrire(lambda r, t: r.setString(t))

    def inserer(self):
        self.ecrire(lambda r, t: r.getText().insertString(r.getEnd(), ("\r" if r.getString() else "") + t, False))

    def copier(self):
        self.job.service("com.sun.star.datatransfer.clipboard.SystemClipboard").setContents(Texte(h.a_poser(self.reponse)), None)
        self.m.etat.Label = "Copié."

    def ouvrir_chat(self):
        self.job.service("com.sun.star.system.SystemShellExecute").execute(self.lien, "", 1)


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(Demander, NOM, (NOM,))
