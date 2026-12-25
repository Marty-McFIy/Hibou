/* Hibou agit (0.31.0) : contrôle de ce que le modèle propose. Rien ici ne touche au document ni à la page.
   Une action hors de la liste, hors du document ou dangereuse est écartée ; les autres sont montrées à la personne avant d'être appliquées.
   Même règles dans libreoffice/pythonpath/hibou_gestes.py ; essais communs : essais-agir.json. */
(() => {
  const STYLES = { titre: "Titre du document", titre1: "Titre 1", titre2: "Titre 2", titre3: "Titre 3", normal: "Texte normal", citation: "Citation", puces: "Liste à puces", numeros: "Liste numérotée" };
  const EFFETS = { gras: "Gras", italique: "Italique", souligne: "Souligné", surligne: "Surligné" };
  const SENS = { gauche: "Aligner à gauche", centre: "Centrer", droite: "Aligner à droite", justifie: "Justifier" };
  const texte = (t) => typeof t === "string", entier = Number.isInteger;
  const une = (t) => t.replace(/[\r\n\t\v]+/g, " ").trim();
  const court = (t, n = 70) => { t = une(t); return t.length > n ? `${t.slice(0, n)}…` : t; };

  // Un petit modèle recopie parfois le repère « [4|titre1] », ou met plusieurs paragraphes dans un seul ajout : remis en ordre.
  const REPERE = /^\s*\[\d+\|(\w+)\]\s*/;
  const ranger = (a) => (!texte(a.texte) ? [a] : a.type !== "inserer" ? [{ ...a, texte: a.texte.replace(REPERE, "") }]
    : a.texte.split(/\n+/).filter((t) => t.trim()).map((t) => { const m = t.match(REPERE); return { ...a, texte: t.replace(REPERE, ""), style: m && Object.hasOwn(STYLES, m[1]) ? m[1] : a.style }; }));

  // Réponse du modèle : JSON imposé par le schéma ; un modèle qui l'entoure de texte reste lisible.
  function lire(t) { try { return JSON.parse(t.slice(t.indexOf("{"), t.lastIndexOf("}") + 1)); } catch { return null; } }
  const actions = (p) => (p && Array.isArray(p.actions) ? p.actions.filter((a) => a && typeof a === "object") : []);

  /* lignes : [{ n, style, texte }], numérotées à partir de 1 ; commentaires : [{ auteur, texte }] ; tableaux : [[[cellule]]].
     → { gestes: [{ type…, titre, avant, apres }], ecartes } */
  function document_(plan, lignes, { commentaires = [], tableaux = [] } = {}) {
    const gestes = [], pris = new Set(), bons = new Set(), max = lignes.length, l = (n) => lignes[n - 1], la = (n) => entier(n) && n >= 1 && n <= max;
    const liste = (n) => Array.isArray(n) && n.length > 0 && n.every(la);
    const plage = (a) => la(a.de) && la(a.a) && a.de <= a.a, suite = (de, a) => Array.from({ length: a - de + 1 }, (_, i) => de + i);
    const tableau = (t) => Array.isArray(t) && t.length && t.length <= 60 && t.every((r) => Array.isArray(r) && r.length && r.length <= 12 && r.every(texte));
    const carre = (t) => { const c = Math.max(...t.map((r) => r.length)); return t.map((r) => [...r.map(une), ...Array(c - r.length).fill("")]); };   // rangée trop courte : complétée
    const mots = (t) => t.map((r) => r.map(une).join(" | ")).join("\n");
    let ecartes = 0;
    const toutes = actions(plan).flatMap(ranger);
    // D'abord ce qui fait disparaître un paragraphe : les autres actions sur ce paragraphe n'ont plus de sens.
    for (const a of toutes) {
      const p = a.type === "supprimer" && la(a.n) ? [a.n] : a.type === "tableau" && plage(a) && tableau(a.lignes) ? suite(a.de, a.a) : null;
      if (p && !p.some((n) => pris.has(n))) { bons.add(a); p.forEach((n) => pris.add(n)); }
    }
    const refait = new Set(), pose = new Map();   // deux styles pour un paragraphe : le dernier compte
    for (const a of toutes) if (a.type === "style" && liste(a.n) && Object.hasOwn(STYLES, a.style)) a.n.forEach((n) => pose.set(n, a));
    let ajouts = 0;
    for (const a of toutes) {
      if (/^inserer/.test(a.type) && ajouts++ && entier(a.apres) && a.apres > max && a.apres < max + ajouts) a.apres = max;   // le modèle a compté le paragraphe qu'il vient d'ajouter à la fin
      const libre = (n) => la(n) && !pris.has(n);
      if (a.type === "style" && liste(a.n) && Object.hasOwn(STYLES, a.style)) {
        const n = [...new Set(a.n)].filter((x) => libre(x) && pose.get(x) === a && l(x).style !== a.style && l(x).texte.trim());
        if (n.length) gestes.push({ type: "style", n, style: a.style, titre: STYLES[a.style], apres: n.map((x) => court(l(x).texte)).join("\n") });
      } else if (a.type === "remplacer" && libre(a.n) && !refait.has(a.n) && texte(a.texte) && une(a.texte)) {
        refait.add(a.n);
        if (une(a.texte) !== une(l(a.n).texte)) gestes.push({ type: "remplacer", n: a.n, texte: une(a.texte), titre: "Remplacer", avant: l(a.n).texte, apres: une(a.texte) });
      } else if (a.type === "inserer" && (a.apres === 0 || la(a.apres)) && texte(a.texte) && une(a.texte) && Object.hasOwn(STYLES, a.style)) {
        gestes.push({ type: "inserer", apres_n: a.apres, texte: une(a.texte), style: a.style, titre: `Ajouter · ${STYLES[a.style]}`, apres: une(a.texte) });
      } else if (a.type === "accent" && libre(a.n) && Object.hasOwn(EFFETS, a.effet) && texte(a.extrait) && a.extrait.trim() && a.extrait.length <= 200 && l(a.n).texte.includes(a.extrait)) {
        gestes.push({ type: "accent", n: a.n, extrait: a.extrait, effet: a.effet, titre: EFFETS[a.effet], apres: a.extrait });
      } else if (a.type === "aligner" && liste(a.n) && Object.hasOwn(SENS, a.sens)) {
        const n = [...new Set(a.n)].filter((x) => libre(x) && l(x).texte.trim());
        if (n.length) gestes.push({ type: "aligner", n, sens: a.sens, titre: SENS[a.sens], apres: n.map((x) => court(l(x).texte)).join("\n") });
      } else if (a.type === "commenter" && libre(a.n) && texte(a.texte) && a.texte.trim() && a.texte.length <= 2000 && texte(a.extrait) && l(a.n).texte.includes(a.extrait) && l(a.n).texte.trim()) {
        gestes.push({ type: "commenter", n: a.n, extrait: a.extrait.trim() ? a.extrait : "", texte: a.texte.trim(), titre: `Commenter « ${court(a.extrait.trim() ? a.extrait : l(a.n).texte)} »`, apres: a.texte.trim() });
      } else if (a.type === "repondre" && entier(a.c) && a.c >= 1 && a.c <= commentaires.length && texte(a.texte) && a.texte.trim() && a.texte.length <= 2000) {
        gestes.push({ type: "repondre", c: a.c, texte: a.texte.trim(), titre: `Répondre à ${une(commentaires[a.c - 1].auteur) || "ce commentaire"} : « ${court(commentaires[a.c - 1].texte)} »`, apres: a.texte.trim() });
      } else if (a.type === "cellule" && entier(a.t) && entier(a.l) && entier(a.c) && texte(a.texte) && ((tableaux[a.t - 1] || [])[a.l - 1] || [])[a.c - 1] !== undefined) {
        const avant = tableaux[a.t - 1][a.l - 1][a.c - 1];
        if (une(a.texte) !== une(avant)) gestes.push({ type: "cellule", t: a.t, l: a.l, c: a.c, texte: une(a.texte), titre: `Tableau ${a.t}, ligne ${a.l}, colonne ${a.c}`, avant, apres: une(a.texte) });
      } else if (a.type === "ligne_tableau" && entier(a.t) && (tableaux[a.t - 1] || []).length && Array.isArray(a.valeurs) && a.valeurs.length && a.valeurs.every(texte) && a.valeurs.length <= tableaux[a.t - 1][0].length) {
        const v = carre([a.valeurs, tableaux[a.t - 1][0]])[0];
        gestes.push({ type: "ligne_tableau", t: a.t, valeurs: v, titre: `Tableau ${a.t} : ajouter une ligne`, apres: v.join(" | ") });
      } else if (a.type === "inserer_tableau" && (a.apres === 0 || la(a.apres)) && tableau(a.lignes)) {
        gestes.push({ type: "inserer_tableau", apres_n: a.apres, lignes: carre(a.lignes), titre: "Ajouter un tableau", apres: mots(a.lignes) });
      } else if (a.type === "supprimer" && bons.has(a)) gestes.push({ type: "supprimer", n: a.n, titre: "Supprimer", avant: l(a.n).texte });
      else if (a.type === "tableau" && bons.has(a)) gestes.push({ type: "tableau", de: a.de, a: a.a, lignes: carre(a.lignes), titre: "Mettre en tableau", avant: suite(a.de, a.a).map((n) => l(n).texte).join("\n"), apres: mots(a.lignes) });
      else ecartes++;
    }
    return { gestes, ecartes };
  }

  // Une formule peut envoyer des données dehors ou lancer un programme : fonctions qui sortent de la feuille, DDE, autre classeur.
  const DANGER = /\b(WEBSERVICE|SERVICEWEB|HYPERLINK|LIEN[._]HYPERTEXTE|IMAGE|DDE|RTD|CALL|REGISTER(\.ID)?|EXEC|FILTERXML|STOCKHISTORY|IMPORT\w*|CUBE\w*|MACRO)\s*\(|:\/\/|\\\\|\[[^\]]*\.\w+\]|'?file:|#\$/i;
  const horsTexte = (f) => f.replace(/"(?:[^"]|"")*"/g, '""');   // « | » dans un texte est permis, ailleurs c'est du DDE
  const formule = (c) => /^\s*[=+\-@]/.test(c) && !/^\s*[+-]?[\d.,\s]+%?$/.test(c);
  const dangereuse = (c) => texte(c) && formule(c) && (DANGER.test(c) || horsTexte(c).includes("|"));
  // Les feuilles attendent les noms anglais ; un petit modèle garde parfois le français. Les textes entre guillemets ne bougent pas.
  const NOMS = { SOMME: "SUM", MOYENNE: "AVERAGE", SI: "IF", "SI.CONDITIONS": "IFS", SIERREUR: "IFERROR", NB: "COUNT", NBVAL: "COUNTA", "NB.SI": "COUNTIF", "NB.SI.ENS": "COUNTIFS", "SOMME.SI": "SUMIF", "SOMME.SI.ENS": "SUMIFS", SOMMEPROD: "SUMPRODUCT", RECHERCHEV: "VLOOKUP", RECHERCHEX: "XLOOKUP", EQUIV: "MATCH", ARRONDI: "ROUND", ET: "AND", OU: "OR", NON: "NOT", AUJOURDHUI: "TODAY", ANNEE: "YEAR", MOIS: "MONTH", JOUR: "DAY", GAUCHE: "LEFT", DROITE: "RIGHT", STXT: "MID", NBCAR: "LEN" };
  const anglais = (c) => (texte(c) && c.startsWith("=") ? c.replace(/"(?:[^"]|"")*"|[A-Z.]+(?=\()/gi, (m) => (Object.hasOwn(NOMS, m.toUpperCase()) ? NOMS[m.toUpperCase()] : m)) : c);
  function adresse(t) {
    const m = texte(t) && t.trim().toUpperCase().replace(/\$/g, "").match(/^([A-Z]{1,3})([1-9]\d{0,6})$/);
    if (!m) return null;
    const x = [...m[1]].reduce((s, c) => s * 26 + c.charCodeAt(0) - 64, 0) - 1, y = +m[2] - 1;
    return x < 16384 && y < 1048576 ? { x, y, nom: m[1] + m[2] } : null;
  }
  const COULEURS = ["vert", "rouge", "jaune", "orange", "bleu", "gris"];
  const NOMBRES = { standard: "standard", entier: "sans décimale", decimal: "deux décimales", euros: "en euros", pourcentage: "en pourcentage", date: "date", texte: "texte" };
  const REGLES = { superieur: "plus grand que", inferieur: "plus petit que", egal: "égal à", contient: "contient", echelle: "dégradé de couleurs", barres: "barres de données" };
  const FORMES = { colonnes: "en colonnes", barres: "en barres", courbes: "en courbes", secteurs: "en secteurs" }, CALCULS = { somme: "Somme", nombre: "Nombre", moyenne: "Moyenne" };
  const nomme = (d, k) => texte(k) && Object.hasOwn(d, k);
  /* feuilles : noms du classeur ; active : celle qui est ouverte. */
  function cellules(plan, { feuilles = [], active = "" } = {}) {
    const connues = [active, ...feuilles], mot = (t, n = 200) => texte(t) && !!une(t) && une(t).length <= n;
    function geste(a) {
      if (a.type === "feuille") {
        const nom = mot(a.nom, 31) && !/[[\]:*?/\\']/.test(a.nom) && une(a.nom);
        if (!nom || connues.some((x) => x.toLowerCase() === nom.toLowerCase())) return null;
        connues.push(nom); return { type: "feuille", nom, titre: "Nouvelle feuille", apres: nom };
      }
      const feuille = a.feuille ? texte(a.feuille) && connues.find((x) => x.toLowerCase() === a.feuille.trim().toLowerCase()) : active;
      const d = adresse(a.cellule), f = a.fin === undefined || a.fin === "" ? d : adresse(a.fin);
      if ((a.feuille && !feuille) || !d || !f || d.x > f.x || d.y > f.y) return null;
      const l = f.x - d.x + 1, h = f.y - d.y + 1, plage = d.nom === f.nom ? d.nom : `${d.nom}:${f.nom}`, ou = feuille === active ? plage : `${feuille}!${plage}`;
      const g = (x, titre, apres) => ({ type: a.type, feuille, plage, x: d.x, y: d.y, l, h, ...x, titre, apres });
      const colonne = () => { const c = texte(a.colonne) ? adresse(`${a.colonne}1`) : null; return c && c.x >= d.x && c.x <= f.x ? c : null; };
      const mots = (v, n) => Array.isArray(v) && v.length > 0 && v.length <= n && v.every((x) => mot(x));
      if (a.type === "ecrire") {
        const c = anglais(a.contenu);
        return l * h <= 10000 && (Number.isFinite(c) || (texte(c) && c.length <= 8000 && !dangereuse(c))) ? g({ contenu: c }, c === "" ? `Effacer ${ou}` : ou, String(c)) : null;
      }
      if (a.type === "inserer") {
        const n = a.nombre, lignes = a.quoi === "lignes";
        return (lignes || a.quoi === "colonnes") && entier(n) && n >= 1 && n <= 100 ? g({ quoi: a.quoi, nombre: n }, `Insérer ${n} ${lignes ? "ligne" : "colonne"}${n > 1 ? "s" : ""} avant ${ou}`, "Le reste est décalé.") : null;
      }
      if (l * h > 1000000) return null;
      if (a.type === "format") {
        const x = {}, m = [];
        for (const [k, nom] of [["gras", "gras"], ["italique", "italique"]]) if (typeof a[k] === "boolean") { x[k] = a[k]; m.push(a[k] ? nom : `sans ${nom}`); }
        if (COULEURS.includes(a.fond) || a.fond === "aucun") { x.fond = a.fond; m.push(a.fond === "aucun" ? "sans fond" : `fond ${a.fond}`); }
        if (COULEURS.includes(a.encre) || a.encre === "noir") { x.encre = a.encre; m.push(`texte ${a.encre}`); }
        if (nomme(NOMBRES, a.nombre)) { x.nombre = a.nombre; m.push(`nombres : ${NOMBRES[a.nombre]}`); }
        if (nomme(SENS, a.aligner) && a.aligner !== "justifie") { x.aligner = a.aligner; m.push(SENS[a.aligner].toLowerCase()); }
        return m.length ? g(x, `Présenter ${ou}`, m.join(", ")) : null;
      }
      if (a.type === "trier") { const c = colonne(); return c && h > 1 && /^(croissant|decroissant)$/.test(a.ordre) ? g({ cle: c.x - d.x, croissant: a.ordre === "croissant", titres: a.titres !== false }, `Trier ${ou}`, `Selon la colonne ${c.nom.slice(0, -1)}, ordre ${a.ordre === "croissant" ? "croissant" : "décroissant"}${a.titres !== false ? ", première ligne gardée en tête" : ""}`) : null; }
      if (a.type === "filtrer") { const c = colonne(); return c && h > 1 && mots(a.valeurs, 50) ? g({ cle: c.x - d.x, valeurs: a.valeurs.map(une) }, `Filtrer ${ou}`, `Garder à l'écran, colonne ${c.nom.slice(0, -1)} : ${a.valeurs.map(une).join(", ")}`) : null; }
      if (a.type === "regle") {
        const seuil = /^(superieur|inferieur|egal|contient)$/.test(a.regle), v = typeof a.valeur === "number" ? a.valeur : texte(a.valeur) ? une(a.valeur) : "";
        const nombre = v !== "" && Number.isFinite(+String(v).replace(",", ".")) ? +String(v).replace(",", ".") : null;
        if (!nomme(REGLES, a.regle) || (seuil && (v === "" || !COULEURS.includes(a.fond) || (/eur$/.test(a.regle) && nombre === null) || /["=]/.test(String(v))))) return null;
        return g({ regle: a.regle, ...(seuil && { valeur: a.regle === "contient" || nombre === null ? String(v) : nombre, fond: a.fond }) }, `Mise en forme automatique de ${ou}`, seuil ? `Fond ${a.fond} si ${REGLES[a.regle]} ${v}` : REGLES[a.regle]);
      }
      if (a.type === "liste") return mots(a.valeurs, 50) && a.valeurs.every((v) => !/[",;=]/.test(v)) && a.valeurs.join().length <= 250 ? g({ valeurs: a.valeurs.map(une) }, `Liste de choix dans ${ou}`, a.valeurs.map(une).join(", ")) : null;
      if (a.type === "graphique") return nomme(FORMES, a.forme) && l * h > 1 && texte(a.titre) ? g({ forme: a.forme, nom: court(a.titre, 100) }, `Graphique ${FORMES[a.forme]} de ${ou}`, court(a.titre, 100) || "Sans titre") : null;
      if (a.type === "croise") return mot(a.lignes) && mot(a.valeurs) && nomme(CALCULS, a.calcul) && h > 1 && (!a.colonnes || mot(a.colonnes)) ? g({ lignes: une(a.lignes), colonnes: a.colonnes ? une(a.colonnes) : "", valeurs: une(a.valeurs), calcul: a.calcul }, `Tableau croisé de ${ou}, dans une nouvelle feuille`, `${CALCULS[a.calcul]} de « ${une(a.valeurs)} » par « ${une(a.lignes)} »${a.colonnes ? ` et « ${une(a.colonnes)} »` : ""}`) : null;
      return null;
    }
    const tous = actions(plan).map(geste), gestes = tous.filter(Boolean);
    return { gestes, ecartes: tous.length - gestes.length };
  }

  /* Présentation. diapos : [{ textes: [contenu de chaque zone de texte] }], numérotées à partir de 1. */
  function diapos_(plan, diapos) {
    const la = (d) => entier(d) && d >= 1 && d <= diapos.length, apres = (a) => a.apres === 0 || la(a.apres), propre = (t) => t.split(/[\r\n\v]+/).map(une).filter(Boolean).join("\n"), otees = new Set();
    const mots = (v, n) => Array.isArray(v) && v.length > 0 && v.length <= n && v.every((x) => texte(x) && une(x) && une(x).length <= 400);
    const place = (n) => (n ? `après la diapositive ${n}` : "au début");
    function geste(a) {
      if (a.type === "remplacer" && la(a.d) && entier(a.z) && diapos[a.d - 1].textes[a.z - 1] !== undefined && texte(a.texte) && propre(a.texte)) {
        const avant = diapos[a.d - 1].textes[a.z - 1], t = propre(a.texte.replace(/^\s*\[[\d.]+\]\s*/, ""));
        return t === propre(avant) ? undefined : { type: a.type, d: a.d, z: a.z, texte: t, titre: `Diapositive ${a.d} : remplacer`, avant, apres: t };
      }
      if (a.type === "ajouter" && apres(a) && texte(a.titre) && une(a.titre) && Array.isArray(a.points) && (!a.points.length || mots(a.points, 12)))
        return { type: a.type, apres_n: a.apres, nom: une(a.titre), points: a.points.map(une), titre: `Nouvelle diapositive, ${place(a.apres)}`, apres: [une(a.titre), ...a.points.map((x) => `• ${une(x)}`)].join("\n") };
      if (a.type === "tableau" && apres(a) && texte(a.titre) && Array.isArray(a.lignes) && a.lignes.length > 0 && a.lignes.length <= 15 && a.lignes.every((x) => Array.isArray(x) && x.length > 0 && x.length <= 8 && x.every(texte))) {
        const c = Math.max(...a.lignes.map((x) => x.length)), v = a.lignes.map((x) => [...x.map(une), ...Array(c - x.length).fill("")]);
        return { type: a.type, apres_n: a.apres, nom: une(a.titre), lignes: v, titre: `Nouvelle diapositive avec un tableau, ${place(a.apres)}`, apres: [une(a.titre), ...v.map((x) => x.join(" | "))].join("\n") };
      }
      if (a.type === "schema" && apres(a) && texte(a.titre) && mots(a.etapes, 6) && a.etapes.length > 1)
        return { type: a.type, apres_n: a.apres, nom: une(a.titre), etapes: a.etapes.map(une), titre: `Nouvelle diapositive avec un schéma, ${place(a.apres)}`, apres: [une(a.titre), a.etapes.map(une).join(" → ")].join("\n") };
      if (a.type === "supprimer" && la(a.d) && !otees.has(a.d) && otees.size < diapos.length - 1) { otees.add(a.d); return { type: a.type, d: a.d, titre: `Supprimer la diapositive ${a.d}`, avant: diapos[a.d - 1].textes.join("\n") }; }
      if (a.type === "deplacer" && la(a.d) && apres(a) && a.apres !== a.d && a.apres !== a.d - 1) return { type: a.type, d: a.d, apres_n: a.apres, titre: `Déplacer la diapositive ${a.d} ${place(a.apres)}`, apres: court(diapos[a.d - 1].textes[0] || "") };
      return null;
    }
    const tous = actions(plan).map(geste);
    return { gestes: tous.filter(Boolean), ecartes: tous.filter((x) => x === null).length };
  }

  /* Navigateur. e : élément relevé dans la page { genre, nom, href, anodin }. */
  const plat = (t) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const SENSIBLE = new RegExp("\\b(" + ["envoy\\w*", "envoi", "supprim\\w*", "archiv\\w*", "deplacer", "suppression", "effacer", "retirer", "vider", "annuler", "resili\\w*", "achat", "achet\\w*", "commander", "payer", "paiement", "regler", "virement", "virer", "transfer\\w*", "don", "donner",
    "publier", "poster", "partager", "inviter", "valider", "validation", "confirm\\w*", "sign(er|ature)", "accept\\w*", "j'accepte", "autoris\\w*", "refus\\w*", "approuv\\w*", "fusionner", "abonn\\w*", "(de)?sinscri\\w*", "inscri\\w*", "creer", "enregistrer", "sauvegarder", "modifier", "remplacer", "reinitialiser",
    "(de)?connexion", "(de)?connecter", "deconnect\\w*", "telecharger", "installer", "executer", "lancer", "redemarrer", "arreter", "eteindre",
    "send", "delete", "remove", "clear", "cancel", "buy", "purchase", "order", "checkout", "pay", "payment", "transfer", "donate", "publish", "post", "share", "invite", "submit", "confirm", "agree", "accept", "allow", "approve", "authorize", "merge", "(un)?subscribe", "sign ?(up|in|out)", "log ?(in|out)", "register", "create", "save", "update", "reset", "download", "install", "run", "execute", "restart", "stop", "shutdown"].join("|") + ")\\b");
  const web = (u) => { try { const x = new URL(u); return /^https?:$/.test(x.protocol) && !x.username && !x.password ? x : null; } catch { return null; } };
  // Sans accord : un lien ordinaire, un onglet, un menu, une case, une recherche. Tout autre bouton demande l'accord, quel que soit son nom.
  function sensible(e) {
    if (SENSIBLE.test(plat(e.nom).replace(/[_-]/g, " "))) return true;
    if (e.genre === "lien") { const u = web(e.href); return !u || SENSIBLE.test(plat(decodeURIComponent(u.pathname.replace(/%(?![\da-f]{2})/gi, "")) + " " + u.search).replace(/[_/&=?+.-]/g, " ")); }
    return !e.anodin;
  }
  /* Adresse que ni la personne ni la page n'a donnée : à montrer avant de l'ouvrir (elle peut emporter des données). */
  const connue = (url, demande, elements) => {
    const sans = (u) => u.replace(/#.*$/, "").replace(/\/$/, ""), u = web(url);
    if (!u) return false;
    const donnees = (demande.match(/https?:\/\/[^\s<>"'»)]+/g) || []).map((x) => x.replace(/[.,;:!?]+$/, "")), nue = (u.pathname === "/" && !u.search);
    return [...donnees, ...elements.filter((e) => e.genre === "lien" && !sensible(e)).map((e) => e.href)].some((x) => web(x) && sans(web(x).href) === sans(u.href)) || (nue && demande.toLowerCase().includes(u.hostname.replace(/^www\./, "")));
  };
  const point = (...v) => v.every((n) => entier(n) && n >= 0 && n <= 1000);
  const TOUCHES = ["Entrée", "Échap", "Retour arrière", "Supprimer", "Tout sélectionner", "Flèche haut", "Flèche bas", "Flèche gauche", "Flèche droite"];
  /* Gestes à la souris et au clavier : l'élément visé n'est connu qu'une fois lu dans la page (e est ajouté ensuite). */
  function page(plan, elements) {
    const a = plan && plan.action, e = a && entier(a.n) ? elements.find((x) => x.n === a.n) : null;
    if (!a) return null;
    if (a.type === "ouvrir") { const u = texte(a.url) && web(a.url.trim()); return u ? { type: "ouvrir", url: u.href, nouveau: a.onglet === "nouveau" } : null; }
    if (a.type === "cliquer") return e && ["lien", "bouton", "case"].includes(e.genre) && (e.genre !== "lien" || web(e.href)) ? { type: "cliquer", n: e.n, e } : null;
    if (a.type === "remplir") return e && e.genre === "champ" && texte(a.texte) && a.texte.length <= 20000 ? { type: "remplir", n: e.n, e, texte: a.texte } : null;
    if (a.type === "choisir") return e && e.genre === "liste" && texte(a.choix) && e.choix.includes(a.choix) ? { type: "choisir", n: e.n, e, choix: a.choix } : null;
    if (a.type === "souris") return ["clic", "double", "droit", "survol"].includes(a.geste) && point(a.x, a.y) ? { type: "souris", geste: a.geste, x: a.x, y: a.y } : null;
    if (a.type === "glisser" || a.type === "zoom") return point(a.x, a.y, a.x2, a.y2) && (a.type === "glisser" || (a.x2 - a.x >= 20 && a.y2 - a.y >= 20)) ? { type: a.type, x: a.x, y: a.y, x2: a.x2, y2: a.y2 } : null;
    if (a.type === "taper") return texte(a.texte) && a.texte && a.texte.length <= 20000 ? { type: "taper", texte: a.texte } : null;
    if (a.type === "touche") return TOUCHES.includes(a.touche) ? { type: "touche", touche: a.touche } : null;
    if (a.type === "defiler") return ["haut", "bas", "gauche", "droite"].includes(a.sens) ? { type: "defiler", sens: a.sens, ...(point(a.x, a.y) && { x: a.x, y: a.y }) } : null;
    if (a.type === "onglet") return entier(a.n) && a.n > 0 ? { type: "onglet", n: a.n } : null;
    if (a.type === "retour" || a.type === "attendre") return { type: a.type };
    if (a.type === "fini" && texte(a.reponse)) return { type: "fini", texte: a.reponse };
    if (a.type === "bloque" && texte(a.raison)) return { type: "bloque", texte: a.raison };
    return null;
  }
  /* Accord à demander avant le geste a sur l'élément a.e. null : geste interdit ; 0 : aucun ; 1 : oui, la personne peut le donner pour toute la demande ;
     2 : oui, à chaque fois (mot d'envoi, d'achat ou de suppression, formulaire rempli, cible sans nom, raccourci clavier). */
  function accord(a) {
    const e = a.e, clic = () => (!sensible(e) ? 0 : !une(e.nom || "") || e.contenu || SENSIBLE.test(plat(e.nom).replace(/[_-]/g, " ")) || e.genre === "lien" ? 2 : 1);
    if (["ouvrir", "onglet", "retour", "attendre", "defiler", "zoom"].includes(a.type)) return 0;
    if (!e || e.genre === "reserve") return a.type === "souris" && e && a.geste === "survol" ? 0 : null;
    if (a.type === "remplir" || a.type === "choisir" || (a.type === "souris" && /^(survol|droit)$/.test(a.geste))) return 0;
    if (a.type === "glisser") return 2;   // peut déplacer un fichier, un courriel, un rendez-vous
    if (a.type === "taper" || a.type === "touche") {
      if (/^(Échap|Flèche|Tout)/.test(a.touche || "")) return 0;
      if (a.touche === "Entrée") return e.genre === "champ" ? (e.anodin ? 0 : 2) : e.genre === "aucun" ? 0 : clic();
      return e.genre === "champ" ? 0 : 2;   // hors d'un champ, une lettre est un raccourci : dans une messagerie, elle peut supprimer
    }
    return /^(champ|liste)$/.test(e.genre) ? 0 : clic();
  }

  const G = { lire, document: document_, cellules, diapos: diapos_, dangereuse, sensible, connue, page, accord, web, court };
  if (typeof window === "undefined") module.exports = G; else window.Gestes = G;
})();
