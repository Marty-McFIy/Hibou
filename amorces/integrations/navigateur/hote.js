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

  window.HOTE = {
    type: "navigateur",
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
