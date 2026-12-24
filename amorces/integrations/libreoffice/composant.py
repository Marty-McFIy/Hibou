"""Hibou pour LibreOffice (#79) : menu « Hibou » de Writer et de Calc. La boîte de dialogue garde les contrôles et le thème de LibreOffice."""
import threading, uno, unohelper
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


def lire_writer(doc):
    s = doc.CurrentController.getSelection()
    if not s or not s.supportsService("com.sun.star.text.TextRanges"):
        return ""
    return "\n".join(s.getByIndex(i).getString() for i in range(s.getCount())).strip("\n")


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


# --- Agir (0.31.0). lire() numérote ce que Hibou voit ; appliquer() relit d'abord et refuse si le document a changé entre-temps. ---
STYLES = {"titre": "Title", "titre1": "Heading 1", "titre2": "Heading 2", "titre3": "Heading 3", "normal": "Text body", "citation": "Quotations", "puces": "Text body", "numeros": "Text body"}
LISTES = {"puces": "List 1", "numeros": "Numbering 123"}
CHANGE = "Le document a changé depuis la proposition. Redemande à Hibou."


class Writer:
    genre, separateur = "document", ""

    def __init__(self, job, doc):
        self.job, self.doc, self.limite = job, doc, h.reglages()["limite"]
        s = doc.CurrentController.getSelection()
        self.selection = [s.getByIndex(i) for i in range(s.getCount())] if s and s.supportsService("com.sun.star.text.TextRanges") else []
        if not any(x.getString() for x in self.selection):
            self.selection = []

    def paragraphes(self):
        """Paragraphes de la sélection, sinon du document ; les tableaux déjà là ne sont pas touchés."""
        t, e, o = self.doc.Text, self.doc.Text.createEnumeration(), []
        while e.hasMoreElements():
            p = e.nextElement()
            if p.supportsService("com.sun.star.text.Paragraph") and (not self.selection or any(self.touche(t, p, s) for s in self.selection)):
                o.append(p)
        return o

    @staticmethod
    def touche(t, p, s):
        try:   # compareRegionStarts(a, b) : 1 si a commence avant b
            return t.compareRegionStarts(p.getStart(), s.getEnd()) > 0 and t.compareRegionEnds(p.getEnd(), s.getStart()) < 0 or t.compareRegionStarts(p.getStart(), s.getStart()) == 0
        except Exception:   # sélection dans un tableau, un cadre ou une note
            return False

    def lire(self):
        noms, self.lignes, taille, ps = {v: k for k, v in STYLES.items() if k not in LISTES}, [], 0, self.paragraphes()
        for p in ps:
            t = p.getString()
            taille += len(t) + 20
            if taille > self.limite:
                break
            style = "liste" if p.NumberingStyleName and p.NumberingIsNumber and not p.ParaStyleName.startswith(("Heading", "Title")) else noms.get(p.ParaStyleName, "normal" if p.ParaStyleName == "Standard" else "autre")
            self.lignes.append({"n": len(self.lignes) + 1, "style": style, "texte": t})
        if not any(x["texte"].strip() for x in self.lignes):
            raise h.Erreur("La sélection n'est pas dans le texte principal du document." if self.selection else "Le document est vide. Écris d'abord un texte, puis demande à Hibou de le mettre en forme.")
        self.note = f"Document long : Hibou n'a lu que les {len(self.lignes)} premiers paragraphes." if len(self.lignes) < len(ps) else "Seule ta sélection est concernée." if self.selection else ""
        return "\n".join(f"[{x['n']}|{x['style']}] {x['texte']}" for x in self.lignes)

    def gestes(self, plan):
        return g.document(plan, self.lignes)

    def appliquer(self, gestes):
        ps, t = self.paragraphes(), self.doc.Text
        if len(ps) < len(self.lignes) or any(p.getString() != x["texte"] for p, x in zip(ps, self.lignes)):
            raise h.Erreur(CHANGE)
        apres = {}

        def styler(p, style, premier=True):
            p.ParaStyleName = STYLES[style]
            p.NumberingStyleName = LISTES.get(style, "")
            if style == "numeros":
                p.ParaIsNumberingRestart = premier   # chaque liste numérotée repart à 1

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

        for a in gestes:
            if a["type"] == "style":
                for i, n in enumerate(a["n"]):
                    styler(ps[n - 1], a["style"], i == 0)
            elif a["type"] == "remplacer":
                ps[a["n"] - 1].setString(a["texte"])
            elif a["type"] == "inserer":
                styler(ajouter(a["apres_n"], a["texte"]), a["style"])
            elif a["type"] == "inserer_tableau":
                p = ajouter(a["apres_n"], "")
                styler(p, "normal")
                tableau(p, a["lignes"])
        for a in gestes:   # après les remplacements : l'extrait est cherché dans le texte en place
            if a["type"] == "accent":
                p = ps[a["n"] - 1]
                i = p.getString().find(a["extrait"])
                if i >= 0:
                    c = t.createTextCursorByRange(p.getStart())
                    c.goRight(i, False)
                    c.goRight(len(a["extrait"]), True)
                    nom, v = {"gras": ("CharWeight", 150.0), "italique": ("CharPosture", uno.Enum("com.sun.star.awt.FontSlant", "ITALIC")), "souligne": ("CharUnderline", 1)}[a["effet"]]
                    setattr(c, nom, v)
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
    genre, separateur = "cellules", ";"

    def __init__(self, job, doc):
        self.doc, self.feuille = doc, doc.CurrentController.ActiveSheet
        s = doc.CurrentController.getSelection()
        self.zone = s.getRangeAddress() if s and hasattr(s, "getRangeAddress") else None

    def lire(self):
        c, z = self.feuille.createCursor(), self.zone
        c.gotoEndOfUsedArea(False)
        f = c.getRangeAddress()
        if z and (z.StartColumn, z.StartRow) != (z.EndColumn, z.EndRow):
            x0, y0, x1, y1 = z.StartColumn, z.StartRow, min(z.EndColumn, f.EndColumn), min(z.EndRow, f.EndRow)
        else:
            x0, y0, x1, y1 = 0, 0, f.EndColumn, f.EndRow
        fin = min(y1, y0 + max(1, 5000 // max(1, x1 - x0 + 1)) - 1)
        self.note = "Grand tableau : Hibou n'en a lu que le début. Sélectionne la partie utile." if fin < y1 else ""
        o = []
        for y in range(y0, fin + 1):
            for x in range(x0, x1 + 1):
                k = self.feuille.getCellByPosition(x, y)
                if k.getFormula():
                    o.append(f"{self.nom(k)} : {k.getFormula()} → {k.getString()}" if k.getFormula().startswith("=") else f"{self.nom(k)} : {k.getString()}")
        choix = self.nom(self.feuille.getCellByPosition(z.StartColumn, z.StartRow)) + ":" + self.nom(self.feuille.getCellByPosition(min(z.EndColumn, 16383), z.EndRow)) if z else "aucune"
        return f"Feuille « {self.feuille.Name} », sélection : {choix}\n" + ("\n".join(o) or "Aucune cellule remplie.")

    @staticmethod
    def nom(k):
        return k.AbsoluteName.rsplit(".", 1)[-1].replace("$", "")

    def plage(self, a):
        return self.feuille.getCellRangeByPosition(a["x"], a["y"], a["x"] + a["l"] - 1, a["y"] + a["h"] - 1)

    def gestes(self, plan):
        o, ecartes = g.cellules(plan)
        for a in o:   # ce que chaque plage contient déjà : montré avant, vérifié au moment d'écrire
            a["vu"] = self.plage(a).getFormulaArray()
            v = [x for r in a["vu"] for x in r if x]
            a["avant"] = f"{len(v)} cellules déjà remplies : {' ; '.join(v[:5])}…" if len(v) > 5 else " ; ".join(v)
        return o, ecartes

    def appliquer(self, gestes):
        if any(self.plage(a).getFormulaArray() != a["vu"] for a in gestes):
            raise h.Erreur(CHANGE.replace("Le document", "La feuille"))
        for a in gestes:
            p, c = self.plage(a), a["contenu"]
            un = p.getCellByPosition(0, 0)
            un.setFormula(str(c))
            jetons = un.getTokens() if str(c).startswith("=") else None   # jetons relatifs : la formule suit chaque cellule
            for y in range(a["h"]):   # une à une : setFormulaArray échappe à l'annulation (Ctrl+Z)
                for x in range(a["l"]):
                    k = p.getCellByPosition(x, y)
                    k.setTokens(jetons) if jetons else k.setFormula(str(c))


class Demander(unohelper.Base, XJobExecutor):
    def __init__(self, ctx):
        self.ctx, self.sm = ctx, ctx.ServiceManager

    def service(self, nom):
        return self.sm.createInstanceWithContext(nom, self.ctx)

    def trigger(self, action):
        doc = self.service("com.sun.star.frame.Desktop").getCurrentComponent()
        try:
            client = h.Client()
        except h.Erreur as e:
            return self.dire(doc, str(e))
        writer = doc.supportsService("com.sun.star.text.TextDocument")
        if action == "agir" and not client.r["agir"]:
            return self.dire(doc, client.r["sans_agir"])
        if action == "agir":
            try:
                cible = (Writer if writer else Calc)(self, doc)
                texte = cible.lire()
            except h.Erreur as e:
                return self.dire(doc, str(e))
            return Boite(self, doc, client, texte, None, writer, cible).montrer()
        texte = lire_writer(doc) if writer else lire_calc(doc)
        a = next((x for x in client.r["actions"] if x["id"] == action), None)
        if a and not texte.strip():
            return self.dire(doc, "Sélectionne d'abord un passage du document." if writer else "Sélectionne d'abord des cellules, en une seule plage.")
        Boite(self, doc, client, texte, a, writer).montrer()

    def dire(self, doc, texte):
        f = doc.CurrentController.Frame.ContainerWindow
        f.getToolkit().createMessageBox(f, INFOBOX, 1, "Hibou", texte).execute()


class Boite:
    """Une demande, sa réponse, et quoi en faire. L'attente est dans un fil à part ; l'écran n'est touché que par le fil principal (AsyncCallback)."""

    def __init__(self, job, doc, client, texte, action, writer, cible=None):
        self.cible, self.plan = cible, []   # cible : Writer ou Calc, pour agir ; sinon une simple question
        self.job, self.doc, self.client, self.texte, self.action, self.writer = job, doc, client, texte, action, writer
        self.reponse, self.lien, self.coupe, self.occupe = "", "", threading.Event(), False
        self.ouverte = True
        seule = writer and not cible and doc.CurrentController.getSelection().getCount() == 1   # plusieurs passages à la fois : on ne sait pas lequel remplacer
        self.m = m = job.service("com.sun.star.awt.UnoControlDialogModel")
        for k, v in {"Width": 300, "Height": 236, "Title": "Agir avec Hibou" if cible else "Demander à Hibou", "Sizeable": False, "Closeable": True}.items():
            setattr(m, k, v)
        extrait = " ".join(texte.split())
        self.poser("FixedText", "sel", 8, 8, 284, 18, Label=f"Hibou propose, tu vérifies, puis tu appliques. {cible.note}" if cible else ("Sélection : " + (extrait[:170] + "…" if len(extrait) > 170 else extrait)) if extrait else "Aucune sélection : la question est posée seule.", MultiLine=True)
        self.poser("FixedText", "etq", 8, 30, 284, 10, Label=("Que doit changer Hibou dans le document ?" if writer else "Que doit écrire Hibou dans la feuille ?") if cible else "Ta demande")
        self.poser("Edit", "demande", 8, 41, 218, 15, Text=action["libelle"] if action else "", TabIndex=0)
        self.poser("Button", "envoyer", 230, 41, 62, 15, Label="Demander", DefaultButton=True, TabIndex=1)
        self.poser("FixedText", "etat", 8, 62, 284, 10, Label="")
        self.poser("Edit", "rep", 8, 74, 284, 132, MultiLine=True, ReadOnly=True, VScroll=True, TabIndex=2)
        x = 8
        for nom, mot, large, f in (("appliquer", "Appliquer", 54, self.appliquer), ("remplacer", "Remplacer", 54, self.remplacer), ("inserer", "Insérer", 46, self.inserer), ("copier", "Copier", 46, self.copier),
                                   ("chat", "Ouvrir dans le chat", 76, self.ouvrir_chat), ("fermer", "Fermer", 46, self.fermer)):
            if nom == "remplacer" and not (seule and action and action.get("remplace")) or nom == "inserer" and not writer or (nom in ("inserer", "copier") if cible else nom == "appliquer"):
                continue
            self.poser("Button", nom, 246 if nom == "fermer" else x, 214, large, 15, Label=mot, Enabled=nom == "fermer")
            x += large + 4
        self.d = d = job.service("com.sun.star.awt.UnoControlDialog")
        d.setModel(m)
        for nom, f in (("envoyer", self.lancer), ("appliquer", self.appliquer), ("remplacer", self.remplacer), ("inserer", self.inserer), ("copier", self.copier), ("chat", self.ouvrir_chat), ("fermer", self.fermer)):
            if d.getControl(nom):
                d.getControl(nom).addActionListener(Clic(f))
        d.createPeer(job.service("com.sun.star.awt.Toolkit"), doc.CurrentController.Frame.ContainerWindow)
        d.addTopWindowListener(Fermeture(self.fermer))
        self.fil = job.service("com.sun.star.awt.AsyncCallback")

    def poser(self, genre, nom, x, y, w, hh, **p):
        c = self.m.createInstance(f"com.sun.star.awt.UnoControl{genre}Model")
        for k, v in {"PositionX": x, "PositionY": y, "Width": w, "Height": hh, **p}.items():
            setattr(c, k, v)
        self.m.insertByName(nom, c)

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
        if self.cible:
            try:
                self.texte = self.cible.lire()   # le document a pu changer depuis la demande précédente
            except h.Erreur as e:
                return self.fin("", "", str(e))
            a = self.client.r["agir"][self.cible.genre]
            consigne = a["consigne"].replace("{separateur}", self.cible.separateur)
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
        if self.cible and r and not erreur:
            return self.proposer()
        self.afficher(r, erreur or ("Réponse arrêtée." if self.coupe.is_set() else "Réponse prête." if r else "Hibou n'a rien répondu. Reformule ta demande."))
        self.boutons(bool(r))

    def proposer(self):
        plan, ecartes, note = g.lire(self.reponse), 0, ""
        if self.coupe.is_set() or plan is None:
            self.plan, resume = [], ""
            etat = "Réponse arrêtée." if self.coupe.is_set() else "Hibou n'a pas trouvé comment faire. Précise ta demande, ou fais-la en plusieurs fois."
        else:
            self.plan, ecartes = self.cible.gestes(plan)
            resume = str(plan.get("resume") or "")
            etat = "Rien n'est changé pour l'instant. Vérifie, puis applique." if self.plan else "Rien à changer."
            if ecartes:
                note = f"\n\nPropositions écartées, hors du document ou non permises : {ecartes}."
        self.m.rep.Text, self.m.etat.Label = (resume + "\n\n" + g.montrer(self.plan)).strip() + note, etat
        self.boutons(bool(self.plan))
        self.m.chat.Enabled = bool(self.lien)

    def appliquer(self):
        u, erreur = self.doc.getUndoManager(), ""
        avant = u.getAllUndoActionTitles()
        u.enterUndoContext("Hibou")   # une seule annulation (Ctrl+Z)
        try:
            self.cible.appliquer(self.plan)
        except h.Erreur as e:
            erreur = str(e)
        except Exception as e:
            erreur = f"LibreOffice a refusé un des changements ({type(e).__name__}) : rien n'a été changé."
        finally:
            u.leaveUndoContext()
        if not erreur:
            return self.fermer()
        if len(u.getAllUndoActionTitles()) > len(avant):   # tout ou rien
            u.undo()
        self.m.etat.Label = erreur
        self.boutons(False)

    def boutons(self, oui):
        for nom in ("appliquer", "remplacer", "inserer", "copier"):
            if self.m.hasByName(nom):
                self.m.getByName(nom).Enabled = oui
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
