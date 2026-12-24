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

  /* Agir (0.31.0). lire() numérote ce que Hibou voit ; appliquer() relit d'abord et refuse si le document a changé entre-temps. */
  const clair = (t) => Object.assign(new Error(t), { clair: true });
  const STYLES = { titre: "Title", titre1: "Heading1", titre2: "Heading2", titre3: "Heading3", normal: "Normal", citation: "Quote", puces: "ListBullet", numeros: "Normal" };
  const NOMS = Object.fromEntries(Object.entries(STYLES).map(([k, v]) => [v, k === "numeros" ? "normal" : k]));

  // Paragraphes de la sélection, sinon du document ; ceux des tableaux et les vides de fin de page sont laissés tels quels.
  async function paragraphes(c, selection) {
    const s = c.document.getSelection(); s.load("isEmpty"); await c.sync();
    const oui = selection ?? !s.isEmpty, ps = (oui ? s : c.document.body).paragraphs;
    ps.load("items/text,items/styleBuiltIn,items/isListItem,items/tableNestingLevel"); await c.sync();
    return { selection: oui, items: ps.items.filter((p) => !p.tableNestingLevel) };
  }
  const lireDocument = () => Word.run(async (c) => {
    const { selection, items } = await paragraphes(c), lignes = [];
    let taille = 0;
    for (const p of items) {
      taille += p.text.length + 20;
      if (taille > HIBOU.limite) break;
      lignes.push({ n: lignes.length + 1, style: p.isListItem ? "liste" : NOMS[p.styleBuiltIn] || "autre", texte: p.text });
    }
    return { selection, lignes, texte: lignes.map((l) => `[${l.n}|${l.style}] ${l.texte}`).join("\n"),
      note: lignes.length < items.length ? `Document long : Hibou n'a lu que les ${lignes.length} premiers paragraphes. Sélectionne une partie pour la suite.` : selection ? "Seule ta sélection est concernée." : "" };
  });
  const appliquerDocument = (lu, gestes) => Word.run(async (c) => {
    const { selection, items } = await paragraphes(c, lu.selection);
    if (selection !== lu.selection || lu.lignes.some((l, i) => !items[i] || items[i].text !== l.texte)) throw clair(lu.selection ? "La sélection a changé. Sélectionne le passage de nouveau, puis redemande." : "Le document a changé depuis la proposition. Redemande à Hibou.");
    const p = (n) => items[n - 1], apres = {}, numerotes = [];
    const styler = (x, style, enListe) => {
      if (enListe) { x.detachFromList(); x.leftIndent = 0; x.firstLineIndent = 0; }
      x.styleBuiltIn = STYLES[style];
    };
    const nouveau = (n) => (t) => (n === 0 ? (apres[0] ? apres[0].insertParagraph(t, "After") : items[0].insertParagraph(t, "Before")) : (apres[n] || p(n)).insertParagraph(t, "After"));
    const tableau = (ou, lignes, place = "After") => { const t = ou.insertTable(lignes.length, lignes[0].length, place, lignes); t.styleBuiltIn = "GridTable1Light"; t.headerRowCount = 1; return t; };
    for (const g of gestes) {
      if (g.type === "style") { for (const n of g.n) styler(p(n), g.style, p(n).isListItem); if (g.style === "numeros") numerotes.push(g.n.map(p)); }
      else if (g.type === "remplacer") p(g.n).getRange("Content").insertText(g.texte, "Replace");
      else if (g.type === "inserer") { const x = nouveau(g.apres_n)(g.texte); styler(x, g.style, g.apres_n && p(g.apres_n).isListItem); apres[g.apres_n] = x; if (g.style === "numeros") numerotes.push([x]); }
      else if (g.type === "inserer_tableau") { const x = nouveau(g.apres_n)(""); styler(x, "normal", g.apres_n && p(g.apres_n).isListItem); tableau(x, g.lignes); apres[g.apres_n] = x; }
      else if (g.type === "tableau") tableau(p(g.a), g.lignes);
    }
    await c.sync();
    for (const g of gestes.filter((x) => x.type === "accent")) {   // après les remplacements : l'extrait est cherché dans le texte en place
      const trouve = p(g.n).search(g.extrait.replace(/\^/g, "^^"), { matchCase: true }); trouve.load("items"); await c.sync();
      if (trouve.items[0]) trouve.items[0].font[{ gras: "bold", italique: "italic" }[g.effet] || "underline"] = g.effet === "souligne" ? "Single" : true;
    }
    for (const suite of numerotes) {   // chaque liste numérotée repart à 1
      const l = suite[0].startNewList(); l.load("id"); await c.sync();
      l.setLevelNumbering(0, "Arabic", [0, "."]);
      for (const x of suite.slice(1)) x.attachToList(l.id, 0);
    }
    for (const g of gestes) { if (g.type === "supprimer") p(g.n).delete(); if (g.type === "tableau") for (let n = g.de; n <= g.a; n++) p(n).delete(); }
    await c.sync();
  });

  // Formules lues et écrites en notation anglaise, la même sur tous les postes ; Excel les affiche dans la langue de la personne.
  const lireFeuille = () => Excel.run(async (c) => {
    const s = c.workbook.getSelectedRange(), f = s.worksheet; s.load("address,cellCount"); f.load("id,name"); await c.sync();
    const u = (s.cellCount === 1 ? f : s).getUsedRangeOrNullObject(true); u.load("rowCount,columnCount,rowIndex,columnIndex"); await c.sync();
    const active = s.address.replace(/^.*!/, ""), cel = [];
    let trop = false;
    if (!u.isNullObject) {
      const max = Math.max(1, Math.floor(5000 / u.columnCount)); trop = u.rowCount > max;
      const r = trop ? u.getAbsoluteResizedRange(max, u.columnCount) : u; r.load("formulas,text"); await c.sync();
      r.formulas.forEach((l, i) => l.forEach((x, j) => { if (x !== "") cel.push(`${colonne(u.columnIndex + j)}${u.rowIndex + i + 1} : ${String(x).startsWith("=") ? `${x} → ${r.text[i][j]}` : r.text[i][j]}`); }));
    }
    return { feuille: f.id, separateur: ",", texte: `Feuille « ${f.name} », sélection : ${active}\n${cel.join("\n") || "Aucune cellule remplie."}`,
      note: trop ? "Grand tableau : Hibou n'en a lu que le début. Sélectionne la partie utile." : "" };
  });
  const plages = (c, id, gestes) => { const f = c.workbook.worksheets.getItem(id); return gestes.map((g) => { const r = f.getRange(g.plage); r.load("formulas"); return r; }); };
  // Ce que chaque plage contient déjà : montré avant, vérifié au moment d'écrire.
  const completer = (lu) => (gestes) => Excel.run(async (c) => {
    const rs = plages(c, lu.feuille, gestes); await c.sync();
    gestes.forEach((g, i) => { g.vu = JSON.stringify(rs[i].formulas); const v = rs[i].formulas.flat().filter((x) => x !== ""); g.avant = v.length ? (v.length > 5 ? `${v.length} cellules déjà remplies : ${v.slice(0, 5).join(" ; ")}…` : v.join(" ; ")) : ""; });
  });
  const appliquerFeuille = (lu, gestes) => Excel.run(async (c) => {
    const rs = plages(c, lu.feuille, gestes); await c.sync();
    if (gestes.some((g, i) => JSON.stringify(rs[i].formulas) !== g.vu)) throw clair("La feuille a changé depuis la proposition. Redemande à Hibou.");
    for (const [i, g] of gestes.entries()) {
      const calcul = typeof g.contenu === "string" && g.contenu.startsWith("=");
      if (!calcul || g.l * g.h === 1) { rs[i].formulas = Array.from({ length: g.h }, () => Array(g.l).fill(g.contenu)); continue; }
      const un = rs[i].getCell(0, 0); un.formulas = [[g.contenu]]; un.load("formulasR1C1"); await c.sync();   // notation relative : la même partout
      rs[i].formulasR1C1 = Array.from({ length: g.h }, () => Array(g.l).fill(un.formulasR1C1[0][0]));
    }
    const apres = plages(c, lu.feuille, gestes); await c.sync();
    gestes.forEach((g, i) => { g.ecrit = JSON.stringify(apres[i].formulas); });
  });
  // Selon sa version, Excel n'annule pas (Ctrl+Z) ce qu'écrit un complément : le panneau remet lui-même l'ancien contenu.
  const defaireFeuille = (lu, gestes) => Excel.run(async (c) => {
    const rs = plages(c, lu.feuille, gestes); await c.sync();
    if (gestes.some((g, i) => JSON.stringify(rs[i].formulas) !== g.ecrit)) throw clair("Ces cellules ont changé depuis. Corrige-les à la main.");
    gestes.forEach((g, i) => { rs[i].formulas = JSON.parse(g.vu); }); await c.sync();
  });

  window.HOTE = {
    async pret() {
      const { host } = await Office.onReady(), excel = host === Office.HostType.Excel;
      HOTE.type = excel ? "excel" : "word";
      HOTE.vide = excel ? "Sélectionne des cellules, puis choisis une action. Ou pose ta question ci-dessous." : "Sélectionne un passage du document, puis choisis une action. Ou pose ta question ci-dessous.";
      if (excel) { delete HOTE.inserer; delete HOTE.remplacer; }   // une réponse ne se pose pas dans une feuille ; « Agir » y écrit, cellule par cellule
      HOTE.agir = excel ? "cellules" : "document";
      HOTE.exemple = excel ? "Que doit écrire Hibou dans la feuille ?" : "Que doit changer Hibou dans le document ?";
      HOTE.lire = excel ? async () => { const lu = await lireFeuille(); HOTE.completer = completer(lu); return lu; } : lireDocument;
      HOTE.appliquer = excel ? appliquerFeuille : appliquerDocument;
      if (excel) HOTE.defaire = defaireFeuille;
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
