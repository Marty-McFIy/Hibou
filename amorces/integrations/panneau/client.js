/* Hibou : question posée au chat depuis Word, Excel ou le navigateur (#79, #80). La question passe par le même chemin que
   le chat : mêmes droits, mêmes sources, et la conversation reste dans l'historique de la personne.
   window.HIBOU (config.js) : { domaine, consigne, limite, actions, agir (null si le modèle est trop petit), sans_agir,
   vision (le modèle voit les captures) }. */
(() => {
  const H = window.HIBOU, CHAT = `https://chat.${H.domaine}`, ACCUEIL = `https://accueil.${H.domaine}`;
  const attendre = (ms) => new Promise((r) => setTimeout(r, ms));
  let cle = null;   // en mémoire seulement : redemandée à chaque ouverture, avec la session de la forge

  class Erreur extends Error { constructor(genre, texte) { super(texte); this.genre = genre; } }
  const MUET = "Hibou ne répond pas. Vérifie le réseau et le certificat de Hibou, puis réessaie.";

  async function connecter() {
    let r, d = {};
    try { r = await fetch(`${ACCUEIL}/integrations/cle`, { credentials: "include", cache: "no-store" }); } catch { throw new Erreur("reseau", MUET); }
    try { d = await r.json(); } catch { /* 401 d'oauth2-proxy : pas de JSON */ }
    if (r.ok && d.cle) { cle = d.cle; return; }
    if (r.status === 401) throw new Erreur("connexion", "Connecte-toi avec ton compte de la forge.");
    if (r.status === 409) throw new Erreur("chat", d.erreur);
    throw new Erreur("autre", d.erreur || MUET);
  }

  async function api(chemin, corps, signal) {
    let r;
    try {
      r = await fetch(CHAT + chemin, { method: corps ? "POST" : "GET", signal, credentials: "omit", cache: "no-store",
        headers: { Authorization: `Bearer ${cle}`, "Content-Type": "application/json" }, body: corps && JSON.stringify(corps) });
    } catch (e) { if (e.name === "AbortError") throw e; throw new Erreur("reseau", MUET); }
    if (r.status === 401) { cle = null; throw new Erreur("connexion", "Ta session est terminée. Reconnecte-toi."); }
    if (!r.ok) throw new Erreur("autre", `Le chat a refusé la demande (erreur ${r.status}). Réessaie dans une minute.`);
    return r.json();
  }

  function composer(demande, texte, consigne = H.consigne) {
    if (!texte) return demande;
    // Une balise fermante dans la page ne doit pas faire sortir son texte du cadre.
    let net = texte.slice(0, H.limite).replace(/<(\/?)\s*texte\s*>/gi, "‹$1texte›");
    // Pour agir, chaque ligne lue porte une marque : une fausse demande cachée dans la page reste reconnaissable.
    if (consigne !== H.consigne) net = net.replace(/^|\r\n|[\r\n\v\u2028\u2029]/g, "\n│ ").slice(1);
    return consigne.replace(/\{demande\}|\{texte\}/g, (m) => (m === "{demande}" ? demande : net));
  }

  // Réflexion et appels d'outils que le chat replie dans <details> : rien à montrer ici.
  const nettoyer = (t) => (t || "").replace(/<details\b[\s\S]*?(<\/details>|$)/g, "").trim();

  /* suite : { chat_id, parent, messages } de la réponse précédente, ou null pour une nouvelle conversation.
     forme : { model, response_format } pour agir (agir.js). Le chat relit lui-même l'historique depuis « parent ». */
  async function demander(question, suite, partiel, signal, forme = { model: "hibou-poste" }) {
    if (!cle) await connecter();
    const id = crypto.randomUUID(), moi = crypto.randomUUID(), parent = suite ? suite.parent : null;
    const messages = [...(suite ? suite.messages : []), { role: "user", content: question }];
    const debut = await api("/api/chat/completions", {
      ...forme, stream: true, parent_id: parent, ...(suite && { chat_id: suite.chat_id }), session_id: "hibou-poste", id, messages,
      user_message: { id: moi, role: "user", content: question, models: [forme.model], timestamp: Math.floor(Date.now() / 1000), parentId: parent, childrenIds: [id] },
      background_tasks: suite ? {} : { title_generation: true } }, signal);
    const chemin = `/api/v1/chats/${debut.chat_id}`, lien = `${CHAT}/c/${debut.chat_id}`;
    const lire = async () => (await api(chemin)).chat.history.messages[id] || {};
    let m, rates = 0;
    for (;;) {
      await attendre(600);
      if (signal.aborted) { await api(`/api/tasks/chat/${debut.chat_id}/stop`, {}).catch(() => {}); m = await lire().catch(() => m); break; }
      try { m = await lire(); rates = 0; } catch (e) { if (e.genre === "connexion" || ++rates > 5) throw e; continue; }   // une lecture ratée n'est pas une réponse perdue
      partiel(nettoyer(m.content), lien);
      if (m.done || m.error) break;
    }
    if (m && m.done) { await attendre(400); m = await lire().catch(() => m); }   // les sources arrivent juste après la fin
    if (m && m.error) throw new Erreur("autre", "Hibou n'a pas pu répondre. Réessaie dans une minute.");
    const texte = nettoyer(m && m.content);
    return { texte, lien, arrete: signal.aborted, suite: { chat_id: debut.chat_id, parent: id, messages: [...messages, { role: "assistant", content: texte }] } };
  }

  /* Une étape dans le navigateur : appel direct, sans conversation. Ni le texte des pages ni les captures ne restent sur le serveur. */
  async function etape(question, images, signal, forme) {
    if (!cle) await connecter();
    const content = images.length ? [{ type: "text", text: question }, ...images.map((url) => ({ type: "image_url", image_url: { url } }))] : question;
    const r = await api("/api/chat/completions", { ...forme, stream: false, messages: [{ role: "user", content }] }, signal);
    const m = r.choices && r.choices[0] && r.choices[0].message;
    if (!m) throw new Erreur("autre", "Hibou n'a pas pu répondre. Réessaie dans une minute.");
    return nettoyer(m.content);
  }
  // Ce qui est gardé dans l'historique de la personne : sa demande, les étapes et la réponse.
  async function garder(demande, reponse) {
    const moi = crypto.randomUUID(), id = crypto.randomUUID(), timestamp = Math.floor(Date.now() / 1000), model = "hibou-poste";
    const messages = { [moi]: { id: moi, parentId: null, childrenIds: [id], role: "user", content: demande, models: [model], timestamp },
      [id]: { id, parentId: moi, childrenIds: [], role: "assistant", content: reponse, model, modelName: "Hibou", done: true, timestamp } };
    const c = await api("/api/v1/chats/new", { chat: { title: demande.slice(0, 60), models: [model], history: { messages, currentId: id }, messages: Object.values(messages), params: {}, files: [] } });
    return { lien: `${CHAT}/c/${c.id}`, suite: { chat_id: c.id, parent: id, messages: [{ role: "user", content: demande }, { role: "assistant", content: reponse }] } };
  }

  /* Markdown → HTML : tout est échappé d'abord ; ni image, ni HTML de la réponse, liens http(s) seulement. */
  const esc = (s) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  function ligne(t) {
    const codes = [];
    return esc(t.replace(/`([^`]+)`/g, (_, c) => `\u0000${codes.push(c) - 1}\u0000`))
      .replace(/!?\[([^\]]*)\]\((https?:\/\/[^\s)]+)\)/g, '<a class="hb-lien" href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/(^|[\s(])[*_]([^*_\s][^*_]*)[*_](?=[\s.,;:!?)]|$)/g, "$1<em>$2</em>")
      .replace(/\u0000(\d+)\u0000/g, (_, n) => `<code class="hb-code">${esc(codes[n] ?? "")}</code>`);
  }
  // shortcut: listes sur un seul niveau et pas de citation imbriquée ; prendre une vraie bibliothèque si les réponses en souffrent.
  function rendu(md) {
    const l = md.replace(/\r/g, "").replace(/\u0000/g, "").split("\n"), o = [];
    const cellules = (s) => s.trim().replace(/^\||\|$/g, "").split("|").map((c) => ligne(c.trim()));
    for (let i = 0; i < l.length;) {
      let m;
      if ((m = l[i].match(/^\s*```/))) {
        const c = []; for (i++; i < l.length && !/^\s*```/.test(l[i]); i++) c.push(l[i]);
        i++; o.push(`<div class="hb-code"><pre tabindex="0">${esc(c.join("\n"))}</pre></div>`);
      } else if ((m = l[i].match(/^#{1,6}\s+(.*)/))) { o.push(`<h3>${ligne(m[1])}</h3>`); i++; }
      else if (/^\s*\|.*\|/.test(l[i]) && /^\s*\|?[\s:|-]+-[\s:|-]*$/.test(l[i + 1] || "")) {
        const t = cellules(l[i]).map((c) => `<th>${c}</th>`).join(""), r = [];
        for (i += 2; i < l.length && /^\s*\|/.test(l[i]); i++) r.push(`<tr>${cellules(l[i]).map((c) => `<td>${c}</td>`).join("")}</tr>`);
        o.push(`<div class="hb-tableau__cadre"><table class="hb-tableau"><thead><tr>${t}</tr></thead><tbody>${r.join("")}</tbody></table></div>`);
      } else if ((m = l[i].match(/^\s*([-*+]|\d+[.)])\s+/))) {
        const num = /\d/.test(m[1]), re = num ? /^\s*\d+[.)]\s+(.*)/ : /^\s*[-*+]\s+(.*)/, e = [];
        for (let x; i < l.length && (x = l[i].match(re)); i++) e.push(`<li>${ligne(x[1])}</li>`);
        o.push(num ? `<ol start="${parseInt(m[1], 10)}">${e.join("")}</ol>` : `<ul>${e.join("")}</ul>`);
      } else if (!l[i].trim() || /^\s*(-{3,}|\*{3,})\s*$/.test(l[i])) i++;
      else {
        const p = [ligne(l[i++].replace(/^>\s?/, ""))];
        while (i < l.length && l[i].trim() && !/^\s*(```|#{1,6}\s|\||[-*+]\s|\d+[.)]\s)/.test(l[i])) p.push(ligne(l[i++].replace(/^>\s?/, "")));
        o.push(`<p>${p.join("<br>")}</p>`);
      }
    }
    return o.join("");
  }

  // Texte à poser dans un document ou un courriel : ni marques, ni ligne de sources, ni numéros de citation.
  const enTexte = (md) => md.replace(/\n+Sources : \[[^\n]*$/, "").replace(/ ?\[\d+(?:\s*,\s*\d+)*\]/g, "").replace(/ ?\[§\d+\]/g, "").replace(/^\s*```.*\n?/gm, "")
    .replace(/^#{1,6}\s+/gm, "").replace(/\*\*(.+?)\*\*/g, "$1").replace(/`([^`\n]+)`/g, "$1").replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, "$1 ($2)")
    .replace(/^\|[ \t:|-]+\|\n?/gm, "").replace(/^\|(.*)\|[ \t]*$/gm, (_, l) => l.split("|").map((c) => c.trim()).join("\t")).trim();   // tableau : colonnes séparées par des tabulations

  window.Client = { connecter, demander, etape, garder, composer, rendu, enTexte, Erreur, CHAT, CONNEXION: `${ACCUEIL}/oauth2/sign_in?rd=${encodeURIComponent(`${ACCUEIL}/integrations/connecte.html`)}` };
})();
