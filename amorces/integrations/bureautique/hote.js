/* Hibou dans Word et Excel (Office.js servi par la page d'accueil, sans Internet). */
(() => {
  const lignes = (t) => t.replace(/\r\n?/g, "\n");
  const colonne = (n) => (n < 26 ? "" : colonne(Math.floor(n / 26) - 1)) + String.fromCharCode(65 + (n % 26));

  const lireWord = () => Word.run(async (c) => { const r = c.document.getSelection(); r.load("text"); await c.sync(); return { texte: lignes(r.text), origine: "Sélection dans le document" }; });

  const lireExcel = () => Excel.run(async (c) => {
    const s = c.workbook.getSelectedRange();
    let r = s.getUsedRangeOrNullObject(true);   // colonne entière : seulement la partie remplie
    s.load("address"); r.load("rowCount,columnCount,rowIndex,columnIndex"); await c.sync();
    const origine = `Cellules ${s.address.replace(/^.*!/, "")}`;
    if (r.isNullObject) return { texte: "", origine };
    if (r.cellCount > 20000) return { texte: "", origine, trop: true };
    const { rowIndex, columnIndex, columnCount } = r, max = Math.ceil(20000 / columnCount);   // au-delà, Excel se fige et la limite de texte est de toute façon passée
    if (r.rowCount > max) r = r.getAbsoluteResizedRange(max, columnCount);
    r.load("formulasLocal,text"); await c.sync();
    const formules = r.formulasLocal.flat().some((f) => typeof f === "string" && f.startsWith("="));
    // Avec des formules : une ligne par cellule remplie (adresse, formule, valeur) ; sinon le tableau tel quel.
    const texte = formules
      ? r.formulasLocal.flatMap((l, i) => l.map((f, j) => (f === "" ? null : `${colonne(columnIndex + j)}${rowIndex + i + 1} : ${String(f).startsWith("=") ? `${f} → ${r.text[i][j]}` : r.text[i][j]}`))).filter(Boolean).join("\n")
      : r.text.map((l) => l.join("\t")).join("\n");
    return { texte, origine };
  });

  window.HOTE = {
    async pret() {
      const { host } = await Office.onReady(), excel = host === Office.HostType.Excel;
      HOTE.type = excel ? "excel" : "word";
      HOTE.vide = excel ? "Sélectionne des cellules, puis choisis une action. Ou pose ta question ci-dessous." : "Sélectionne un passage du document, puis choisis une action. Ou pose ta question ci-dessous.";
      if (excel) { delete HOTE.inserer; delete HOTE.remplacer; }   // rien n'est écrit dans une feuille
    },
    suivre(f) {
      const lire = HOTE.type === "excel" ? lireExcel : lireWord;
      let tour = 0;
      const relire = async () => { const n = ++tour; const s = await lire().catch(() => null); if (n === tour) f(s); };   // plusieurs plages à la fois : rien
      Office.context.document.addHandlerAsync(Office.EventType.DocumentSelectionChanged, relire);
      relire();
    },
    ouvrir: (url) => new Promise((ok, non) => Office.context.ui.displayDialogAsync(url, { height: 70, width: 40 }, (r) => {
      if (r.status !== Office.AsyncResultStatus.Succeeded) return non(new Error(r.error.message));
      const d = r.value, fermer = () => { if (!fermer.ferme) d.close(); };
      d.addEventHandler(Office.EventType.DialogEventReceived, (e) => { if (e.error === 12006) fermer.ferme = true; });   // 12006 : refermée par la personne
      ok(fermer);
    })),
    inserer: (texte) => Word.run(async (c) => {
      const r = c.document.getSelection(); r.load("isEmpty"); await c.sync();
      if (r.isEmpty) r.insertText(texte, "End"); else for (const l of texte.split("\n").reverse()) r.insertParagraph(l, "After");
      await c.sync();
    }).catch(() => { throw new Error("Word n'a pas accepté l'insertion à cet endroit. Copie la réponse, puis colle-la."); }),
    remplacer: (texte, depuis) => Word.run(async (c) => {
      const r = c.document.getSelection(); r.load("text"); await c.sync();
      if (lignes(r.text) !== depuis.texte) throw new Error("La sélection a changé. Sélectionne le passage de nouveau, ou copie la réponse.");
      r.insertText(depuis.texte.endsWith("\n") ? `${texte}\n` : texte, "Replace"); await c.sync();
    }),
  };
})();
