/* Hibou dans Word, Excel et PowerPoint (Office.js servi par la page d'accueil, sans Internet). */
(() => {
  const lignes = (t) => t.replace(/\r\n?/g, "\n").replace(/\v/g, "\n");
  const colonne = (n) => (n < 26 ? "" : colonne(Math.floor(n / 26) - 1)) + String.fromCharCode(65 + (n % 26));
  const clair = (t) => Object.assign(new Error(t), { clair: true });
  const sait = (jeu, v) => Office.context.requirements.isSetSupported(jeu, v);
  let dernier = null;   // dernière lecture : les repères cités dans une réponse y renvoient

  /* Agir (0.31.0). lire() numérote ce que Hibou voit ; appliquer() relit d'abord et refuse si le document a changé entre-temps. */

  // ---------- Word ----------
  const lireSelection = () => Word.run(async (c) => { const r = c.document.getSelection(); r.load("text"); await c.sync(); return { texte: lignes(r.text), origine: "Sélection dans le document" }; });
  const STYLES = { titre: "Title", titre1: "Heading1", titre2: "Heading2", titre3: "Heading3", normal: "Normal", citation: "Quote", puces: "ListBullet", numeros: "Normal" };
  const NOMS = Object.fromEntries(Object.entries(STYLES).map(([k, v]) => [v, k === "numeros" ? "normal" : k]));

  // Paragraphes et tableaux de la sélection, sinon du document. Un tableau est lu à part, cellule par cellule.
  async function morceaux(c, selection) {
    const s = c.document.getSelection(); s.load("isEmpty"); await c.sync();
    const oui = selection ?? !s.isEmpty, ou = oui ? s : c.document.body, ps = ou.paragraphs, ts = ou.tables;
    ps.load("items/text,items/styleBuiltIn,items/isListItem,items/tableNestingLevel"); ts.load("items/values,items/nestingLevel"); await c.sync();
    return { ou, selection: oui, tous: ps.items, items: ps.items.filter((p) => !p.tableNestingLevel), tables: ts.items.filter((t) => t.nestingLevel === 1) };
  }
  const lireDocument = (tout) => Word.run(async (c) => {
    const { ou, selection, tous, items, tables } = await morceaux(c, tout === true ? false : undefined), lignes = [], o = [], notes = [];
    let taille = 0, t = 0, dedans = false;
    for (const p of tous) {
      if (p.tableNestingLevel) {
        if (!dedans && tables[t]) { t++; o.push(`Tableau T${t} :`, ...tables[t - 1].values.map((l, i) => `T${t} ligne ${i + 1} | ${l.join(" | ")}`)); taille += o[o.length - 1].length * tables[t - 1].values.length; }
        dedans = true; continue;
      }
      dedans = false; taille += p.text.length + 20;
      if (taille > HIBOU.limite) break;
      lignes.push({ n: lignes.length + 1, style: p.isListItem ? "liste" : NOMS[p.styleBuiltIn] || "autre", texte: p.text });
      o.push(`[${lignes.length}|${lignes[lignes.length - 1].style}] ${p.text}`);
    }
    let commentaires = [];
    if (sait("WordApi", "1.4")) {
      const cs = ou.getComments(); cs.load("items/authorName,items/content,items/resolved,items/replies"); await c.sync();
      const ouverts = cs.items.filter((x) => !x.resolved), zones = ouverts.map((x) => { const r = x.getRange(), p = r.paragraphs.getFirst(); r.load("text"); p.load("text"); return { r, p }; }); await c.sync();
      commentaires = ouverts.map((x, i) => ({ auteur: x.authorName, texte: x.content, objet: i, n: (lignes.find((l) => l.texte === zones[i].p.text) || {}).n, sur: zones[i].r.text, reponses: x.replies.items.map((y) => `${y.authorName} : ${y.content}`) }));
      if (commentaires.length) o.push("", "Commentaires :", ...commentaires.map((x, i) => `C${i + 1}${x.n ? `, paragraphe ${x.n}` : ""}, de ${x.auteur}, sur « ${Gestes.court(x.sur, 200)} » : ${x.texte}${x.reponses.map((y) => ` ; réponse de ${y}`).join("")}`));
    }
    if (sait("WordApi", "1.6")) {
      const m = ou.getTrackedChanges(); m.load("items/author,items/type,items/text"); await c.sync();
      if (m.items.length) o.push("", "Modifications suivies, pas encore acceptées :", ...m.items.slice(0, 300).map((x) => `${{ Added: "ajout", Deleted: "suppression", Formatted: "mise en forme" }[x.type] || "changement"} de ${x.author} : « ${Gestes.court(x.text, 300)} »`));
    }
    if (lignes.length < items.length) notes.push(`Document long : Hibou n'a lu que les ${lignes.length} premiers paragraphes. Sélectionne une partie pour la suite.`);
    else if (selection) notes.push("Seule ta sélection est concernée.");
    return (dernier = { selection, lignes, commentaires, tableaux: tables.slice(0, t).map((x) => x.values), texte: o.join("\n"), vide: !lignes.some((l) => l.texte.trim()) && !t, note: notes.join(" ") });
  });
  const appliquerDocument = (lu, gestes, { suivi } = {}) => Word.run(async (c) => {
    const { ou, selection, items, tables } = await morceaux(c, lu.selection);
    const perime = selection !== lu.selection || lu.lignes.some((l, i) => !items[i] || items[i].text !== l.texte) || gestes.some((g) => g.t && JSON.stringify((tables[g.t - 1] || {}).values) !== JSON.stringify(lu.tableaux[g.t - 1]));
    if (perime) throw clair(lu.selection ? "La sélection a changé. Sélectionne le passage de nouveau, puis redemande." : "Le document a changé depuis la proposition. Redemande à Hibou.");
    let avant = null, fils = [];
    if (suivi) { c.document.load("changeTrackingMode"); await c.sync(); avant = c.document.changeTrackingMode; c.document.changeTrackingMode = "TrackAll"; }
    if (gestes.some((g) => g.type === "repondre")) { const cs = ou.getComments(); cs.load("items/content,items/resolved"); await c.sync(); fils = cs.items.filter((x) => !x.resolved); if (gestes.some((g) => g.type === "repondre" && (fils[g.c - 1] || {}).content !== lu.commentaires[g.c - 1].texte)) throw clair("Les commentaires ont changé depuis la proposition. Redemande à Hibou."); }
    const p = (n) => items[n - 1], apres = {}, numerotes = [];
    const styler = (x, style, enListe) => {
      if (enListe) { x.detachFromList(); x.leftIndent = 0; x.firstLineIndent = 0; }
      x.styleBuiltIn = STYLES[style];
    };
    const nouveau = (n) => (t) => (n === 0 ? (apres[0] ? apres[0].insertParagraph(t, "After") : items[0].insertParagraph(t, "Before")) : (apres[n] || p(n)).insertParagraph(t, "After"));
    const tableau = (ou, lignes, place = "After") => { const t = ou.insertTable(lignes.length, lignes[0].length, place, lignes); t.styleBuiltIn = "GridTable1Light"; t.headerRowCount = 1; return t; };
    // Seulement les mots qui changent : la mise en forme et les commentaires du reste sont gardés, et le suivi ne montre que ces mots. Fin de paragraphe touchée : remplacé en entier.
    async function changer(g) {
      const x = p(g.n), m = x.getTextRanges([" "], false); m.load("items/text"); await c.sync();
      const a = m.items.map((r) => r.text), b = g.texte.match(/[^ ]* |[^ ]+$/g) || [];
      let i = 0, j = 0;
      while (i < a.length && a[i] === b[i]) i++;
      while (j < Math.min(a.length, b.length) - i && a[a.length - 1 - j] === b[b.length - 1 - j]) j++;
      if (!j || a.join("") !== x.text) return x.getRange("Content").insertText(g.texte, "Replace");
      const neuf = b.slice(i, b.length - j).join("");
      if (a.length - j === i) m.items[i].insertText(neuf, "Start"); else { const r = m.items[i].expandTo(m.items[a.length - j - 1]); if (neuf) r.insertText(neuf, "Replace"); else r.delete(); }
    }
    const extrait = async (g) => { const t = p(g.n).search(g.extrait.replace(/\^/g, "^^").slice(0, 255), { matchCase: true }); t.load("items"); await c.sync(); return t.items[0]; };
    try {
      for (const g of gestes) {   // avant tout remplacement : le commentaire se pose sur le texte lu
        if (g.type === "commenter") { const r = (g.extrait && (await extrait(g))) || p(g.n).getRange("Content"); r.insertComment(g.texte); }
        else if (g.type === "repondre") fils[g.c - 1].reply(g.texte);
      }
      for (const g of gestes) {
        if (g.type === "style") { for (const n of g.n) styler(p(n), g.style, p(n).isListItem); if (g.style === "numeros") numerotes.push(g.n.map(p)); }
        else if (g.type === "aligner") for (const n of g.n) p(n).alignment = { gauche: "Left", centre: "Centered", droite: "Right", justifie: "Justified" }[g.sens];
        else if (g.type === "remplacer") await changer(g);
        else if (g.type === "inserer") { const x = nouveau(g.apres_n)(g.texte); styler(x, g.style, g.apres_n && p(g.apres_n).isListItem); apres[g.apres_n] = x; if (g.style === "numeros") numerotes.push([x]); }
        else if (g.type === "inserer_tableau") { const x = nouveau(g.apres_n)(""); styler(x, "normal", g.apres_n && p(g.apres_n).isListItem); tableau(x, g.lignes); apres[g.apres_n] = x; }
        else if (g.type === "tableau") tableau(p(g.a), g.lignes);
        else if (g.type === "cellule") tables[g.t - 1].getCell(g.l - 1, g.c - 1).body.paragraphs.getFirst().getRange("Content").insertText(g.texte, "Replace");
        else if (g.type === "ligne_tableau") tables[g.t - 1].addRows("End", 1, [g.valeurs]);
      }
      await c.sync();
      for (const g of gestes.filter((x) => x.type === "accent")) {   // après les remplacements : l'extrait est cherché dans le texte en place
        const r = await extrait(g);
        if (r) Object.assign(r.font, { gras: { bold: true }, italique: { italic: true }, souligne: { underline: "Single" }, surligne: { highlightColor: "Yellow" } }[g.effet]);
      }
      for (const suite of numerotes) {   // chaque liste numérotée repart à 1
        const l = suite[0].startNewList(); l.load("id"); await c.sync();
        l.setLevelNumbering(0, "Arabic", [0, "."]);
        for (const x of suite.slice(1)) x.attachToList(l.id, 0);
      }
      for (const g of gestes) { if (g.type === "supprimer") p(g.n).delete(); if (g.type === "tableau") for (let n = g.de; n <= g.a; n++) p(n).delete(); }
      await c.sync();
    } finally { if (avant) { c.document.changeTrackingMode = avant; await c.sync(); } }
  });

  // ---------- Excel ----------
  const lireCellules = () => Excel.run(async (c) => {
    const s = c.workbook.getSelectedRange();
    let r = s.getUsedRangeOrNullObject(true);   // colonne entière : seulement la partie remplie
    s.load("address,cellCount"); r.load("cellCount,rowCount,columnCount,rowIndex,columnIndex"); await c.sync();
    const origine = `Cellules ${s.address.replace(/^.*!/, "")}`;
    if (r.isNullObject || s.cellCount === 1) return { texte: "", origine };   // une seule cellule : la question porte sur le classeur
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

  // Formules lues et écrites en notation anglaise, la même sur tous les postes ; Excel les affiche dans la langue de la personne.
  const lireClasseur = (tout) => Excel.run(async (c) => {
    const s = c.workbook.getSelectedRange(), f = s.worksheet, fs = c.workbook.worksheets; s.load("address,cellCount"); f.load("id,name"); fs.load("items/id,items/name,items/visibility"); await c.sync();
    const entiere = tout === true || s.cellCount === 1, notes = [], o = [];
    let reste = 5000;
    async function lire(zone, titre) {
      const u = zone.getUsedRangeOrNullObject(true); u.load("rowCount,columnCount,rowIndex,columnIndex"); await c.sync();
      if (u.isNullObject) return o.push(titre, "Aucune cellule remplie.");
      const max = Math.max(1, Math.floor(reste / u.columnCount)), trop = u.rowCount > max, r = trop ? u.getAbsoluteResizedRange(max, u.columnCount) : u; r.load("formulas,text"); await c.sync();
      const cel = []; reste = Math.max(0, reste - Math.min(max, u.rowCount) * u.columnCount);
      r.formulas.forEach((l, i) => l.forEach((x, j) => { if (x !== "") cel.push(`${colonne(u.columnIndex + j)}${u.rowIndex + i + 1} : ${String(x).startsWith("=") ? `${x} → ${r.text[i][j]}` : r.text[i][j]}`); }));
      o.push(trop ? `${titre} (${u.rowCount} lignes, début seulement)` : titre, ...cel);
      if (trop && !notes.length) notes.push("Grand classeur : Hibou n'en a lu que le début. Sélectionne la partie utile.");
    }
    await lire(entiere ? f : s, `Feuille ouverte « ${f.name} », sélection : ${s.address.replace(/^.*!/, "")}`);
    const vues = fs.items.filter((x) => x.visibility === "Visible"), cachees = fs.items.length - vues.length;
    if (entiere) for (const x of vues.filter((y) => y.id !== f.id)) await lire(x, `\nFeuille « ${x.name} »`);
    if (cachees) notes.push(`${cachees > 1 ? `${cachees} feuilles masquées` : "Une feuille masquée"} : Hibou ne les lit pas.`);
    return (dernier = { active: f.name, feuilles: vues.map((x) => x.name), separateur: ",", ailleurs: "'Nom de la feuille'!A1", texte: o.join("\n"), note: notes.join(" ") });
  });
  const lieu = (c, g) => c.workbook.worksheets.getItem(g.feuille).getRange(g.plage);
  const ECRIT = /^(ecrire|trier)$/;   // changent le contenu : contrôlé avant, remis tel quel par « Revenir en arrière »
  // Ce que chaque plage contient déjà : montré avant, vérifié au moment d'écrire. Une feuille créée par le plan est encore vide.
  const plages = (c, lu, gestes) => gestes.map((g) => { if (!ECRIT.test(g.type) || !lu.feuilles.includes(g.feuille)) return null; const r = lieu(c, g); r.load("formulas"); return r; });
  const completer = (lu) => (gestes) => Excel.run(async (c) => {
    const rs = plages(c, lu, gestes); await c.sync();
    for (const [i, g] of gestes.entries()) {
      if (rs[i]) {
        g.vu = JSON.stringify(rs[i].formulas); const v = rs[i].formulas.flat().filter((x) => x !== "");
        if (g.type === "ecrire") g.avant = v.length ? (v.length > 5 ? `${v.length} cellules déjà remplies : ${v.slice(0, 5).join(" ; ")}…` : v.join(" ; ")) : "";
      }
      if (g.type === "croise" && lu.feuilles.includes(g.feuille)) {
        const t = lieu(c, g).getRow(0); t.load("text"); await c.sync();
        const manque = [g.lignes, g.colonnes, g.valeurs].filter((x) => x && !t.text[0].includes(x));
        if (manque.length) throw clair(`Tableau croisé impossible : ${g.plage} n'a pas de colonne « ${manque[0]} ». Précise la plage et les titres.`);
      }
    }
  });
  const rempli = (g, v) => Array.from({ length: g.h }, () => Array(g.l).fill(v));
  const teinte = (nom, n) => `#${HIBOU.agir.cellules[nom][n]}`;
  /* Un geste, et de quoi le défaire (rend une fonction (c) => …). */
  const FAIRE = {
    async feuille(c, g) { c.workbook.worksheets.add(g.nom); return (d) => d.workbook.worksheets.getItem(g.nom).delete(); },
    async ecrire(c, g, r) {
      const calcul = typeof g.contenu === "string" && g.contenu.startsWith("=");
      if (!calcul || g.l * g.h === 1) { r.formulas = rempli(g, g.contenu); return; }
      const un = r.getCell(0, 0); un.formulas = [[g.contenu]]; un.load("formulasR1C1"); await c.sync();   // notation relative : la même partout
      r.formulasR1C1 = rempli(g, un.formulasR1C1[0][0]);
    },
    async trier(c, g, r) { r.sort.apply([{ key: g.cle, ascending: g.croissant }], false, g.titres); },
    async filtrer(c, g, r) { const f = c.workbook.worksheets.getItem(g.feuille); f.autoFilter.apply(r, g.cle, { filterOn: "Values", values: g.valeurs }); return (d) => d.workbook.worksheets.getItem(g.feuille).autoFilter.remove(); },
    async format(c, g, r) {
      const P = { format: { fill: { color: true }, font: { bold: true, italic: true, color: true }, horizontalAlignment: true } }, petit = g.l * g.h <= 5000, p = petit && r.getCellProperties(P); r.load("numberFormat"); await c.sync();
      const nombres = r.numberFormat;
      if (g.gras !== undefined) r.format.font.bold = g.gras;
      if (g.italique !== undefined) r.format.font.italic = g.italique;
      if (g.fond === "aucun") r.format.fill.clear(); else if (g.fond) r.format.fill.color = teinte("couleurs", g.fond);
      if (g.encre) r.format.font.color = teinte("encres", g.encre);
      if (g.aligner) r.format.horizontalAlignment = { gauche: "Left", centre: "Center", droite: "Right" }[g.aligner];
      if (g.nombre) r.numberFormat = petit ? rempli(g, HIBOU.agir.cellules.nombres[g.nombre]) : [[HIBOU.agir.cellules.nombres[g.nombre]]];
      // Sans fond, Excel répond « blanc » : rendu comme une absence de fond, pour ne pas cacher le quadrillage.
      return petit && ((d) => { const z = lieu(d, g), blanc = (x) => /^#?f{6}$/i.test((x || "").replace("#", "")); z.format.fill.clear(); z.setCellProperties(p.value.map((l) => l.map((x) => (blanc(x.format.fill.color) ? { format: { font: x.format.font, horizontalAlignment: x.format.horizontalAlignment } } : x)))); if (g.nombre) z.numberFormat = nombres; });
    },
    async regle(c, g, r) {
      const t = { echelle: "ColorScale", barres: "DataBar", contient: "ContainsText" }[g.regle] || "CellValue", m = r.conditionalFormats.add(t); m.load("id");
      const v = typeof g.valeur === "string" ? `="${g.valeur}"` : String(g.valeur);
      if (t === "ColorScale") m.colorScale.criteria = { minimum: { type: "LowestValue", color: teinte("couleurs", "rouge") }, midpoint: { type: "Percentile", formula: "50", color: teinte("couleurs", "jaune") }, maximum: { type: "HighestValue", color: teinte("couleurs", "vert") } };
      if (t === "ContainsText") { m.textComparison.format.fill.color = teinte("couleurs", g.fond); m.textComparison.rule = { operator: "Contains", text: g.valeur }; }
      if (t === "CellValue") { m.cellValue.format.fill.color = teinte("couleurs", g.fond); m.cellValue.rule = { formula1: v, operator: { superieur: "GreaterThan", inferieur: "LessThan", egal: "EqualTo" }[g.regle] }; }
      await c.sync(); const { id } = m;
      return (d) => lieu(d, g).conditionalFormats.getItem(id).delete();
    },
    async liste(c, g, r) { const v = r.dataValidation; v.load("rule,type"); await c.sync(); const { rule, type } = v; v.rule = { list: { inCellDropDown: true, source: g.valeurs.join(",") } }; return (d) => { const w = lieu(d, g).dataValidation; w.clear(); if (!/^(None|Inconsistent|MixedCriteria)$/.test(type)) w.rule = rule; }; },
    async inserer(c, g) {
      const zone = (d) => { const f = d.workbook.worksheets.getItem(g.feuille); return g.quoi === "lignes" ? f.getRange(`${g.y + 1}:${g.y + g.nombre}`) : f.getRange(`${colonne(g.x)}:${colonne(g.x + g.nombre - 1)}`); };
      zone(c).insert(g.quoi === "lignes" ? "Down" : "Right"); return (d) => zone(d).delete(g.quoi === "lignes" ? "Up" : "Left");
    },
    async graphique(c, g, r) {
      const t = c.workbook.worksheets.getItem(g.feuille).charts.add({ colonnes: "ColumnClustered", barres: "BarClustered", courbes: "Line", secteurs: "Pie" }[g.forme], r, "Auto"); t.load("name");
      if (g.nom) t.title.text = g.nom;
      t.setPosition(`${colonne(g.x + g.l + 1)}${g.y + 1}`, `${colonne(g.x + g.l + 8)}${g.y + 16}`); await c.sync(); const { name } = t;
      return (d) => d.workbook.worksheets.getItem(g.feuille).charts.getItem(name).delete();
    },
    async croise(c, g, r) {
      const f = c.workbook.worksheets.add(); f.load("name"); await c.sync(); const { name } = f;
      const t = f.pivotTables.add(`Hibou ${name}`, r, f.getRange("A3")), h = (n) => t.hierarchies.getItem(n);
      t.rowHierarchies.add(h(g.lignes)); if (g.colonnes) t.columnHierarchies.add(h(g.colonnes));
      t.dataHierarchies.add(h(g.valeurs)).summarizeBy = { somme: "Sum", nombre: "Count", moyenne: "Average" }[g.calcul]; await c.sync();
      return (d) => d.workbook.worksheets.getItem(name).delete();
    },
  };
  const appliquerClasseur = (lu, gestes) => Excel.run(async (c) => {
    const rs = plages(c, lu, gestes); await c.sync();
    if (gestes.some((g, i) => rs[i] && JSON.stringify(rs[i].formulas) !== g.vu)) throw clair("La feuille a changé depuis la proposition. Redemande à Hibou.");
    lu.retours = [];
    for (const g of gestes) {
      const r = g.type === "feuille" ? null : lieu(c, g), avant = ECRIT.test(g.type) ? r.load("formulas") && (await c.sync(), r.formulas) : null;
      const defaire = await FAIRE[g.type](c, g, r); await c.sync();
      if (avant) { r.load("formulas"); await c.sync(); const ecrit = JSON.stringify(r.formulas); lu.retours.push(async (d) => { const z = lieu(d, g); z.load("formulas"); await d.sync(); if (JSON.stringify(z.formulas) !== ecrit) throw clair("Ces cellules ont changé depuis. Corrige-les à la main."); z.formulas = avant; }); } else if (defaire) lu.retours.push(defaire);
    }
  });
  // Selon sa version, Excel n'annule pas (Ctrl+Z) ce qu'écrit un complément : le panneau remet lui-même l'ancien état, du dernier geste au premier.
  // shortcut: après un tri, le contenu revient en place, pas une couleur posée à la main sur une cellule ; la relever aussi si le cas se présente.
  const defaireClasseur = (lu) => Excel.run(async (c) => { while (lu.retours.length) { await lu.retours[lu.retours.length - 1](c); await c.sync(); lu.retours.pop(); } });

  // ---------- PowerPoint ----------
  const lireTexte = () => new Promise((ok) => Office.context.document.getSelectedDataAsync(Office.CoercionType.Text, (r) => ok({ texte: r.status === Office.AsyncResultStatus.Succeeded ? lignes(r.value || "") : "", origine: "Sélection dans la diapositive" })));
  async function pages(c) {
    const s = c.presentation.slides; s.load("items/id"); await c.sync();
    s.items.forEach((d) => d.shapes.load("items/id,items/name,items/type")); await c.sync();
    const avec = s.items.map((d) => d.shapes.items.filter((f) => /^(GeometricShape|TextBox|Placeholder)$/.test(f.type)));
    const charger = (l) => { l.forEach((f) => { f.textFrame.load("hasText"); f.textFrame.textRange.load("text"); }); return c.sync(); }, refus = new Set();
    // Une zone sans texte possible (image dans un espace réservé) fait refuser tout le lot : elles sont alors lues une à une.
    await charger(avec.flat()).catch(async () => { for (const f of avec.flat()) await charger([f]).catch(() => refus.add(f)); });
    const tables = s.items.map((d) => (sait("PowerPointApi", "1.8") ? d.shapes.items.filter((f) => f.type === "Table").map((f) => { const t = f.getTable(); t.load("values"); return t; }) : []));
    if (tables.flat().length) await c.sync();
    return s.items.map((d, i) => ({ objet: d, tables: tables[i].map((t) => t.values), zones: avec[i].filter((f) => !refus.has(f) && (f.textFrame.hasText || f.type === "Placeholder")) }));
  }
  const lirePresentation = () => PowerPoint.run(async (c) => {
    const l = await pages(c), o = [], diapos = [];
    for (const [i, d] of l.entries()) {
      diapos.push({ textes: d.zones.map((f) => lignes(f.textFrame.textRange.text)) });
      o.push(`Diapositive ${i + 1}`, ...diapos[i].textes.map((t, z) => `[${i + 1}.${z + 1}|${/titre|title/i.test(d.zones[z].name) ? "titre" : "texte"}] ${t}`), ...d.tables.flatMap((t) => ["Tableau, à ne pas modifier :", ...t.map((x) => `| ${x.join(" | ")}`)]));
      if (o.join("\n").length > HIBOU.limite) break;
    }
    return (dernier = { diapos, vide: !diapos.length, texte: o.join("\n"), note: diapos.length < l.length ? `Longue présentation : Hibou n'a lu que les ${diapos.length} premières diapositives.` : "" });
  });
  const appliquerPresentation = (lu, gestes) => PowerPoint.run(async (c) => {
    const l = await pages(c);
    if (lu.diapos.some((d, i) => !l[i] || JSON.stringify(l[i].zones.map((f) => lignes(f.textFrame.textRange.text))) !== JSON.stringify(d.textes))) throw clair("La présentation a changé depuis la proposition. Redemande à Hibou.");
    const ordre = l.map((d) => d.objet), suite = {}, bouge = sait("PowerPointApi", "1.8");
    if (!bouge && gestes.some((g) => /^(tableau|deplacer)$/.test(g.type))) throw clair("Cette version de PowerPoint ne sait pas déplacer une diapositive ni poser un tableau depuis un complément. Décoche ces lignes.");
    const placer = (d, n) => { const i = ordre.indexOf(d); if (i >= 0) ordre.splice(i, 1); const a = suite[n] || (n ? l[n - 1].objet : null), j = a ? ordre.indexOf(a) + 1 : 0; ordre.splice(j, 0, d); suite[n] = d; if (bouge) d.moveTo(j); };
    const modeles = c.presentation.slideMasters.getItemAt(0).layouts; modeles.load("items/id,items/name"); await c.sync();
    const modele = (motif, rang) => (modeles.items.find((m) => motif.test(m.name)) || modeles.items[rang] || modeles.items[0]).id;
    async function neuve(g, motif, rang) {
      c.presentation.slides.add({ layoutId: modele(motif, rang) }); const s = c.presentation.slides; s.load("items/id"); await c.sync();
      const d = s.items[s.items.length - 1]; d.shapes.load("items/id,items/name,items/left,items/top,items/width,items/height"); await c.sync();
      const [titre, corps] = d.shapes.items; ordre.push(d);
      if (titre) titre.textFrame.textRange.text = g.nom;
      const bas = titre ? titre.top + titre.height + 24 : 130, gauche = titre ? titre.left : 60, large = titre ? titre.width : 840;
      placer(d, g.apres_n); return { d, corps, bas, gauche, large };
    }
    for (const g of gestes) {
      if (g.type === "remplacer") l[g.d - 1].zones[g.z - 1].textFrame.textRange.text = g.texte;
      else if (g.type === "ajouter") { const { corps } = await neuve(g, ...(g.points.length ? [/^(titre et contenu|title and content)$/i, 1] : [/^(titre de section|section header|en-tête de section)$/i, 0])); if (corps && g.points.length) corps.textFrame.textRange.text = g.points.join("\n"); }
      else if (g.type === "tableau") { const { d, bas, gauche, large } = await neuve(g, /^(titre seul|title only)$/i, 5); d.shapes.addTable(g.lignes.length, g.lignes[0].length, { values: g.lignes, left: gauche, top: bas, width: large }); }
      else if (g.type === "schema") {
        const { d, bas, gauche, large } = await neuve(g, /^(titre seul|title only)$/i, 5), n = g.etapes.length, w = large / n;
        g.etapes.forEach((t, i) => { const f = d.shapes.addGeometricShape(i ? "Chevron" : "HomePlate", { left: gauche + i * w, top: bas + 60, width: w * 1.04, height: 110 }); f.name = `Étape ${i + 1}`; f.textFrame.textRange.text = t; f.textFrame.wordWrap = true; f.textFrame.verticalAlignment = "MiddleCentered"; });
      }
      await c.sync();
    }
    for (const g of gestes) if (g.type === "deplacer") placer(l[g.d - 1].objet, g.apres_n);
    for (const g of gestes) if (g.type === "supprimer") l[g.d - 1].objet.delete();
    await c.sync();
  });

  // ---------- Ce que le panneau utilise ----------
  const APPS = {
    Word: { type: "word", agir: "document", vide: "Sélectionne un passage, ou pose ta question : sans sélection, Hibou lit tout le document.", exemple: "Que doit changer Hibou dans le document ?",
      selection: lireSelection, tout: () => lireDocument(true), lire: () => lireDocument(), appliquer: appliquerDocument, reperes: "le numéro du paragraphe, par exemple [§12]",
      aller: (r) => Word.run(async (c) => { const { items } = await morceaux(c, false); const p = items[+r.slice(1) - 1]; if (p) p.select(); await c.sync(); }) },
    Excel: { type: "excel", agir: "cellules", vide: "Sélectionne des cellules, ou pose ta question : sans sélection, Hibou lit tout le classeur.", exemple: "Que doit faire Hibou dans le classeur ?",
      selection: lireCellules, tout: () => lireClasseur(true), async lire() { const lu = await lireClasseur(); HOTE.completer = completer(lu); return lu; }, appliquer: appliquerClasseur, defaire: defaireClasseur, reperes: "la cellule, par exemple [B12], ou [Ventes!B12] pour une autre feuille",
      aller: (r) => Excel.run(async (c) => { const [, f, p] = r.match(/^(?:(.*)!)?([^!]+)$/), w = f ? c.workbook.worksheets.getItem(f.replace(/^'|'$/g, "")) : c.workbook.worksheets.getItem(dernier.active); w.activate(); w.getRange(p).select(); await c.sync(); }) },
    PowerPoint: { type: "powerpoint", agir: "diapos", vide: "Sélectionne un texte, ou pose ta question : sans sélection, Hibou lit toute la présentation.", exemple: "Que doit faire Hibou dans la présentation ?",
      selection: lireTexte, tout: lirePresentation, lire: lirePresentation, appliquer: appliquerPresentation, reperes: "le numéro de la diapositive, par exemple [D3]",
      aller: (r) => new Promise((ok, non) => Office.context.document.goToByIdAsync(+r.slice(1), Office.GoToType.Index, (x) => (x.status === Office.AsyncResultStatus.Succeeded ? ok() : non(new Error(x.error.message))))) },
  };
  window.HOTE = {
    async pret() {
      const { host } = await Office.onReady(), app = APPS[Object.keys(APPS).find((k) => Office.HostType[k] === host)] || APPS.Word;
      Object.assign(HOTE, app); HOTE.suivi = app === APPS.Word && sait("WordApi", "1.4");
      if (app !== APPS.Word) { delete HOTE.inserer; delete HOTE.remplacer; }   // une réponse ne se pose pas telle quelle dans une feuille ou une diapositive ; « Agir » le fait
    },
    suivre(f) {
      let tour = 0;
      const relire = async () => { const n = ++tour; const s = await HOTE.selection().catch(() => null); if (n === tour) f(s); };   // plusieurs plages à la fois : rien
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
