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
<meta http-equiv="refresh" content="0; url=/{cible}"><title>Procédure : {nom}</title></head>
<body><p>Procédure de l'alerte {nom} : <a href="/{cible}">/{cible}</a></p></body></html>
"""

INCONNUE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Alerte sans procédure</title>
<style>body{font-family:system-ui,sans-serif;max-width:44rem;margin:3rem auto;padding:0 1rem;line-height:1.5}
a.bouton{display:inline-block;padding:.6rem 1rem;border-radius:.4rem;background:#c98a1b;color:#111;text-decoration:none;font-weight:600}
code{background:#8882;padding:.1rem .3rem;border-radius:.2rem}</style></head>
<body><h1>Alerte <code id="nom">?</code></h1>
<p id="resume"></p>
<p>Aucune page de la documentation ne déclare encore cette alerte.</p>
<p><a class="bouton" id="chat" href="#">Rédiger la procédure avec Hibou</a></p>
<p>Une fois la procédure publiée, ajoute <code>alertes: [<span id="nom2">?</span>]</code> dans son en-tête :
les prochaines notifications de cette alerte y mèneront directement.</p>
<p><a href="/">Documentation</a> · procédures connues : <span id="connues">aucune</span></p>
<script>
const connues = {connues};
const nom = (location.pathname.match(/\\/alertes\\/([A-Za-z][A-Za-z0-9_]*)/) || [])[1] || "";
const resume = new URLSearchParams(location.search).get("r") || "";
document.getElementById("nom").textContent = nom || "inconnue";
document.getElementById("nom2").textContent = nom || "NomAlerte";
document.getElementById("resume").textContent = resume;
const liste = document.getElementById("connues");
const noms = Object.keys(connues).sort();
if (noms.length) { liste.textContent = ""; noms.forEach((n, i) => { const a = document.createElement("a");
  a.href = "/" + connues[n]; a.textContent = n; if (i) liste.append(", "); liste.append(a); }); }
const lien = document.getElementById("chat");
function preparer(message) {
  if (message) document.getElementById("resume").textContent = "Message de l'alerte : " + message;
  const demande = "Rédige une procédure courte : que faire quand l'alerte de supervision « " + nom + " » se déclenche" +
    (message ? " (message : « " + message + " »)" : "") +
    ". Écris « À compléter : » pour ce que tu ne sais pas. Titre : « Réagir à l'alerte " + nom + " ». Mets « alertes: [" + nom + "] » dans l'en-tête du document.";
  lien.href = location.origin.replace("://docs.", "://chat.") + "/?models=hibou&q=" + encodeURIComponent(demande);
}
preparer(resume);
// Message de la règle (alertes.json, écrit par Hibou sur forge) : contexte pour la rédaction.
fetch("/alertes.json").then(r => r.ok ? r.json() : {}).then(d => { if (!resume && d[nom]) preparer(d[nom]); }).catch(() => {});
</script></body></html>
"""


def main(site):
    connues = {}
    for racine, _, fichiers in os.walk("docs"):
        for f in sorted(fichiers):
            if not f.endswith(".md"):
                continue
            p = os.path.join(racine, f)
            for nom in alertes_de(open(p, encoding="utf-8").read()):
                connues.setdefault(nom, adresse(p))
    d = os.path.join(site, "alertes")
    os.makedirs(d, exist_ok=True)
    for nom, cible in connues.items():
        os.makedirs(os.path.join(d, nom), exist_ok=True)
        with open(os.path.join(d, nom, "index.html"), "w", encoding="utf-8") as s:
            s.write(REDIRECTION.format(nom=html.escape(nom), cible=html.escape(cible)))
    with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as s:
        s.write(INCONNUE.replace("{connues}", json.dumps(connues, ensure_ascii=False).replace("</", "<\\/")))
    print(f"Alertes reliées à une procédure : {len(connues)}.")


if __name__ == "__main__":
    main(sys.argv[1])
