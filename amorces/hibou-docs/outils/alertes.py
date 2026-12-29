"""Alerte → procédure : pages /alertes/ du site de documentation.

Les notifications d'alerte (ntfy) renvoient vers https://docs.<domaine>/alertes/<NomAlerte>/.
- Une page qui déclare l'alerte dans son en-tête (« alertes: [NomAlerte] ») reçoit une redirection depuis cette adresse.
- Sinon Caddy sert alertes/index.html : la page propose de faire rédiger la procédure par Hibou dans le chat.
Usage : python3 outils/alertes.py <dossier du site construit>   (depuis la racine du dépôt, après mkdocs build)
"""
import html
import json
import os
import re
import sys

NOM = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")

# Nom lisible des alertes de Hibou (le nom technique, en un seul mot, reste dans l'adresse et l'en-tête des pages).
# Une alerte absente d'ici est coupée à ses majuscules : « MonAlerte » → « Mon alerte ».
TITRES = {
    "AttenteLongue": "Attente longue",
    "AuditArrete": "Journal d’audit arrêté",
    "BaseFaillesAncienne": "Base de failles ancienne",
    "ContexteSature": "Contexte saturé",
    "ControleEnEchec": "Contrôle en échec",
    "DependanceManquante": "Dépendance manquante",
    "DisquePresquePlein": "Disque presque plein",
    "DocumentationNonPubliee": "Documentation non publiée",
    "EchecsDeConnexion": "Échecs de connexion",
    "ErreurSmart": "Erreur SMART",
    "EssaiRepriseAncien": "Essai de reprise ancien",
    "EssaiRepriseEnEchec": "Essai de reprise en échec",
    "EssaiRepriseJamaisFait": "Essai de reprise jamais fait",
    "EssaiRestaurationAncien": "Essai de restauration ancien",
    "EssaiRestaurationEnEchec": "Essai de restauration en échec",
    "EssaiRestaurationJamaisFait": "Essai de restauration jamais fait",
    "EvaluationAncienne": "Évaluation ancienne",
    "EvaluationEnRecul": "Évaluation en recul",
    "FileBloquee": "File bloquée",
    "GpuTropChaud": "Carte graphique trop chaude",
    "HorsClusterEnEchec": "Sauvegarde hors cluster en échec",
    "HorsClusterJamaisReussie": "Sauvegarde hors cluster jamais réussie",
    "MachineInjoignable": "Machine injoignable",
    "ModeleModifie": "Fichier de modèle modifié",
    "ServeurModelesArrete": "Serveur de modèles arrêté",
    "ModelesEnRecul": "Modèles en recul",
    "PagesARevoir": "Pages à revoir",
    "RetraitsEnMasse": "Départs en masse retenus",
    "ChatSansReponse": "Chat sans réponse après sa relance",
    "ReponsesMalNotees": "Réponses mal notées",
    "SauvegardeEnRetard": "Sauvegarde en retard",
    "SauvegardeJamaisReussie": "Sauvegarde jamais réussie",
    "ServiceArrete": "Service arrêté",
    "ServicesPasSurveilles": "Services pas surveillés",
    "SupervisionEnErreur": "Supervision en erreur",
}


def alertes_de(texte):
    """Noms d'alertes déclarés dans l'en-tête YAML (« alertes: [A, B] » ou liste « - A »). Fonction pure."""
    m = re.match(r"---\n(.*?)\n---", texte, flags=re.S)
    if not m:
        return []
    entete = m.group(1)
    l = re.search(r"^alertes:\s*\[(.*?)\]\s*$", entete, flags=re.M)
    if l:
        noms = [n.strip().strip("\"'") for n in l.group(1).split(",")]
    else:
        b = re.search(r"^alertes:\s*\n((?:\s+-\s*.+\n?)+)", entete, flags=re.M)
        noms = [n.strip().strip("\"'") for n in re.findall(r"-\s*(.+)", b.group(1))] if b else []
    return [n for n in noms if NOM.match(n)]


def adresse(chemin_md):
    """docs/procedures/x.md → procedures/x/ (use_directory_urls de mkdocs). Fonction pure."""
    p = chemin_md.replace(os.sep, "/")
    p = re.sub(r"^docs/", "", p)[:-3]
    if p == "index" or p.endswith("/index"):
        return p[:-5]
    return p + "/"


REDIRECTION = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="0; url=/{cible}"><title>Procédure : {nom}</title>
<link rel="stylesheet" href="/assets/hibou-jetons.css"><link rel="stylesheet" href="/assets/hibou-composants.css"></head>
<body><p>Procédure de l'alerte {nom} : <a href="/{cible}">/{cible}</a></p></body></html>
"""

# Page servie par Caddy pour toute alerte sans procédure : jetons et composants de la charte, copiés dans docs/assets/.
INCONNUE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Alerte sans procédure · Hibou</title>
<link rel="stylesheet" href="/assets/hibou-jetons.css"><link rel="stylesheet" href="/assets/hibou-composants.css">
<style>
main { max-width: 688px; margin: 0 auto; padding: var(--espace-8) var(--espace-5); }
section { margin-top: var(--espace-8); }
h1, h2, p { margin: 0; }
h1 { margin-top: var(--espace-2) !important; font-size: clamp(28px, 7vw, 52px) !important; overflow-wrap: anywhere; }
.doux { color: var(--texte-doux); }
</style></head>
<body>
<header class="hb-barre"><a class="hb-barre__nom" href="/">
<svg class="hb-logo" viewBox="0 0 120 120" aria-hidden="true" data-etat="ecoute"><path class="hb-logo__tete" d="M18 34 L36 12 L52 30 H68 L84 12 L102 34 V74 A42 42 0 0 1 18 74 Z"/><circle class="hb-logo__orbite" cx="44" cy="60" r="17"/><circle class="hb-logo__orbite" cx="76" cy="60" r="17"/><g class="hb-logo__regard"><circle class="hb-logo__iris" cx="44" cy="60" r="10"/><circle class="hb-logo__iris" cx="76" cy="60" r="10"/><circle class="hb-logo__pupille" cx="44" cy="60" r="4.5"/><circle class="hb-logo__pupille" cx="76" cy="60" r="4.5"/></g><path class="hb-logo__bec" d="M54 74 L66 74 L60 88 Z"/></svg>Documentation</a></header>
<main>
<p><span class="hb-etat hb-etat--erreur"><span class="hb-icone hb-icone--sm hb-icone--alerte" aria-hidden="true"></span>Alerte sans procédure</span></p>
<h1 class="t-titre" id="nom"></h1>
<p class="t-corps" id="resume" style="margin-top: var(--espace-4)" hidden></p>
<p class="t-corps doux" style="margin-top: var(--espace-4)">Personne n’a encore écrit quoi faire. Hibou peut préparer une première version à partir de ce message, et tu la relis avant de la publier.</p>
<p style="margin-top: var(--espace-6)"><a class="hb-bouton hb-bouton--principal hb-bouton--grand" id="chat" href="#">Rédiger la procédure avec Hibou</a></p>
<section><h2 class="t-intertitre">Une fois publiée, relie-la à l’alerte</h2>
<p class="t-corps-petit doux" style="margin: var(--espace-2) 0 var(--espace-4)">Ajoute cette ligne à l’en-tête de la page. Les prochaines notifications y mèneront directement.</p>
<div class="hb-code hb-code--ligne"><code id="ligne"></code><button class="hb-bouton hb-bouton--discret hb-bouton--petit" id="copier">Copier</button></div></section>
<section><h2 class="t-intertitre" style="margin-bottom: var(--espace-2)">Alertes qui ont déjà leur procédure</h2>
<ul class="hb-liste" id="connues"></ul><p class="hb-vide" id="aucune">Aucune pour l’instant. Celle-ci sera la première.</p></section>
</main>
<script>
const connues = {connues}, titres = {titres};
const $ = i => document.getElementById(i), nom = (location.pathname.match(/\\/alertes\\/([A-Za-z][A-Za-z0-9_]*)/) || [])[1] || "";
const resume = new URLSearchParams(location.search).get("r") || "";
const lisible = n => titres[n] || n.replace(/_/g, " ").replace(/[a-z0-9](?=[A-Z])|[A-Z](?=[A-Z][a-z])/g, "$& ").replace(/ [A-Z](?=[a-z ])/g, m => m.toLowerCase());
// Ligne à copier, nom en un seul mot : une césure possible avant chaque majuscule. textContent partout, rien n'est lu comme du HTML.
const couper = (e, t) => e.replaceChildren(...t.split(/(?=[A-Z])/).flatMap(m => [document.createElement("wbr"), m]));
$("nom").textContent = lisible(nom) || "Alerte inconnue"; couper($("ligne"), "alertes: [" + (nom || "NomAlerte") + "]");
for (const n of Object.keys(connues).sort()) {
  const li = document.createElement("li"), a = document.createElement("a"), c = document.createElement("span"), f = document.createElement("span");
  li.append(a); a.append(c, f); a.className = "hb-liste__ligne hb-liste__ligne--lien"; a.href = "/" + connues[n][0]; c.className = "hb-liste__corps"; f.className = "hb-icone hb-icone--sm hb-icone--chevron-droit"; f.ariaHidden = "true";
  for (const [k, t] of [["titre", connues[n][1]], ["detail", lisible(n)]]) { const s = document.createElement("span"); s.className = "hb-liste__" + k; s.textContent = t; c.append(s); }
  $("connues").append(li); $("aucune").hidden = true;
}
$("copier").onclick = async () => { let t = "Copié"; try { await navigator.clipboard.writeText($("ligne").textContent); } catch { t = "Copie refusée"; } $("copier").textContent = t; setTimeout(() => $("copier").textContent = "Copier", 2000); };
function preparer(message) {
  $("resume").textContent = message; $("resume").hidden = !message;
  const demande = "Rédige une procédure courte : que faire quand l'alerte de supervision « " + nom + " » se déclenche" +
    (message ? " (message : « " + message + " »)" : "") +
    ". Écris « À compléter : » pour ce que tu ne sais pas. Titre : « Réagir à l'alerte " + lisible(nom) + " ». Mets « alertes: [" + nom + "] » dans l'en-tête du document.";
  $("chat").href = location.origin.replace("://docs.", "://chat.") + "/?models=hibou&q=" + encodeURIComponent(demande);
}
preparer(resume);
// Message de la règle (alertes.json, écrit par Hibou sur forge) : contexte pour la rédaction.
fetch("/alertes.json").then(r => r.ok ? r.json() : {}).then(d => { if (!resume && d[nom]) preparer(d[nom]); }).catch(() => {});
</script></body></html>
"""


def titre_de(texte, defaut):
    """Premier titre de la page, sinon son adresse. Fonction pure."""
    m = re.search(r"^# +(.+?) *#*$", re.sub(r"\A---\n.*?\n---", "", texte, flags=re.S), flags=re.M)
    return m.group(1).replace("`", "").replace("*", "") if m else defaut


def main(site):
    connues = {}
    for racine, _, fichiers in os.walk("docs"):
        for f in sorted(fichiers):
            if not f.endswith(".md"):
                continue
            p = os.path.join(racine, f)
            texte = open(p, encoding="utf-8").read()
            for nom in alertes_de(texte):
                connues.setdefault(nom, (adresse(p), titre_de(texte, adresse(p))))
    d = os.path.join(site, "alertes")
    os.makedirs(d, exist_ok=True)
    for nom, (cible, _) in connues.items():
        os.makedirs(os.path.join(d, nom), exist_ok=True)
        with open(os.path.join(d, nom, "index.html"), "w", encoding="utf-8") as s:
            s.write(REDIRECTION.format(nom=html.escape(nom), cible=html.escape(cible)))
    with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as s:
        s.write(INCONNUE.replace("{connues}", json.dumps(connues, ensure_ascii=False).replace("</", "<\\/"))
                .replace("{titres}", json.dumps(TITRES, ensure_ascii=False)))
    print(f"Alertes reliées à une procédure : {len(connues)}.")


assert titre_de("---\ntitre: x\n# commentaire\n---\n\n# Libérer de la `place`\n", "x/") == "Libérer de la place" and titre_de("## Non\n", "x/") == "x/"

if __name__ == "__main__":
    main(sys.argv[1])
