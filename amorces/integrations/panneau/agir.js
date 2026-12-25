/* Hibou agit (0.31.0), sur demande écrite de la personne et bascule « Agir » active.
   Document et feuille : le plan entier est montré, la personne décoche ce qu'elle ne veut pas, puis applique.
   Navigateur : une action à la fois, puis une nouvelle capture ; accord par site, puis avant chaque geste qui peut envoyer, changer ou supprimer.
   HOTE.lire(), HOTE.completer?(gestes), HOTE.appliquer(etat, gestes, { suivi }), HOTE.defaire?(etat), HOTE.suivi (modifications suivies) pour Office ; HOTE.page pour le navigateur. */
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

  async function document_(genre, demande, { contenu, etat, signal, avant }) {
    etat("Hibou lit le document…");
    const lu = await HOTE.lire();
    if (lu.vide) throw new Client.Erreur("autre", "Le document est vide. Écris d'abord un texte, puis demande à Hibou de le mettre en forme.");
    etat("Hibou prépare ses propositions…");
    const r = await demander(genre, demande, avant + lu.texte, null, signal, { separateur: lu.separateur, ailleurs: lu.ailleurs });
    if (r.arrete) return r;
    const plan = Gestes.lire(r.texte), { gestes, ecartes } = genre === "document" ? Gestes.document(plan, lu.lignes, lu) : genre === "diapos" ? Gestes.diapos(plan, lu.diapos) : Gestes.cellules(plan, lu);
    if (!plan) throw new Client.Erreur("autre", RATE);
    if (HOTE.completer && gestes.length) await HOTE.completer(gestes);
    contenu.replaceChildren(creer("p", "", gestes.length ? plan.resume || "Voici ce que je propose." : plan.resume || "Je n'ai rien à changer."));
    if (lu.note) contenu.append(creer("p", "hb-note", lu.note));
    if (ecartes) contenu.append(creer("p", "hb-note", ecartes > 1 ? `${ecartes} propositions écartées : hors du document ou non permises.` : "Une proposition écartée : hors du document ou non permise."));
    r.resume = [plan.resume, ...gestes.map((g) => `${g.titre} : ${g.apres || ""}`)].join("\n");
    if (!gestes.length) return r;
    const liste = creer("div", "gestes"), bas = creer("div", "actions"), oui = bouton("Appliquer", "valider", "hb-bouton--principal"), non = bouton("Ne rien changer", "fermer"), mot = creer("p", "hb-note");
    liste.append(...gestes.map(carte)); mot.setAttribute("role", "status"); bas.append(oui, non); contenu.append(liste);
    const suivi = creer("input");
    if (HOTE.suivi) {   // comme si la personne écrivait avec le suivi des modifications : chaque changement s'accepte ou se refuse dans Word
      const c = creer("label", "hb-case"); suivi.type = "checkbox"; suivi.checked = localStorage.suivi === "1"; suivi.onchange = () => { localStorage.suivi = suivi.checked ? "1" : ""; };
      c.append(suivi, creer("span", "", "Garder les changements visibles (suivi des modifications)")); contenu.append(c);
    }
    contenu.append(bas, mot);
    const choix = () => [...liste.querySelectorAll("input:checked")].map((k) => gestes[k.value]);
    liste.onchange = () => { oui.disabled = !choix().length; };
    const finir = (t) => { bas.remove(); liste.querySelectorAll("input").forEach((k) => { k.disabled = true; }); mot.textContent = t; };
    non.onclick = () => finir("Rien n'a été changé.");
    oui.onclick = async () => {
      oui.setAttribute("aria-busy", "true"); oui.disabled = non.disabled = true; mot.textContent = "";
      const faits = choix();
      try {
        await HOTE.appliquer(lu, faits, { suivi: suivi.checked });
        finir(HOTE.defaire ? "Appliqué." : "Appliqué. Ctrl+Z dans le document pour revenir en arrière.");
        if (HOTE.defaire) {
          const retour = bouton("Revenir en arrière", "historique"); mot.after(retour);
          retour.onclick = () => HOTE.defaire(lu).then(() => { mot.textContent = "Remis comme avant."; retour.remove(); }, (e) => { mot.textContent = e.clair ? e.message : "Excel n'a pas pu remettre l'ancien contenu."; });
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

  /* Accord : rien ne se passe tant que la personne n'a pas choisi. faire() part du clic lui-même (le navigateur l'exige pour ses droits).
     toujours : troisième choix, « ne plus demander » jusqu'à la fin de la demande ; rend alors "toujours". */
  function accord(titre, textes, mot, faire, signal, toujours) {
    return new Promise((fini) => {
      const d = creer("dialog", "hb-confirmation"), h = creer("h2", "hb-confirmation__titre", titre), b = creer("div", "hb-confirmation__actions"), oui = creer("button", "hb-bouton hb-bouton--principal", mot), non = creer("button", "hb-bouton", "Refuser");
      oui.type = non.type = "button"; h.id = "accord-titre"; d.setAttribute("aria-labelledby", h.id);
      d.append(h, ...textes.filter(Boolean).map((t) => creer("p", "hb-confirmation__texte", t)), b); b.append(oui, non);
      const clore = (r) => { signal.removeEventListener("abort", refuser); d.remove(); fini(r); }, refuser = () => clore(false);
      signal.addEventListener("abort", refuser); d.oncancel = refuser; non.onclick = refuser;
      oui.onclick = () => { const p = faire ? faire() : true; Promise.resolve(p).then(clore, refuser); };
      if (toujours) { const t = creer("button", "hb-bouton hb-bouton--discret", toujours); t.type = "button"; t.onclick = () => clore("toujours"); b.append(t); }
      document.body.append(d); d.showModal(); non.focus();
    });
  }

  // Sans clic sur l'icône ni site autorisé, le navigateur cache l'adresse de la page à l'extension.
  const ICONE = "Hibou ne voit pas la page ouverte. Clique sur son icône dans la barre d'outils, puis redemande.";
  const { vue, schema } = (agir || {}).page || {};
  /* Schéma de l'étape : seulement les numéros qui existent, et les actions possibles ici. Sans cela, un modèle invente un numéro pour ce qu'il ne voit que dans l'image.
     Sans image, pas de geste à la souris. */
  function forme(elements, image, onglets) {
    const par = (...genres) => elements.filter((e) => genres.includes(e.genre)).map((e) => e.n), nums = { cliquer: par("lien", "bouton", "case"), remplir: par("champ"), choisir: par("liste") };
    const anyOf = schema.properties.action.anyOf.flatMap((x) => {
      const t = x.properties.type.const;
      if ((!image && vue.actions.includes(t)) || (t === "onglet" && !onglets) || (nums[t] && !nums[t].length)) return [];
      return [nums[t] ? { ...x, properties: { ...x.properties, n: { enum: nums[t] } } } : x];
    });
    return { ...schema, properties: { ...schema.properties, action: { anyOf } } };
  }
  const dire = (a, nom) => ({ cliquer: () => `Cliquer sur « ${nom} »`, remplir: () => `Remplir « ${nom} » : ${Gestes.court(a.texte, 120)}`, choisir: () => `Choisir « ${a.choix} » dans « ${nom} »`,
    souris: () => `${{ clic: "Cliquer", double: "Double-cliquer", droit: "Clic droit", survol: "Passer la souris" }[a.geste]} sur « ${nom} »`, glisser: () => `Glisser « ${nom} »`, taper: () => `Écrire dans « ${nom} » : ${Gestes.court(a.texte, 120)}`,
    touche: () => `Appuyer sur ${a.touche}`, defiler: () => `Défiler vers ${{ haut: "le haut", bas: "le bas", gauche: "la gauche", droite: "la droite" }[a.sens]}`, zoom: () => "Regarder de plus près", onglet: () => `Passer à l'onglet ${a.n}`, retour: () => "Page précédente", attendre: () => "Attendre la page" }[a.type])();

  async function navigateur(genre, demande, ui) {
    const { contenu, etat, bas, avant, prudent } = ui, P = HOTE.page, etapes = creer("ol", "etapes"), capture = creer("img", "capture"), faites = [], arret = new AbortController(), { signal } = arret;
    const couper = () => arret.abort(); ui.signal.addEventListener("abort", couper);
    let rates = 0, zone = null, ordinaires = new Set();
    capture.alt = "Ce que Hibou voit de la page"; capture.hidden = true;
    const noter = (t, constat) => { faites.push(constat ? `${t} (${Gestes.court(constat, 300)})` : t); etapes.append(creer("li", "", t)); bas(); };
    const site = async (origine, detail) => {
      if (P.interdit(origine)) throw new Client.Erreur("autre", "Hibou n'agit pas sur ses propres pages d'accueil et de chat.");
      if (await P.permis(origine)) return true;
      const tout = await P.demandeTout();
      return accord(`Agir sur ${new URL(origine).host}`, [detail, "Hibou pourra lire et regarder les pages de ce site, y cliquer, y défiler et y remplir des champs. Il te demandera ton accord avant d'envoyer, de changer ou de supprimer quelque chose. Tu peux retirer le site à tout moment.",
        tout && "Firefox va demander l'accès à tous les sites : c'est sa condition pour que Hibou voie la page. Hibou reste limité aux sites que tu autorises ici."], "Autoriser ce site", () => P.autoriser(origine, tout), signal);
    };
    async function suivre() {
      for (let i = 0; i < agir.page.etapes; i++) {
        etat("Hibou regarde la page…");
        const ici = await P.adresse();
        let vu = { elements: [], texte: `Adresse : ${ici || `aucune page visible. Si la demande porte sur la page ouverte, termine par « bloque » avec cette explication : ${ICONE}`}` }, images = [];
        if (Gestes.web(ici)) {
          if (!(await site(new URL(ici).origin))) return "Arrêté : ce site n'est pas autorisé.";
          vu = await P.relever(); images = await P.voir(vu, ici, zone); zone = null;
          if (images.length) { capture.src = images[images.length - 1]; capture.hidden = false; bas(); }
        }
        if (signal.aborted) return "Arrêté.";
        etat("Hibou réfléchit…");
        const extra = Object.fromEntries(["vue", "gestes", "ecran"].map((c) => [c, images.length ? vue[c] : ""]));
        const onglets = await P.onglets(), texte = `${avant}Étapes déjà faites :\n${faites.map((t, n) => `${n + 1}. ${t}`).join("\n") || "aucune"}\n\n${onglets}${vu.texte}`;
        const plan = Gestes.lire(await Client.etape(Client.composer(demande, texte, agir.page.consigne.replace(/\{(\w+)\}/g, (m, c) => extra[c] ?? m)), images, signal,
          { model: "hibou-agir", response_format: { type: "json_schema", json_schema: { name: genre, schema: forme(vu.elements, images.length > 0, !!onglets) } } }));
        if (signal.aborted) return "Arrêté.";
        const a = Gestes.page(plan, vu.elements), ecarter = (t) => { faites.push(`(action impossible, écartée : ${t})`); return ++rates > 3; };
        if (!a || (vue.actions.includes(a.type) && !images.length)) { if (ecarter("choisis un numéro et une action de la liste")) return ici ? RATE : ICONE; continue; }
        if (a.type === "fini" || a.type === "bloque") return a.texte;
        if (a.type === "ouvrir") {
          const u = new URL(a.url);
          if (!(await site(u.origin, `Page à ouvrir : ${a.url}`))) return "Arrêté : ce site n'est pas autorisé.";
          if (!Gestes.connue(a.url, demande, vu.elements) && !(await accord("Ouvrir cette adresse", [a.url, "Ni toi ni la page n'avez donné cette adresse. Elle peut transmettre des informations au site."], "Ouvrir", null, signal))) return "Arrêté : adresse refusée.";
          etat("Hibou ouvre la page…"); noter(`Ouvrir ${a.url}`, plan.constat); await P.ouvrir(a.url, a.nouveau);
        } else {
          if (a.type === "souris" || a.type === "glisser") a.e = await P.viser(a);
          if (a.type === "taper" || a.type === "touche") a.e = await P.actif();
          const nom = Gestes.court((a.e && a.e.nom) || (a.e && a.e.genre === "aucun" ? "la page" : "élément sans nom"), 80), quoi = dire(a, nom), u = /^(cliquer|souris)$/.test(a.type) && /^(clic|double|undefined)$/.test(a.geste) && a.e && a.e.genre === "lien" ? Gestes.web(a.e.href) : null;
          let faut = Gestes.accord(a);
          if (faut === null || (a.e && a.e.genre === "lien" && !Gestes.web(a.e.href))) { if (ecarter(`${quoi} ; réservé à la personne`)) return RATE; continue; }
          if (u && !(await site(u.origin, `Lien à suivre : ${u.href}`))) return "Arrêté : ce site n'est pas autorisé.";
          if (prudent() && !/^(zoom|defiler|attendre|onglet)$/.test(a.type)) faut = 2;
          const la = Gestes.web(ici) ? new URL(ici).host : "";
          if (faut === 2 || (faut === 1 && !ordinaires.has(la))) {
            const r = await accord(quoi, [`Sur ${la}.`, u && u.href, /^(taper|remplir)$/.test(a.type) && a.texte, a.e && a.e.contenu && `Ce qui est rempli :\n${a.e.contenu}`], { taper: "Écrire", remplir: "Remplir", choisir: "Choisir", touche: "Appuyer", glisser: "Glisser", retour: "Revenir" }[a.type] || "Cliquer", null, signal, faut === 1 && "Ne plus demander pour les clics ordinaires de ce site, cette fois-ci");
            if (!r) return "Arrêté : tu as refusé ce geste.";
            if (r === "toujours") ordinaires.add(la);
          }
          if (signal.aborted) return "Arrêté.";
          etat("Hibou agit dans la page…");
          if (a.type === "zoom") zone = [a.x, a.y, a.x2, a.y2];
          // La page a pu changer pendant l'accord : l'élément doit être resté le même, sinon rien n'est fait et Hibou regarde de nouveau.
          const fait = a.type === "zoom" || a.type === "attendre" ? true : a.type === "onglet" ? await P.changer(a.n) : a.type === "retour" ? await P.retour() : await P.agir(a, ici);
          noter(fait ? quoi : `${quoi} : ${a.type === "defiler" ? "rien de plus à voir" : "non fait, la page a changé"}`, plan.constat);
          if (a.type === "attendre") await new Promise((r) => setTimeout(r, 2000));
        }
        rates = 0;
        await P.attendre(signal);
        if (signal.aborted) return "Arrêté.";
      }
      return `Arrêté après ${agir.page.etapes} étapes. Regarde où en est la page, puis demande la suite.`;
    }
    contenu.replaceChildren(etapes, capture);
    await P.prendre(couper);
    let t;
    try { t = await suivre(); } catch (e) { if (e.name !== "AbortError") throw e; t = "Arrêté."; } finally { ui.signal.removeEventListener("abort", couper); await P.finir(); }
    contenu.append(creer("p", "", t));
    const vus = [...etapes.children].map((l, n) => `${n + 1}. ${l.textContent}`).join("\n");
    return { texte: t, arrete: false, ...(await Client.garder(demande, vus ? `${t}\n\nÉtapes :\n${vus}` : t).catch(() => ({}))) };
  }

  window.Agir = agir && { mener: (demande, ui) => (HOTE.agir === "page" ? navigateur : document_)(HOTE.agir, demande, ui) };
})();
