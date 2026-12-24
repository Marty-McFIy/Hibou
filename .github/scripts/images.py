"""Contrôle : chaque image de IMAGES (étiquette) et de EMPREINTES (empreinte) existe encore au registre.

Ne télécharge rien : une requête HEAD sur le manifeste, avec un jeton anonyme si le registre en demande un.
Usage : python3 .github/scripts/images.py [hibou]
"""
import json, re, sys, time, urllib.error, urllib.parse, urllib.request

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


PRESENTE, ABSENTE, NON_VERIFIEE = "présente", "absente", "non vérifiée"


def classer(code):
    """Code HTTP d'un échec → ABSENTE (404, 401/403 après jeton) ou NON_VERIFIEE (429, 5xx, autre). Fonction pure."""
    return ABSENTE if code in (401, 403, 404) else NON_VERIFIEE


assert [classer(c) for c in (404, 401, 403, 429, 500, 502, 503)] == [ABSENTE] * 3 + [NON_VERIFIEE] * 4


def attente(e):
    """Délai avant un nouvel essai : Retry-After s'il est donné, 30 s au plus."""
    try:
        return min(30.0, max(1.0, float(e.headers.get("Retry-After", 5))))
    except (TypeError, ValueError, AttributeError):
        return 5.0


def existe(ref):
    """PRESENTE, ABSENTE ou NON_VERIFIEE (registre saturé, en panne ou injoignable après 2 nouveaux essais)."""
    reg, depot, refe = decouper(ref)
    url = f"https://{reg}/v2/{depot}/manifests/{refe}"
    entetes = {"Accept": ACCEPTE, "User-Agent": "hibou-controle"}
    essais = 0
    while True:
        try:
            urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers=entetes), timeout=30)
            return PRESENTE
        except urllib.error.HTTPError as e:
            defi = e.headers.get("WWW-Authenticate", "")
            if e.code == 401 and "Authorization" not in entetes and defi.startswith("Bearer "):
                p = dict(re.findall(r'(\w+)="([^"]*)"', defi))
                q = urllib.parse.urlencode({k: v for k, v in (("service", p.get("service")), ("scope", f"repository:{depot}:pull")) if v})
                try:
                    with urllib.request.urlopen(f"{p['realm']}?{q}", timeout=30) as r:
                        d = json.load(r)
                except (urllib.error.URLError, OSError, ValueError) as e2:
                    if essais >= 2:
                        return NON_VERIFIEE
                    essais += 1; time.sleep(attente(e2)); continue
                entetes["Authorization"] = "Bearer " + (d.get("token") or d.get("access_token"))
                continue
            if classer(e.code) == ABSENTE:
                return ABSENTE
            if essais >= 2:
                return NON_VERIFIEE
            essais += 1; time.sleep(attente(e))
        except (urllib.error.URLError, OSError) as e:
            if essais >= 2:
                return NON_VERIFIEE
            essais += 1; time.sleep(attente(e))


if __name__ == "__main__":
    src = open(sys.argv[1] if len(sys.argv) > 1 else "hibou").read()
    refs = list(tableau(src, "IMAGES").values()) + list(tableau(src, "EMPREINTES").values())
    etats = {r: existe(r) for r in refs}
    for r, etat in etats.items():
        print(f"{etat:13} {r}")
        if etat == NON_VERIFIEE:
            print(f"::warning::Image non vérifiée (registre saturé ou injoignable) : {r}")
    manque = [r for r, etat in etats.items() if etat == ABSENTE]
    if manque:
        sys.exit(f"{len(manque)} image(s) introuvable(s) au registre : mets à jour IMAGES ou EMPREINTES dans hibou.")
