/* Hibou agit (0.31.0), sur demande écrite de la personne et bascule « Agir » active.
   Document et feuille : le plan entier est montré, la personne décoche ce qu'elle ne veut pas, puis applique.
   Navigateur : une action à la fois ; accord par site, puis avant chaque clic qui peut envoyer, changer ou supprimer.
   HOTE.lire(), HOTE.completer?(gestes), HOTE.appliquer(etat, gestes), HOTE.defaire?(etat, gestes) pour Office ; HOTE.page pour le navigateur. */
(() => {
  const { agir } = HIBOU, creer = (nom, classe, texte) => { const e = document.createElement(nom); if (classe) e.className = classe; if (texte !== undefined) e.textContent = texte; return e; };
  const bouton = (texte, icone, classe = "") => {
    const b = creer("button", `hb-bouton hb-bouton--petit ${classe}`), i = creer("span", `hb-icone hb-icone--sm hb-icone--${icone}`);
    b.type = "button"; i.setAttribute("aria-hidden", "true"); b.append(i, texte); return b;
  };
  const demander = (genre, demande, texte, suite, signal, extra = {}) => Client.demander(
    Client.composer(demande, texte, agir[genre].consigne.replace(/\{(\w+)\}/g, (m, c) => extra[c] ?? m)), suite && { ...suite, parent: null, messages: [] }, () => {}, signal,
    { model: "hibou-agir", response_format: { type: "json_schema", json_schema: { name: genre, schema: agir[genre].schema } } });
  const RATE = "Hibou n'a pas trouvé comment faire. Précise ta demande, ou fais-la en plusieurs fois.";

  function carte(g, i) {
    const c = creer("label", "hb-case geste"), k = creer("input"), t = creer("span", "geste__corps");
    k.type = "checkbox"; k.checked = true; k.value = i; t.append(creer("strong", "", g.titre));
    if (g.avant) t.append(creer("del", "geste__texte", g.avant));
    if (g.apres) t.append(creer(g.avant ? "ins" : "span", "geste__texte", g.apres));
    c.append(k, t); return c;
  }

  async function document_(genre, demande, { contenu, etat, signal }) {
    etat("Hibou lit le document…");
    const lu = await HOTE.lire();
    if (!lu.texte.trim() && genre === "document") throw new Client.Erreur("autre", "Le document est vide. Écris d'abord un texte, puis demande à Hibou de le mettre en forme.");
    etat("Hibou prépare ses propositions…");
    const r = await demander(genre, demande, lu.texte, null, signal, { separateur: lu.separateur || "," });
    if (r.arrete) return r;
    const plan = Gestes.lire(r.texte), { gestes, ecartes } = genre === "document" ? Gestes.document(plan, lu.lignes) : Gestes.cellules(plan);
    if (!plan) throw new Client.Erreur("autre", RATE);
    if (HOTE.completer && gestes.length) await HOTE.completer(gestes);
    contenu.replaceChildren(creer("p", "", gestes.length ? plan.resume || "Voici ce que je propose." : plan.resume || "Je n'ai rien à changer."));
    if (lu.note) contenu.append(creer("p", "hb-note", lu.note));
    if (ecartes) contenu.append(creer("p", "hb-note", ecartes > 1 ? `${ecartes} propositions écartées : hors du document ou non permises.` : "Une proposition écartée : hors du document ou non permise."));
    if (!gestes.length) return r;
    const liste = creer("div", "gestes"), bas = creer("div", "actions"), oui = bouton("Appliquer", "valider", "hb-bouton--principal"), non = bouton("Ne rien changer", "fermer"), mot = creer("p", "hb-note");
    liste.append(...gestes.map(carte)); mot.setAttribute("role", "status"); bas.append(oui, non); contenu.append(liste, bas, mot);
    const choix = () => [...liste.querySelectorAll("input:checked")].map((k) => gestes[k.value]);
    liste.onchange = () => { oui.disabled = !choix().length; };
    const finir = (t) => { bas.remove(); liste.querySelectorAll("input").forEach((k) => { k.disabled = true; }); mot.textContent = t; };
    non.onclick = () => finir("Rien n'a été changé.");
    oui.onclick = async () => {
      oui.setAttribute("aria-busy", "true"); oui.disabled = non.disabled = true; mot.textContent = "";
      const faits = choix();
      try {
        await HOTE.appliquer(lu, faits);
        finir(HOTE.defaire ? "Appliqué." : "Appliqué. Ctrl+Z dans le document pour revenir en arrière.");
        if (HOTE.defaire) {
          const retour = bouton("Revenir en arrière", "historique"); mot.after(retour);
          retour.onclick = () => HOTE.defaire(lu, faits).then(() => { mot.textContent = "Remis comme avant."; retour.remove(); }, (e) => { mot.textContent = e.clair ? e.message : "Excel n'a pas pu remettre l'ancien contenu."; });
        }
      } catch (e) {
        mot.textContent = e.clair ? e.message : "Le logiciel a refusé une partie des changements. Regarde le document ; Ctrl+Z annule ce qui a été fait.";
        if (!e.clair) console.error(e);
        oui.disabled = non.disabled = false;
      }
      oui.removeAttribute("aria-busy");
    };
    return r;
  }

  /* Accord : rien ne se passe tant que la personne n'a pas choisi. faire() part du clic lui-même (le navigateur l'exige pour ses droits). */
  function accord(titre, textes, mot, faire, signal) {
    return new Promise((fini) => {
      const d = creer("dialog", "hb-confirmation"), h = creer("h2", "hb-confirmation__titre", titre), b = creer("div", "hb-confirmation__actions"), oui = creer("button", "hb-bouton hb-bouton--principal", mot), non = creer("button", "hb-bouton", "Refuser");
      oui.type = non.type = "button"; h.id = "accord-titre"; d.setAttribute("aria-labelledby", h.id);
      d.append(h, ...textes.filter(Boolean).map((t) => creer("p", "hb-confirmation__texte", t)), b); b.append(oui, non);
      const clore = (r) => { signal.removeEventListener("abort", refuser); d.remove(); fini(r); }, refuser = () => clore(false);
      signal.addEventListener("abort", refuser); d.oncancel = refuser; non.onclick = refuser;
      oui.onclick = () => { const p = faire ? faire() : true; Promise.resolve(p).then(clore, refuser); };
      document.body.append(d); d.showModal(); non.focus();
    });
  }

  // Sans clic sur l'icône ni site autorisé, le navigateur cache l'adresse de la page à l'extension.
  const ICONE = "Hibou ne voit pas la page ouverte. Clique sur son icône dans la barre d'outils, puis redemande.";
  async function navigateur(genre, demande, { contenu, etat, signal, bas }) {
    const P = HOTE.page, etapes = creer("ol", "etapes"), faites = []; let suite = null, r = {}, rates = 0;
    const noter = (t) => { faites.push(t); etapes.append(creer("li", "", t)); bas(); };
    const conclure = (t) => { contenu.append(creer("p", "", t)); return { ...r, texte: t, arrete: false }; };
    const site = async (origine, detail) => {
      if (P.interdit(origine)) throw new Client.Erreur("autre", "Hibou n'agit pas sur ses propres pages d'accueil et de chat.");
      return (await P.permis(origine)) || accord(`Agir sur ${new URL(origine).host}`, [detail, "Hibou pourra lire les pages de ce site, y suivre des liens et y remplir des champs. Il te demandera ton accord avant d'envoyer, de changer ou de supprimer quelque chose. Tu peux retirer le site à tout moment."],
        "Autoriser ce site", () => P.autoriser(origine), signal);
    };
    contenu.replaceChildren(etapes);
    await P.prendre();
    for (let i = 0; i < agir.page.etapes; i++) {
      etat("Hibou lit la page…");
      const ici = await P.adresse();
      let vu = { elements: [], texte: `Adresse : ${ici || `aucune page visible. Si la demande porte sur la page ouverte, termine par « bloque » avec cette explication : ${ICONE}`}` };
      if (Gestes.web(ici)) {
        if (!(await site(new URL(ici).origin))) return conclure("Arrêté : ce site n'est pas autorisé.");
        vu = await P.relever();
      }
      if (signal.aborted) return conclure("Arrêté.");
      etat("Hibou réfléchit…");
      r = await demander("page", demande, `Étapes déjà faites :\n${faites.map((t, n) => `${n + 1}. ${t}`).join("\n") || "aucune"}\n\n${vu.texte}`, suite, signal);
      suite = r.suite;
      if (r.arrete) return conclure("Arrêté.");
      const plan = Gestes.lire(r.texte), a = Gestes.page(plan, vu.elements);
      if (!a) { if (++rates > 2) return conclure(ici ? RATE : ICONE); faites.push("(action impossible, écartée : choisis un numéro et une action de la liste)"); continue; }
      if (a.type === "fini" || a.type === "bloque") return conclure(a.texte);
      if (a.type === "ouvrir") {
        const u = new URL(a.url);
        if (!(await site(u.origin, `Page à ouvrir : ${a.url}`))) return conclure("Arrêté : ce site n'est pas autorisé.");
        if (!Gestes.connue(a.url, demande, vu.elements) && !(await accord("Ouvrir cette adresse", [a.url, "Ni toi ni la page n'avez donné cette adresse. Elle peut transmettre des informations au site."], "Ouvrir", null, signal))) return conclure("Arrêté : adresse refusée.");
        etat("Hibou ouvre la page…"); noter(`Ouvrir ${a.url}`); await P.ouvrir(a.url);
      } else {
        const nom = Gestes.court(a.e.nom || "sans nom", 80);
        if (a.type === "cliquer") {
          const u = a.e.genre === "lien" ? new URL(a.e.href) : null;
          if (u && !(await site(u.origin, `Lien à suivre : ${a.e.href}`))) return conclure("Arrêté : ce site n'est pas autorisé.");
          if (Gestes.sensible(a.e) && !(await accord(`Cliquer sur « ${nom} »`, [`Sur ${new URL(ici).host}.`, u && a.e.href, a.e.contenu && `Ce qui est rempli :\n${a.e.contenu}`], "Cliquer", null, signal))) return conclure("Arrêté : tu as refusé ce clic.");
        }
        if (signal.aborted) return conclure("Arrêté.");
        etat("Hibou agit dans la page…");
        const quoi = { cliquer: `Cliquer sur « ${nom} »`, remplir: `Remplir « ${nom} » : ${Gestes.court(a.texte || "", 120)}`, choisir: `Choisir « ${a.choix} » dans « ${nom} »` }[a.type];
        // La page a pu changer pendant l'accord : l'élément doit être resté le même, sinon rien n'est fait et Hibou relit.
        noter((await P.agir(a, ici)) ? quoi : `${quoi} : non fait, la page a changé`);
      }
      await P.attendre(signal);
      if (signal.aborted) return conclure("Arrêté.");
    }
    return conclure(`Arrêté après ${agir.page.etapes} étapes. Regarde où en est la page, puis demande la suite.`);
  }

  window.Agir = agir && { mener: (demande, ui) => (HOTE.agir === "page" ? navigateur : document_)(HOTE.agir, demande, ui) };
})();
