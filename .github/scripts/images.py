"""Contrôle : chaque image de IMAGES (étiquette) et de EMPREINTES (empreinte) existe encore au registre.

Ne télécharge rien : une requête HEAD sur le manifeste, avec un jeton anonyme si le registre en demande un.
Usage : python3 .github/scripts/images.py [hibou]
"""
import json, re, sys, urllib.error, urllib.parse, urllib.request

ACCEPTE = ", ".join(["application/vnd.oci.image.index.v1+json", "application/vnd.docker.distribution.manifest.list.v2+json",
                     "application/vnd.oci.image.manifest.v1+json", "application/vnd.docker.distribution.manifest.v2+json"])


def tableau(src, nom):
    bloc = re.search(rf"declare -A {nom}=\((.*?)\n\)", src, re.S).group(1)
    return dict(re.findall(r'\[([a-z0-9-]+)\]="([^"]+)"', bloc))


def decouper(ref):
    """« registre/dépôt:étiquette » ou « registre/dépôt@sha256:… » → (registre, dépôt, référence). Fonction pure."""
    if "@" in ref:
        nom, refe = ref.split("@", 1)
    else:
        nom, _, refe = ref.rpartition(":")
    reg, _, depot = nom.partition("/")
    if reg == "docker.io":
        reg = "registry-1.docker.io"
    return reg, depot, refe


assert decouper("docker.io/library/caddy:2") == ("registry-1.docker.io", "library/caddy", "2")
assert decouper("ghcr.io/a/b@sha256:" + "0" * 64) == ("ghcr.io", "a/b", "sha256:" + "0" * 64)


def existe(ref):
    reg, depot, refe = decouper(ref)
    url = f"https://{reg}/v2/{depot}/manifests/{refe}"
    entetes = {"Accept": ACCEPTE, "User-Agent": "hibou-controle"}
    for _ in range(2):
        try:
            urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers=entetes), timeout=30)
            return True
        except urllib.error.HTTPError as e:
            defi = e.headers.get("WWW-Authenticate", "")
            if e.code != 401 or "Authorization" in entetes or not defi.startswith("Bearer "):
                return False
            p = dict(re.findall(r'(\w+)="([^"]*)"', defi))
            q = urllib.parse.urlencode({k: v for k, v in (("service", p.get("service")), ("scope", f"repository:{depot}:pull")) if v})
            with urllib.request.urlopen(f"{p['realm']}?{q}", timeout=30) as r:
                d = json.load(r)
            entetes["Authorization"] = "Bearer " + (d.get("token") or d.get("access_token"))
    return False


if __name__ == "__main__":
    src = open(sys.argv[1] if len(sys.argv) > 1 else "hibou").read()
    refs = list(tableau(src, "IMAGES").values()) + list(tableau(src, "EMPREINTES").values())
    manque = [r for r in refs if not existe(r)]
    for r in refs:
        print(("ABSENTE  " if r in manque else "présente ") + r)
    if manque:
        sys.exit(f"{len(manque)} image(s) introuvable(s) au registre : mets à jour IMAGES ou EMPREINTES dans hibou.")
