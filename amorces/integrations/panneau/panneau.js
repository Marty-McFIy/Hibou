/* Panneau « Demander à Hibou ». hote.js fournit window.HOTE :
   { type et vide (connus après pret()), pret(): Promise, suivre(f), ouvrir(url): Promise<fermer(), avec fermer.ferme>, inserer?(texte), remplacer?(texte),
     agir? et ce que demande agir.js,
     tout?() : { texte, note } du document entier, reperes : comment Hibou y cite un passage, aller?(repère) }
   f reçoit { texte, origine, page?, note? } à chaque nouvelle sélection, ou pour la page entière (page).
   Une action ouvre une nouvelle conversation ; une question écrite continue celle qui est à l'écran. */
(() => {
  const $ = (id) => document.getElementById(id), logo = document.querySelector(".hb-logo");
  const montrer = (id, oui) => { $(id).hidden = !oui; };
  let selection = { texte: "" }, suite = null, dernier = "", envoye = "", arret = null, suivante;

  function erreur(t) { montrer("erreur", !!t); $("erreur-texte").textContent = t || ""; if (t) logo.dataset.etat = "erreur"; }

  function choisir(s) {
    if (arret) { suivante = s; return; }   // une réponse en cours garde sa sélection
    selection = s && s.texte.trim() ? s : { texte: "" };
    const t = selection.texte;
    montrer("extrait", !!t); montrer("vide", !t && !$("fil").firstChild);
    $("vide").textContent = (s && s.note) || HOTE.vide;
    document.querySelectorAll("#actions [data-remplace]").forEach((b) => { b.hidden = !!selection.page; });   // une page ne se reformule pas
    $("extrait-texte").textContent = t.trim().slice(0, 600);
    $("origine").textContent = selection.origine || "Sélection";
    montrer("coupe", t.length > HIBOU.limite);
    $("coupe").textContent = `Texte très long : Hibou lira les ${HIBOU.limite.toLocaleString("fr-FR")} premiers caractères.`;
  }

  function occuper(oui) {
    document.querySelectorAll("#actions button, #oublier, #neuve, #agir").forEach((b) => { b.disabled = oui; });
    const b = $("envoyer"); b.type = oui ? "button" : "submit"; b.disabled = !oui && !$("saisie").value.trim();
    b.setAttribute("aria-label", oui ? "Arrêter" : "Envoyer");
    b.firstElementChild.className = `hb-icone hb-icone--${oui ? "arreter" : "envoyer"}`;
  }

  function neuve() { suite = null; dernier = ""; envoye = ""; erreur(""); $("fil").replaceChildren(); montrer("neuve", false); choisir(selection); }

  // L'échange précédent, donné à Hibou quand il agit : « applique ce que tu viens de proposer ».
  const retenir = (demande, texte) => { dernier = texte ? `Dernier échange avec la personne. Demande : ${demande}\nRéponse de Hibou : ${texte.slice(0, 6000)}\n\n` : ""; };
  const agit = () => $("agir").checked && !$("mode").hidden;
  async function poser(libelle, demande, action) {
    if (arret) return;
    const agir = !action && agit();   // une action du haut (résumer, corriger…) reste une question
    if (action) neuve();
    const depuis = selection, joint = !agir && (action || depuis.texte !== envoye) ? depuis.texte : "";   // un texte déjà donné n'est pas renvoyé
    const tour = $("tour").content.firstElementChild.cloneNode(true), q = (c) => tour.querySelector(c), contenu = q(".hb-reponse");
    const bas = () => { const z = document.querySelector("main"); if (z.scrollHeight - z.scrollTop - z.clientHeight < 160) z.scrollTop = z.scrollHeight; };
    arret = new AbortController(); erreur(""); occuper(true); montrer("vide", false); montrer("neuve", true);
    q(".question").textContent = libelle; $("fil").append(tour); tour.scrollIntoView({ block: "nearest" }); logo.dataset.etat = "reflexion";
    const voulu = consignes(demande);
    try {
      if (agir) {
        const r = await Agir.mener(voulu, { contenu, etat: (t) => { q(".etat").textContent = t; }, signal: arret.signal, bas, avant: dernier, prudent: () => $("prudent").checked });
        if (r.suite) suite = r.suite;
        retenir(demande, r.resume || r.texte);
        if (r.lien) { q(".chat").href = r.lien; q(".suites").hidden = false; q(".copier").hidden = true; }
        if (!contenu.textContent) contenu.textContent = "Arrêté.";
        $("annonce").textContent = r.arrete ? "Arrêté." : "Hibou a fini."; logo.dataset.etat = "veille";
        return;
      }
      let entier = null;
      if (HOTE.tout && !joint && !depuis.texte) {   // rien de sélectionné : la question porte sur le document entier, relu à chaque fois et envoyé seulement s'il a changé
        q(".etat").textContent = "Hibou lit le document…"; const lu = await HOTE.tout();
        if (!lu.vide && lu.texte !== envoye) entier = lu;
        q(".etat").textContent = "Hibou réfléchit…";
      }
      const reperes = HOTE.tout && !depuis.texte ? `\n\nQuand tu t'appuies sur un passage du document, indique où entre crochets : ${HOTE.reperes}.` : "";
      const r = await Client.demander(Client.composer(voulu + reperes, entier ? entier.texte : joint), suite, (t) => {
        if (!t) return;
        contenu.innerHTML = Client.rendu(t); q(".etat").textContent = "Hibou écrit…"; logo.dataset.etat = "ecriture"; bas();
      }, arret.signal);
      suite = r.suite; if (joint) envoye = joint; if (entier) envoye = entier.texte;
      retenir(demande, r.texte);
      contenu.innerHTML = Client.rendu(r.texte); if (HOTE.aller) citer(contenu); if (entier && entier.note) contenu.append(Object.assign(document.createElement("p"), { className: "hb-note", textContent: entier.note })); q(".chat").href = r.lien;
      q(".suites").hidden = false; q(".copier").hidden = !r.texte;
      q(".inserer").hidden = !r.texte || !HOTE.inserer; q(".remplacer").hidden = !r.texte || !(action && action.remplace) || !HOTE.remplacer;
      const texte = Client.enTexte(r.texte), faire = (quoi, mot) => async (ev) => {
        const b = ev.currentTarget; erreur("");
        try { await HOTE[quoi](texte, depuis); fait(b, mot); } catch (e) { erreur(e.message); }
      };
      q(".inserer").onclick = faire("inserer", "Inséré"); q(".remplacer").onclick = faire("remplacer", "Remplacé");
      q(".copier").onclick = (ev) => copier(ev.currentTarget, texte);
      if (!r.texte) contenu.textContent = r.arrete ? "Réponse arrêtée." : "Hibou n'a rien répondu. Reformule ta demande.";
      $("annonce").textContent = r.arrete ? "Réponse arrêtée." : "Réponse prête."; logo.dataset.etat = "veille";
    } catch (e) {
      if (!contenu.textContent) tour.remove();
      if (!action && !$("saisie").value) $("saisie").value = demande;   // la question n'est pas perdue
      if (e.name === "AbortError") logo.dataset.etat = "veille"; else if (e.genre === "connexion") porte(e); else erreur(e.genre || e.clair ? e.message : "Le panneau a rencontré une erreur. Ferme-le, puis rouvre-le.");
      if (!e.genre && !e.clair && e.name !== "AbortError") console.error(e);
    } finally {
      q(".attente").remove(); arret = null; occuper(false); bas(); if (agir) sites();
      if (suivante !== undefined) { choisir(suivante); suivante = undefined; }
    }
  }

  // Repères cités ([§12], [B12], [D3]) : un clic mène au passage.
  function citer(contenu) {
    const M = { word: /\[(§\d+)\]/g, excel: /\[((?:[^[\]!]+!)?\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?)\]/g, powerpoint: /\[(D\d+)\]/g }[HOTE.type], w = document.createTreeWalker(contenu, NodeFilter.SHOW_TEXT), l = [];
    while (w.nextNode()) if (!w.currentNode.parentElement.closest("pre, code")) l.push(w.currentNode);
    for (const t of l) t.replaceWith(...t.data.split(M).map((x, i) => {
      if (!(i % 2)) return x;
      const b = document.createElement("button"); b.type = "button"; b.className = "hb-lien repere"; b.textContent = x; b.setAttribute("aria-label", `Aller à ${x}`);
      b.onclick = () => HOTE.aller(x).catch(() => erreur("Ce passage n'est plus là. Redemande à Hibou.")); return b;
    }));
  }
  // Consignes de la personne pour ce logiciel : écrites une fois, jointes à chaque demande.
  const PERSO = "consignes";
  const consignes = (demande) => { const t = (localStorage[PERSO + HOTE.type] || "").trim(); return t ? `${demande}\n\nConsignes habituelles de la personne, à suivre quand elles s'appliquent : ${t}` : demande; };

  /* Porte d'entrée : pas connecté, chat jamais ouvert, ou Hibou muet. */
  function porte(e) {
    const lien = { connexion: Client.CONNEXION, chat: `${Client.CHAT}/` }[e.genre], b = $("porte-bouton");
    montrer("porte", true); montrer("travail", false); montrer("invite", false); logo.dataset.etat = e.genre === "reseau" ? "endormi" : "veille";
    $("porte-titre").textContent = { connexion: "Connexion", chat: "Une première fois dans le chat", reseau: "Hibou ne répond pas" }[e.genre] || "Accès impossible";
    $("porte-texte").textContent = e.message;
    b.textContent = { connexion: "Se connecter", chat: "Ouvrir le chat" }[e.genre] || "Réessayer";
    b.onclick = async () => {
      if (!lien) return entrer();
      b.setAttribute("aria-busy", "true");
      try {
        const fermer = await HOTE.ouvrir(lien);
        for (let i = 0; i < 150; i++) {   // cinq minutes pour se connecter
          await new Promise((r) => setTimeout(r, 2000));
          if (fermer.ferme) break;   // fenêtre refermée par la personne
          if (await Client.connecter().then(() => true, () => false)) { fermer(); break; }
        }
      } catch { /* fenêtre refusée ou fermée : l'écran de connexion reste */ }
      b.removeAttribute("aria-busy"); entrer();
    };
  }

  async function entrer() {
    try { await Client.connecter(); } catch (e) { return porte(e); }
    montrer("porte", false); montrer("travail", true); montrer("invite", true); logo.dataset.etat = "veille";
  }

  function fait(b, mot) { const t = b.lastChild, avant = t.data; if (b.dataset.fait) return; b.dataset.fait = 1; t.data = mot; $("annonce").textContent = mot; setTimeout(() => { t.data = avant; delete b.dataset.fait; }, 2000); }
  async function copier(b, t) {
    try { await navigator.clipboard.writeText(t); } catch {   // panneau d'Office : presse-papiers moderne parfois refusé
      const z = document.createElement("textarea"); z.value = t; document.body.append(z); z.select(); document.execCommand("copy"); z.remove();
    }
    fait(b, "Copié");
  }
  $("neuve").onclick = () => { neuve(); $("saisie").focus(); };
  $("oublier").onclick = () => { choisir(null); $("saisie").focus(); };
  // Bascule « Agir » : coupée à chaque ouverture du panneau.
  async function sites() {
    const l = HOTE.page && agit() ? await HOTE.page.autorises() : [];
    montrer("sites", !!HOTE.page && agit()); $("sites-titre").hidden = !l.length;
    $("sites-liste").replaceChildren(...l.map((o) => {
      const li = document.createElement("li"), b = document.createElement("button"), h = new URL(o).host;
      b.type = "button"; b.className = "hb-bouton hb-bouton--discret hb-bouton--petit"; b.textContent = "Retirer"; b.setAttribute("aria-label", `Retirer ${h}`);
      b.onclick = async () => { await HOTE.page.retirer(o); sites(); };
      li.append(h, b); return li;
    }));
  }
  $("consignes").oninput = () => { localStorage[PERSO + HOTE.type] = $("consignes").value; };
  $("prudent").checked = localStorage.prudent === "1"; $("prudent").onchange = () => { localStorage.prudent = $("prudent").checked ? "1" : ""; };
  $("agir").onchange = () => { $("saisie").placeholder = agit() ? HOTE.exemple : "Demande à Hibou…"; $("saisie").focus(); sites(); };
  $("saisie").oninput = () => { if (!arret) $("envoyer").disabled = !$("saisie").value.trim(); };
  $("saisie").onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!arret) $("invite").requestSubmit(); } };
  $("envoyer").onclick = () => { if (arret) arret.abort(); };
  $("invite").onsubmit = (e) => { e.preventDefault(); const q = $("saisie").value.trim(); if (!q || arret) return; $("saisie").value = ""; poser(q, q); };

  HOTE.pret().then(() => {
    for (const a of HIBOU.actions.filter((x) => x.ou.includes(HOTE.type))) {
      const b = document.createElement("button"), i = document.createElement("span");
      b.type = "button"; b.className = "hb-bouton hb-bouton--petit"; i.className = `hb-icone hb-icone--sm hb-icone--${a.icone}`; i.setAttribute("aria-hidden", "true");
      b.append(i, a.libelle); b.onclick = () => poser(a.libelle, a.demande, a); if (a.remplace) b.dataset.remplace = 1; $("actions").append(b);
    }
    $("vide").textContent = [HOTE.vide, HOTE.agir && HIBOU.sans_agir].filter(Boolean).join(" "); montrer("mode", !!(HOTE.agir && HIBOU.agir));
    $("consignes").value = localStorage[PERSO + HOTE.type] || "";
    HOTE.suivre(choisir);
    return entrer();
  });
})();
