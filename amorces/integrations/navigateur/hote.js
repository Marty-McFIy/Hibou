/* Hibou dans Edge et Firefox. */
(() => {
  // Exécutée dans la page : pose le texte à l'endroit du curseur ; execCommand garde l'annulation (Ctrl+Z) et prévient la page.
  function poser(texte, attendu) {
    let a = document.activeElement;
    while (a && a.tagName === "IFRAME") { try { a = a.contentDocument.activeElement; } catch { return "champ"; } }
    const champ = a && /^(TEXTAREA|INPUT)$/.test(a.tagName);
    if (!a || !(champ || a.isContentEditable)) return "champ";
    const d = a.ownerDocument, s = d.getSelection();
    if (attendu !== null && (champ ? a.value.slice(a.selectionStart, a.selectionEnd) : s.toString()) !== attendu) return "selection";
    if (attendu === null) { if (champ) a.selectionStart = a.selectionEnd; else if (s.rangeCount) s.collapseToEnd(); }
    a.focus();
    return d.execCommand("insertText", false, texte) ? "" : "champ";
  }
  const MOTS = { champ: "Clique d'abord dans un champ de texte de la page. Si tu as changé d'onglet, copie la réponse.",
    selection: "La sélection a changé, ou elle n'est pas dans un champ de texte. Copie la réponse, ou sélectionne le texte de nouveau." };
  async function dansLaPage(texte, attendu) {
    let r = "champ";
    try {
      const [o] = await chrome.tabs.query({ active: true, currentWindow: true });
      r = (await chrome.scripting.executeScript({ target: { tabId: o.id }, func: poser, args: [texte, attendu] }))[0].result;
    } catch { /* onglet jamais ouvert à Hibou, ou page protégée */ }
    if (r) throw new Error(MOTS[r] || MOTS.champ);
  }

  /* Exécutée dans la page, dans le monde isolé de l'extension : la page ne voit ni ne change ce relevé.
     « relever » : éléments utilisables, numérotés, et texte affiché. « viser » et « actif » : ce qu'il y a sous un point, ou l'élément qui reçoit le clavier.
     Les ordres qui agissent refusent (false) si l'élément n'est plus celui qui a été montré.
     Mots de passe, codes, cartes bancaires, fichiers et cadres d'un autre site : jamais lus, jamais remplis, cachés sur la capture.
     shortcut: les éléments d'un cadre du même site ne sont pas numérotés, seulement visibles sur la capture ; les relever si une messagerie web en a besoin. */
  function dansPage(ordre, p = {}) {
    const net = (t, k = 100) => (t || "").replace(/\s+/g, " ").trim().slice(0, k);
    const RESERVE = /mot de passe|passwords?\b|passwd|\bcvv|\bcvc|cryptogramme|card.?(number|holder|exp)|carte (bancaire|de credit)|numero de (la )?carte|\biban\b|\bcode (secret|pin|de securite|de verification)|\bpin\b|\botp\b|one.?time|secret|jeton|token|cle (api|privee|secrete)|api.?key/;
    const SEL = "a[href], button, input:not([type=hidden]), textarea, select, summary, [role=button], [role=link], [role=tab], [role=menuitem], [role=checkbox], [role=radio], [role=switch], [role=option], [contenteditable=''], [contenteditable=true]";
    const plat = (t) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const vu = (e) => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && (!e.checkVisibility || e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true, opacityProperty: true, visibilityProperty: true })); };
    const nom = (e) => net((e.getAttribute("aria-labelledby") || "").split(/\s+/).map((i) => i && document.getElementById(i)).filter(Boolean).map((x) => x.innerText).join(" ") || e.getAttribute("aria-label") || (e.labels && [...e.labels].map((x) => (e.innerText ? x.innerText.replace(e.innerText, "") : x.innerText)).join(" "))
      || (/^(submit|button|reset)$/.test(e.type) && e.tagName === "INPUT" && (e.value || { submit: "Envoyer", reset: "Effacer" }[e.type])) || (e.matches("input, textarea, select") ? "" : e.innerText) || e.placeholder || e.title || e.alt || (e.querySelector && (e.querySelector("img[alt]") || {}).alt) || e.name);
    const cherche = (e) => { const f = e.form; return !!f && !!(f.getAttribute("role") === "search" || (f.method === "get" && f.querySelector("input[type=search]")) || e.closest("[role=search], search")); };
    // Ce que l'envoi du formulaire emporterait : montré à la personne au moment de l'accord.
    const contenu = (e) => (!e.form ? "" : [...e.form.elements].map((x) => [x, /^(INPUT|TEXTAREA|SELECT)$/.test(x.tagName) && !/^(hidden|submit|button|reset|image)$/.test(x.type) && decrire(x)]).filter(([, y]) => y && y.genre !== "reserve" && y.valeur && y.valeur !== "vide").map(([, y]) => `${y.nom || "Champ"} : ${y.valeur}`).slice(0, 12).join("\n"));
    function decrire(e) {
      const role = e.getAttribute("role") || "", t = e.tagName, type = t === "INPUT" ? e.type : "";
      const d = { nom: nom(e) };
      if (t === "SELECT") return { ...d, genre: "liste", valeur: net((e.selectedOptions[0] || {}).text), choix: [...e.options].map((o) => net(o.text)).slice(0, 80) };
      if (/^(checkbox|radio)$/.test(type) || /^(checkbox|radio|switch)$/.test(role)) return { ...d, genre: "case", valeur: (e.checked ?? e.getAttribute("aria-checked") === "true") ? "cochée" : "vide", anodin: true };
      if (t === "TEXTAREA" || e.isContentEditable || (t === "INPUT" && !/^(submit|button|reset|image)$/.test(type))) {
        const reserve = /^(password|file)$/.test(type) || /cc-|one-time|password/.test(e.autocomplete || "") || RESERVE.test(plat([d.nom, e.name, e.id, e.placeholder, e.getAttribute("aria-label")].join(" ")).replace(/[_-]/g, " "));
        return reserve || e.disabled || e.readOnly ? { ...d, genre: "reserve" } : { ...d, genre: "champ", valeur: net(e.isContentEditable ? e.innerText : e.value) };
      }
      if (t === "A" && e.href && !/^(button|tab|menuitem)$/.test(role)) return { ...d, genre: "lien", href: e.href.baseVal || e.href, ...(e.hasAttribute("download") && { nom: `Télécharger ${d.nom}` }) };
      const anodin = !!(t === "SUMMARY" || role === "tab" || e.hasAttribute("aria-expanded") || e.hasAttribute("aria-haspopup") || cherche(e));
      return { ...d, genre: "bouton", anodin, contenu: anodin ? "" : contenu(e) };
    }
    const tout = (r) => [...r.querySelectorAll("*")].flatMap((e) => (e.shadowRoot ? [e, ...tout(e.shadowRoot)] : [e]));
    const dedans = (e) => { try { return e.contentDocument; } catch { return null; } };   // null : cadre d'un autre site
    const cadre = (r) => [r.left, r.top, r.right, r.bottom];
    // À cacher sur la capture : champs réservés déjà remplis, cadres d'un autre site.
    const cacher = () => tout(document).filter((e) => (/^(IFRAME|FRAME|OBJECT|EMBED)$/.test(e.tagName) ? !dedans(e) : /^(INPUT|TEXTAREA)$/.test(e.tagName) && e.type !== "hidden" && !e.disabled && !e.readOnly && e.value && decrire(e).genre === "reserve") && vu(e)).map((e) => cadre(e.getBoundingClientRect()));
    // Élément le plus profond sous un point, à travers les cadres du même site et les composants fermés sur eux-mêmes.
    function sous(x, y) {
      let e = document.elementFromPoint(x, y), r = e && e.shadowRoot, dx = 0, dy = 0;
      for (let i = 0; e && i < 20; i++) {
        const d = /^I?FRAME$/.test(e.tagName) && dedans(e);
        if (d) { const b = e.getBoundingClientRect(); dx += b.left + e.clientLeft; dy += b.top + e.clientTop; r = d; } else r = e.shadowRoot;
        const f = r && r.elementFromPoint(x - dx, y - dy);
        if (!f || f === e) break;
        e = f;
      }
      return e;
    }
    // Ce qu'un clic à cet endroit toucherait vraiment.
    function cible(e) {
      if (!e) return null;
      if (/^(IFRAME|FRAME|OBJECT|EMBED)$/.test(e.tagName)) return { nom: "cadre d'un autre site", genre: "reserve" };
      for (let k = e; k; k = k.parentElement || k.getRootNode().host) {
        if (k.matches(SEL)) return decrire(k);
        if (k.tagName === "LABEL" && k.control) return decrire(k.control);
      }
      const main = e.ownerDocument.defaultView.getComputedStyle(e).cursor === "pointer" || /^(canvas|svg|path|g|img|video)$/i.test(e.tagName);
      return { nom: nom(e), genre: "zone", anodin: !main };
    }
    const cle = (d) => JSON.stringify([d.genre, d.nom, d.href, d.anodin, d.contenu]), meme = (d, a) => !!d && cle(d) === cle(a);
    const actif = () => { let a = document.activeElement; for (let s; a && (s = (a.shadowRoot || dedans(a) || {}).activeElement);) a = s; return a; };
    const decrireActif = () => { const a = actif(); if (!a || a === a.ownerDocument.body) return { genre: "aucun", nom: "" }; const d = cible(a); return d.genre === "champ" ? { ...d, anodin: cherche(a), contenu: contenu(a) || d.valeur } : d; };
    const px = (n, max) => Math.min(max - 1, Math.round(n * max / 1000)), X = px(p.x ?? 0, innerWidth), Y = px(p.y ?? 0, innerHeight);
    const prevenir = (e) => { for (const t of ["input", "change"]) e.dispatchEvent(new Event(t, { bubbles: true })); };

    if (ordre === "relever") {
      const vus = tout(document).filter((e) => e.matches(SEL) && !e.disabled && vu(e)), garde = globalThis.__hibou = [], lignes = [], elements = [];
      for (const e of vus) {
        const d = decrire(e);
        if (!d.nom && d.genre !== "champ" && d.genre !== "liste") continue;
        if (d.genre === "reserve") { lignes.push(`champ « ${d.nom} » réservé à la personne`); continue; }
        if (garde.length >= 200) break;   // au-delà, un petit modèle s'y perd
        const r = e.getBoundingClientRect(), x = Math.round((r.left + r.width / 2) * 1000 / innerWidth), y = Math.round((r.top + r.height / 2) * 1000 / innerHeight);
        garde.push(e); const k = garde.length; elements.push({ n: k, ...d });
        lignes.push(`[${k}] ${d.genre} « ${d.nom} »${d.valeur ? ` = ${d.valeur}` : ""}${d.href ? ` → ${d.href.slice(0, 200)}` : ""}${d.choix ? ` ; choix : ${d.choix.join(" | ").slice(0, 600)}` : ""}${p.vue && x >= 0 && x <= 1000 && y >= 0 && y <= 1000 ? ` @(${x},${y})` : ""}`);
      }
      const page = document.body ? document.body.innerText.replace(/\n{3,}/g, "\n\n").trim() : "", S = document.scrollingElement || document.documentElement;
      const place = S.scrollHeight > innerHeight + 5 ? `\nPosition : ${Math.round(100 * S.scrollTop / (S.scrollHeight - innerHeight))} % de la hauteur de la page` : "";
      return { elements, cacher: cacher(), largeur: innerWidth, texte: `Adresse : ${location.href}\nTitre : ${net(document.title)}${place}\n\nÉléments de la page :\n${lignes.join("\n") || "aucun"}\n\nTexte de la page :\n${page.slice(0, 12000)}` };
    }
    if (ordre === "cacher") return cacher();
    if (ordre === "viser") return cible(sous(X, Y));
    if (ordre === "actif") return decrireActif();
    if (ordre === "curseur") {   // la souris de Hibou, visible de la personne et sur la capture ; elle ne reçoit aucun clic
      let c = globalThis.__curseur;
      if (p.fin) { if (c) c.remove(); return true; }
      if (!c || !c.isConnected) {
        c = globalThis.__curseur = document.createElement("div");
        c.style.cssText = "all: initial; position: fixed; left: 0; top: 0; width: 24px; height: 24px; z-index: 2147483647; pointer-events: none; transition: transform .25s";
        const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), t = document.createElementNS(s.namespaceURI, "path");
        s.setAttribute("viewBox", "0 0 24 24"); t.setAttribute("d", "M3 2 L3 19 L8 15 L11 22 L14 21 L11 14 L18 14 Z"); t.style.cssText = "fill: Highlight; stroke: Canvas; stroke-width: 1.5"; s.append(t); c.attachShadow({ mode: "closed" }).append(s);
        document.documentElement.append(c);
      }
      c.style.transform = `translate(${X - 3}px, ${Y - 2}px)`;
      return true;
    }
    if (ordre === "defiler") {
      const pas = { haut: [0, -0.8], bas: [0, 0.8], gauche: [-0.8, 0], droite: [0.8, 0] }[p.sens], racine = document.scrollingElement || document.documentElement;
      for (let e = p.x === undefined ? null : sous(X, Y); ; e = e.parentElement || e.getRootNode().host) {
        const z = e || racine, avant = [z.scrollLeft, z.scrollTop];
        if (!e || /auto|scroll/.test(getComputedStyle(e).overflow + getComputedStyle(e).overflowY)) z.scrollBy({ left: pas[0] * z.clientWidth, top: pas[1] * z.clientHeight, behavior: "instant" });
        if (z.scrollLeft !== avant[0] || z.scrollTop !== avant[1]) return true;
        if (!e) return false;
      }
    }

    // Ordres qui agissent : l'élément doit être resté celui que la personne et Hibou ont vu.
    if (ordre === "amener") {   // élément numéroté : le met à l'écran et rend son centre, en pixels, s'il n'est recouvert par rien
      const e = (globalThis.__hibou || [])[p.n - 1];
      if (!e || !e.isConnected || !vu(e) || !meme(decrire(e), p.attendu)) return false;
      e.scrollIntoView({ block: "center", behavior: "instant" });
      const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
      return { x, y, libre: meme(cible(sous(x, y)), p.attendu) };
    }
    if (ordre === "souris") {   // sans pilotage du navigateur (Firefox) : mêmes événements qu'une souris, mais la page peut voir qu'ils sont simulés
      const e = sous(p.px, p.py);
      if (!meme(cible(e), p.attendu)) return false;
      const o = { bubbles: true, cancelable: true, composed: true, clientX: p.px, clientY: p.py, button: p.geste === "droit" ? 2 : 0 };
      const jouer = (...l) => l.forEach((t) => e.dispatchEvent(new (t.startsWith("pointer") ? PointerEvent : MouseEvent)(t, { ...o, pointerId: 1, isPrimary: true, buttons: /down/.test(t) ? 1 : 0 })));
      jouer("pointerover", "mouseover", "pointermove", "mousemove");
      if (p.geste === "survol") return true;
      for (let i = 0; i < (p.geste === "double" ? 2 : 1); i++) {
        jouer("pointerdown", "mousedown");
        const f = e.closest("input, textarea, select, button, a, [tabindex], [contenteditable]"); if (f) f.focus();
        jouer("pointerup", "mouseup");
        if (p.geste === "droit") jouer("contextmenu"); else if (e.click) e.click(); else jouer("click");
      }
      if (p.geste === "double") jouer("dblclick");
      return true;
    }
    if (ordre === "glisser") {
      const e = sous(p.px, p.py), f = sous(p.px2, p.py2);
      if (!e || !f || !meme(cible(e), p.attendu)) return false;
      const jouer = (z, t, x, y) => z.dispatchEvent(new (t.startsWith("pointer") ? PointerEvent : MouseEvent)(t, { bubbles: true, cancelable: true, composed: true, clientX: x, clientY: y, buttons: /up/.test(t) ? 0 : 1, pointerId: 1, isPrimary: true }));
      jouer(e, "pointerdown", p.px, p.py); jouer(e, "mousedown", p.px, p.py);
      for (let i = 1; i <= 10; i++) { const x = p.px + (p.px2 - p.px) * i / 10, y = p.py + (p.py2 - p.py) * i / 10, z = sous(x, y) || e; jouer(z, "pointermove", x, y); jouer(z, "mousemove", x, y); }
      jouer(f, "pointerup", p.px2, p.py2); jouer(f, "mouseup", p.px2, p.py2);
      return true;
    }
    if (ordre === "taper" || ordre === "touche") {   // au clavier, dans l'élément actif
      const a = actif(), d = a && a.ownerDocument;
      if (!meme(decrireActif(), p.attendu)) return false;
      if (p.verifier) return true;
      if (ordre === "taper") return d.execCommand("insertText", false, p.texte);
      if (p.touche === "Retour arrière") return d.execCommand("delete");
      if (p.touche === "Supprimer") return d.execCommand("forwardDelete");
      if (p.touche === "Tout sélectionner") return d.execCommand("selectAll");
      const k = { "Entrée": "Enter", "Échap": "Escape", "Flèche haut": "ArrowUp", "Flèche bas": "ArrowDown", "Flèche gauche": "ArrowLeft", "Flèche droite": "ArrowRight" }[p.touche], o = { key: k, code: k, bubbles: true, cancelable: true, composed: true };
      const libre = a.dispatchEvent(new KeyboardEvent("keydown", o)); a.dispatchEvent(new KeyboardEvent("keyup", o));
      if (libre && k === "Enter") { if (a.tagName === "INPUT" && a.form) a.form.requestSubmit(); else if (a.tagName === "TEXTAREA" || a.isContentEditable) d.execCommand("insertText", false, "\n"); else if (a.click) a.click(); }
      return true;
    }
    const e = (globalThis.__hibou || [])[p.n - 1];
    if (!e || !e.isConnected || !vu(e) || !meme(decrire(e), p.attendu)) return false;
    e.scrollIntoView({ block: "center" });
    if (ordre === "cliquer") { e.click(); return true; }
    e.focus();
    if (ordre === "choisir") { e.selectedIndex = [...e.options].findIndex((o) => net(o.text) === p.choix); prevenir(e); return true; }
    // Comme au clavier : la page est prévenue et Ctrl+Z marche ; repli sur la valeur pour les champs de date ou de nombre.
    const d = e.ownerDocument, s = d.getSelection(), valeur = p.texte;
    if (e.isContentEditable) s.selectAllChildren(e); else if (e.select) e.select();
    if (!(valeur ? d.execCommand("insertText", false, valeur) : d.execCommand("delete")) || (!e.isContentEditable && e.value.replace(/\r/g, "") !== valeur)) {
      if (e.isContentEditable) return e.innerText.includes(valeur);
      Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), "value").set.call(e, valeur);
      e.dispatchEvent(new Event("input", { bubbles: true }));
    }
    e.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }

  const pause = (ms) => new Promise((r) => setTimeout(r, ms));
  // Une fenêtre de la page (alerte, confirmation) fige tout : c'est à la personne d'y répondre.
  const FIGE = "La page ne répond plus. Si elle affiche une fenêtre, réponds-lui, puis redemande à Hibou.";
  const vite = (p, ms = 15000) => { let t; return Promise.race([p, new Promise((_, non) => { t = setTimeout(() => non(new Client.Erreur("autre", FIGE)), ms); })]).finally(() => clearTimeout(t)); };

  let onglet = null, onglets = [], pilotes = new Set(), coupe = () => {};   // onglets de la demande : changer d'onglet pendant le travail ne détourne pas Hibou
  const lancer = async (ordre, p) => (await vite(chrome.scripting.executeScript({ target: { tabId: onglet }, func: dansPage, args: [ordre, p || {}] })))[0].result;
  const autorises = async () => (await chrome.storage.local.get("sites")).sites || [];
  const motif = (o) => `${new URL(o).protocol}//${new URL(o).hostname}/*`;   // un motif n'a pas de port
  const TOUS = "<all_urls>";   // Firefox ne laisse voir une page qu'avec ce droit ; la liste des sites du panneau reste le verrou

  /* Edge : le navigateur joue lui-même la souris et le clavier (chrome.debugger, comme Claude in Chrome) et montre un bandeau tant que Hibou agit.
     Firefox n'a pas cette commande : événements simulés dans la page. */
  const cdp = (methode, p = {}) => vite(chrome.debugger.sendCommand({ tabId: onglet }, methode, p), 8000);
  async function piloter() {
    if (!chrome.debugger || pilotes.has(onglet)) return;
    try { await chrome.debugger.attach({ tabId: onglet }, "1.3"); pilotes.add(onglet); } catch { /* interdit sur ce poste : comme Firefox */ }
  }
  if (chrome.debugger) chrome.debugger.onDetach.addListener((s, raison) => { if (pilotes.delete(s.tabId) && raison === "canceled_by_user") coupe(); });
  const reel = () => pilotes.has(onglet);
  const bouger = (x, y, plus) => cdp("Input.dispatchMouseEvent", { type: "mouseMoved", x, y, ...plus });
  async function appuyer(x, y, geste) {
    const button = geste === "droit" ? "right" : "left";
    for (let n = 1; n <= (geste === "double" ? 2 : 1); n++) for (const type of ["mousePressed", "mouseReleased"]) await cdp("Input.dispatchMouseEvent", { type, x, y, button, clickCount: n });
  }
  const TOUCHES = { "Entrée": ["Enter", 13, "\r"], "Échap": ["Escape", 27], "Retour arrière": ["Backspace", 8], "Supprimer": ["Delete", 46], "Flèche haut": ["ArrowUp", 38], "Flèche bas": ["ArrowDown", 40], "Flèche gauche": ["ArrowLeft", 37], "Flèche droite": ["ArrowRight", 39] };

  // Capture réduite à 1280 points de large, champs réservés et cadres d'un autre site couverts ; zone : [x1, y1, x2, y2] sur 1000.
  function image(b, caches, largeur, zone) {
    const [x1, y1, x2, y2] = zone ? [zone[0] * b.width / 1000, zone[1] * b.height / 1000, zone[2] * b.width / 1000, zone[3] * b.height / 1000] : [0, 0, b.width, b.height];
    const k = zone ? Math.min(1280 / (x2 - x1), 1280 / (y2 - y1), 4) : Math.min(1, 1280 / b.width), c = document.createElement("canvas"), g = c.getContext("2d"), f = b.width / largeur;
    c.width = Math.round((x2 - x1) * k); c.height = Math.round((y2 - y1) * k);
    g.drawImage(b, x1, y1, x2 - x1, y2 - y1, 0, 0, c.width, c.height); g.fillStyle = "GrayText";
    for (const [l, t, r, m] of caches) g.fillRect((l * f - x1) * k, (t * f - y1) * k, (r - l) * f * k, (m - t) * f * k);
    return c.toDataURL("image/jpeg", 0.8);
  }

  const page = {
    async prendre(arreter) { const [o] = await chrome.tabs.query({ active: true, currentWindow: true }); onglet = o.id; onglets = [o.id]; coupe = arreter; },
    async finir() {   // le bandeau d'Edge et la souris de Hibou disparaissent avec la demande
      const l = onglets; onglets = [];
      for (const id of l) { onglet = id; await lancer("curseur", { fin: true }).catch(() => {}); }
      for (const id of pilotes) { pilotes.delete(id); await chrome.debugger.detach({ tabId: id }).catch(() => {}); }
    },
    async adresse() { const o = await chrome.tabs.get(onglet).catch(() => { throw new Client.Erreur("autre", "L'onglet a été fermé."); }); return o.url || ""; },
    async onglets() {
      const l = (await Promise.all(onglets.map((id) => chrome.tabs.get(id).catch(() => null)))).filter(Boolean); onglets = l.map((o) => o.id);
      return l.length < 2 ? "" : `Onglets de Hibou :\n${l.map((o, i) => `${i + 1}. ${(o.title || "").slice(0, 80)} (${(o.url || "").slice(0, 120)})${o.id === onglet ? " : ouvert devant toi" : ""}`).join("\n")}\n\n`;
    },
    async changer(n) { if (!onglets[n - 1]) return false; onglet = onglets[n - 1]; await chrome.tabs.update(onglet, { active: true }); return true; },
    interdit: (o) => [`accueil.${HIBOU.domaine}`, `chat.${HIBOU.domaine}`].includes(new URL(o).hostname),
    // Deux verrous : l'accord donné dans le panneau, et le droit du navigateur sur ce site.
    permis: async (o) => (await autorises()).includes(o) && chrome.permissions.contains({ origins: [motif(o)] }),
    async demandeTout() { return HIBOU.vision && !chrome.debugger && !(await chrome.storage.local.get("sansVue")).sansVue && !(await chrome.permissions.contains({ origins: [TOUS] })); },
    async autoriser(o, tout) {
      const oui = await chrome.permissions.request({ origins: [tout ? TOUS : motif(o)] });
      if (oui) await chrome.storage.local.set({ sites: [...new Set([...(await autorises()), o])] }); else if (tout) await chrome.storage.local.set({ sansVue: true });
      return oui;
    },
    autorises,
    async retirer(o) {
      const reste = (await autorises()).filter((x) => x !== o); await chrome.storage.local.set({ sites: reste });
      await chrome.permissions.remove({ origins: [motif(o), ...(reste.length ? [] : [TOUS])] }).catch(() => {});
    },
    async relever() {
      await piloter();
      try { return await lancer("relever", { vue: HIBOU.vision }); } catch (e) { throw e.genre ? e : new Client.Erreur("autre", "Cette page ne se laisse pas lire (page protégée ou PDF)."); }
    },
    /* Ce que la personne verrait : [page entière, détail]. Rien si l'onglet n'est pas devant (Firefox) ou si la page a changé entre-temps :
       un site pas encore autorisé n'est jamais photographié. */
    async voir(vu, ici, zone) {
      if (!HIBOU.vision) return [];
      try {
        const o = await chrome.tabs.get(onglet);
        if (!reel() && !(o.active && (await chrome.permissions.contains({ origins: [TOUS] })))) return [];
        const u = reel() ? `data:image/jpeg;base64,${(await cdp("Page.captureScreenshot", { format: "jpeg", quality: 85 })).data}` : await vite(chrome.tabs.captureVisibleTab(o.windowId, { format: "jpeg", quality: 85 }), 8000);
        const caches = [...vu.cacher, ...(await lancer("cacher"))], apres = await chrome.tabs.get(onglet);
        if (apres.url !== ici || (!reel() && !apres.active)) return [];
        const b = await createImageBitmap(await (await fetch(u)).blob());
        return [image(b, caches, vu.largeur), ...(zone ? [image(b, caches, vu.largeur, zone)] : [])];
      } catch (e) { if (e.genre) throw e; return []; }
    },
    viser: (a) => lancer("viser", a).catch(() => null),
    actif: () => lancer("actif").catch(() => null),
    async agir(a, ici) {
      if ((await page.adresse()).replace(/#.*/, "") !== ici.replace(/#.*/, "")) return false;
      const clic = a.type === "cliquer" || (a.type === "souris" && /^(clic|double)$/.test(a.geste));
      const p = { ...a, attendu: a.e, e: undefined };
      try {
        if (a.type === "souris" || a.type === "glisser") await lancer("curseur", a);
        if (clic && a.e.genre === "lien" && !a.e.href.startsWith(`${ici.replace(/#.*/, "")}#`)) { await page.ouvrir(a.e.href); return true; }   // jamais de nouvel onglet perdu de vue
        const v = await chrome.scripting.executeScript({ target: { tabId: onglet }, func: () => [innerWidth, innerHeight] }).then((r) => r[0].result), px = (n, k) => Math.min(v[k] - 1, Math.round(n * v[k] / 1000));
        if (a.type === "cliquer") {
          const c = await lancer("amener", p);
          if (!c) return false;
          await lancer("curseur", { x: c.x * 1000 / v[0], y: c.y * 1000 / v[1] });
          if (!reel() || !c.libre) return await lancer("cliquer", p);
          await bouger(c.x, c.y); await pause(80);
          if (!((await lancer("amener", p)) || {}).libre) return false;
          await appuyer(c.x, c.y, "clic"); return true;
        }
        if (a.type === "souris") {
          p.px = px(a.x, 0); p.py = px(a.y, 1);
          if (!reel()) return await lancer("souris", p);
          await bouger(p.px, p.py); await pause(80);   // le survol peut changer la page : la cible est revue juste avant d'appuyer
          if (a.geste === "survol") return true;
          if (JSON.stringify(await page.viser(a)) !== JSON.stringify(a.e)) return false;
          await appuyer(p.px, p.py, a.geste); return true;
        }
        if (a.type === "glisser") {
          Object.assign(p, { px: px(a.x, 0), py: px(a.y, 1), px2: px(a.x2, 0), py2: px(a.y2, 1) });
          if (!reel()) return await lancer("glisser", p);
          await bouger(p.px, p.py);
          if (JSON.stringify(await page.viser(a)) !== JSON.stringify(a.e)) return false;
          await cdp("Input.dispatchMouseEvent", { type: "mousePressed", x: p.px, y: p.py, button: "left", clickCount: 1 });
          for (let i = 1; i <= 10; i++) await bouger(p.px + (p.px2 - p.px) * i / 10, p.py + (p.py2 - p.py) * i / 10, { button: "left", buttons: 1 });
          await cdp("Input.dispatchMouseEvent", { type: "mouseReleased", x: p.px2, y: p.py2, button: "left", clickCount: 1 }); await lancer("curseur", { x: a.x2, y: a.y2 }); return true;
        }
        if ((a.type === "taper" || a.type === "touche") && reel() && a.touche !== "Tout sélectionner") {
          if (!(await lancer(a.type, { ...p, verifier: true }))) return false;
          if (a.type === "taper") { await cdp("Input.insertText", { text: a.texte }); return true; }
          const [key, windowsVirtualKeyCode, text] = TOUCHES[a.touche];
          await cdp("Input.dispatchKeyEvent", { type: text ? "keyDown" : "rawKeyDown", key, code: key, windowsVirtualKeyCode, ...(text && { text }) }); await cdp("Input.dispatchKeyEvent", { type: "keyUp", key, code: key, windowsVirtualKeyCode });
          return true;
        }
        return await lancer(a.type, p);
      } catch (e) { if (e.genre) throw e; return false; }
    },
    async ouvrir(url, nouveau) { if (!nouveau) return chrome.tabs.update(onglet, { url }); const o = await chrome.tabs.create({ url, openerTabId: onglet }); onglet = o.id; if (!onglets.includes(o.id)) onglets.push(o.id); },
    retour: () => chrome.tabs.goBack(onglet).then(() => true, () => false),
    async attendre(signal) {   // une page qui se charge sans fin ne bloque pas : quinze secondes au plus
      for (let i = 0, calme = 0; i < 50 && calme < 3 && !signal.aborted; i++) {
        await pause(300);
        calme = (await chrome.tabs.get(onglet).catch(() => ({}))).status === "loading" ? 0 : calme + 1;
      }
    },
  };
  // Un onglet ouvert par la page à la suite d'un geste de Hibou : il le suit au lieu de le perdre de vue.
  chrome.tabs.onCreated.addListener((o) => { if (onglets.includes(o.openerTabId) && !onglets.includes(o.id)) { onglets.push(o.id); onglet = o.id; } });

  window.HOTE = {
    type: "navigateur", agir: "page", page, exemple: "Que doit faire Hibou dans la page ?",
    vide: "Clique sur l'icône Hibou de la barre d'outils pour parler de la page ouverte. Ou sélectionne un texte, puis clic droit, « Demander à Hibou ».",
    pret: async () => {},
    async suivre(f) {
      const { id } = await chrome.windows.getCurrent(), voir = (d) => { if (d && d.fenetre === id) f(d); };
      chrome.storage.session.onChanged.addListener((c) => voir(c.demande && c.demande.newValue));
      voir((await chrome.storage.session.get("demande")).demande);
    },
    async ouvrir(url) {
      const o = await chrome.tabs.create({ url }), fermer = () => { chrome.tabs.remove(o.id).catch(() => {}); };
      chrome.tabs.onRemoved.addListener((n) => { if (n === o.id) fermer.ferme = true; });
      return fermer;
    },
    inserer: (texte) => dansLaPage(texte, null),
    remplacer: (texte, depuis) => dansLaPage(texte, depuis.texte),
  };
})();
