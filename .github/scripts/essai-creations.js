// Créations du chat (0.28.0) : lecture des réponses et exports, sans navigateur. Lancé par la CI : node .github/scripts/essai-creations.js
const assert = require('node:assert/strict');
const {extraire, branche, csv, nomFichier, isoler} = require('../../amorces/open-webui/creations.js');
const F = '```';

// Page : titre de la page, CSS et JavaScript des blocs suivants rassemblés au bon endroit ; un bloc seul n’est pas une création.
let [p, ...reste] = extraire(`## Ailleurs\n${F}html\n<html><head><title>Minuteur</title></head><body><p>a</p></body></html>\n${F}\n${F}css\np{color:red}\n${F}\n${F}js\nlet n=0\n${F}`);
assert.equal(reste.length, 0);
assert.equal(p.type, 'page'); assert.equal(p.titre, 'Minuteur');
assert.match(p.source, /p\{color:red\}\n<\/style>\n<\/head>/); assert.match(p.source, /let n=0\n<\/script>\n<\/body>/);
assert.deepEqual(extraire(`${F}css\np{}\n${F}\n${F}python\nprint(1)\n${F}`), []);

// Schéma, image, tableau dans l’ordre, avec le titre qui les précède.
const t = extraire(`# Réseau\n${F}mermaid\ngraph LR; a-->b\n${F}\n**Débits :**\n\n| Lien | Débit |\n|:--|--:|\n| \`a \\| b\` | 1 000 |\n| **c** | [x](http://y) | trop |\n| d |\n\nfin\n${F}xml\n<svg viewBox="0 0 1 1"/>\n${F}`);
assert.deepEqual(t.map(c => [c.type, c.titre]), [['schema', 'Réseau'], ['tableau', 'Débits'], ['image', 'Débits']]);
assert.deepEqual(t[1].lignes, [['Lien', 'Débit'], ['a | b', '1 000'], ['c', 'x'], ['d', '']]);
// Rien dans le raisonnement, dans un bloc de code, ni dans un bloc encore ouvert ; une clôture plus longue garde les clôtures courtes.
assert.deepEqual(extraire(`<details type="reasoning">\n${F}html\n<p>\n${F}\n</details>\n${F}md\n| a | b |\n|---|---|\n| 1 | 2 |\n${F}\n${F}html\n<p>en cours`), []);
assert.equal(extraire(`~~~~html\n<pre>\n~~~\n</pre>\n~~~~`)[0].source, '<pre>\n~~~\n</pre>');
// Le volet repliable d’une page reste dans la page ; du code entre trois accents sur une seule ligne n’ouvre pas de bloc.
assert.match(extraire(`${F}html\n<details><summary>Q</summary>R</details>\n${F}`)[0].source, /<details><summary>Q/);
assert.equal(extraire(`${F}npm i${F}\n${F}html\n<p>a</p>\n${F}`).length, 1);
assert.deepEqual(extraire('a | b\n---\nc'), []); assert.deepEqual(extraire(undefined), []);

// Quiz : questions lues avec leurs réponses ; une question sans bonne réponse ou sans piège est laissée de côté.
const [z] = extraire(`## Sauvegarde\n${F}quiz\n1. Quand part-elle ?\n- à midi\n+ à **2 h**\n> La nuit.\n> Voir l’étape 3.\n\nQuestion 2 : Sans réponse ?\n- a\n- b\n\nSans piège ?\n+ a\n${F}`);
assert.equal(z.titre, 'Sauvegarde');
assert.deepEqual(z.questions, [{question: 'Quand part-elle ?', choix: [{texte: 'à midi', juste: false}, {texte: 'à 2 h', juste: true}], explication: 'La nuit. Voir l’étape 3.'}]);
assert.deepEqual(extraire(`${F}quiz\nOù ?\n+ ici\n+ là\n- ailleurs\n${F}`)[0].questions[0].choix.map(c => c.juste), [true, false, false]);   // « + » en trop : la première
assert.deepEqual(extraire(`${F}quiz\nbonjour\n${F}`), []);

// Branche affichée seulement ; une boucle dans l’historique ne bloque pas.
const m = {1: {id: '1', role: 'user', parentId: null}, 2: {id: '2', role: 'assistant', parentId: '1'}, 3: {id: '3', role: 'assistant', parentId: '1'}, 4: {id: '4', role: 'user', parentId: '3'}, 5: {id: '5', role: 'assistant', parentId: '4'}};
assert.deepEqual(branche({currentId: '5', messages: m}).map(x => x.id), ['3', '5']);
assert.deepEqual(branche({currentId: 'a', messages: {a: {id: 'a', role: 'assistant', parentId: 'a'}}}).length, 1); assert.deepEqual(branche(undefined), []);

// Tableur : guillemets, formules neutralisées, nombres négatifs gardés.
assert.equal(csv([['a;b', 'dit "x"'], ['=1+1', '-54,5'], ['@x', '-a']]), '\ufeff"a;b";"dit ""x"""\r\n\'=1+1;-54,5\r\n\'@x;\'-a\r\n');
assert.equal(nomFichier('Débits des liens (été) !', 'csv'), 'debits-des-liens-ete.csv'); assert.equal(nomFichier('«»', 'png'), 'creation.png');
// La règle d’isolement passe avant tout ce que la page contient.
assert.ok(isoler('<!doctype html><html>').indexOf("default-src 'none'") < isoler('<!doctype html><html>').indexOf('<html>'));
console.log('Créations : lecture et exports conformes.');
