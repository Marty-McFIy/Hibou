"""Veille des versions : compare les images et les outils figés dans `hibou` aux dernières versions publiées en amont.

Signale aussi ce qui sort du support éditeur dans les 60 jours (dates de endoflife.date), et marque « prioritaire » une version
dont les notes parlent de sécurité. Le ticket est public : il ne dit jamais quelle faille est corrigée.
Sortie : un rapport Markdown sur la sortie standard, vide si tout est à jour. Bibliothèque standard uniquement.
Les étiquettes flottantes (cuda, main, 2) sont rafraîchies par `hibou telecharger` : elles ne sont pas suivies ici.
"""
import datetime, json, os, re, sys, urllib.request

# image -> (forge, dépôt amont, préfixe des tags à suivre, remarque)
AMONT = {
    "forgejo": ("forgejo", "forgejo/forgejo", "v", "si la majeure change : migration de la base au démarrage, sans retour"),
    "forgejo-runner": ("forgejo", "forgejo/runner", "v", ""),
    "caddy": ("github", "caddyserver/caddy", "v", ""),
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
# OpenCode n’est pas figé (dernière version à la préparation) : on compare à celle que `hibou` dit avoir relue.
OPENCODE = ("npm", "@opencode%2fcli", "remplace `opencode-ai`, dont `hibou` prend la dernière version : passage à préparer (serveur et permissions changés)")
# Support éditeur : produit de endoflife.date -> où lire la version suivie dans `hibou`.
SUPPORT = {
    "forgejo": r'forgejo/forgejo:(\d+)',
    "grafana": r'grafana/grafana:(\d+\.\d+)',
    "ubuntu": r'UBUNTU_VERSION="([\d.]+)"',
    "debian": r'DEBIAN_SUITE="\w+" +# Debian (\d+)',
    "nodejs": r'FROM node:(\d+)',
    "python": r'FROM python:(\d+\.\d+)',
    "dotnet": r'dotnet-sdk-(\d+)',
}
PREAVIS = 60   # jours ; une version de Forgejo n’est suivie qu’environ 105 jours : plus long, la ligne serait presque toujours là
# Version majeure à ne pas dépasser (choix assumé, noté dans le script et le journal).
PLAFOND = {"gpu-exporter": 1}
API = {"github": "https://api.github.com/repos/{}/releases?per_page=50",
       "forgejo": "https://code.forgejo.org/api/v1/repos/{}/releases?limit=50",
       "pypi": "https://pypi.org/pypi/{}/json", "openvsx": "https://open-vsx.org/api/{}",
       "npm": "https://registry.npmjs.org/{}/latest", "support": "https://endoflife.date/api/v1/products/{}"}


def version(t):
    m = re.match(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:-cuda.*)?$", t)
    return tuple(int(x or 0) for x in m.groups()) if m else None


def lire(forge, depot):
    entetes = {"Accept": "application/json", "User-Agent": "hibou-veille"}
    if forge == "github" and os.environ.get("GITHUB_TOKEN"):
        entetes["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(API.get(forge, "{}").format(depot), headers=entetes), timeout=30) as r:
        return json.load(r) if forge in API else r.read().decode()


def plus_recentes(d, forge, a, n, plafond):
    """{étiquette: notes} des versions stables plus récentes que a (comparée sur ses n premiers nombres), de la plus haute à la plus basse."""
    if forge in ("pypi", "openvsx", "npm"):
        d = [{"tag_name": d["info"]["version"] if forge == "pypi" else d["version"]}]
    r = {x["tag_name"]: x.get("body") or "" for x in d if not x.get("prerelease") and not x.get("draft") and version(x["tag_name"])}
    r = {t: c for t, c in r.items() if version(t)[:n] > a[:n] and version(t)[0] <= (plafond or version(t)[0])}
    return dict(sorted(r.items(), key=lambda x: version(x[0]), reverse=True))


def prioritaire(depot, notes):
    """Une des versions parues depuis corrige-t-elle une faille, d’après ses notes ?"""
    if depot == "forgejo/forgejo":   # notes hors de l’API, une par version
        notes = {t: lire("texte", f"https://code.forgejo.org/{depot}/raw/branch/forgejo/release-notes-published/{t.lstrip('v')}.md") for t in notes}
    return any(re.search(r"securit|vulnerab|CVE-\d|GHSA-", c, re.I) for c in notes.values())


def fin_proche(releases, v, jour):
    """Date de fin de support de la version v si elle est passée ou à moins de PREAVIS jours, sinon None."""
    fin = next((x["eolFrom"] for x in releases if x["name"] in (v, f"{v}.0")), None)
    return fin if fin and datetime.date.fromisoformat(fin) <= jour + datetime.timedelta(PREAVIS) else None


def chercher(motif, src):
    m = re.search(motif, src)
    return m.group(1) if m else sys.exit(f"Motif de veille absent du script : {motif}. Mets veille.py à jour.")


def figees(script):
    """[(nom, version figée, forge, dépôt, remarque)] : images puis outils."""
    src = open(script, encoding="utf-8").read()
    images = dict(re.findall(r'\[([a-z0-9-]+)\]="[^"]*:([^":]+)"', re.search(r"declare -A IMAGES=\((.*?)\n\)", src, re.S).group(1)))
    outils = dict(re.findall(r'^([A-Z_]+)="([^"]+)"', src, re.M))
    if perdus := set(OUTILS) - set(outils):
        sys.exit(f"Outils suivis absents du script : {', '.join(sorted(perdus))}. Mets OUTILS à jour.")
    return [(n, images[n], f, d, r) for n, (f, d, _, r) in sorted(AMONT.items()) if n in images] \
        + [("opencode", chercher(r"relevé dans la (\d+\.\d+\.\d+)", src), *OPENCODE)] \
        + [(n.removesuffix("_VERSION").lower().replace("_", "-"), outils[n], f, d, r) for n, (f, d, r) in sorted(OUTILS.items())]


def main(script="hibou"):
    lignes, erreurs = [], []
    for nom, tag, forge, depot, remarque in figees(script):
        if not (a := version(tag)):
            continue
        try:
            # Tag figé sur une version majeure seule (runner:13) : on ne compare que la majeure.
            notes = plus_recentes(lire(forge, depot), forge, a, tag.lstrip("v").count(".") + 1, PLAFOND.get(nom))
            urgent = prioritaire(depot, notes)
        except Exception as x:
            erreurs.append(f"- {nom} : amont injoignable ({x.__class__.__name__})")
            continue
        if notes:
            lignes.append(f"| {nom} | `{tag}` | `{next(iter(notes))}` | {'**prioritaire** ' if urgent else ''}{remarque} |")
    if lignes:
        print("Versions plus récentes publiées en amont. À essayer avec `HIBOU_ACTUALISER` en essai avant de les figer.\n")
        print("| Image ou outil | Figée | Amont | Remarque |\n| --- | --- | --- | --- |")
        print("\n".join(lignes))
    src, fins = open(script, encoding="utf-8").read(), []
    for produit, motif in SUPPORT.items():
        v = chercher(motif, src)
        try:
            fin = fin_proche(lire("support", produit)["result"]["releases"], v, datetime.date.today())
        except Exception as x:
            erreurs.append(f"- support de {produit} : amont injoignable ({x.__class__.__name__})")
            continue
        if fin:
            fins.append(f"| {produit} {v} | {fin} |")
    if fins:
        print(f"\nFin de support éditeur dans moins de {PREAVIS} jours, ou dépassée :\n\n| Version | Fin |\n| --- | --- |\n" + "\n".join(fins))
    if erreurs:
        print("\nNon vérifiées :\n" + "\n".join(erreurs))


def autotest(script="hibou"):
    """Sans réseau : chaque version suivie se lit encore dans `hibou`, et le préavis tombe au bon jour."""
    src, r = open(script, encoding="utf-8").read(), [{"name": "17.0", "eolFrom": "2027-01-28"}, {"name": "18.0", "eolFrom": None}]
    assert figees(script) and all(chercher(m, src) for m in SUPPORT.values())
    assert fin_proche(r, "17", datetime.date(2026, 11, 29)) == "2027-01-28" and not fin_proche(r, "17", datetime.date(2026, 11, 28))
    d = [{"tag_name": t, "body": c} for t, c in (("v1.0.9", "Security"), ("v3.1.0", ""), ("v3.0.6", "Security bug fixes"), ("v3.0.5", "CVE-1"), ("v4.0.0-rc1", ""))]
    n = plus_recentes(d, "github", (3, 0, 5), 3, None)
    assert list(n) == ["v3.1.0", "v3.0.6"] and prioritaire("x", n) and not prioritaire("x", plus_recentes(d, "github", (3, 0, 6), 3, None))
    assert not plus_recentes(d, "github", (3, 0, 0), 1, None) and not plus_recentes(d, "github", (2, 0, 0), 3, 2)
    assert fin_proche(r, "17", datetime.date(2027, 3, 1)) and not fin_proche(r, "18", datetime.date(2027, 3, 1))


if __name__ == "__main__" and os.environ.get("HIBOU_AUTOTEST"):
    autotest()
elif __name__ == "__main__":
    main(*sys.argv[1:])
