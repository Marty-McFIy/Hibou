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
     ordre « relever » : éléments utilisables, numérotés, et texte affiché. Les autres ordres refusent (false) si l'élément n'est plus celui qui a été montré.
     Mots de passe, codes, cartes bancaires et fichiers : jamais lus, jamais remplis.
     shortcut: page principale seulement, pas ses cadres ; les relever aussi si une messagerie web en a besoin. */
  function dansPage(ordre, n, valeur, attendu) {
    const net = (t, k = 100) => (t || "").replace(/\s+/g, " ").trim().slice(0, k);
    const RESERVE = /mot de passe|passwords?\b|passwd|\bcvv|\bcvc|cryptogramme|card.?(number|holder|exp)|carte (bancaire|de credit)|numero de (la )?carte|\biban\b|\bcode (secret|pin|de securite|de verification)|\bpin\b|\botp\b|one.?time|secret|jeton|token|cle (api|privee|secrete)|api.?key/;
    const plat = (t) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const vu = (e) => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && (!e.checkVisibility || e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true, opacityProperty: true, visibilityProperty: true })); };
    const nom = (e) => net((e.getAttribute("aria-labelledby") || "").split(/\s+/).map((i) => i && document.getElementById(i)).filter(Boolean).map((x) => x.innerText).join(" ") || e.getAttribute("aria-label") || (e.labels && [...e.labels].map((x) => (e.innerText ? x.innerText.replace(e.innerText, "") : x.innerText)).join(" "))
      || (/^(submit|button|reset)$/.test(e.type) && e.tagName === "INPUT" && (e.value || { submit: "Envoyer", reset: "Effacer" }[e.type])) || (e.matches("input, textarea, select") ? "" : e.innerText) || e.placeholder || e.title || e.alt || (e.querySelector && (e.querySelector("img[alt]") || {}).alt) || e.name);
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
      const f = e.form, cherche = f && (f.getAttribute("role") === "search" || (f.method === "get" && f.querySelector("input[type=search]")) || e.closest("[role=search], search"));
      const anodin = !!(t === "SUMMARY" || role === "tab" || e.hasAttribute("aria-expanded") || e.hasAttribute("aria-haspopup") || cherche);
      // Ce que le bouton enverrait : montré à la personne au moment de l'accord.
      const contenu = f && !anodin ? [...f.elements].map((x) => [x, /^(INPUT|TEXTAREA|SELECT)$/.test(x.tagName) && !/^(hidden|submit|button|reset|image)$/.test(x.type) && decrire(x)]).filter(([, y]) => y && y.genre !== "reserve" && y.valeur && y.valeur !== "vide").map(([, y]) => `${y.nom || "Champ"} : ${y.valeur}`).slice(0, 12).join("\n") : "";
      return { ...d, genre: "bouton", anodin, contenu };
    }
    if (ordre === "relever") {
      const tout = (r) => [...r.querySelectorAll("*")].flatMap((e) => (e.shadowRoot ? [e, ...tout(e.shadowRoot)] : [e]));
      const SEL = "a[href], button, input:not([type=hidden]), textarea, select, summary, [role=button], [role=link], [role=tab], [role=menuitem], [role=checkbox], [role=radio], [role=switch], [role=option], [contenteditable=''], [contenteditable=true]";
      const vus = tout(document).filter((e) => e.matches(SEL) && !e.disabled && vu(e)), garde = globalThis.__hibou = [], lignes = [], elements = [];
      for (const e of vus) {
        const d = decrire(e);
        if (!d.nom && d.genre !== "champ" && d.genre !== "liste") continue;
        if (d.genre === "reserve") { lignes.push(`champ « ${d.nom} » réservé à la personne`); continue; }
        if (garde.length >= 200) break;   // au-delà, un petit modèle s'y perd
        garde.push(e); const k = garde.length; elements.push({ n: k, ...d });
        lignes.push(`[${k}] ${d.genre} « ${d.nom} »${d.valeur ? ` = ${d.valeur}` : ""}${d.href ? ` → ${d.href.slice(0, 200)}` : ""}${d.choix ? ` ; choix : ${d.choix.join(" | ").slice(0, 600)}` : ""}`);
      }
      const page = document.body ? document.body.innerText.replace(/\n{3,}/g, "\n\n").trim() : "";
      return { elements, texte: `Adresse : ${location.href}\nTitre : ${net(document.title)}\n\nÉléments de la page :\n${lignes.join("\n") || "aucun"}\n\nTexte de la page :\n${page.slice(0, 12000)}` };
    }
    const e = (globalThis.__hibou || [])[n - 1], cle = (d) => JSON.stringify([d.genre, d.nom, d.href, d.anodin, d.contenu]);
    if (!e || !e.isConnected || !vu(e) || cle(decrire(e)) !== cle(attendu)) return false;
    e.scrollIntoView({ block: "center" });
    if (ordre === "cliquer") { e.click(); return true; }
    e.focus();
    if (ordre === "choisir") { e.selectedIndex = [...e.options].findIndex((o) => net(o.text) === valeur); e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true })); return true; }
    // Comme au clavier : la page est prévenue et Ctrl+Z marche ; repli sur la valeur pour les champs de date ou de nombre.
    const d = e.ownerDocument, s = d.getSelection();
    if (e.isContentEditable) s.selectAllChildren(e); else if (e.select) e.select();
    if (!(valeur ? d.execCommand("insertText", false, valeur) : d.execCommand("delete")) || (!e.isContentEditable && e.value.replace(/\r/g, "") !== valeur)) {
      if (e.isContentEditable) return e.innerText.includes(valeur);
      Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), "value").set.call(e, valeur);
      e.dispatchEvent(new Event("input", { bubbles: true }));
    }
    e.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }

  let onglet = null;   // celui de la demande : changer d'onglet pendant le travail ne détourne pas Hibou
  const lancer = async (...args) => (await chrome.scripting.executeScript({ target: { tabId: onglet }, func: dansPage, args }))[0].result;
  const autorises = async () => (await chrome.storage.local.get("sites")).sites || [];
  const motif = (o) => ({ origins: [`${new URL(o).protocol}//${new URL(o).hostname}/*`] });   // un motif n'a pas de port
  const page = {
    async prendre() { const [o] = await chrome.tabs.query({ active: true, currentWindow: true }); onglet = o.id; },
    async adresse() { const o = await chrome.tabs.get(onglet).catch(() => { throw new Client.Erreur("autre", "L'onglet a été fermé."); }); return o.url || ""; },
    interdit: (o) => [`accueil.${HIBOU.domaine}`, `chat.${HIBOU.domaine}`].includes(new URL(o).hostname),
    // Deux verrous : l'accord donné dans le panneau, et le droit du navigateur sur ce site.
    permis: async (o) => (await autorises()).includes(o) && chrome.permissions.contains(motif(o)),
    autoriser: (o) => chrome.permissions.request(motif(o)).then(async (oui) => { if (oui) await chrome.storage.local.set({ sites: [...new Set([...(await autorises()), o])] }); return oui; }),
    autorises,
    async retirer(o) { await chrome.storage.local.set({ sites: (await autorises()).filter((x) => x !== o) }); await chrome.permissions.remove(motif(o)).catch(() => {}); },
    async relever() {
      try { return await lancer("relever", 0, "", null); } catch { throw new Client.Erreur("autre", "Cette page ne se laisse pas lire (page protégée ou PDF)."); }
    },
    async agir(a, ici) {
      if ((await page.adresse()).replace(/#.*/, "") !== ici.replace(/#.*/, "")) return false;
      if (a.type === "cliquer" && a.e.genre === "lien" && !a.e.href.startsWith(`${ici.replace(/#.*/, "")}#`)) { await page.ouvrir(a.e.href); return true; }   // jamais de nouvel onglet perdu de vue
      try { return await lancer(a.type, a.e.n, a.texte ?? a.choix ?? "", a.e); } catch { return false; }
    },
    ouvrir: (url) => chrome.tabs.update(onglet, { url }),
    async attendre(signal) {   // une page qui se charge sans fin ne bloque pas : quinze secondes au plus
      for (let i = 0, calme = 0; i < 50 && calme < 3 && !signal.aborted; i++) {
        await new Promise((r) => setTimeout(r, 300));
        calme = (await chrome.tabs.get(onglet).catch(() => ({}))).status === "loading" ? 0 : calme + 1;
      }
    },
  };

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
