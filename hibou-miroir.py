#!/usr/bin/env python3
"""hibou-miroir — prépare (machine connectée) puis importe (forge, hors ligne) des dépendances dans Forgejo.

  hibou-miroir.py prepare --src bundle/miroir.d --out bundle/mirror
  hibou-miroir.py push    --dir /m --url http://forgejo:3000 --owner hibou \
                          --user <admin> --password XXX --token YYY --registry forge.hibou.lan

prepare : paquets Python téléchargés dans des conteneurs python:<version>-slim (HIBOU_PY_VERSIONS,
          ex. « 3.11 3.12 3.13 ») pour avoir les bonnes roues ; npm par Docker si npm est absent.
push    : lancé dans l’image hibou/miroir sur forge (twine, npm, git, client Docker).

Listes lues dans --src (une entrée par ligne, '#' = commentaire) :
  requirements.txt    paquets Python (syntaxe pip)           -> registre PyPI de Forgejo
  npm-packages.txt    paquets npm (nom ou nom@version)      -> registre npm de Forgejo
  git-repos.txt       URLs de dépôts git                     -> dépôts Forgejo (créés par l’API, puis push)
  docker-images.txt   images Docker (nom:tag)                -> registre de conteneurs de Forgejo
  maven-packages.txt  groupId:artifactId:version             -> registre Maven de Forgejo (0.19.0, avec leurs dépendances)
  nuget-packages.txt  Id ou Id@version                       -> registre NuGet de Forgejo
  cargo-crates.txt    nom ou nom@version                     -> registre Cargo de Forgejo (index « sparse »)
  go-modules.txt      module ou module@version               -> proxy Go de Forgejo
  debian-packages.txt paquets Debian (HIBOU_DEBIAN, bookworm) -> registre Debian de Forgejo
  rpm-packages.txt    paquets RPM (HIBOU_RPM, almalinux:9)   -> registre RPM de Forgejo

Les squelettes de projet Java et .NET (HIBOU_MODELES/java et dotnet) sont construits à la préparation : leurs greffons
et paquets de test entrent dans le miroir, donc leur CI passe hors ligne.

--dry-run : affiche ce qui serait fait sans rien exécuter ni télécharger.
"""
import argparse, base64, hashlib, json, os, re, shlex, shutil, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

# --------------------------------------------------------------------------- utilitaires
def log(msg): print(f"[hibou miroir] {msg}", flush=True)

def read_list(path):
    p = Path(path)
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out

SECRETS = set()

def redact(text):
    for s in SECRETS:
        if s:
            text = text.replace(s, "***")
    return text

def run(cmd, dry, cwd=None, env=None, check=True, capture=False):
    log("$ " + redact(" ".join(shlex.quote(str(c)) for c in cmd)))
    if dry:
        return subprocess.CompletedProcess(cmd, 0, "", "")
    return subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, check=check,
                          text=True, capture_output=capture)

def pip_download(cmd, dry):
    """pip download -> noms des fichiers voulus. pip garde un fichier déjà là si son empreinte est celle de l'index (N794)."""
    log("$ " + " ".join(shlex.quote(str(c)) for c in cmd))
    if dry:
        return set()
    r = subprocess.run([str(c) for c in cmd], check=True, text=True, stdout=subprocess.PIPE)   # erreurs de pip : laissées à l'écran
    return pip_fichiers(r.stdout)

def pip_fichiers(sortie):
    return {m.rsplit("/", 1)[-1] for m in re.findall(r"^\s*(?:Saved|File was already downloaded) (\S+)\s*$", sortie, re.M)}

def docker_cmd():
    return shlex.split(os.environ.get("HIBOU_DOCKER", "docker"))

def safe(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_")

def semver_key(v):
    """Clé de tri simple : les versions finales passent après leurs pré-versions."""
    core, _, pre = v.partition("-")
    core = core.split("+", 1)[0]
    nums = tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[.]", core))
    nums = nums + (0,) * (4 - len(nums))
    return (nums, 1 if not pre else 0, pre)

def is_prerelease(v):
    return "-" in v.split("+", 1)[0]

# --------------------------------------------------------------------------- npm
def parse_npm_lock(lock):
    """package-lock.json (v2/v3) -> [{name, version, resolved, integrity}] dédupliqué."""
    seen, out = set(), []
    for key, meta in (lock.get("packages") or {}).items():
        if not key or "node_modules/" not in key:
            continue
        resolved = meta.get("resolved")
        if not resolved or not resolved.startswith("http"):
            continue
        name = key.rsplit("node_modules/", 1)[1]
        ver = meta.get("version")
        if not ver or (name, ver) in seen:
            continue
        seen.add((name, ver))
        out.append({"name": name, "version": ver, "resolved": resolved,
                    "integrity": meta.get("integrity", "")})
    return sorted(out, key=lambda e: (e["name"], semver_key(e["version"])))

def check_integrity(data, integrity):
    if not integrity:
        return True
    algo, _, b64 = integrity.partition("-")
    if algo not in ("sha512", "sha384", "sha256", "sha1"):
        return True
    return base64.b64encode(hashlib.new(algo, data).digest()).decode() == b64

TOUT = {"pypi", "npm", "git", "images", "maven", "nuget", "cargo", "go", "debian", "rpm"}

# --------------------------------------------------------------------------- 0.19.0 (#55) : autres écosystèmes
def maven_coord(ligne):
    """« g:a:v » -> (g, a, v) ; None si la ligne n'a pas trois parties."""
    p = ligne.split(":")
    return tuple(p) if len(p) == 3 and all(p) else None

def maven_pom(coords):
    deps = "".join(f"<dependency><groupId>{g}</groupId><artifactId>{a}</artifactId><version>{v}</version></dependency>"
                   for g, a, v in coords)
    return ('<?xml version="1.0" encoding="UTF-8"?><project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion>'
            f'<groupId>hibou</groupId><artifactId>miroir</artifactId><version>0</version><packaging>pom</packaging><dependencies>{deps}</dependencies></project>')

def maven_fichiers(m2):
    """Fichiers d'un dépôt Maven local à publier : jar, pom, module… (ni sommes, ni états de Maven)."""
    m2 = Path(m2); out = []
    for f in sorted(m2.rglob("*")):
        if not f.is_file() or f.name.startswith(("_", "maven-metadata", "resolver-status")):
            continue
        if f.suffix in (".sha1", ".md5", ".sha256", ".sha512", ".lastUpdated", ".asc", ".repositories", ".properties") :
            continue
        out.append(f.relative_to(m2).as_posix())
    return out

def nuget_ligne(l):
    """« Id@version » ou « Id » -> (id, version ou "")."""
    i, _, v = l.partition("@")
    return i.strip(), v.strip()

def cargo_publication(entree):
    """Ligne de l'index de crates.io -> métadonnées de « cargo publish » (format de l'API d'envoi)."""
    deps = []
    for d in entree.get("deps", []):
        nom = d.get("package") or d["name"]
        deps.append({"name": nom, "version_req": d["req"], "features": d.get("features", []), "optional": d.get("optional", False),
                     "default_features": d.get("default_features", True), "target": d.get("target"), "kind": d.get("kind", "normal"),
                     "registry": None, "explicit_name_in_toml": d["name"] if d.get("package") else None})
    features = {**entree.get("features", {}), **entree.get("features2", {})}
    return {"name": entree["name"], "vers": entree["vers"], "deps": deps, "features": features, "authors": [],
            "description": None, "documentation": None, "homepage": None, "readme": None, "readme_file": None,
            "keywords": [], "categories": [], "license": None, "license_file": None, "repository": None,
            "badges": {}, "links": entree.get("links"), "rust_version": entree.get("rust_version")}

def cargo_corps(meta, crate):
    """Corps binaire de l'envoi Cargo : longueur + JSON, longueur + .crate (petit-boutiste, 32 bits)."""
    j = json.dumps(meta).encode()
    return len(j).to_bytes(4, "little") + j + len(crate).to_bytes(4, "little") + crate

def index_crates(nom):
    """Chemin de l'index « sparse » de crates.io pour un nom de crate."""
    n = nom.lower()
    if len(n) <= 2:
        return f"{len(n)}/{n}"
    if len(n) == 3:
        return f"3/{n[0]}/{n}"
    return f"{n[:2]}/{n[2:4]}/{n}"

def go_zips(cache):
    """Module de cache Go (…/cache/download) -> [(module, version, zip)] ; le chemin encode les majuscules en « !x »."""
    out = []
    for z in sorted(Path(cache).rglob("@v/*.zip")):
        mod = z.parent.parent.relative_to(cache).as_posix()
        mod = re.sub(r"!([a-z])", lambda m: m.group(1).upper(), mod)
        out.append((mod, z.stem, z))
    return out

def go_sans_zip(cache):
    """Modules dont Go a lu le go.mod sans télécharger le code : leur zip est demandé aussi (sinon le proxy de Forgejo n'a pas le .mod)."""
    out = []
    for m in sorted(Path(cache).rglob("@v/*.mod")):
        if not m.with_suffix(".zip").exists():
            mod = re.sub(r"!([a-z])", lambda x: x.group(1).upper(), m.parent.parent.relative_to(cache).as_posix())
            out.append(f"{mod}@{m.stem}")
    return out

def rendre(script, *dossiers):
    """Conteneur lancé en root : fichiers rendus à l'utilisateur de la préparation, même en cas d'échec."""
    return f"( {script} ); s=$?; chown -R {os.getuid()}:{os.getgid()} {' '.join(dossiers)}; exit $s"

def envoi(url, data, user, password, methode="PUT", entetes=None):
    """Envoi HTTP authentifié -> code HTTP (409 = déjà présent)."""
    # Type explicite : sans lui, urllib annonce un formulaire et Forgejo lit le corps comme tel (400 « EOF »).
    h = {"Authorization": "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode(),
         "Content-Type": "application/octet-stream", **(entetes or {})}
    req = urllib.request.Request(url, data=data, method=methode, headers=h)
    try:
        return urllib.request.urlopen(req, timeout=300).status
    except urllib.error.HTTPError as x:
        return x.code

def prepare_autres(src, out, only, dry):
    dk = docker_cmd()
    modeles = Path(os.environ.get("HIBOU_MODELES", ""))
    mav = [c for c in map(maven_coord, read_list(src / "maven-packages.txt")) if c]
    # 0.22.0 : le modèle Java Gradle teste avec JUnit 5 et son lanceur (Gradle ne les trouve pas seul).
    if (Path(os.environ.get("HIBOU_MODELES", "")) / "java-gradle").is_dir():
        mav += [c for c in map(maven_coord, ["org.junit.jupiter:junit-jupiter:5.11.4", "org.junit.platform:junit-platform-launcher:1.11.4"]) if c and c not in mav]
    nug = [nuget_ligne(l) for l in read_list(src / "nuget-packages.txt")]
    car = read_list(src / "cargo-crates.txt")
    gom = read_list(src / "go-modules.txt")
    deb = read_list(src / "debian-packages.txt")
    rpm = read_list(src / "rpm-packages.txt")
    log(f"listes : maven={len(mav)} nuget={len(nug)} cargo={len(car)} go={len(gom)} debian={len(deb)} rpm={len(rpm)}")

    if "maven" in only and (mav or (modeles / "java").is_dir()):
        d = out / "maven"; shutil.rmtree(d, ignore_errors=True); (d / "m2").mkdir(parents=True)
        work = out / "_maven"; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
        if mav:
            (work / "liste").mkdir(); (work / "liste" / "pom.xml").write_text(maven_pom(mav))
        if (modeles / "java").is_dir():
            shutil.copytree(modeles / "java", work / "modele")
        # Même Maven que l'image de l'agent (Debian bookworm : 3.8.7, Java 17) : mêmes greffons par défaut.
        script = ("set -e; [ ! -d liste ] || (cd liste && mvn -B -q -Dmaven.repo.local=/m2 dependency:go-offline dependency:copy-dependencies -DoutputDirectory=/tmp/x); "
                  "[ ! -d modele ] || (cd modele && mvn -B -q -Dmaven.repo.local=/m2 package dependency:go-offline)")
        run([*dk, "run", "--rm", "-v", f"{work.resolve()}:/w", "-v", f"{(d / 'm2').resolve()}:/m2", "-w", "/w",
             "maven:3.8.7-eclipse-temurin-17", "sh", "-c", rendre(script, "/w", "/m2")], dry)
        shutil.rmtree(work, ignore_errors=True)
        if not dry:
            log(f"maven : {len(maven_fichiers(d / 'm2'))} fichiers")

    if "nuget" in only and (nug or (modeles / "dotnet").is_dir()):
        d = out / "nuget"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        work = out / "_nuget"; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
        if (modeles / "dotnet").is_dir():
            shutil.copytree(modeles / "dotnet", work / "modele")
        # .NET 10 (#95) ; net8.0 et net9.0 en plus : leurs packs de références restent au miroir. « Exe » (N847) y ajoute l’hôte d’exécution
        # (Microsoft.NETCore.App.Host), sans lequel une application ou un site en net8.0 ne se construit pas hors Internet.
        # Pruning coupé : sinon net10.0 retire aussi à net8.0 les paquets que .NET 10 contient (System.Reflection.Metadata…).
        refs = "".join(f'<PackageReference Include="{i}"' + (f' Version="{v}"' if v else ' Version="*"') + " />" for i, v in nug)
        (work / "liste").mkdir()
        (work / "liste" / "liste.csproj").write_text(f'<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFrameworks>net10.0;net9.0;net8.0</TargetFrameworks><OutputType>Exe</OutputType><RestoreEnablePackagePruning>false</RestoreEnablePackagePruning></PropertyGroup><ItemGroup>{refs}</ItemGroup></Project>')
        script = ("set -e; export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1; dotnet restore liste --packages /cache; "
                  "[ ! -d modele ] || dotnet restore modele/Projet.sln --packages /cache")
        cache = work / "cache"; cache.mkdir()
        run([*dk, "run", "--rm", "-v", f"{work.resolve()}:/w", "-v", f"{cache.resolve()}:/cache", "-w", "/w",
             "mcr.microsoft.com/dotnet/sdk:10.0", "sh", "-c", rendre(script, "/w", "/cache")], dry)
        if not dry:
            for f in cache.rglob("*.nupkg"):
                shutil.copy2(f, d / f.name.lower())
            log(f"nuget : {len(list(d.glob('*.nupkg')))} paquets")
        shutil.rmtree(work, ignore_errors=True)

    if "cargo" in only and car:
        d = out / "cargo"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        work = out / "_cargo"; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
        script = ("set -e; cargo new -q --lib /w/liste && cd /w/liste && "
                  + " && ".join(f"cargo add -q {shlex.quote(c)}" for c in car) + " && cargo fetch -q")
        run([*dk, "run", "--rm", "-e", "CARGO_HOME=/w/home", "-v", f"{work.resolve()}:/w", "rust:1-slim-bookworm", "sh", "-c", rendre(script, "/w")], dry)
        if not dry:
            index = []
            for c in sorted((work / "home" / "registry" / "cache").rglob("*.crate")):
                m = re.match(r"^(.+)-(\d+\.\d+\.\d+.*)\.crate$", c.name)
                if not m:
                    continue
                nom, vers = m.groups()
                lignes = urllib.request.urlopen(f"https://index.crates.io/{index_crates(nom)}", timeout=60).read().decode().splitlines()
                entree = next((json.loads(l) for l in lignes if json.loads(l)["vers"] == vers), None)
                if not entree:
                    sys.exit(f"cargo : {nom} {vers} absent de l'index de crates.io")
                shutil.copy2(c, d / c.name)
                index.append({"file": c.name, "meta": cargo_publication(entree)})
            (d / "index.json").write_text(json.dumps(index, indent=1))
            log(f"cargo : {len(index)} crates")
        shutil.rmtree(work, ignore_errors=True)

    if "go" in only and gom:
        d = out / "go"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        work = out / "_go"; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
        mods = " ".join(shlex.quote(m if "@" in m else m + "@latest") for m in gom)
        # Tout le graphe : go get, go mod download, puis le code des modules dont seul le go.mod avait été lu.
        env = [*dk, "run", "--rm", "-e", "GOMODCACHE=/w/gomod", "-e", "GOFLAGS=-modcacherw", "-e", "GOTOOLCHAIN=local",
               "-v", f"{work.resolve()}:/w", "golang:1-bookworm", "sh", "-c"]
        run([*env, rendre(f"set -e; mkdir /w/liste && cd /w/liste && go mod init hibou/miroir 2>/dev/null && go get {mods} && go mod download all", "/w")], dry)
        if not dry:
            reste = go_sans_zip(work / "gomod" / "cache" / "download")
            if reste:
                run([*env, rendre("cd /w/liste && for m in " + " ".join(shlex.quote(m) for m in reste) + "; do go mod download \"$m\" || true; done", "/w")], dry)
        if not dry:
            index = []
            for mod, vers, z in go_zips(work / "gomod" / "cache" / "download"):
                f = safe(f"{mod}@{vers}") + ".zip"; shutil.copy2(z, d / f)
                index.append({"module": mod, "version": vers, "file": f})
            (d / "index.json").write_text(json.dumps(index, indent=1))
            log(f"go : {len(index)} modules")
        shutil.rmtree(work, ignore_errors=True)

    if "debian" in only and deb:
        dist = os.environ.get("HIBOU_DEBIAN", "bookworm")
        d = out / "debian" / dist; shutil.rmtree(out / "debian", ignore_errors=True); d.mkdir(parents=True)
        # Conteneur nu : apt télécharge le paquet et toutes ses dépendances absentes de l'image de base.
        script = ("set -e; apt-get update -qq && apt-get install -y -qq --download-only --no-install-recommends "
                  + " ".join(shlex.quote(p) for p in deb) + " && cp /var/cache/apt/archives/*.deb /out/")
        run([*dk, "run", "--rm", "-v", f"{d.resolve()}:/out", f"debian:{dist}", "sh", "-c", rendre(script, "/out")], dry)

    if "rpm" in only and rpm:
        image = os.environ.get("HIBOU_RPM", "almalinux:9")
        d = out / "rpm"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        script = ("set -e; dnf -q -y install dnf-plugins-core >/dev/null && dnf -q download --resolve --alldeps --destdir /out "
                  + " ".join(shlex.quote(p) for p in rpm))
        run([*dk, "run", "--rm", "-v", f"{d.resolve()}:/out", image, "sh", "-c", rendre(script, "/out")], dry)

def push_autres(d, a, base, only, dry):
    echecs = 0
    def compte(nom, codes):
        nonlocal echecs
        ok = sum(1 for c in codes if c in (200, 201, 202)); deja = sum(1 for c in codes if c == 409)
        mauvais = [c for c in codes if c not in (200, 201, 202, 409)]
        echecs += len(mauvais)
        log(f"{nom} : {ok} publiés, {deja} déjà présents" + (f", {len(mauvais)} ÉCHEC(S) (HTTP {sorted(set(mauvais))})" if mauvais else ""))
    pk = f"{base}/api/packages/{a.owner}"
    if "maven" in only and (d / "maven" / "m2").is_dir():
        fichiers = maven_fichiers(d / "maven" / "m2")
        # pom avant jar : Forgejo rattache le fichier à la version créée par le premier envoi.
        fichiers.sort(key=lambda f: (f.rsplit("/", 1)[0], not f.endswith(".pom"), f))
        codes = []
        for f in fichiers:
            c = 0 if dry else envoi(f"{pk}/maven/{f}", (d / "maven" / "m2" / f).read_bytes(), a.user, a.password)
            if c == 400 and f.endswith(".pom"):
                # Vieux POM que Forgejo ne sait pas lire (entité HTML, ex. plexus 1.0.4) : laissé de côté, sans bloquer l'import.
                log(f"maven ignoré {f} : POM refusé par Forgejo (XML non standard)"); continue
            if c not in (200, 201, 409, 0): log(f"maven ÉCHEC {f} : HTTP {c}")
            codes.append(c or 201)
        compte("maven", codes)
    if "nuget" in only and (d / "nuget").is_dir():
        codes = []
        for f in sorted((d / "nuget").glob("*.nupkg")):
            c = 0 if dry else envoi(f"{pk}/nuget", f.read_bytes(), a.user, a.password)
            if c not in (200, 201, 409, 0): log(f"nuget ÉCHEC {f.name} : HTTP {c}")
            codes.append(c or 201)
        compte("nuget", codes)
    if "cargo" in only and (d / "cargo" / "index.json").is_file():
        codes = []
        for e in json.loads((d / "cargo" / "index.json").read_text()):
            corps = cargo_corps(e["meta"], (d / "cargo" / e["file"]).read_bytes())
            c = 0 if dry else envoi(f"{pk}/cargo/api/v1/crates/new", corps, a.user, a.password)
            if c not in (200, 201, 409, 0): log(f"cargo ÉCHEC {e['file']} : HTTP {c}")
            codes.append(c or 201)
        compte("cargo", codes)
    if "go" in only and (d / "go" / "index.json").is_file():
        codes = []
        for e in json.loads((d / "go" / "index.json").read_text()):
            c = 0 if dry else envoi(f"{pk}/go/upload", (d / "go" / e["file"]).read_bytes(), a.user, a.password)
            if c not in (200, 201, 409, 0): log(f"go ÉCHEC {e['module']}@{e['version']} : HTTP {c}")
            codes.append(c or 201)
        compte("go", codes)
    if "debian" in only and (d / "debian").is_dir():
        codes = []
        for dist in sorted(p for p in (d / "debian").iterdir() if p.is_dir()):
            for f in sorted(dist.glob("*.deb")):
                c = 0 if dry else envoi(f"{pk}/debian/pool/{dist.name}/main/upload", f.read_bytes(), a.user, a.password)
                if c not in (200, 201, 409, 0): log(f"debian ÉCHEC {f.name} : HTTP {c}")
                codes.append(c or 201)
        compte("debian", codes)
    if "rpm" in only and (d / "rpm").is_dir():
        codes = []
        for f in sorted((d / "rpm").glob("*.rpm")):
            c = 0 if dry else envoi(f"{pk}/rpm/upload", f.read_bytes(), a.user, a.password)
            if c not in (200, 201, 409, 0): log(f"rpm ÉCHEC {f.name} : HTTP {c}")
            codes.append(c or 201)
        compte("rpm", codes)
    return echecs

# --------------------------------------------------------------------------- prepare
def prepare(a):
    src, out, dry = Path(a.src), Path(a.out), a.dry_run
    out.mkdir(parents=True, exist_ok=True)
    only = set(a.only.split(",")) if a.only else TOUT

    reqs = read_list(src / "requirements.txt")
    npms = read_list(src / "npm-packages.txt")
    gits = read_list(src / "git-repos.txt")
    imgs = read_list(src / "docker-images.txt")
    log(f"listes : pypi={len(reqs)} npm={len(npms)} git={len(gits)} images={len(imgs)}")

    if reqs and "pypi" in only:
        d = out / "pypi"; d.mkdir(parents=True, exist_ok=True); voulus = []
        tmp = out / "_requirements.txt"; tmp.write_text("\n".join(reqs) + "\n")
        versions = os.environ.get("HIBOU_PY_VERSIONS", "").split()
        if versions:
            # Une passe par version de Python : roues compilées (cp311, cp312…) pour chacune.
            for v in versions:
                voulus.append(pip_download([*docker_cmd(), "run", "--rm", "-v", f"{d.resolve()}:/out", "-v", f"{tmp.resolve()}:/req.txt:ro",
                     f"python:{v}-slim", "pip", "download", "--progress-bar", "off", "--disable-pip-version-check", "-r", "/req.txt", "-d", "/out"], dry))
        else:
            voulus.append(pip_download([sys.executable, "-m", "pip", "download", "--progress-bar", "off", "-r", tmp, "-d", d], dry))
        # Anciennes versions retirées, sauf si une version de pip ne dit plus ce qu'elle garde.
        if voulus and all(voulus):
            for f in d.iterdir():
                if f.name not in set().union(*voulus):
                    f.unlink()
        elif not dry:
            log("pypi : fichiers voulus illisibles dans la sortie de pip, anciennes versions gardées")
        tmp.unlink(missing_ok=True)

    if npms and "npm" in only:
        d = out / "npm"; d.mkdir(parents=True, exist_ok=True); repris = 0
        work = out / "_npm_work"; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
        (work / "package.json").write_text('{"name":"hibou mirror","version":"0.0.0","private":true}')
        npm = ["npm"] if shutil.which("npm") else [*docker_cmd(), "run", "--rm", "-v", f"{work.resolve()}:/w", "-w", "/w", "node:22-bookworm-slim", "npm"]
        # --legacy-peer-deps : une liste de paquets sans lien entre eux ne doit pas échouer sur un conflit de dépendances « peer ».
        run([*npm, "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund", "--legacy-peer-deps", *npms], dry, cwd=work)
        entries = []
        if not dry:
            lock = json.loads((work / "package-lock.json").read_text())
            for e in parse_npm_lock(lock):
                fname = e["resolved"].rsplit("/", 1)[-1]
                dest = d / safe(e["name"]) / fname
                dest.parent.mkdir(parents=True, exist_ok=True)
                if e["integrity"] and dest.is_file() and check_integrity(dest.read_bytes(), e["integrity"]):
                    repris += 1
                else:
                    log(f"npm  {e['name']}@{e['version']}")
                    data = urllib.request.urlopen(e["resolved"], timeout=120).read()
                    if not check_integrity(data, e["integrity"]):
                        sys.exit(f"intégrité invalide : {e['name']}@{e['version']}")
                    dest.write_bytes(data)
                entries.append({"name": e["name"], "version": e["version"], "file": str(dest.relative_to(out))})
            (d / "index.json").write_text(json.dumps(entries, indent=1))
            gardes = {out / e["file"] for e in entries}
            for f in d.glob("*/*"):
                if f not in gardes:
                    f.unlink()
            log(f"npm : {len(entries)} tarballs, dont {repris} déjà là")
        shutil.rmtree(work, ignore_errors=True)

    if gits and "git" in only:
        d = out / "git"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        index = []
        for url in gits:
            name = safe(re.sub(r"\.git$", "", url.rstrip("/").rsplit("/", 1)[-1]))
            dest = d / f"{name}.git"
            run(["git", "clone", "--mirror", url, dest], dry)
            index.append({"name": name, "dir": f"git/{name}.git", "origin": url})
        if not dry:
            (d / "index.json").write_text(json.dumps(index, indent=1))

    if imgs and "images" in only:
        d = out / "images"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        index = []
        for img in imgs:
            f = d / (safe(img) + ".tar")
            run([*docker_cmd(), "pull", img], dry)
            run([*docker_cmd(), "save", "-o", f, img], dry)
            index.append({"image": img, "file": f"images/{f.name}"})
        if not dry:
            (d / "index.json").write_text(json.dumps(index, indent=1))
    prepare_autres(src, out, only, dry)
    log("préparation terminée")

# --------------------------------------------------------------------------- push
def target_image_ref(image, registry, owner):
    """ghcr.io/foo/bar:1.2 -> 127.0.0.1:3001/<owner>/foo-bar:1.2 ; ubuntu:24.04 -> .../ubuntu:24.04"""
    name, _, tag = image.rpartition(":") if re.search(r":[^/]+$", image) else (image, "", "latest")
    if not name:
        name, tag = image, "latest"
    parts = name.split("/")
    if len(parts) > 1 and ("." in parts[0] or ":" in parts[0] or parts[0] == "localhost"):
        parts = parts[1:]                      # retire le registre d'origine
    if parts and parts[0] == "library":
        parts = parts[1:]
    flat = "-".join(parts).lower()
    return f"{registry}/{owner}/{flat}:{tag}"

def push(a):
    d, dry = Path(a.dir), a.dry_run
    SECRETS.update({a.password, a.token})
    base = a.url.rstrip("/")
    only = set(a.only.split(",")) if a.only else TOUT
    host_port = re.sub(r"^https?://", "", base)
    registry = a.registry or host_port

    echecs = 0   # comptés : le script hibou ne marque le miroir « importé » que sans échec, pour réessayer sinon

    # --- PyPI (twine de l’image hibou/miroir)
    pyfiles = sorted(p for p in (d / "pypi").glob("*") if p.is_file()) if (d / "pypi").is_dir() else []
    if pyfiles and "pypi" in only:
        # Forgejo refuse --skip-existing : un envoi par fichier, 409 = déjà présent. Mot de passe par l’environnement.
        env = {**os.environ, "TWINE_USERNAME": a.user, "TWINE_PASSWORD": a.password}
        ok = skipped = 0
        for f in pyfiles:
            r = run([shutil.which("twine") or "twine", "upload", "--non-interactive",
                     "--repository-url", f"{base}/api/packages/{a.owner}/pypi", f], dry, env=env, check=False, capture=True)
            text = (r.stdout or "") + (r.stderr or "")
            if r.returncode == 0:
                ok += 1
            elif re.search(r"409|Conflict|already exists", text, re.I):
                skipped += 1
            elif "InvalidDistribution" in text and not dry:
                # Métadonnées anciennes (Metadata-Version 2.0, ex. pyserial) refusées par twine, acceptées par Forgejo :
                # envoi direct par l’API de dépôt PyPI.
                code = envoi_pypi(f"{base}/api/packages/{a.owner}/pypi", a.user, a.password, f)
                if code in (200, 201):
                    ok += 1
                elif code == 409:
                    skipped += 1
                else:
                    echecs += 1; log(redact(f"pypi ÉCHEC {f.name}: envoi direct, HTTP {code}"))
            else:
                echecs += 1; log(redact(f"pypi ÉCHEC {f.name}: {text.strip()[-300:]}"))
        log(f"pypi : {ok} publiés, {skipped} déjà présents")

    # --- npm (npm publish de chaque tarball, versions croissantes => dist-tag latest = la plus récente)
    idx = d / "npm" / "index.json"
    if idx.is_file() and "npm" in only:
        entries = json.loads(idx.read_text())
        entries.sort(key=lambda e: (e["name"], semver_key(e["version"])))
        npmrc = Path(a.tmpdir or "/tmp") / "hibou-npmrc"
        reg = f"{base}/api/packages/{a.owner}/npm/"
        npmrc.write_text(f"registry={reg}\n//{host_port}/api/packages/{a.owner}/npm/:_authToken={a.token}\n")
        os.chmod(npmrc, 0o600)
        ok = skipped = 0
        for e in entries:
            tag = "prerelease" if is_prerelease(e["version"]) else "latest"
            # --provenance=false : certains paquets la demandent (publishConfig), impossible hors d’une CI publique.
            r = run(["npm", "publish", d / e["file"], "--userconfig", npmrc, "--registry", reg, "--tag", tag, "--provenance=false"],
                    dry, check=False, capture=True)
            text = (r.stdout or "") + (r.stderr or "")
            if r.returncode == 0:
                ok += 1
            elif re.search(r"409|Conflict|previously published|already exists", text, re.I):
                skipped += 1
            else:
                echecs += 1; log(redact(f"npm ÉCHEC {e['name']}@{e['version']}: {text.strip()[-300:]}"))
        npmrc.unlink(missing_ok=True)
        log(f"npm : {ok} publiés, {skipped} déjà présents")

    # --- git (branches + tags uniquement : Forgejo refuse les refs cachées type refs/pull/*)
    idx = d / "git" / "index.json"
    if idx.is_file() and "git" in only:
        for e in json.loads(idx.read_text()):
            remote = f"http://{a.user}:{a.token}@{host_port}/{a.owner}/{e['name']}.git"
            # Dépôt créé par l’API (409 : déjà là) : Forgejo n’accepte plus la création par push.
            if not dry:
                req = urllib.request.Request(f"{base}/api/v1/orgs/{a.owner}/repos", method="POST",
                                             data=json.dumps({"name": e["name"], "private": True}).encode(),
                                             headers={"Content-Type": "application/json", "Authorization": f"token {a.token}"})
                try:
                    urllib.request.urlopen(req, timeout=60)
                except urllib.error.HTTPError as x:
                    if x.code != 409:
                        echecs += 1; log(f"git ÉCHEC création de {a.owner}/{e['name']} : HTTP {x.code}")
            # Conteneur root, dépôt monté appartenant à l’utilisateur du bundle : git exige safe.directory.
            run(["git", "-c", f"safe.directory={(d / e['dir']).resolve()}", "-C", d / e["dir"], "-c", "credential.helper=", "push", "--prune", remote,
                 "+refs/heads/*:refs/heads/*", "+refs/tags/*:refs/tags/*"], dry)

    # --- images Docker -> registre de conteneurs
    idx = d / "images" / "index.json"
    if idx.is_file() and "images" in only:
        dk = docker_cmd()
        if not dry:
            subprocess.run([*dk, "login", registry, "-u", a.user, "--password-stdin"],
                           input=a.password, text=True, check=True)
        else:
            log(f"$ docker login {registry} -u {a.user} --password-stdin")
        for e in json.loads(idx.read_text()):
            ref = target_image_ref(e["image"], registry, a.owner)
            run([*dk, "load", "-i", d / e["file"]], dry)
            run([*dk, "tag", e["image"], ref], dry)
            run([*dk, "push", ref], dry)
            log(f"image publiée : {ref}")
    echecs += push_autres(d, a, base, only, dry)
    if echecs:
        log(f"import terminé avec {echecs} échec(s)"); sys.exit(2)
    log("import terminé")

def envoi_pypi(url, user, password, f):
    """Dépôt d’un fichier par l’API PyPI de Forgejo (multipart), sans twine → code HTTP."""
    nom = f.name
    m = re.match(r"^(.+?)-(\d[^-]*)(-.+)?\.whl$", nom) or re.match(r"^(.+?)-(\d[^-]*)\.(tar\.gz|zip)$", nom)
    if not m:
        return 0
    data = f.read_bytes(); limite = "hibou" + hashlib.sha256(data).hexdigest()[:16]
    champs = {":action": "file_upload", "protocol_version": "1", "name": m.group(1), "version": m.group(2),
              "sha256_digest": hashlib.sha256(data).hexdigest(), "filetype": "bdist_wheel" if nom.endswith(".whl") else "sdist"}
    corps = b"".join(f"--{limite}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode() for k, v in champs.items())
    corps += f"--{limite}\r\nContent-Disposition: form-data; name=\"content\"; filename=\"{nom}\"\r\nContent-Type: application/octet-stream\r\n\r\n".encode()
    corps += data + f"\r\n--{limite}--\r\n".encode()
    req = urllib.request.Request(url, data=corps, method="POST", headers={
        "Content-Type": f"multipart/form-data; boundary={limite}",
        "Authorization": "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()})
    try:
        return urllib.request.urlopen(req, timeout=120).status
    except urllib.error.HTTPError as x:
        return x.code

# --------------------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description="Hibou : miroir de dépendances via Forgejo")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("prepare"); p.add_argument("--src", required=True); p.add_argument("--out", required=True)
    p.add_argument("--only"); p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=prepare)

    q = sub.add_parser("push"); q.add_argument("--dir", required=True); q.add_argument("--url", required=True)
    q.add_argument("--owner", required=True); q.add_argument("--user", required=True)
    q.add_argument("--password", required=True); q.add_argument("--token", required=True)
    q.add_argument("--registry")
    q.add_argument("--tmpdir"); q.add_argument("--only"); q.add_argument("--dry-run", action="store_true")
    q.set_defaults(fn=push)

    a = ap.parse_args()
    try:
        a.fn(a)
    except subprocess.CalledProcessError as e:   # sans la ligne de commande brute : elle peut contenir un jeton
        log(redact(f"ÉCHEC ({e.returncode}) : {' '.join(str(c) for c in e.cmd)}")); sys.exit(1)

if __name__ == "__main__":
    main()
