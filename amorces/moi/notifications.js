/* Hibou : notifications personnelles (#38) et première visite (#37), sur l'accueil et dans l'espace de travail (1.0.0).
   Tout passe par /moi/etat, avec la session de la personne. Textes posés par textContent : aucun titre n'est lu comme du HTML. */
(() => {
  const place = document.getElementById("notifications");
  if (!place || location.protocol !== "https:") return;   // en HTTP (certificat pas encore installé) : rien
  const portail = place.dataset.page === "portail";
  const el = (nom, attributs = {}, ...enfants) => {
    const e = document.createElement(nom);
    for (const [k, v] of Object.entries(attributs)) k in e && k !== "list" ? e[k] = v : e.setAttribute(k, v);
    e.append(...enfants.filter(x => x !== null)); return e;
  };
  const icone = (n) => el("span", {className: "hb-icone hb-icone--" + n, "aria-hidden": "true"});
  const fermer = (d) => el("button", {type: "button", className: "hb-bouton hb-bouton--discret hb-bouton--rond", "aria-label": "Fermer", onclick: () => d.close()}, icone("fermer"));
  const local = {   // réglage propre à ce navigateur ; stockage refusé : la fonction reste éteinte
    lire: (k) => { try { return localStorage.getItem(k); } catch { return null; } },
    ecrire: (k, v) => { try { localStorage.setItem(k, v); } catch { /* rien */ } },
  };
  // /oauth2/auth d'abord : renouvelle la session au besoin et rend le nouveau témoin au navigateur (N530), ce que /moi/etat ne fait pas.
  const appel = (corps) => fetch("/oauth2/auth", {credentials: "same-origin"}).then(() => fetch("/moi/etat", {credentials: "same-origin", cache: "no-store",
      ...(corps && {method: "PUT", headers: {"Content-Type": "application/json"}, body: JSON.stringify(corps)})}))
    .then(async r => r.ok ? r.json() : Promise.reject(Object.assign(new Error((await r.json().catch(() => ({}))).erreur || "La forge ne répond pas."), {code: r.status})));
  const fr = (t) => t.replace(/« /g, "«\u00a0").replace(/ ([»:;?])/g, "\u00a0$1");   // espaces insécables
  const quand = (t) => new Date(t * 1000).toLocaleString("fr-FR", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});

  let etat = null;
  const compte = el("span", {className: "hb-compte"});
  const bouton = el("button", {type: "button", className: "hb-bouton hb-bouton--discret", onclick: ouvrir}, "Notifications", compte);
  const panneau = el("dialog", {className: "hb-panneau", id: "notifications-panneau", "aria-labelledby": "notifications-titre"});
  const visite = el("dialog", {className: "hb-confirmation", "aria-labelledby": "visite-titre"});
  for (const d of [panneau, visite]) d.addEventListener("click", (e) => { if (e.target === d && d === panneau) d.close(); });
  document.body.append(panneau, visite);

  // ── Réglages : trois sujets, puis où les recevoir ──
  function reglages(suite) {
    const erreur = el("p", {className: "hb-vide hb-vide--erreur", hidden: true, role: "alert"});
    const bascule = (texte, coche, changer, inactif = false) => {
      const c = el("input", {type: "checkbox", checked: coche, disabled: inactif});
      c.onchange = async () => {
        c.disabled = true; erreur.hidden = true;
        try { c.checked = await changer(c.checked); suite?.(); }
        catch (x) { c.checked = !c.checked; erreur.textContent = x.message; erreur.hidden = false; }
        c.disabled = false; c.focus();
      };
      return el("label", {className: "hb-bascule"}, c, el("span", {className: "hb-bascule__rail"}), texte);
    };
    const serveur = (cle, texte, inactif) => bascule(texte, etat.reglages[cle], async (v) => {
      etat = await appel({reglages: {[cle]: v}}); afficher(); return etat.reglages[cle];
    }, inactif);
    const lignes = [
      serveur("pr", "Une pull request attend ma relecture"),
      ...(etat.liens.code ? [serveur("agent", "L’agent a répondu à mon ticket")] : []),
      ...(etat.liens.docs ? [serveur("page", "Une page dont je suis responsable est à revoir")] : []),
      ...(etat.relais && etat.courriel ? [serveur("courriel", "Aussi par courriel, à " + etat.courriel)] : []),
    ];
    if (portail && "Notification" in window) lignes.push(bascule("Aussi sur cet écran, quand cet espace est ouvert", ecran(), async (v) => {
      if (v && await Notification.requestPermission() !== "granted") throw new Error("Le navigateur refuse les notifications de ce site. Autorise-les dans ses réglages, puis recommence.");
      local.ecrire("hibou-notifications", v ? "oui" : "non"); return v;
    }));
    return [...lignes, erreur];
  }
  const ecran = () => "Notification" in window && Notification.permission === "granted" && local.lire("hibou-notifications") === "oui";

  // ── Panneau ──
  function remplir() {
    const liste = etat.avis.length
      ? el("ul", {className: "hb-liste"}, ...etat.avis.map(a => el("li", {}, el("a", {className: "hb-liste__ligne hb-liste__ligne--lien", href: a.lien, target: "_blank", rel: "noopener"},
          el("span", {className: "hb-liste__corps"}, el("span", {className: "hb-liste__titre"}, a.titre), el("span", {className: "hb-liste__detail"}, (a.lu ? "" : "Nouveau · ") + a.detail + " · " + quand(a.quand)))))))
      : el("p", {className: "hb-vide"}, Object.entries(etat.reglages).some(([k, v]) => v && k !== "courriel") ? "Rien de nouveau pour toi." : "Tout est éteint. Choisis ci-dessous ce qui doit te prévenir.");
    panneau.replaceChildren(
      el("div", {className: "hb-panneau__tete"}, el("h2", {className: "hb-panneau__titre", id: "notifications-titre"}, "Notifications"), fermer(panneau)),
      liste,
      el("div", {className: "hb-panneau__section"}, el("h3", {className: "hb-liste__titre"}, "Me prévenir quand"), ...reglages()),
      el("div", {className: "hb-panneau__section"}, el("button", {type: "button", className: "hb-bouton hb-bouton--discret", onclick: () => { panneau.close(); visiter(); }}, "Revoir la visite")));
  }
  function ouvrir() {
    remplir(); panneau.showModal();
    const dernier = Math.max(0, ...etat.avis.map(a => a.id));
    if (etat.avis.some(a => !a.lu)) appel({lus: dernier}).then(e => { etat = e; afficher(); }).catch(() => {});
  }
  function afficher() {
    const n = etat.avis.filter(a => !a.lu).length;
    compte.textContent = n || ""; place.append(bouton);   // absent tant que la personne n'est pas connue
    bouton.setAttribute("aria-label", n ? `Notifications, ${n} nouvelle${n > 1 ? "s" : ""}` : "Notifications");
  }

  // ── Première visite : une étape par outil installé, selon l'équipe ──
  function etapes() {
    const dans = (e) => etat.equipes.includes(e), l = etat.liens, dev = dans("dev") || dans("owners");
    return [
      {titre: "Bienvenue dans Hibou", texte: "Des IA qui tournent ici, dans l’entreprise. Ce que tu écris n’en sort pas. En une minute, voici ce qui t’attend et par où commencer."},
      l.chat && {titre: "Le chat", lien: l.chat, texte: dans("doc")
        ? "Demande une procédure, une fiche ou un compte rendu : Hibou cherche dans la documentation, cite ses sources et suit les modèles de l’équipe. Sous une réponse, « Publier » la propose à la relecture, « Exporter » en fait un Word ou un PDF."
        : "Pose tes questions, joins un fichier ou une capture d’écran. Hibou cherche dans la documentation et le code de l’équipe, et cite ses sources."},
      l.code && dev && {titre: "L’agent de code", lien: l.code, texte: "Il lit ton dépôt, écrit le code et ses tests, puis ouvre une pull request que tu relis. Tu peux aussi l’installer sur ton poste depuis la page d’accueil."},
      l.forge && {titre: "La forge", lien: l.forge, texte: l.code && dev
        ? "Dépôts, tickets et pull requests. Pose l’étiquette « hibou » sur un ticket : l’agent s’en occupe et revient avec une pull request. Rien n’est fusionné sans l’accord d’une personne."
        : "Rien n’est publié sans relecture. Ouvre une pull request, lis l’onglet « Fichiers modifiés », puis approuve ou demande une correction."},
      l.docs && {titre: "La documentation", lien: l.docs, texte: "Les pages relues par l’équipe, avec une recherche. C’est là que le chat puise ses réponses : une page juste ici donne une réponse juste là-bas."},
      {titre: "Tes notifications", texte: "Choisis ce qui doit te prévenir. Tu pourras changer d’avis avec le bouton « Notifications ».", reglages: true},
    ].filter(Boolean);
  }
  function visiter(n = 0) {
    const liste = etapes(), e = liste[n], dernier = n === liste.length - 1;
    const b = (texte, classe, action) => el("button", {type: "button", className: "hb-bouton " + classe, onclick: action}, texte);
    const suivant = b(dernier ? "Terminer" : "Suivant", "hb-bouton--principal", () => dernier ? visite.close() : visiter(n + 1));
    visite.replaceChildren(...[
      el("p", {className: "hb-liste__detail", style: "margin: 0 0 var(--espace-2)"}, `Étape ${n + 1} sur ${liste.length}`),
      el("h2", {className: "hb-confirmation__titre", id: "visite-titre"}, e.titre),
      el("p", {className: "hb-confirmation__texte", id: "visite-texte"}, fr(e.texte)),
      ...(e.reglages ? [el("div", {style: "display: grid; justify-items: start; gap: var(--espace-4); margin-top: var(--espace-4)"}, ...reglages())] : []),
      e.lien ? el("p", {style: "margin: var(--espace-3) 0 0"}, el("a", {className: "hb-lien", href: e.lien, target: "_blank", rel: "noopener"}, "Ouvrir dans un nouvel onglet")) : null,
      el("div", {className: "hb-confirmation__actions"}, suivant, n ? b("Précédent", "", () => visiter(n - 1)) : null, dernier ? null : b("Passer la visite", "hb-bouton--discret", () => visite.close()))].filter(Boolean));
    visite.setAttribute("aria-describedby", "visite-texte");
    if (!visite.open) visite.showModal();
    suivant.focus();
  }
  visite.addEventListener("close", () => { if (!etat.visite) appel({visite: true}).then(e => { etat = e; }).catch(() => {}); });

  // ── Relevé : à l'ouverture, puis chaque minute ──
  function prevenir(avant) {
    if (!portail || !avant || !ecran()) return;
    const connu = Math.max(0, Number(local.lire("hibou-notifications-id")) || 0, ...avant.avis.map(a => a.id));
    for (const a of etat.avis.filter(a => a.id > connu && !a.lu)) {
      const n = new Notification(a.titre, {body: a.detail, tag: "hibou-" + a.id});   // même étiquette : une seule fois, même avec deux onglets
      n.onclick = () => { window.open(a.lien, "_blank", "noopener"); n.close(); };
    }
    local.ecrire("hibou-notifications-id", String(Math.max(connu, ...etat.avis.map(a => a.id))));
  }
  function connexion() {   // pas de session sur le portail : le chat et le code demandent la leur dans leur cadre, ces avis ont la leur
    if (!portail || local.lire("hibou-connexion") === "non") return;
    const bandeau = el("div", {className: "hb-bandeau", role: "status"}, icone("info"),
      el("span", {className: "hb-bandeau__texte"}, "Première visite ? Connecte-toi pour découvrir Hibou en une minute et choisir tes notifications."),
      el("a", {className: "hb-bouton hb-bouton--petit", href: "/oauth2/sign_in?rd=" + encodeURIComponent(location.href)}, "Se connecter"));
    const x = fermer({close: () => { local.ecrire("hibou-connexion", "non"); bandeau.remove(); }});
    bandeau.append(x); document.querySelector(".hb-barre").after(bandeau);
  }
  async function relever() {
    if (panneau.open || visite.open) return;   // rien ne bouge sous les doigts
    const avant = etat;
    try { etat = await appel(); } catch (x) { if (!avant && x.code === 401) connexion(); return; }
    afficher(); prevenir(avant);
    if (!avant && !etat.visite) visiter();
    else if (!avant && location.hash === "#notifications") ouvrir();
  }
  relever(); setInterval(relever, 60000);
})();
