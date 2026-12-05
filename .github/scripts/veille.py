"""Veille des versions : compare les images figées dans `hibou` aux dernières versions publiées en amont.

Sortie : un rapport Markdown sur la sortie standard, vide si tout est à jour. Bibliothèque standard uniquement.
Les étiquettes flottantes (cuda, main, 2) sont rafraîchies par `hibou telecharger` : elles ne sont pas suivies ici.
"""
import json, os, re, sys, urllib.request

# image -> (forge, dépôt amont, préfixe des tags à suivre, remarque)
AMONT = {
    "forgejo": ("codeberg", "forgejo/forgejo", "v", "version majeure : migration de la base au démarrage, sans retour"),
    "forgejo-runner": ("forgejo", "forgejo/runner", "v", ""),
    "prometheus": ("github", "prometheus/prometheus", "v", ""),
    "alertmanager": ("github", "prometheus/alertmanager", "v", ""),
    "node-exporter": ("github", "prometheus/node_exporter", "v", ""),
    "grafana": ("github", "grafana/grafana", "v", ""),
    "ntfy": ("github", "binwiederhier/ntfy", "v", ""),
    "oauth2-proxy": ("github", "oauth2-proxy/oauth2-proxy", "v", ""),
    "gpu-exporter": ("github", "utkuozdemir/nvidia_gpu_exporter", "v", "2.x exige AVX2 : rester en 1.x tant que des Xeon sans AVX2 sont visés"),
}
# Version majeure à ne pas dépasser (choix assumé, noté dans le script et le journal).
PLAFOND = {"gpu-exporter": 1}
API = {"github": "https://api.github.com/repos/{}/releases/latest",
       "codeberg": "https://codeberg.org/api/v1/repos/{}/releases/latest",
       "forgejo": "https://code.forgejo.org/api/v1/repos/{}/releases/latest"}


def version(t):
    m = re.match(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?$", t)
    return tuple(int(x or 0) for x in m.groups()) if m else None


def derniere(forge, depot):
    entetes = {"Accept": "application/json", "User-Agent": "hibou-veille"}
    if forge == "github" and os.environ.get("GITHUB_TOKEN"):
        entetes["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(API[forge].format(depot), headers=entetes), timeout=30) as r:
        return json.load(r)["tag_name"]


def figees(script):
    bloc = re.search(r"declare -A IMAGES=\((.*?)\n\)", open(script, encoding="utf-8").read(), re.S).group(1)
    return dict(re.findall(r'\[([a-z0-9-]+)\]="[^"]*:([^":]+)"', bloc))


def main(script="hibou"):
    lignes, erreurs = [], []
    for nom, tag in sorted(figees(script).items()):
        if nom not in AMONT:
            continue
        forge, depot, _, remarque = AMONT[nom]
        try:
            amont = derniere(forge, depot)
        except Exception as x:
            erreurs.append(f"- {nom} : amont injoignable ({x.__class__.__name__})")
            continue
        a, b = version(tag), version(amont)
        if not (a and b) or b[0] > PLAFOND.get(nom, b[0]):
            continue
        # Tag figé sur une version majeure seule (forgejo:17, runner:13) : on ne compare que la majeure.
        n = tag.lstrip("v").count(".") + 1
        if b[:n] > a[:n]:
            lignes.append(f"| {nom} | `{tag}` | `{amont}` | {remarque} |")
    if lignes:
        print("Versions plus récentes publiées en amont. À essayer avec `HIBOU_ACTUALISER` sur le banc d’essai avant de les figer.\n")
        print("| Image | Figée | Amont | Remarque |\n| --- | --- | --- | --- |")
        print("\n".join(lignes))
    if erreurs:
        print("\nNon vérifiées :\n" + "\n".join(erreurs))


if __name__ == "__main__":
    main(*sys.argv[1:])
