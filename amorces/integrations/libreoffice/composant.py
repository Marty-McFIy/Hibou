"""Hibou pour LibreOffice (#79) : menu « Hibou » de Writer et de Calc. La boîte de dialogue garde les contrôles et le thème de LibreOffice."""
import threading, uno, unohelper
from com.sun.star.awt import XActionListener, XCallback, XTopWindowListener
from com.sun.star.awt.MessageBoxType import INFOBOX
from com.sun.star.beans import PropertyValue
from com.sun.star.datatransfer import DataFlavor, XTransferable
from com.sun.star.task import XJobExecutor

import hibou_client as h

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

    def __init__(self, job, doc, client, texte, action, writer):
        self.job, self.doc, self.client, self.texte, self.action, self.writer = job, doc, client, texte, action, writer
        self.reponse, self.lien, self.coupe, self.occupe = "", "", threading.Event(), False
        self.ouverte = True
        seule = writer and doc.CurrentController.getSelection().getCount() == 1   # plusieurs passages à la fois : on ne sait pas lequel remplacer
        self.m = m = job.service("com.sun.star.awt.UnoControlDialogModel")
        for k, v in {"Width": 300, "Height": 236, "Title": "Demander à Hibou", "Sizeable": False, "Closeable": True}.items():
            setattr(m, k, v)
        extrait = " ".join(texte.split())
        self.poser("FixedText", "sel", 8, 8, 284, 18, Label=("Sélection : " + (extrait[:170] + "…" if len(extrait) > 170 else extrait)) if extrait else "Aucune sélection : la question est posée seule.", MultiLine=True)
        self.poser("FixedText", "etq", 8, 30, 284, 10, Label="Ta demande")
        self.poser("Edit", "demande", 8, 41, 218, 15, Text=action["libelle"] if action else "", TabIndex=0)
        self.poser("Button", "envoyer", 230, 41, 62, 15, Label="Demander", DefaultButton=True, TabIndex=1)
        self.poser("FixedText", "etat", 8, 62, 284, 10, Label="")
        self.poser("Edit", "rep", 8, 74, 284, 132, MultiLine=True, ReadOnly=True, VScroll=True, TabIndex=2)
        x = 8
        for nom, mot, large, f in (("remplacer", "Remplacer", 54, self.remplacer), ("inserer", "Insérer", 46, self.inserer), ("copier", "Copier", 46, self.copier),
                                   ("chat", "Ouvrir dans le chat", 76, self.ouvrir_chat), ("fermer", "Fermer", 46, self.fermer)):
            if nom == "remplacer" and not (seule and action and action.get("remplace")) or nom == "inserer" and not writer:
                continue
            self.poser("Button", nom, 246 if nom == "fermer" else x, 214, large, 15, Label=mot, Enabled=nom == "fermer")
            x += large + 4
        self.d = d = job.service("com.sun.star.awt.UnoControlDialog")
        d.setModel(m)
        for nom, f in (("envoyer", self.lancer), ("remplacer", self.remplacer), ("inserer", self.inserer), ("copier", self.copier), ("chat", self.ouvrir_chat), ("fermer", self.fermer)):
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
        threading.Thread(target=self.travail, args=(self.client.composer(demande, self.texte),), daemon=True).start()

    def travail(self, question):
        try:
            r, lien = self.client.demander(question, lambda t: t and self.ecran(lambda: self.afficher(t, "Hibou écrit…")), self.coupe.is_set)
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
        self.afficher(r, erreur or ("Réponse arrêtée." if self.coupe.is_set() else "Réponse prête." if r else "Hibou n'a rien répondu. Reformule ta demande."))
        self.boutons(bool(r))

    def boutons(self, oui):
        for nom in ("remplacer", "inserer", "copier"):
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
