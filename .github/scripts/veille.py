"""Veille des versions : compare les images et les outils figés dans `hibou` aux dernières versions publiées en amont.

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
    "gpu-exporter": ("github", "utkuozdemir/nvidia_gpu_exporter", "v", "2.x exige AVX2 : rester en 1.x tant que des processeurs sans AVX2 sont visés"),
    "open-webui": ("github", "open-webui/open-webui", "v", "relire « À revérifier » de `charte/OUTILS.md`"),
    "llama-swap": ("github", "mostlygeek/llama-swap", "v", "étiquette `-cuda-…` du même numéro"),
}
# Outils téléchargés par `hibou telecharger` : variable du script -> (forge, dépôt ou paquet, remarque).
OUTILS = {
    "SMARTCTL_EXPORTER": ("github", "prometheus-community/smartctl_exporter", ""),
    "RUST_VERSION": ("github", "rust-lang/rust", ""),
    "GRADLE_VERSION": ("github", "gradle/gradle", ""),
    "GITLEAKS": ("github", "gitleaks/gitleaks", ""),
    "OSV_SCANNER": ("github", "google/osv-scanner", ""),
    "TRIVY": ("github", "aquasecurity/trivy", ""),
    "SEMGREP": ("pypi", "semgrep", ""),
    "CONTINUE_VSCODE": ("openvsx", "Continue/continue", ""),
    "VSCODIUM": ("github", "VSCodium/vscodium", "empreintes à refaire (`VSCODIUM_*_SHA256`)"),
}
# Version majeure à ne pas dépasser (choix assumé, noté dans le script et le journal).
PLAFOND = {"gpu-exporter": 1}
API = {"github": "https://api.github.com/repos/{}/releases/latest",
       "codeberg": "https://codeberg.org/api/v1/repos/{}/releases/latest",
       "forgejo": "https://code.forgejo.org/api/v1/repos/{}/releases/latest",
       "pypi": "https://pypi.org/pypi/{}/json", "openvsx": "https://open-vsx.org/api/{}"}


def version(t):
    m = re.match(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:-cuda.*)?$", t)
    return tuple(int(x or 0) for x in m.groups()) if m else None


def derniere(forge, depot):
    entetes = {"Accept": "application/json", "User-Agent": "hibou-veille"}
    if forge == "github" and os.environ.get("GITHUB_TOKEN"):
        entetes["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(API[forge].format(depot), headers=entetes), timeout=30) as r:
        d = json.load(r)
    return d["info"]["version"] if forge == "pypi" else d["version"] if forge == "openvsx" else d["tag_name"]


def figees(script):
    """[(nom, version figée, forge, dépôt, remarque)] : images puis outils."""
    src = open(script, encoding="utf-8").read()
    images = dict(re.findall(r'\[([a-z0-9-]+)\]="[^"]*:([^":]+)"', re.search(r"declare -A IMAGES=\((.*?)\n\)", src, re.S).group(1)))
    outils = dict(re.findall(r'^([A-Z_]+)="([^"]+)"', src, re.M))
    if perdus := set(OUTILS) - set(outils):
        sys.exit(f"Outils suivis absents du script : {', '.join(sorted(perdus))}. Mets OUTILS à jour.")
    return [(n, images[n], f, d, r) for n, (f, d, _, r) in sorted(AMONT.items()) if n in images] \
        + [(n.removesuffix("_VERSION").lower().replace("_", "-"), outils[n], f, d, r) for n, (f, d, r) in sorted(OUTILS.items())]


def main(script="hibou"):
    lignes, erreurs = [], []
    for nom, tag, forge, depot, remarque in figees(script):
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
        print("Versions plus récentes publiées en amont. À essayer avec `HIBOU_ACTUALISER` en essai avant de les figer.\n")
        print("| Image ou outil | Figée | Amont | Remarque |\n| --- | --- | --- | --- |")
        print("\n".join(lignes))
    if erreurs:
        print("\nNon vérifiées :\n" + "\n".join(erreurs))


if __name__ == "__main__":
    main(*sys.argv[1:])
