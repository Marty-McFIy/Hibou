/* Hibou : menu « Demander à Hibou » et icône de la barre. La page n'est lue qu'au clic (activeTab), jamais avant :
   la sélection s'il y en a une, sinon le texte affiché par la page. */
chrome.runtime.onInstalled.addListener(() => chrome.contextMenus.create({ id: "hibou", title: "Demander à Hibou", contexts: ["page", "selection"] }));

function lire() {   // exécutée dans la page
  const a = document.activeElement;
  const s = a && /^(TEXTAREA|INPUT)$/.test(a.tagName) && a.type !== "password" && a.selectionStart !== a.selectionEnd ? a.value.slice(a.selectionStart, a.selectionEnd) : getSelection().toString();
  if (s.trim()) return { selection: s };
  // Le contenu principal quand la page le désigne et qu'il porte l'essentiel ; sinon tout. innerText : seulement ce qui s'affiche.
  const tout = document.body ? document.body.innerText : "", m = [...document.querySelectorAll("main, [role=main], article")].map((e) => e.innerText).sort((x, y) => y.length - x.length)[0] || "";
  return { page: (m.length > 500 && m.length > tout.length / 4 ? m : tout).replace(/\n{3,}/g, "\n\n").trim() };
}

async function demander(onglet, cadre, repli = "") {
  // Le panneau s'ouvre avant toute attente : après, le navigateur ne reconnaît plus le geste de la personne.
  const ouvert = chrome.sidePanel ? chrome.sidePanel.open({ windowId: onglet.windowId }) : chrome.sidebarAction.open();
  const nom = (onglet.title || "sans titre").slice(0, 80);
  let vus = [];   // les cadres du même site comptent (messagerie web) ; ceux d'un autre site restent fermés
  try { vus = (await chrome.scripting.executeScript({ target: { tabId: onglet.id, ...(cadre ? { frameIds: [cadre] } : { allFrames: true }) }, func: lire })).map((r) => r.result || {}); } catch { /* page protégée, PDF */ }
  const selection = (vus.find((v) => v.selection) || {}).selection || repli, page = vus.map((v) => v.page).filter(Boolean).join("\n\n");
  const d = selection ? { texte: selection, origine: `Sélection · ${nom}` } : page ? { texte: `${nom}\n${onglet.url || ""}\n\n${page}`, origine: `Page · ${nom}`, page: true }
    : { texte: "", note: "Cette page ne se laisse pas lire. Sélectionne un texte, puis clic droit, « Demander à Hibou »." };
  await chrome.storage.session.set({ demande: { ...d, fenetre: onglet.windowId, n: Date.now() } });
  await ouvert;
}
chrome.contextMenus.onClicked.addListener((i, onglet) => demander(onglet, i.frameId, i.selectionText));
chrome.action.onClicked.addListener((onglet) => demander(onglet));
