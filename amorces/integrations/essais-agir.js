/* Contrôle des actions proposées par le modèle : node essais-agir.js (lancé par « construire.py --autotest » quand node est là). */
const assert = require("assert"), E = require("./essais-agir.json"), G = require("./panneau/gestes.js");
for (const [nom, plan, types, ecartes] of E.document.cas) { const r = G.document(plan, E.document.lignes, E.document); assert.deepStrictEqual([r.gestes.map((g) => g.type), r.ecartes], [types, ecartes], nom); }
for (const [cellule, fin, contenu, bon] of E.cellules) assert.strictEqual(G.cellules({ actions: [{ type: "ecrire", cellule, fin, contenu }] }).gestes.length === 1, bon, `${cellule} ${contenu}`);
const vu = (r) => (r.gestes[0] ? [r.gestes[0].titre, r.gestes[0].apres ?? null] : [null, null]);
for (const [a, titre, apres] of E.classeur) assert.deepStrictEqual(vu(G.cellules({ actions: [a] }, { feuilles: ["Ventes", "Stock"], active: "Stock" })), [titre, apres], JSON.stringify(a));
for (const [a, titre, apres] of E.diapos.cas) assert.deepStrictEqual(vu(G.diapos({ actions: [a] }, E.diapos.pages)), [titre, apres], JSON.stringify(a));
for (const [f, attendue] of E.formules) assert.strictEqual(G.cellules({ actions: [{ type: "ecrire", cellule: "A1", contenu: f }] }).gestes[0].contenu, attendue);
for (const [e, oui] of E.clics) assert.strictEqual(G.sensible(e), oui, e.nom);
for (const [url, demande, oui] of E.adresses) assert.strictEqual(G.connue(url, demande, E.elements), oui, url);
for (const [action, bon] of E.pas) assert.strictEqual(!!G.page({ action }, E.elements), bon, JSON.stringify(action));
for (const [a, e, faut] of E.accords) assert.strictEqual(G.accord({ ...a, e }), faut, JSON.stringify([a, e]));
assert.deepStrictEqual([G.lire("```json\n{\"a\":1}\n```"), G.lire("rien"), G.page(null, [])], [{ a: 1 }, null, null]);
