// Captures du banc (« hibou banc ») : ouvre chaque écran comme une personne, en Brume, en Nuit et au téléphone, avec le Chromium de
// l’image docs-builder, sur forge. Vérifie au passage que l’écran s’affiche et que le panneau « Créations » dessine tout.
// node captures.js <domaine> <liste « nom<TAB>adresse[<TAB>question<TAB>attendu<TAB>fichier<TAB>contenu en base64] »> <dossier de sortie> ; comptes en JSON sur l’entrée standard, jamais affichés.
const fs = require('fs'), path = require('path');
const [, , DOMAINE, LISTE, SORTIE] = process.argv;
const MODES = [
  {nom: 'brume', theme: 'light', viewport: {width: 1280, height: 800, deviceScaleFactor: 4}},   // densité des captures publiées
  {nom: 'nuit', theme: 'dark', viewport: {width: 1280, height: 800, deviceScaleFactor: 2}},
  {nom: 'telephone', theme: 'light', viewport: {width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true}}];
const dormir = ms => new Promise(ok => setTimeout(ok, ms));
const dire = (etat, libelle, detail = '') => console.log(`R\t${etat}\t${libelle}\t${String(detail).replace(/\s+/g, ' ').slice(0, 200)}`);

// Page demandée, connexion par Forgejo comprise. → état HTTP de la dernière page
async function ouvrir(page, url, compte) {
  const aller = async u => (await page.goto(u, {waitUntil: 'load', timeout: 60000}))?.status() ?? 0;
  const cliquer = async selecteur => { await Promise.all([page.waitForNavigation({timeout: 30000}).catch(() => {}), page.click(selecteur)]); };
  let etat = await aller(url), connexions = 0, passe = false;   // passe : une étape de connexion vient d’être franchie
  for (let i = 0; i < 10; i++) {
    await dormir(1500);
    if (new URL(page.url()).host === `chat.${DOMAINE}`)   // le chat ne renvoie à sa page de connexion qu’une fois chargé
      await page.waitForFunction(() => location.host.startsWith('chat.') && (location.pathname.startsWith('/auth') || document.querySelector('#chat-input')), {timeout: 30000})
        .catch(() => { throw new Error('le chat ne s’affiche pas'); });
    const u = new URL(page.url());
    if (u.host === `forge.${DOMAINE}` && u.pathname.startsWith('/user/login')) {
      if (connexions++) throw new Error('connexion refusée par la forge');
      passe = true;
      await page.type('#user_name', compte.nom); await page.type('#password', compte.mdp);
      await cliquer('form button.primary');
    } else if (u.host === `forge.${DOMAINE}` && u.pathname.startsWith('/login/oauth/')) { passe = true; await cliquer('#authorize-app, button[name=granted][value=true]'); }
    else if (u.host === `chat.${DOMAINE}` && u.pathname.startsWith('/auth')) { passe = true; await aller(`https://chat.${DOMAINE}/oauth/oidc/login`); }
    else if (u.pathname.startsWith('/oauth2/')) { passe = true; await cliquer('button'); }
    else if (passe) { passe = false; etat = await aller(url); }   // connecté : retour à la page demandée
    else return etat;
  }
  throw new Error(`arrivé sur ${new URL(page.url()).pathname}`);
}

// Panneau « Créations » : ouvert par son bouton, chaque onglet dessiné sans erreur. → nombre de créations
async function creations(page) {
  await page.waitForFunction(() => { const b = document.getElementById('hibou-creations')?.shadowRoot?.querySelector('#ouvrir'), d = document.getElementById('hibou-creations')?.shadowRoot?.querySelector('dialog'); return b && (!b.hidden || d.open); }, {timeout: 30000})
    .catch(() => { throw new Error('bouton « Créations » absent'); });
  return page.evaluate(async () => {
    const r = document.getElementById('hibou-creations').shadowRoot, attendre = ms => new Promise(ok => setTimeout(ok, ms));
    if (!r.querySelector('dialog').open) r.querySelector('#ouvrir').click();
    const n = r.querySelectorAll('#onglets [role=tab]').length;
    for (let i = n - 1; i >= 0; i--) {   // finit sur la première, celle de la capture
      r.querySelectorAll('#onglets [role=tab]')[i].click();
      for (let t = 0; t < 40 && (!t || r.querySelector('#vue').hasAttribute('aria-busy')); t++) await attendre(500);
      if (r.querySelector('.hb-vide--erreur')) throw new Error(`création illisible : ${r.querySelector('#genre').textContent}`);
    }
    return n;
  });
}

// Question posée dans la page du chat, fichier joint, comme une personne : le calcul sur un tableau se fait dans son navigateur (N772).
// La conversation obtenue devient l’écran à photographier.
async function poser(page, e, compte) {
  await ouvrir(page, e.url, compte);
  if (e.fichier) {
    const f = path.join(SORTIE, '..', e.fichier); fs.writeFileSync(f, Buffer.from(e.contenu, 'base64'));
    await (await page.waitForSelector('input[type=file]:not([webkitdirectory])')).uploadFile(f);
    await page.waitForFunction(nom => document.body.innerText.includes(nom), {timeout: 60000}, path.parse(e.fichier).name);
    await page.waitForFunction(() => !document.querySelector('#send-message-button')?.disabled, {timeout: 60000}).catch(() => {});
    await dormir(3000);
    fs.rmSync(f);
  }
  await page.click('#chat-input'); await page.keyboard.type(e.question); await dormir(500); await page.keyboard.press('Enter');
  const reponse = () => page.evaluate(() => [...document.querySelectorAll('.chat-assistant, [id^=response-content-container]')].map(x => x.innerText).join(' ').replace(/\s/g, ''));
  for (let t = 0; t < 300; t++) {
    await dormir(1000);
    if ((await reponse()).includes(e.attendu) && new URL(page.url()).pathname.startsWith('/c/')) {
      e.url = page.url();
      if (!/graphique/.test(e.question)) return;
      await page.waitForSelector('.chat-assistant img[src*="/api/v1/files/"]', {timeout: 60000}).catch(() => { throw new Error('résultat juste, mais pas de graphique'); });
      return;
    }
  }
  if (new URL(page.url()).pathname.startsWith('/c/')) e.url = page.url();
  throw new Error(`« ${e.attendu} » absent de la réponse en 5 min : « ${(await reponse()).slice(-120)} »`);
}

(async () => {
  const comptes = JSON.parse(fs.readFileSync(0, 'utf8')), {essai: E, admin: A} = comptes;
  const depuis = process.env.HIBOU_PUPPETEER || '/usr/local/lib/node_modules/@mermaid-js/mermaid-cli';
  const puppeteer = require(require.resolve('puppeteer', {paths: [depuis, path.dirname(path.dirname(depuis))]}));
  const ecrans = fs.readFileSync(LISTE, 'utf8').split('\n').filter(Boolean).map(l => l.split('\t')).map(([nom, url, question, attendu, fichier, contenu]) => ({nom, url, question, attendu, fichier, contenu, compte: E}));
  ecrans.push({nom: 'administration', url: `https://accueil.${DOMAINE}/admin/`, compte: A});
  // Les noms de la forge mènent à cette machine ; la validité des certificats est contrôlée par « hibou essai ».
  const nav = await puppeteer.launch({acceptInsecureCerts: true, args: ['--no-sandbox', '--disable-dev-shm-usage', '--lang=fr-FR',
    `--host-resolver-rules=MAP *.${DOMAINE} 127.0.0.1, MAP ${DOMAINE} 127.0.0.1`], ...(process.env.HIBOU_CHROME ? {executablePath: process.env.HIBOU_CHROME} : {})});
  const fautes = new Map(), nombres = new Map();
  try {
    for (const e of ecrans.filter(x => x.question)) {
      const ctx = await nav.createBrowserContext(), page = await ctx.newPage();
      await page.setViewport(MODES[0].viewport);
      await poser(page, e, e.compte).catch(x => fautes.set(e.nom, [x.message]));
      await ctx.close();
    }
    // Les trois modes en même temps ; les écrans d’un mode l’un après l’autre, avec une seule connexion.
    await Promise.all(MODES.map(async mode => { for (const compte of new Set(ecrans.map(e => e.compte))) {
      const ctx = await nav.createBrowserContext(), page = await ctx.newPage(), cdp = await page.createCDPSession();
      await cdp.send('Emulation.setUserAgentOverride', {userAgent: await nav.userAgent(), acceptLanguage: 'fr-FR,fr'});   // langue vue par le chat
      await page.emulateTimezone('Europe/Paris');
      await page.setViewport(mode.viewport); await page.emulateMediaFeatures([{name: 'prefers-color-scheme', value: mode.theme}, {name: 'prefers-reduced-motion', value: 'reduce'}]);
      await ouvrir(page, `https://forge.${DOMAINE}/user/settings`, compte).catch(() => {});   // connexion d’abord : la forge a aussi une page publique
      for (const e of ecrans.filter(x => x.compte === compte)) {
        try {
          const etat = await ouvrir(page, e.url, compte);
          if (etat >= 400) throw new Error(`réponse ${etat}`);
          await page.waitForNetworkIdle({idleTime: 800, timeout: 5000}).catch(() => {});   // une page peut garder une connexion ouverte
          await page.evaluate(() => document.fonts.ready.then(() => 0));
          if (e.nom.startsWith('creations')) nombres.set(e.nom, await creations(page));
          await dormir(800);
        } catch (x) { fautes.set(e.nom, [...(fautes.get(e.nom) || []), `${mode.nom} : ${x.message}`]); }
        await page.screenshot({path: path.join(SORTIE, `${e.nom}-${mode.nom}.png`)}).catch(() => {});   // un écran en défaut est gardé aussi
      }
      await ctx.close();
    } }));
  } finally { await nav.close(); }
  for (const e of ecrans) {
    const f = fautes.get(e.nom);
    dire(f ? 'echec' : 'ok', `Écran « ${e.nom} »`, f ? f.join(' ; ') : `Brume, Nuit et téléphone${nombres.has(e.nom) ? `, ${nombres.get(e.nom)} création(s) dessinée(s)` : ''}`);
  }
})().catch(x => { dire('echec', 'Captures', x.message); process.exit(1); });
