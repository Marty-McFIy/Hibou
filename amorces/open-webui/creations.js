/* Hibou — Créations (0.28.0, #77) : panneau du chat qui montre les pages, images, schémas, tableaux et quiz écrits par Hibou, avec leurs exports.
   Monté à la place de /static/loader.js, le point d’accroche prévu par Open WebUI. Rien ne sort du chat : la conversation est relue par
   son API avec la session de la personne ; aucune ressource extérieure. Style : /static/hibou/creations.css, tiré de la charte. */
(() => {
'use strict';

// ─── Lecture d’une réponse (sans page, essayé par .github/scripts/essai-creations.js) ───
const ligneTableau = l => l.trim().replace(/^\||(?<!\\)\|$/g, '').split(/(?<!\\)\|/).map(c => c.trim());
const estSeparateur = l => /\|/.test(l) && ligneTableau(l).every(c => /^:?-+:?$/.test(c));
const texteCellule = c => c.replace(/\\\|/g, '|').replace(/<br\s*\/?>/gi, '\n').replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
  .replace(/(\*\*|__|~~|`)(.+?)\1/g, '$2').replace(/(^|\s)[*_](\S(?:.*?\S)?)[*_](?=\s|$)/g, '$1$2').trim();
const estNombre = c => /^[+\-−]?\d[\d\s.,]*\s?%?$/.test(c);

function lireQuiz(texte) {   // « + » bonne réponse, « - » mauvaise, « > » explication, toute autre ligne : question
  const suite = [];
  for (const l of texte.split('\n').map(x => x.trim()).filter(Boolean)) {
    const [, signe, reste] = l.match(/^([+\->])\s*(.+)$/) || [, '', l], q = suite.at(-1), propre = texteCellule(reste);
    if (!signe) suite.push({question: propre.replace(/^(?:#+\s*)?(?:question\s*)?(?:\d+\s*[.):]\s*)?/i, ''), choix: [], explication: ''});
    else if (q && signe === '>') q.explication += (q.explication && ' ') + propre;
    // Une seule bonne réponse est demandée, en premier : un petit modèle met parfois « + » aussi aux suivantes.
    else if (q) q.choix.push({texte: propre, juste: signe === '+' && !q.choix.some(c => c.juste)});
  }
  return suite.filter(q => q.choix.some(c => c.juste) && q.choix.some(c => !c.juste));   // une question sans piège ou sans réponse ne se corrige pas
}
function extraire(contenu) {   // réponse en Markdown → [{type, titre, source | lignes}], dans l’ordre
  // Réflexion et appels d’outils (<details type="…">) retirés ; un <details> écrit par Hibou dans une page en fait partie.
  const lignes = String(contenu || '').replace(/<details\s[^>]*\btype="[\s\S]*?<\/details>/g, '').replace(/<think>[\s\S]*?<\/think>/g, '').split(/\r?\n/);
  const trouve = [];
  let titre = '', page = null;
  for (let i = 0; i < lignes.length; i++) {
    const ouvre = lignes[i].match(/^\s*(`{3,}(?!.*`)|~{3,})\s*([\w+-]*)/);   // ```x``` sur une ligne : du code dans la phrase
    if (ouvre) {
      const fin = new RegExp('^\\s*' + ouvre[1][0] + '{' + ouvre[1].length + ',}\\s*$');
      let j = i + 1;
      while (j < lignes.length && !fin.test(lignes[j])) j++;
      if (j === lignes.length) break;   // bloc pas encore refermé : la réponse s’écrit encore
      const code = lignes.slice(i + 1, j).join('\n'), langue = ouvre[2].toLowerCase();
      i = j;
      if (!code.trim()) continue;
      if (langue === 'html') {
        const t = code.match(/<title[^>]*>([^<]+)<\/title>/i);
        trouve.push(page = {type: 'page', titre: t ? t[1].trim() : titre, source: code});
      } else if (page && langue === 'css') page.source = inserer(page.source, `<style>\n${code}\n</style>`, 'head');
      else if (page && (langue === 'js' || langue === 'javascript')) page.source = inserer(page.source, `<script>\n${code}\n</script>`, 'body');
      else if (langue === 'svg' || (langue === 'xml' && /^\s*(<\?xml[^>]*>\s*)?<svg\b/.test(code))) trouve.push({type: 'image', titre, source: code});
      else if (langue === 'quiz') { const questions = lireQuiz(code); if (questions.length) trouve.push({type: 'quiz', titre, source: code, questions}); }
      else if (langue === 'mermaid') trouve.push({type: 'schema', titre, source: code});
      continue;
    }
    const entete = lignes[i].match(/^#{1,6}\s+(.+?)\s*#*$/) || lignes[i].match(/^\*\*([^*]+)\*\*\s*:?\s*$/);
    if (entete) { titre = texteCellule(entete[1]).replace(/\s*:$/, ''); continue; }
    if (lignes[i].includes('|') && i + 1 < lignes.length && estSeparateur(lignes[i + 1])) {
      const tete = ligneTableau(lignes[i]).map(texteCellule);
      if (tete.length !== ligneTableau(lignes[i + 1]).length) continue;
      const corps = [];
      for (i += 2; i < lignes.length && lignes[i].includes('|'); i++) {
        const c = ligneTableau(lignes[i]).map(texteCellule);
        corps.push(tete.map((_, k) => c[k] ?? ''));
      }
      i--;
      if (corps.length) trouve.push({type: 'tableau', titre, lignes: [tete, ...corps]});
    }
  }
  return trouve;
}
function inserer(html, ajout, balise) {   // avant la dernière balise fermante, sinon à la fin
  const i = html.toLowerCase().lastIndexOf(`</${balise}>`);
  return i < 0 ? `${html}\n${ajout}` : `${html.slice(0, i)}${ajout}\n${html.slice(i)}`;
}
function branche(historique) {   // réponses de la branche affichée, de la première à la dernière
  const suite = [], vus = new Set();
  for (let m = historique?.messages?.[historique.currentId]; m && !vus.has(m.id); m = historique.messages[m.parentId]) {
    vus.add(m.id);
    if (m.role === 'assistant') suite.unshift(m);
  }
  return suite;
}
function csv(lignes) {   // point-virgule et BOM : Excel et LibreOffice en français l’ouvrent d’un double-clic
  // Une cellule qui commence comme une formule est gardée en texte : un tableau copié d’ailleurs ne doit rien exécuter.
  const cellule = c => { c = /^[=+\-@\t\r]/.test(c) && !estNombre(c) ? "'" + c : c; return /[";\r\n]/.test(c) ? `"${c.replace(/"/g, '""')}"` : c; };
  return '\ufeff' + lignes.map(l => l.map(cellule).join(';')).join('\r\n') + '\r\n';
}
const nomFichier = (titre, ext) => (titre.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^\w]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60).toLowerCase() || 'creation') + '.' + ext;
// Page isolée : ni réseau, ni accès au chat. Le bac à sable de l’iframe retire l’origine, cette règle retire les ressources extérieures.
const REGLE = "default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; form-action 'none'; base-uri 'none'";
const isoler = html => `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${REGLE}">${html}`;

if (typeof document === 'undefined') { module.exports = {extraire, branche, csv, nomFichier, isoler}; return; }

// ─── Panneau ───
const NOMS = {page: 'Page', image: 'Image', schema: 'Schéma', tableau: 'Tableau', quiz: 'Quiz'};
const DEPART = Date.now(), dejaVues = new Set(), quizEnCours = new Map();
let conversation = '', signature = '', creations = [], choisie = null, attente = 0, essais = 0, rendu = 0, avant = null;

const hote = document.createElement('div');
hote.id = 'hibou-creations';
const ombre = hote.attachShadow({mode: 'open'});   // les styles d’Open WebUI et ceux de la charte ne se mélangent pas
ombre.innerHTML = `<link rel="stylesheet" href="/static/hibou/creations.css">
<style>
:host{position:relative;z-index:45}
#cadre{background:none}
[hidden]{display:none!important}
#ouvrir{position:fixed;top:2px;right:84px}
dialog.hb-panneau{display:none;flex-direction:column;width:min(50vw,760px);overflow:hidden}
dialog.hb-panneau[open]{display:flex;animation:none}
#onglets{flex:none;margin-bottom:var(--espace-4)}
#onglets button{max-width:240px}
#actions{display:flex;flex-wrap:wrap;align-items:center;gap:var(--espace-2);margin-bottom:var(--espace-4)}
#genre{margin-right:auto}
#vue{flex:1 1 0;min-height:0;overflow:auto;background:var(--surface-haute)}
#vue iframe{display:block;width:100%;height:100%;border:1px solid var(--filet);border-radius:var(--rayon-md);color-scheme:light;background:Canvas}
#vue:has(img){display:grid;place-items:center;padding:var(--espace-4);border:1px solid var(--filet);border-radius:var(--rayon-md)}
#vue img{max-width:100%;max-height:100%;min-width:0;min-height:0}
#vue .nombre{text-align:right;font-variant-numeric:tabular-nums}
#vue td{white-space:pre-line}
#vue fieldset{border:0;margin:0 0 var(--espace-6);padding:0;min-width:0}
#vue legend{padding:0;margin-bottom:var(--espace-2);font-weight:600}
#vue fieldset .hb-case{display:flex;opacity:1}
#vue fieldset .hb-note{margin:var(--espace-1) 0 0}
#vue form .hb-etat{display:flex;margin:var(--espace-2) 0 0;white-space:normal}
#vue form>.hb-etat{margin:0 0 var(--espace-5);font-size:18px;font-weight:600}
@media (max-width:1023px){dialog.hb-panneau{width:100%}#ouvrir{top:44px;right:var(--espace-3)}}
</style>
<div id="cadre">
  <button id="ouvrir" class="hb-bouton hb-bouton--petit" type="button" aria-haspopup="dialog" hidden>Créations <span class="hb-compte"></span></button>
  <dialog class="hb-panneau" aria-labelledby="titre">
    <div class="hb-panneau__tete"><h2 class="hb-panneau__titre" id="titre">Créations</h2>
      <button id="fermer" class="hb-bouton hb-bouton--discret hb-bouton--rond" type="button" aria-label="Fermer les créations"><span class="hb-icone hb-icone--fermer"></span></button></div>
    <div id="onglets" class="hb-onglets" role="tablist" aria-label="Créations de la conversation"></div>
    <div id="actions"><span id="genre" class="hb-note"></span></div>
    <div id="vue" role="tabpanel" tabindex="0" aria-labelledby="titre"></div>
  </dialog>
</div>`;
const $ = s => ombre.querySelector(s);
const el = (nom, classe = '', texte = '') => Object.assign(document.createElement(nom), {className: classe, textContent: texte});
const panneau = $('dialog'), vue = $('#vue');

const theme = () => { $('#cadre').dataset.theme = document.documentElement.classList.contains('dark') ? 'nuit' : 'brume'; };
const place = () => {   // sur grand écran la conversation se resserre, elle n’est pas recouverte
  document.body.style.paddingRight = panneau.open && innerWidth >= 1024 ? panneau.offsetWidth + 'px' : '';
};
function ouvrir(creation, garderFocus) {
  const actif = document.activeElement;
  if (!panneau.open) { avant = garderFocus ? null : $('#ouvrir'); panneau.show(); $('#ouvrir').hidden = true; }
  if (garderFocus) actif?.focus?.();   // ouvert tout seul : la personne continue d’écrire
  place();
  montrer(creation);
}
function fermer() {
  panneau.close(); vue.replaceChildren(); place();
  $('#ouvrir').hidden = !creations.length;
  avant?.focus();
}

function montrer(creation) {
  // La liste a pu être relue depuis (réponse finie, suggestions) : l’onglet cliqué garde l’ancienne copie, on reprend la création par sa clé (N938).
  creation = creations.find(c => c.cle === creation?.cle) || creations.at(-1);
  if (!creation) return;
  choisie = creation.cle;
  const titres = creations.map(c => c.titre || NOMS[c.type]);
  $('#onglets').replaceChildren(...creations.map((c, i) => {
    const b = el('button', 'hb-onglets__onglet'), l = el('span', 'hb-onglets__libelle', titres[i]);
    b.type = 'button'; b.role = 'tab'; b.title = titres[i]; b.ariaSelected = String(c === creation); b.tabIndex = c === creation ? 0 : -1;
    b.append(l); b.onclick = () => { montrer(c); $('[aria-selected=true]').focus(); };   // la liste est refaite : le focus suit
    return b;
  }));
  const actif = $('[aria-selected=true]');
  actif.scrollIntoView({block: 'nearest', inline: 'nearest'});
  $('#genre').textContent = NOMS[creation.type];
  dessiner(creation, titres[creations.indexOf(creation)]);
}

function action(libelle, icone, faire) {
  const b = el('button', 'hb-bouton hb-bouton--petit'), i = el('span', `hb-icone hb-icone--sm hb-icone--${icone}`);
  b.type = 'button'; b.append(i, libelle);
  b.onclick = async () => {
    b.setAttribute('aria-busy', 'true');
    try { await faire(b); } catch (e) { console.error('Créations', e); b.lastChild.data = 'Échec, réessaie'; }
    b.removeAttribute('aria-busy');
  };
  return b;
}
const copier = texte => action('Copier', 'copier', async b => { await navigator.clipboard.writeText(texte); b.lastChild.data = 'Copié'; setTimeout(() => { b.lastChild.data = 'Copier'; }, 2000); });
function enregistrer(donnees, type, nom) {
  const a = el('a'); a.href = URL.createObjectURL(new Blob([donnees], {type})); a.download = nom; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}

async function dessiner(c, titre) {
  const tour = ++rendu, actions = [];
  const grand = action('Plein écran', 'oeil', () => vue.requestFullscreen());
  vue.removeAttribute('data-theme'); vue.setAttribute('aria-busy', 'true');
  let contenu;
  try {
    if (c.type === 'page') {
      contenu = el('iframe'); contenu.title = titre;
      contenu.setAttribute('sandbox', 'allow-scripts'); contenu.referrerPolicy = 'no-referrer';
      contenu.srcdoc = isoler(c.source);
      actions.push(action('HTML', 'telecharger', () => enregistrer(c.source, 'text/html;charset=utf-8', nomFichier(titre, 'html'))), grand, copier(c.source));
    } else if (c.type === 'quiz') {
      if (!quizEnCours.has(c.cle)) quizEnCours.set(c.cle, quiz(c.questions));   // les réponses cochées restent quand la conversation continue
      contenu = quizEnCours.get(c.cle);
      actions.push(action('Recommencer', 'rafraichir', () => { quizEnCours.delete(c.cle); dessiner(c, titre); }));
    } else if (c.type === 'tableau') {
      contenu = tableau(c.lignes);
      actions.push(action('Tableur (CSV)', 'telecharger', () => enregistrer(csv(c.lignes), 'text/csv;charset=utf-8', nomFichier(titre, 'csv'))),
        copier(c.lignes.map(l => l.map(x => x.replace(/[\t\n]+/g, ' ')).join('\t')).join('\n')));
    } else {
      const svg = finir(c.type === 'schema' ? await schema(c.source) : c.source, c.type === 'schema' ? await police() : '');
      if (tour !== rendu) return;
      if (c.type === 'schema') vue.dataset.theme = 'brume';   // un schéma est toujours en Brume, comme dans les exports (charte/OUTILS.md)
      contenu = el('img'); contenu.alt = titre; contenu.src = adresse(svg.texte);   // image : aucun script du SVG ne s’exécute
      await contenu.decode();
      actions.push(action('PNG', 'telecharger', async () => enregistrer(await png(svg, c.type === 'schema'), 'image/png', nomFichier(titre, 'png'))),
        action('SVG', 'telecharger', () => enregistrer(svg.texte, 'image/svg+xml', nomFichier(titre, 'svg'))), grand, copier(c.source));
    }
  } catch (e) {
    console.warn('Créations', e);
    if (tour !== rendu) return;
    vue.removeAttribute('data-theme');
    contenu = el('div');
    const p = el('p', 'hb-vide hb-vide--erreur'), bloc = el('div', 'hb-code');
    p.append(el('span', 'hb-icone hb-icone--alerte'), c.type === 'schema' && !window.mermaid ? 'Schéma non affiché : Mermaid ne répond pas sur le serveur. Recharge la page, puis préviens l’administrateur.'
      : `${NOMS[c.type]} illisible. Demande à Hibou de corriger sa syntaxe.`);
    bloc.append(el('pre', '', c.source)); contenu.append(p, bloc);
    actions.splice(0, Infinity, copier(c.source));
  }
  if (tour !== rendu) return;   // une autre création a été choisie pendant le rendu
  vue.removeAttribute('aria-busy'); vue.replaceChildren(contenu);
  $('#actions').replaceChildren($('#genre'), ...actions);
}

function tableau(lignes) {
  const cadre = el('div', 'hb-tableau__cadre'), t = el('table', 'hb-tableau'), corps = lignes.slice(1);
  const nombre = lignes[0].map((_, k) => corps.every(l => !l[k] || estNombre(l[k])) && corps.some(l => l[k]));
  const rangee = (l, balise) => { const tr = el('tr'); tr.append(...l.map((x, k) => { const td = el(balise, nombre[k] ? 'nombre' : '', x); if (balise === 'th') td.scope = 'col'; return td; })); return tr; };
  t.createTHead().append(rangee(lignes[0], 'th'));
  t.createTBody().append(...corps.map(l => rangee(l, 'td')));
  cadre.append(t);
  return cadre;
}

function quiz(questions) {
  const f = el('form'), bilan = el('p', 'hb-etat'), corriger = el('button', 'hb-bouton hb-bouton--principal', 'Corriger');
  bilan.setAttribute('role', 'status'); bilan.hidden = true;
  const blocs = questions.map((q, n) => {
    const b = el('fieldset');
    b.append(el('legend', '', `${n + 1}. ${q.question}`));
    const choix = q.choix.map(c => ({c, place: Math.random()})).sort((x, y) => x.place - y.place).map(({c}) => {   // le modèle met souvent la bonne en premier
      const l = el('label', 'hb-case'), i = el('input');
      i.type = 'radio'; i.name = `q${n}`; l.append(i, c.texte); b.append(l);
      return {i, c};
    });
    return {b, q, choix};
  });
  f.onsubmit = e => {
    e.preventDefault();
    let justes = 0;
    for (const {b, q, choix} of blocs) {
      const juste = choix.every(({i, c}) => i.checked === c.juste), bonnes = choix.filter(({c}) => c.juste).map(({c}) => c.texte).join(' ; ');
      justes += juste; b.disabled = true;
      const verdict = el('p', `hb-etat hb-etat--${juste ? 'reussi' : 'erreur'}`);
      verdict.append(el('span', `hb-icone hb-icone--sm hb-icone--${juste ? 'valider' : 'fermer'}`), juste ? 'Juste' : `Réponse : ${bonnes}`);
      b.append(verdict);
      if (q.explication) b.append(el('p', 'hb-note', q.explication));
    }
    corriger.hidden = true; bilan.hidden = false; bilan.textContent = `${justes} sur ${questions.length}`;
    f.prepend(bilan); vue.scrollTop = 0;
  };
  f.append(...blocs.map(x => x.b), corriger, bilan);
  return f;
}

// ─── Schémas et images ───
let moteur, fonte, numero = 0;
const lire = async (adr, forme) => { const r = await fetch(adr); if (!r.ok) throw new Error(`${adr} : ${r.status}`); return r[forme](); };
const unefois = p => p.catch(e => { moteur = fonte = undefined; throw e; });   // un échec de chargement ne reste pas en mémoire
function schema(source) {
  moteur ??= unefois((async () => {
    const reglages = await lire('/static/hibou/mermaid.json', 'json');
    await new Promise((ok, non) => { const s = el('script'); s.src = '/static/hibou/mermaid.min.js'; s.onload = ok; s.onerror = () => non(new Error('mermaid.min.js absent')); document.head.append(s); });
    // Étiquettes en texte SVG (htmlLabels: false) : l’image se convertit en PNG et s’ouvre dans les autres outils.
    window.mermaid.initialize({...reglages, startOnLoad: false, securityLevel: 'strict', suppressErrorRendering: true, htmlLabels: false, flowchart: {htmlLabels: false},
      themeCSS: '.edgeLabel rect{opacity:1!important}'});   // sinon le trait passe à travers le texte des flèches
    return window.mermaid;
  })());
  return moteur.then(m => m.render(`hibou-schema-${++numero}`, source)).then(r => r.svg);
}
const police = () => fonte ??= unefois(lire('/static/hibou/Inter-variable.woff2', 'blob').then(b => new Promise((ok, non) => {
  const f = new FileReader(); f.onload = () => ok(f.result); f.onerror = () => non(f.error); f.readAsDataURL(b); })));
const adresse = svg => 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
function finir(texte, inter) {   // SVG autonome : dimensions écrites, police embarquée
  if (!/<svg[^>]*\sxmlns=/.test(texte)) texte = texte.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"');
  const doc = new DOMParser().parseFromString(texte, 'image/svg+xml'), r = doc.documentElement;
  if (doc.querySelector('parsererror') || r.localName !== 'svg') throw new Error('SVG illisible');
  const boite = (r.getAttribute('viewBox') || '').trim().split(/[\s,]+/).map(Number), taille = n => /^[\d.]+(px)?$/.test(r.getAttribute(n) || '') && parseFloat(r.getAttribute(n));
  const l = taille('width') || boite[2] || 800, h = taille('height') || (boite[3] ? l * boite[3] / boite[2] : 600);
  r.setAttribute('width', l); r.setAttribute('height', h); r.style.maxWidth = '';
  if (inter) { const s = doc.createElementNS('http://www.w3.org/2000/svg', 'style'); s.textContent = `@font-face{font-family:Inter;font-weight:100 900;src:url(${inter}) format("woff2")}`; r.prepend(s); }
  return {texte: new XMLSerializer().serializeToString(doc), l, h};
}
async function png({texte, l, h}, fond) {
  const image = new Image(); image.src = adresse(texte); await image.decode();
  const e = Math.min(2, 8192 / Math.max(l, h)), toile = Object.assign(el('canvas'), {width: Math.ceil(l * e), height: Math.ceil(h * e)}), k = toile.getContext('2d');
  if (fond) { k.fillStyle = getComputedStyle(vue).backgroundColor; k.fillRect(0, 0, toile.width, toile.height); }
  k.drawImage(image, 0, 0, toile.width, toile.height);
  return new Promise((ok, non) => toile.toBlob(b => b ? ok(b) : non(new Error('PNG impossible')), 'image/png'));
}

// ─── Suivi de la conversation ───
async function relire() {
  const id = location.pathname.match(/^\/c\/([\w-]+)$/)?.[1] || '';
  if (id !== conversation) {
    conversation = id; signature = ''; creations = []; choisie = null;
    if (panneau.open) { avant = null; fermer(); }
    $('#ouvrir').hidden = true;
  }
  if (!id) return;   // accueil, ou conversation temporaire : rien n’est enregistré, rien à relire
  const messages = [...document.querySelectorAll('[id^="message-"]')];
  const s = `${messages.length} ${messages.reduce((n, m) => n + m.textContent.length, 0)}`;
  if (s === signature) return;
  const r = await fetch(`/api/v1/chats/${id}`, {headers: localStorage.token ? {Authorization: `Bearer ${localStorage.token}`} : {}});
  if (!r.ok || id !== conversation) return;
  const reponses = branche((await r.json()).chat?.history);
  if (id !== conversation) return;
  signature = s;
  // La fin de la réponse n’est pas encore enregistrée : relue un peu plus tard, dix fois au plus (une réponse interrompue le reste).
  if (reponses.at(-1)?.done === false && essais < 10) { essais++; signature = ''; planifier(1500); } else essais = 0;
  const suite = reponses.flatMap(m => extraire(m.content).map((c, i) => ({...c, cle: `${m.id}/${i}`, le: (m.timestamp || 0) * 1000})));
  const change = JSON.stringify(suite) !== JSON.stringify(creations), nouvelles = suite.filter(c => !dejaVues.has(c.cle));
  creations = suite;
  nouvelles.forEach(c => dejaVues.add(c.cle));
  $('.hb-compte').textContent = suite.length;
  $('#ouvrir').setAttribute('aria-label', `Ouvrir les créations (${suite.length})`);
  if (!panneau.open) $('#ouvrir').hidden = !suite.length;
  if (!change) return;
  if (!suite.length) { if (panneau.open) fermer(); return; }
  // Une page ou une image qui vient d’être écrite s’ouvre seule (comme l’aperçu d’origine) ; schémas et tableaux se lisent déjà dans la réponse.
  const neuve = nouvelles.filter(c => c.le > DEPART).at(-1);
  if (neuve && (panneau.open || ['page', 'image', 'quiz'].includes(neuve.type))) ouvrir(neuve, true);
  else if (panneau.open) montrer(suite.find(c => c.cle === choisie) || suite.at(-1));
}
const planifier = (delai = 600) => { clearTimeout(attente); attente = setTimeout(() => relire().catch(e => console.warn('Créations', e)), delai); };

$('#ouvrir').onclick = () => { ouvrir(creations.find(c => c.cle === choisie) || creations.at(-1)); $('[aria-selected=true]').focus(); };
$('#fermer').onclick = fermer;
panneau.addEventListener('keydown', e => {
  e.stopPropagation();   // les raccourcis du chat ne réagissent pas aux touches du panneau
  if (e.key === 'Escape') return fermer();
  const pas = {ArrowRight: 1, ArrowLeft: -1}[e.key], onglets = [...$('#onglets').children], i = onglets.indexOf(ombre.activeElement);
  if (pas && i >= 0) { onglets[(i + pas + onglets.length) % onglets.length].click(); }
});
addEventListener('resize', place);
new MutationObserver(theme).observe(document.documentElement, {attributes: true, attributeFilter: ['class']});
theme();
document.body.append(hote);
new MutationObserver(() => planifier()).observe(document.body, {childList: true, subtree: true, characterData: true});
planifier();
})();
