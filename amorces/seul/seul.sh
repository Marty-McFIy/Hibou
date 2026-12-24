# shellcheck shell=bash disable=SC2034,SC2154
# Hibou « seul » (0.29.0, #88) : forge et un seul serveur de modèles sur une machine Ubuntu ou Debian, sans Proxmox ni VM.
# Lu par « hibou » quand la configuration porte HIBOU_SEUL=1, ou pour « hibou seul … ». Il remplace ce qui suppose des VM à
# soi (noyau, pilote, disque, DNS, heure, pare-feu, clavier) : sur une machine personnelle, Hibou n’y touche pas.
#
# Réseau : rien n’écoute hors de cette machine. Les conteneurs se parlent par leur réseau Docker (noms hibou-forge, hibou-doc
# et hibou-dev, sites forge.<domaine>… donnés à Caddy) ; le navigateur passe par /etc/hosts et 127.0.0.1.
# Modèles : un seul serveur, deux noms. Le nom « doc » coupe la réflexion (rédaction), le nom « dev » la garde (code).

SEUL_DOSSIER=/opt/hibou              # script, configuration, modèles : le « bundle » de cette machine
SEUL_ETAT=/var/lib/hibou/seul        # ce que Hibou a ajouté à la machine, lu par la désinstallation
SEUL_PHRASE=/etc/hibou/seul-phrase   # phrase des secrets, root seul
SEUL_CA=/usr/local/share/ca-certificates/hibou-seul.crt
HIBOU_SEUL=1 HIBOU_RENFORT=0
export HIBOU_CLES_PREPARATION=$SEUL_ETAT/cles XDG_CACHE_HOME=$SEUL_ETAT/cache   # rien dans le dossier de root
# Jamais le socle des VM ; le miroir de paquets n’a pas de sens sur une machine reliée à Internet.
HIBOU_SAUTER="socle,miroir${HIBOU_SAUTER:+,$HIBOU_SAUTER}"
# Version d’essai pour Windows (0.30.0, #89) : même mode, dans une distribution WSL à part, préparée par site/installer.ps1.
seul_wsl() { [[ -d /usr/lib/wsl/lib ]]; }
if seul_wsl; then PATH+=:/usr/lib/wsl/lib; fi   # nvidia-smi : pilote de Windows
COMPOSANTS=${COMPOSANTS/,partage/}   # partage SMB : réglerait le Samba de la machine
[[ ! -r "$SEUL_PHRASE" ]] || PHRASE=$(cat "$SEUL_PHRASE")

# ─── Ce que les autres fonctions font autrement ici ─────────────────────────
seul_garder() { eval "$1_base() $(declare -f "$1" | tail -n +2)"; }   # garde l’original sous <nom>_base
for _f in profil config_priorite ecrire_config fichiers_comptes journaux_docker installer construire roles_ia signer_bundle image_charte; do seul_garder "$_f"; done; unset _f

sur_hote() { true; }
clavier_vm() { :; }; pare_feu() { :; }; remote_installer() { :; }
ssh_vm() { shift; bash -c "sudo() { env \"\$@\"; }; $*"; }   # « dans la VM » : ici même, déjà root
qm() { [[ "${1:-}" != status ]] || echo "status: running"; }
timeout() { if [[ "${2:-}" == ssh ]]; then ssh_vm ici "${!#}"; else command timeout "$@"; fi; }
journaux_docker() { [[ ! -f $SEUL_ETAT/docker ]] || journaux_docker_base; }   # Docker déjà là : ses réglages restent à la personne

# Un seul serveur : le modèle principal du palier, embeddings et complétion sur le processeur.
profil() {
  profil_base doc "${HIBOU_PROFIL_DOC:-8}"
  local a d m c x; IFS='|' read -r a d m c x <<< "${MODELES_ROLE[0]}"
  # Réflexion laissée au modèle, la file la coupe pour « doc » ; sur 4 Go il tourne en boucle (journal A1-bis) : coupée partout.
  [[ "${HIBOU_PROFIL_DOC:-8}" == 4 ]] || x=${x/--reasoning-budget 0/}
  MODELES_ROLE[0]="$a|$d|$m|${HIBOU_SEUL_CONTEXTE:-$c}|--cache-reuse 256 $x"
  [[ "$1" != dev ]] || MODELES_ROLE=("${MODELES_ROLE[0]}")   # OpenCode : le modèle de code, pas les embeddings
  MODELES_ROLE+=("fim|ggml-org/Qwen2.5-Coder-0.5B-Q8_0-GGUF|*q8_0*|8192|-ngl 0")
  GROUPES=${GROUPES/members: \[/members: [fim, }
}
config_priorite() {
  config_priorite_base "$@"
  local t; t=$(jq --arg d "$HIBOU_IP_DOC" --arg s "llm-doc.$DOMAINE" '. + {sans_reflexion: [$d, $s]}' /srv/hibou/priorite.json)
  printf '%s\n' "$t" > /srv/hibou/priorite.json
}
ecrire_config() {
  ecrire_config_base "$1"
  local v; for v in HIBOU_SEUL HIBOU_SEUL_ACCES HIBOU_SEUL_CONTEXTE; do [[ ! -v "$v" ]] || printf '%s=%q\n' "$v" "${!v}"; done >> "$1/config.env"
}
fichiers_comptes() {
  fichiers_comptes_base
  sed -i 's/^COMPOSE_FILE=.*/&:compose.seul.yaml/' /srv/forgejo/.env
  # git par SSH depuis les conteneurs : forge.<domaine> y est Caddy ; Forgejo répond sur 2222 dans son propre conteneur.
  [[ ! -f /srv/hibou/ssh/config ]] || grep -q HostName /srv/hibou/ssh/config \
    || printf '  HostName forgejo\n  HostKeyAlias forge.%s\n' "$DOMAINE" >> /srv/hibou/ssh/config
}
# Images prises et construites sur place : pas d’aller-retour par des archives, seulement la liste pour la désinstallation.
seul_noter() { install -d "$SEUL_ETAT"; printf '%s\n' "$2" >> "$SEUL_ETAT/$1"; sort -u -o "$SEUL_ETAT/$1" "$SEUL_ETAT/$1"; }
enregistrer() {
  docker image inspect "$2" >/dev/null 2>&1 || erreur "Image $1 non téléchargée." "Vérifie la connexion, puis relance la même commande : ce qui est déjà là est gardé."
  echo "$1 $2 $3" >> "$SORTIE/images/digests.txt"; seul_noter images "$2"
}
signer_bundle() { signer_bundle_base "$@" >/dev/null; }   # même machine : aucune empreinte à noter ni à comparer
construire() { local i; for i in $(awk 'toupper($1)=="FROM" {print $2}' "$CTX/Dockerfile"); do seul_noter images "$i"; done; construire_base "$@"; }
image_charte() { image_charte_base "$@"; seul_noter images "hibou/$1:actuel"; }
# Images des composants non choisis : ni téléchargées, ni attendues (open-webui sert aussi à préparer des modules).
seul_images_absentes() { printf ' %s %s ' "$(absents services | sed 's/open-webui//')" "$(composant supervision || echo gpu-exporter)"; }
charger_images() {
  local n i sans; sans=$(seul_images_absentes); for n in $(images_du_role "$2"); do
    [[ "$sans" != *" $n "* ]] || continue
    i=${IMAGES[$n]:-hibou/$n:actuel}
    docker image inspect "$i" >/dev/null 2>&1 || erreur "L’image $i manque." "Relance : sudo hibou seul installer"
  done
  fait "Images présentes."
}
roles_ia() { if [[ -n "${SEUL_PREPARATION:-}" ]]; then echo doc; else roles_ia_base; fi; }   # mêmes modèles : pris une fois
configurer_bundle() { source "$1/config.env"; }   # questions déjà posées par « seul installer »
# Le serveur « dev » est celui de « doc » : rien à installer deux fois ; Open WebUI suit après un changement de modèles.
installer() {
  [[ "${1:-}" != dev ]] || { note "Hibou · Code utilise le même serveur de modèles que Hibou : rien à faire pour dev."; return 0; }
  seul_compose
  HIBOU_SANS_VERIF=${HIBOU_SANS_VERIF:-1} installer_base "$@"
  [[ "${1:-}" != doc ]] || HIBOU_PHASE=owui installer_forge "${2:-$BUNDLE}"
}
appliquer_role() { ( export HIBOU_MAJ=1 "${@:3}"; installer "$1" "$2" ); }
mettre_a_jour_tout() { local r; for r in forge doc; do ( HIBOU_MAJ=1; installer "$r" "$BUNDLE" ); done; }
revenir_modeles() { revenir_modeles_vm; }
revenir() { seul_revenir; }; restaurer() { seul_restaurer "$@"; }; diagnostic() { seul_diagnostic; }
essai() { essai_forge "$BUNDLE"; }
menu() { seul_aide; }

# ─── Fonctions pures (autotest) ─────────────────────────────────────────────
# Seuils en Mio de mémoire libre : poids, cache, projecteur et tampons mesurés ou calculés dans « profil », plus 1 Go de marge.
# Les modèles à partir de 32 Go gardent une table en mémoire système : sans assez de RAM, le palier d’en dessous.
seul_palier() {  # Mio libres, Go de RAM → « palier contexte », rien si la carte est trop petite
  local l=$1 ram=$2 seuil r p c
  while read -r seuil r p c; do (( l >= seuil && ram >= r )) && { echo "$p $c"; return 0; }; done <<'T'
120000 60 128 524288
88000 60 96 262144
56000 40 64 262144
38000 40 48 262144
26500 28 32 262144
22500 28 24 65536
15200 0 16 32768
8200 0 8 65536
6600 0 8 32768
3500 0 4 32768
T
  return 0
}
# Cartes du même modèle, celles qui ont ensemble le plus de mémoire (mélanger des modèles ralentit) : « nom|nombre|Go|Mio libres ».
seul_cartes() {  # lit « nom, Mio en tout, Mio libres »
  awk -F', *' 'NF >= 3 {n[$1]++; t[$1] += $2; l[$1] += $3; g[$1] = int(($2 + 512) / 1024)}
    END {for (k in n) if (t[k] > max) {max = t[k]; m = k} if (m != "") printf "%s|%d|%d|%d\n", m, n[m], g[m], l[m]}'
}
# Bloc à nous dans un fichier de la machine : posé ou remplacé (contenu sur l’entrée), retiré avec « retirer ». Le reste est intact.
seul_bloc() {  # fichier [retirer]
  local f=$1 t; t=$(mktemp)
  sed -e '/^# >>> Hibou >>>$/,/^# <<< Hibou <<<$/d' -e '$a\' "$f" > "$t"   # $a\ : fin de ligne ajoutée si elle manque
  [[ "${2:-}" == retirer ]] || { echo "# >>> Hibou >>>"; cat; echo "# <<< Hibou <<<"; } >> "$t"
  cat "$t" > "$f"; rm -f "$t"
}
# Tout ce que Hibou pose hors de /opt/hibou et des modèles : copié par la sauvegarde, retiré par la désinstallation.
seul_chemins() {  # → chemins présents, relatifs à /
  ( cd / && shopt -s nullglob && printf '%s\n' srv/{forgejo,hibou,docs-site,workspace,opencode,supervision}/ etc/hibou/ var/log/hibou/ usr/local/lib/hibou/ \
      root/hibou-acces.txt var/lib/hibou/{agent,audit,dependances,manquants.json} etc/systemd/system/hibou-* etc/systemd/system/*.wants/hibou-* usr/local/bin/hibou-* \
      var/lib/docker/volumes/hibou-{forge,doc}_*/ | while IFS= read -r p; do [[ ! -e "$p" && ! -L "$p" ]] || echo "${p%/}"; done )
}
seul_effacer() {
  local p; chattr -R -a /srv/hibou/audit 2>/dev/null || true   # journal d’audit en ajout seul : ni effaçable ni remplaçable sinon
  seul_chemins | while IFS= read -r p; do rm -rf "/${p:?}"; done
}
seul_archive_sure() {  # liste d’une archive sur l’entrée : vrai si tout est à Hibou, sans « .. », et si la configuration y est
  awk -v ok='^((srv/(forgejo|hibou|docs-site|workspace|opencode|supervision)|etc/hibou|var/log/hibou|usr/local/lib/hibou|var/lib/hibou/(agent|audit|dependances)|var/lib/docker/volumes/hibou-(forge|doc)_[^/]+)(/|$)|(opt/hibou/(config[.]env|secrets[.]chiffre)|root/hibou-acces[.]txt|var/lib/hibou/manquants[.]json|etc/systemd/system/(([a-z.-]+[.]wants/)?hibou-[^/]*|hibou-[^/]*[.]d/[^/]+)|usr/local/bin/hibou-[^/]*)$)' \
    '{sub("/$", "")} $0 !~ ok || /(^|[/])[.][.]([/]|$)/ {mal = 1} $0 == "opt/hibou/config.env" {conf = 1} END {exit mal || !conf}'
}
seul_autotest() {
  local x
  for x in "3000 16=" "3900 16=4 32768" "7300 32=8 32768" "11500 32=8 65536" "15800 32=16 32768" "23400 32=24 65536" "23400 16=16 32768" "48000 64=48 262144" "97000 128=96 262144"; do
    # shellcheck disable=SC2046
    [[ "$(seul_palier ${x%%=*})" == "${x#*=}" ]] || erreur "Seul : palier de « ${x%%=*} » : $(seul_palier ${x%%=*}), attendu ${x#*=}."
  done
  [[ "$(printf 'NVIDIA T400, 4096, 3900\nNVIDIA RTX 4000, 8192, 7900\nNVIDIA RTX 4000, 8192, 8000\n' | seul_cartes)" == "NVIDIA RTX 4000|2|8|15900" ]] || erreur "Seul : choix des cartes."
  x=$(mktemp); printf '127.0.0.1 localhost\n10.0.0.1 nas\n' > "$x"; cp "$x" "$x.avant"
  seul_bloc "$x" <<< "127.0.0.1 a"; seul_bloc "$x" <<< "127.0.0.1 b"
  [[ "$(grep -c Hibou "$x")" == 2 && "$(grep -c '127.0.0.1 [ab]$' "$x")" == 1 ]] || erreur "Seul : bloc en double."
  seul_bloc "$x" retirer < /dev/null; cmp -s "$x" "$x.avant" || erreur "Seul : fichier non rendu à l’identique."; rm -f "$x" "$x.avant"
  local base=$'opt/hibou/config.env\n'
  printf 'opt/hibou/config.env\nsrv/forgejo/\nsrv/forgejo/data/x\netc/hibou/seul-phrase\netc/systemd/system/hibou-eval.service.d/\netc/systemd/system/hibou-eval.service.d/attendre-forge.conf\nvar/lib/docker/volumes/hibou-forge_caddy/_data\n' | seul_archive_sure || erreur "Seul : archive saine refusée."
  ! seul_archive_sure <<< srv/forgejo || erreur "Seul : archive sans configuration acceptée."
  for x in etc/shadow srv/autre srv/forgejo/../../etc/passwd 'usr/local/bin/hibou-x/../../../etc/passwd' var/lib/docker/volumes/autre/_data etc/hibouvole; do
    ! seul_archive_sure <<< "$base$x" || erreur "Seul : archive avec $x acceptée."
  done
  [[ "$(COMPOSANTS=chat,documentation HIBOU_COMPOSANTS=chat,documentation seul_images_absentes)" == *" grafana "*" gpu-exporter "* ]] || erreur "Seul : images des composants absents."
  # Chaque palier : un modèle principal, embeddings et complétion ; le même principal pour doc et dev.
  local p a; for p in 128 96 64 48 32 24 16 8 4; do
    HIBOU_PROFIL_DOC=$p HIBOU_SEUL_CONTEXTE=32768; profil dev; a=$PRINCIPAL; (( ${#MODELES_ROLE[@]} == 2 )) || erreur "Seul : profil dev $p."
    profil doc; [[ "$a" == "$PRINCIPAL" && "${MODELES_ROLE[0]}" == *"|32768|"* && "$GROUPES" == *"[fim, qwen3-embedding]"* ]] || erreur "Seul : profil doc $p."
  done
  fait "Mode « seul » : paliers, cartes, blocs, archives, profils."
}

# ─── Installation ───────────────────────────────────────────────────────────
seul_installe() { [[ -f $SEUL_ETAT/version ]]; }
seul_ports() { [[ "${HIBOU_SEUL_ACCES:-poste}" == reseau ]] && echo 0.0.0.0 || echo 127.0.0.1; }

seul_controles() {  # rien n’est modifié ici ; la première raison de refuser arrête tout
  exiger_root
  etape "Contrôle de la machine"
  [[ ! -f /etc/pve/.version ]] || erreur "Cette machine est un hôte Proxmox." "Utilise « hibou en-ligne » : Hibou s’installe dans des VM."
  local os v; os=$(. /etc/os-release; echo "$ID $VERSION_ID"); v=$(. /etc/os-release; echo "$PRETTY_NAME")
  [[ "$(uname -m)" == x86_64 ]] || erreur "Processeur $(uname -m) : Hibou demande un processeur x86-64."
  [[ "$os" =~ ^(ubuntu\ 26\.04|debian\ 13)$ || -n "${HIBOU_FORCER:-}" ]] \
    || erreur "$v n’est pas prévu (Ubuntu 26.04 ou Debian 13)." "HIBOU_FORCER=1 pour essayer quand même, sans garantie."
  [[ -d /run/systemd/system ]] || erreur "systemd ne tourne pas sur cette machine." "Hibou en a besoin pour démarrer ses services."
  if ! nvidia-smi -L >/dev/null 2>&1; then
    ! seul_wsl || erreur "La carte NVIDIA n’est pas visible depuis Linux." "Mets à jour le pilote NVIDIA de Windows et WSL (wsl --update), redémarre le PC, puis relance."
    case "$os" in ubuntu*) v="sudo ubuntu-drivers install, puis redémarre" ;; *) v="paquet nvidia-driver (dépôt non-free), puis redémarre : https://wiki.debian.org/NvidiaGraphicsDrivers" ;; esac
    erreur "Aucune carte NVIDIA utilisable (nvidia-smi ne répond pas)." "Installe d’abord le pilote : $v. Hibou n’installe ni ne remplace jamais le pilote."
  fi
  local d
  case "$(readlink -f "$(command -v docker || true)")" in
    */snap*) erreur "Docker est installé par snap : il ne peut pas lire /srv." "Retire-le (sudo snap remove docker) ; Hibou installera le paquet docker.io." ;;
  esac
  if d=$(docker info -f '{{.DockerRootDir}}' 2>/dev/null); then
    [[ "$d" == /var/lib/docker ]] || erreur "Docker range ses données dans $d." "Cette version de Hibou ne connaît que /var/lib/docker."
  fi
  if ! seul_installe && [[ ! -f $SEUL_ETAT/debut ]]; then
    for d in /srv/{forgejo,hibou,docs-site,workspace,opencode,supervision,models} /etc/hibou $SEUL_DOSSIER; do
      [[ ! -e "$d" ]] || erreur "$d existe déjà et n’est pas à cette installation de Hibou." "Déplace-le ou renomme-le, puis relance : Hibou n’écrase rien."
    done
    for d in 80 443 2222 3000 8080 8081; do
      v=$(ss -Hltnp "sport = :$d" 2>/dev/null | sed -n 's/.*users:(("\([^"]*\)".*/\1/p' | head -1)
      [[ -z "$(ss -Hltn "sport = :$d")" ]] || erreur "Le port $d est déjà pris${v:+ par $v}." "Arrête ce service, puis relance. Ports utilisés par Hibou : 80, 443, 2222, 3000, 8080, 8081."
    done
  fi
  # WSL : le disque annoncé est virtuel ; la place réelle est contrôlée côté Windows.
  if seul_wsl; then fait "WSL, pilote NVIDIA $(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1)."; return 0; fi
  local libre; libre=$(df --output=avail -BG /opt /srv /var/lib | tail -n +2 | tr -dc '0-9\n' | sort -n | head -1)
  seul_installe || (( libre >= 100 )) || [[ -n "${HIBOU_FORCER:-}" ]] || erreur "Il reste ${libre} Go sur le disque ; il en faut 100, et 200 pour être à l’aise."
  (( libre >= 200 )) || note "Il reste ${libre} Go sur le disque : 200 sont conseillés."
  fait "$(. /etc/os-release; echo "$PRETTY_NAME"), pilote NVIDIA $(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1), ${libre} Go libres."
}

seul_materiel() {  # → HIBOU_DOC_*, HIBOU_DEV_*, HIBOU_PROFIL_*, HIBOU_SEUL_CONTEXTE d’après la mémoire libre de la carte
  local nom nb go libre ram p c
  IFS='|' read -r nom nb go libre <<< "$(nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader,nounits | seul_cartes)"
  ram=$(awk '/^MemTotal/ {print int($2 / 1048576 + 0.5)}' /proc/meminfo)
  read -r p c <<< "$(seul_palier "$libre" "$ram")"
  [[ -z "${HIBOU_SEUL_PALIER:-}" ]] || { p=$HIBOU_SEUL_PALIER c=${HIBOU_SEUL_CONTEXTE:-32768}; }   # choix forcé
  [[ -n "$p" ]] || erreur "$nom : ${libre} Mio libres, trop peu pour un modèle (3500 au moins)." "Ferme les logiciels qui utilisent la carte (nvidia-smi les liste), puis relance."
  HIBOU_DOC_GPU=$nom HIBOU_DOC_GO=$go HIBOU_DOC_NB=$nb HIBOU_DEV_GPU=$nom HIBOU_DEV_GO=$go HIBOU_DEV_NB=$nb
  HIBOU_PROFIL_DOC=$p HIBOU_PROFIL_DEV=$p HIBOU_SEUL_CONTEXTE=$c HIBOU_PALIERS=1
  profil doc
  dire "Carte : $nb × $nom, $(( (libre + 512) / 1024 )) Go libres sur $(( nb * go )). Mémoire : $ram Go."
  dire "Modèle choisi : $PRINCIPAL, $(( c / 1024 ))k de contexte."
  (( ram >= 30 )) || note "32 Go de mémoire sont conseillés : ferme les gros logiciels pendant que Hibou travaille."
}

seul_questions() {  # → configuration et secrets dans $SEUL_DOSSIER
  local nom mail mdp c
  HIBOU_DOMAINE=${HIBOU_DOMAINE:-hibou.lan}; DOMAINE=$HIBOU_DOMAINE
  HIBOU_ROLES=doc,dev HIBOU_IP_FORGE=hibou-forge HIBOU_IP_DOC=hibou-doc HIBOU_IP_DEV=hibou-dev HIBOU_IP_PVE_DOC="" HIBOU_IP_PVE_DEV="" HIBOU_IP_CLUSTER=""
  HIBOU_VMID_FORGE=1 HIBOU_VMID_DOC=2 HIBOU_VMID_DEV=3   # sans VM : seulement pour les fonctions qui les listent
  HIBOU_IMG_NB=0 HIBOU_RAG_NB=0 HIBOU_RERANKER=0 HIBOU_SPECULATIF=0 HIBOU_DEV_CHOIX=1 HIBOU_MIROIR=0 HIBOU_PY_VERSIONS="" HIBOU_SECURITE=0 HIBOU_SECURITE_SOURCES="" HIBOU_MODELE_EXPORT=hibou
  HIBOU_SEUL_ACCES=${HIBOU_SEUL_ACCES:-poste}
  etape "Tes choix"
  [[ -z "${HIBOU_SEUL_DEMO:-}" ]] || HIBOU_COMPOSANTS=chat,documentation,accueil
  if [[ ! -v HIBOU_COMPOSANTS ]]; then
    choisir c "Que veux-tu installer ?" 1 "Tout Hibou, comme sur un serveur (supervision, tests, relecture, notifications…)" \
      "L’essentiel : chat, documentation, agent de code, sauvegarde (moins de mémoire)" "Choisir un par un"
    case $c in 2) HIBOU_COMPOSANTS=chat,documentation,accueil,sauvegarde ;; 3) choisir_composants ;; *) HIBOU_COMPOSANTS=$COMPOSANTS_DEFAUT ;; esac
  fi
  local moi=${SUDO_USER:-}; moi=$(tr -dc 'a-z0-9-' <<< "${moi,,}"); [[ "$moi" =~ ^[a-z][a-z0-9-]{1,30}$ && "$moi" != root && "$moi" != hibou* ]] || moi=""
  demander nom "Ton identifiant dans Hibou" "$moi" '^[a-z][a-z0-9-]{1,30}$'
  [[ "$nom" != hibou-* ]] || erreur "Les identifiants hibou-… sont réservés." "Relance avec un autre."
  demander_mdp mdp "Ton mot de passe (aussi celui du compte administrateur hibou-admin)"
  mail="$nom@$HIBOU_DOMAINE"
  if [[ -z "${HIBOU_SEUL_DEMO:-}" ]]; then   # Windows : déjà dit et confirmé par installer.ps1
  dire "Hibou va ajouter à cette machine : Docker et les outils NVIDIA pour conteneurs s’ils manquent, /opt/hibou, /srv, ses noms"
  dire "(*.$HIBOU_DOMAINE) dans /etc/hosts et son certificat dans le système, Firefox et Chrome. Rien n’est ouvert au réseau."
  dire "« sudo hibou seul desinstaller » retire tout cela, et seulement cela."
  choisir c "On y va ? (30 à 60 Go à télécharger)" 1 "Installer" "Arrêter ici"
  [[ "$c" == 1 ]] || { note "Rien n’a été modifié."; exit 0; }
  fi

  HIBOU_ADMIN_NOM=hibou-admin HIBOU_ADMIN_MAIL="hibou-admin@$HIBOU_DOMAINE" HIBOU_ADMIN_MDP=$mdp HIBOU_VM_MDP=""
  HIBOU_UTILISATEURS=("$nom|$mail|$mdp|doc,dev|$(cle)")
  HIBOU_CLE_WEBUI=$(cle) HIBOU_CLE_OPENCODE=$(cle) HIBOU_CLE_RELECTEUR=$(cle)
}
seul_ecrire_reponses() {
  local t; t=$(mktemp -d)
  ssh-keygen -q -t ed25519 -N '' -C "hibou@$HIBOU_DOMAINE" -f "$t/vm"; ssh-keygen -q -t ed25519 -N '' -C "hibou-dev@$HIBOU_DOMAINE" -f "$t/agent"
  HIBOU_SSH_VM_B64=$(base64 -w0 < "$t/vm") HIBOU_SSH_VM_PUB=$(cat "$t/vm.pub") HIBOU_SSH_AGENT_B64=$(base64 -w0 < "$t/agent"); rm -rf "$t"
  install -d -m 700 /etc/hibou; [[ -s "$SEUL_PHRASE" ]] || ( umask 077; cle > "$SEUL_PHRASE" ); PHRASE=$(cat "$SEUL_PHRASE")
  ecrire_config "$SEUL_DOSSIER"; ( umask 077; chiffrer_secrets "$SEUL_DOSSIER" "$PHRASE" )
}

seul_installes() { dpkg-query -f '${db:Status-Abbrev} ${Package}\n' -W | sed -n 's/^.i *//p' | sort; }   # sans ceux retirés dont les réglages restent
seul_paquets() {  # Docker et outils manquants ; ce qui est ajouté est noté
  etape "Docker et outils"
  local avant p=() c ctk=""; install -d /etc/apt/keyrings; avant=$(mktemp); seul_installes > "$avant"
  export DEBIAN_FRONTEND=noninteractive
  for c in jq rsync zstd curl git python3 update-ca-certificates:ca-certificates openssl ssh-keygen:openssh-client certutil:libnss3-tools ss:iproute2 chattr:e2fsprogs; do command -v "${c%%:*}" >/dev/null || p+=("${c##*:}"); done
  python3 -c 'import ensurepip' 2>/dev/null || p+=(python3-venv)
  if ! command -v docker >/dev/null; then : > "$SEUL_ETAT/docker"; p+=(docker.io); fi
  c=$(. /etc/os-release; echo "$ID")
  [[ "$c" != debian || ! -f "$SEUL_ETAT/docker" ]] || p+=(docker-cli)   # Debian 13 : la commande « docker » est à part
  if [[ "$c" == debian ]]; then c=docker-compose; else c=docker-compose-v2; fi
  docker compose version >/dev/null 2>&1 || p+=("$c")
  docker buildx version >/dev/null 2>&1 || p+=(docker-buildx)
  if ! command -v nvidia-container-runtime-hook >/dev/null; then
    ctk=1; p+=(nvidia-container-toolkit)
    # Docker ne voit les outils NVIDIA qu’à son démarrage : une relance, dite avant s’il y a d’autres conteneurs.
    if [[ -n "$(docker ps -q 2>/dev/null)" ]]; then
      note "Docker doit être relancé une fois : tes $(docker ps -q | wc -l) conteneur(s) vont s’arrêter ; ceux sans redémarrage automatique resteront arrêtés."
      choisir c "Relancer Docker ?" 1 "Oui" "Non, j’arrête l’installation ici"; [[ "$c" == 1 ]] || exit 0
    fi
  fi
  if (( ${#p[@]} )); then
    apt-get update -qq || erreur "apt n’arrive pas à lire ses dépôts." "Lance « sudo apt-get update » pour voir lequel, corrige, puis relance."
    if [[ -n "$ctk" ]]; then
      command -v curl >/dev/null || apt-get install -y -qq --no-install-recommends curl >/dev/null
      curl -fsSL --retry 3 https://nvidia.github.io/libnvidia-container/gpgkey -o /etc/apt/keyrings/hibou-nvidia-ctk.asc \
        || erreur "Dépôt NVIDIA injoignable." "Vérifie l’accès à nvidia.github.io, puis relance."
      chmod 644 /etc/apt/keyrings/hibou-nvidia-ctk.asc
      echo "deb [signed-by=/etc/apt/keyrings/hibou-nvidia-ctk.asc] $NVIDIA_CTK /" > /etc/apt/sources.list.d/hibou-nvidia-ctk.list
      apt-get update -qq
    fi
    # --no-remove : jamais un paquet de la personne retiré pour en poser un.
    apt-get install -y -qq --no-remove --no-install-recommends "${p[@]}" >/dev/null || erreur "apt refuse l’installation de : ${p[*]}" "Lance à la main pour voir pourquoi : sudo apt-get install --no-remove ${p[*]}"
  fi
  seul_installes | comm -13 "$avant" - >> "$SEUL_ETAT/paquets"; sort -u -o "$SEUL_ETAT/paquets" "$SEUL_ETAT/paquets"; rm -f "$avant"
  [[ -z "$ctk" ]] || systemctl restart docker
  systemctl enable --now docker >/dev/null 2>&1 || true
  c=$(docker compose version --short 2>/dev/null | tr -d v); [[ "$(printf '2.24.4\n%s\n' "$c" | sort -V | head -1)" == 2.24.4 ]] \
    || erreur "Docker Compose ${c:-absent} : il faut 2.24.4 ou plus récent." "Mets à jour le paquet docker-compose-plugin, puis relance."
  seul_noter images node:22-bookworm-slim
  docker run --rm --gpus all node:22-bookworm-slim nvidia-smi -L >/dev/null 2>&1 \
    || erreur "Les conteneurs ne voient pas la carte graphique." "Essaie : sudo docker run --rm --gpus all node:22-bookworm-slim nvidia-smi"
  fait "Docker $(docker version -f '{{.Server.Version}}'), Compose $c, carte vue par les conteneurs."
}

seul_code() {  # copie le script et ses dossiers dans /opt/hibou (rien d’autre n’y est touché)
  [[ "$ICI_HIBOU" != "$SEUL_DOSSIER" ]] || return 0
  install -d -m 755 "$SEUL_DOSSIER"
  local d; for d in amorces charte docs site; do [[ ! -d "$ICI_HIBOU/$d" ]] || rsync -a --delete --no-owner --no-group "$ICI_HIBOU/$d" "$SEUL_DOSSIER/"; done
  install -m 755 "$ICI_HIBOU/hibou" "$ICI_HIBOU/hibou-miroir.py" "$SEUL_DOSSIER/"
}

# Réglages Docker propres à cette machine, relus à chaque installation ou mise à jour.
seul_compose() {
  local a n sites=""; a=$(seul_ports)
  for n in $(noms_dns); do sites+="$n.$DOMAINE, "; done; sites+="$DOMAINE"
  install -d /srv/forgejo /srv/hibou/etat /srv/supervision/prometheus "$SEUL_DOSSIER/apt/ubuntu" /usr/local/lib/hibou/amorces/seul
  [[ -f "$SEUL_DOSSIER/apt/ubuntu/Packages.gz" ]] || : | gzip > "$SEUL_DOSSIER/apt/ubuntu/Packages.gz"   # pas de paquets ici, mais son empreinte est lue
  install -m 644 "$ICI_HIBOU/amorces/seul/seul.sh" /usr/local/lib/hibou/amorces/seul/   # les minuteries lancent cette copie du script
  [[ -f /srv/forgejo/.env ]] || printf 'COMPOSE_FILE=compose.yaml:compose.seul.yaml\n' > /srv/forgejo/.env
  { cat <<EOF
# Généré par Hibou $VERSION_HIBOU (une seule machine).
services:
  caddy:
    ports: !override ["$a:80:80", "$a:443:443"]
    networks: { default: { aliases: [$sites] } }
  forgejo:
    ports: !override ["$a:2222:2222", "127.0.0.1:3000:3000"]
    environment: { SSH_LISTEN_PORT: "2222" }
EOF
    ! composant supervision || cat <<EOF
  node-exporter:   # pas sur le réseau de la machine : son port y serait ouvert à tous
    network_mode: !reset null
    networks: { default: { aliases: [hibou-forge] } }
  prometheus:
    command: !override [--config.file=/etc/prometheus/seul.yml, --storage.tsdb.retention.time=30d]
EOF
  } > /srv/forgejo/compose.seul.yaml
  cat > /srv/hibou/compose.override.yaml <<EOF
# Généré par Hibou $VERSION_HIBOU (une seule machine) : le serveur de modèles rejoint le réseau de la forge.
services:
  priorite:
    ports: !override ["127.0.0.1:8080:8080"]
    networks: { interne: {}, externe: {}, forge: { aliases: [hibou-doc, hibou-dev] } }
  gpu-exporter:$(composant supervision || printf '\n    profiles: [jamais]')
    ports: !override []
    networks: { forge: { aliases: [hibou-carte] } }
  node-exporter: { profiles: [jamais] }   # celui de la forge suffit : même machine
$(! seul_wsl || cat <<'W'
  llama-swap:   # WSL : une carte ne s’y choisit pas par son numéro, toutes sont données
    deploy: { resources: { reservations: { devices: !override [{ driver: nvidia, count: all, capabilities: [gpu] }] } } }
W
)
networks: { forge: { external: true, name: hibou-forge_default } }
EOF
  # Une machine, un serveur de modèles : chaque mesure relevée une seule fois.
  cat > /srv/supervision/prometheus/seul.yml <<EOF
global: { scrape_interval: 30s, evaluation_interval: 30s }
$(composant alertes && echo 'alerting: { alertmanagers: [{ static_configs: [{ targets: ["alertmanager:9093"] }] }] }')
rule_files: [/etc/prometheus/regles.yml]
scrape_configs:
  - { job_name: noeuds, static_configs: [{ targets: ["hibou-forge:9100"], labels: { machine: forge } }] }
  - { job_name: gpu, static_configs: [{ targets: ["hibou-carte:9835"], labels: { machine: doc } }] }
  - { job_name: llm, scrape_interval: 15s, static_configs: [{ targets: ["hibou-doc:8080"], labels: { serveur: doc } }] }
EOF
  # Noms de Hibou pour les navigateurs et les services de cette machine.
  seul_bloc /etc/hosts <<EOF
127.0.0.1 ${sites//,/} hibou-forge hibou-doc hibou-dev
EOF
  # Pare-feu ufw actif : Caddy (conteneur) doit joindre les services de l’hôte sur docker0 (pages réservées, administration).
  if ufw status 2>/dev/null | grep -q '^Status: active' && [[ ! -f $SEUL_ETAT/ufw ]]; then
    ufw allow from 172.16.0.0/12 to 172.17.0.1 port 8092:8094 proto tcp comment 'Hibou' >/dev/null && : > "$SEUL_ETAT/ufw"
  fi
}

# Certificat de Hibou reconnu par le système, Firefox et Chrome de la personne qui installe.
seul_navigateurs() {  # poser | retirer
  local f=/etc/firefox/policies/policies.json c=/etc/firefox/policies/hibou.crt u=${SUDO_USER:-} h b
  [[ -n "$u" ]] || u=$(cat "$SEUL_ETAT/personne" 2>/dev/null || true)
  if [[ "$1" == poser ]]; then
    install -m 644 /srv/hibou/hibou-ca.crt "$SEUL_CA"; update-ca-certificates >/dev/null 2>&1
    # /etc/firefox/policies : lu par le paquet comme par le snap.
    install -d /etc/firefox/policies; install -m 644 "$SEUL_CA" "$c"
    [[ -f "$f" ]] || { echo '{}' > "$f"; : > "$SEUL_ETAT/firefox"; }
    b=$(jq --arg c "$c" '.policies.Certificates.Install = ((.policies.Certificates.Install // []) + [$c] | unique)' "$f") && printf '%s\n' "$b" > "$f" \
      || note "Firefox a déjà des règles que je ne sais pas lire ($f) : ajoute-y le certificat $c à la main."
  else
    rm -f "$SEUL_CA"; update-ca-certificates --fresh >/dev/null 2>&1 || true
    if [[ -f "$SEUL_ETAT/firefox" ]]; then rm -f "$f"
    elif [[ -f "$f" ]]; then
      b=$(jq --arg c "$c" 'if .policies.Certificates.Install then .policies.Certificates.Install -= [$c] else . end
        | if .policies.Certificates.Install == [] then del(.policies.Certificates.Install) else . end | if .policies.Certificates == {} then del(.policies.Certificates) else . end' "$f") && printf '%s\n' "$b" > "$f"
    fi
    rm -f "$c"; rmdir /etc/firefox/policies /etc/firefox 2>/dev/null || true
  fi
  [[ -n "$u" && "$u" != root ]] || return 0
  install -d "$SEUL_ETAT"; echo "$u" > "$SEUL_ETAT/personne"; h=$(getent passwd "$u" | cut -d: -f6)
  for b in "$h/.pki/nssdb" "$h/snap/chromium/current/.pki/nssdb"; do
    if [[ "$1" == poser ]]; then
      [[ -d "$b" || ( "$b" == "$h/.pki/nssdb" && -n "$(command -v google-chrome chromium brave-browser microsoft-edge)" ) ]] || continue
      [[ -f "$b/cert9.db" ]] || runuser -u "$u" -- sh -c 'mkdir -p "$1" && certutil -d "sql:$1" -N --empty-password' - "$b"
      runuser -u "$u" -- certutil -d "sql:$b" -D -n Hibou >/dev/null 2>&1 || true
      runuser -u "$u" -- certutil -d "sql:$b" -A -t C,, -n Hibou -i "$SEUL_CA" >/dev/null 2>&1 || note "Certificat non ajouté à Chrome ($b)."
    elif [[ -f "$b/cert9.db" ]] && command -v certutil >/dev/null; then runuser -u "$u" -- certutil -d "sql:$b" -D -n Hibou >/dev/null 2>&1 || true; fi
  done
}

seul_installer() {
  seul_controles
  if seul_installe && [[ "$ICI_HIBOU" != "$SEUL_DOSSIER" ]]; then seul_mettre_a_jour "$ICI_HIBOU"; return; fi
  if [[ ! -f "$SEUL_DOSSIER/secrets.chiffre" ]]; then seul_materiel; seul_questions; fi   # reprise après une coupure : réponses gardées
  install -d -m 700 "$SEUL_ETAT"; : > "$SEUL_ETAT/debut"
  [[ -z "${SUDO_USER:-}" ]] || echo "$SUDO_USER" > "$SEUL_ETAT/personne"
  # Images déjà là avant Hibou : jamais retirées par la désinstallation.
  [[ -f "$SEUL_ETAT/images-avant" ]] || { docker images --format '{{.Repository}}:{{.Tag}}' 2>/dev/null || true; } > "$SEUL_ETAT/images-avant"
  seul_paquets
  seul_code
  ln -sfn "$SEUL_DOSSIER/hibou" /usr/local/bin/hibou
  [[ -f "$SEUL_DOSSIER/secrets.chiffre" ]] || seul_ecrire_reponses
  exec env HIBOU_IMBRIQUE=1 "$SEUL_DOSSIER/hibou" seul poser
}

seul_poser() {  # dans /opt/hibou : télécharge, installe forge puis le serveur de modèles (HIBOU_MAJ=1 : mise à jour)
  exiger_root
  exec 8>"$SEUL_ETAT/verrou"; flock -n 8 || erreur "Une autre commande « hibou seul » est en cours." "Attends sa fin, puis relance."
  # Sans « || » : il couperait l’arrêt à la première erreur (set -e) dans toute la préparation.
  ( SEUL_PREPARATION=1 HIBOU_PARTIES=extra,images,modeles HIBOU_FORCER=1 HIBOU_ACTUALISER=${HIBOU_ACTUALISER:-}
    for x in $(seul_images_absentes); do unset "IMAGES[$x]"; done; telecharger "$SEUL_DOSSIER" )
  seul_compose
  installer forge "$SEUL_DOSSIER"
  installer doc "$SEUL_DOSSIER"
  etape "Certificat dans le système et les navigateurs"
  seul_navigateurs poser
  echo "$VERSION_HIBOU" > "$SEUL_ETAT/version"
  rm -f "$SEUL_ETAT/maj"
  rm -rf /var/lib/hibou/hibou-[0-9]*/   # archives dépliées par installer.sh : tout est dans /opt/hibou
  # shellcheck disable=SC1091
  source "$SEUL_DOSSIER/config.env"; secrets "$SEUL_DOSSIER"
  ! seul_wsl || return 0   # la suite (adresses, certificat, raccourcis) est faite et dite par installer.ps1
  printf '\n'; fait "Hibou est prêt : https://$DOMAINE"
  dire "Ferme puis rouvre ton navigateur, et connecte-toi avec « ${HIBOU_UTILISATEURS[0]%%|*} »."
  note "Contrôle : sudo hibou seul diagnostic. Rendre la carte à un jeu : sudo hibou seul arreter. Le reste : hibou seul"
}

# ─── Copie, mise à jour, retour ─────────────────────────────────────────────
seul_conteneurs() { docker ps -aq --filter label=com.docker.compose.project=hibou-forge; docker ps -aq --filter label=com.docker.compose.project=hibou-doc; docker ps -aq --filter name='^hibou-'; }
seul_exiger() { exiger_root; seul_installe || erreur "Hibou n’est pas installé seul sur cette machine." "sudo ./hibou seul installer"
  exec 8>"$SEUL_ETAT/verrou"; flock -n 8 || erreur "Une autre commande « hibou seul » est en cours." "Attends sa fin, puis relance."; }

# Refaits depuis /opt/hibou/extra : jamais dans une copie (3 Go).
SEUL_REFAITS=(osv semgrep trivy postes:charte/caddy/accueil/postes)
seul_copier() {  # archive : données et configuration, conteneurs arrêtés le temps de la copie (bases cohérentes), modèles exclus
  local f=$1 marche unites besoin libre ok=0 liste; liste=$(mktemp)
  install -m 600 /dev/null "$f.partiel" || erreur "Je ne peux pas écrire dans $(dirname "$f")."
  { seul_chemins; echo opt/hibou/config.env; echo opt/hibou/secrets.chiffre; } > "$liste"
  besoin=$(cd / && xargs -d '\n' du -skc < "$liste" | tail -1 | cut -f1); libre=$(df -k --output=avail "$(dirname "$f")" | tail -1)
  (( libre > besoin )) || { rm -f "$f.partiel"; erreur "Pas assez de place dans $(dirname "$f") : $(( besoin / 1048576 + 1 )) Go au plus, $(( libre / 1048576 )) libres."; }
  marche=$(docker ps -q --filter name='^hibou-')
  # hibou-admin-hote : c’est lui qui lance cette commande quand elle est demandée depuis la page d’administration.
  unites=$(systemctl list-units --plain --no-legend --state=active 'hibou-*' | awk '$1 !~ /^hibou-(admin-hote|services)[.]/ {print $1}')
  # shellcheck disable=SC2086  # relancés même si la copie échoue ou si on l’interrompt
  # « || true » : avec set -e, un échec dans le piège ferait passer une copie réussie pour ratée.
  if ( trap '[[ -z "$marche" ]] || docker start $marche || true; [[ -z "$unites" ]] || systemctl start $unites || true' EXIT; trap 'exit 1' INT TERM
       [[ -z "$unites" ]] || systemctl stop $unites; [[ -z "$marche" ]] || docker stop -t 30 $marche
       tar -C / --numeric-owner --xattrs --acls --exclude-from=<(for c in "${SEUL_REFAITS[@]}"; do echo "srv/hibou/${c#*:}"; done) -cf - -T "$liste" | zstd -q -T0 -3 -f -o "$f.partiel" \
         && tar --zstd -tf "$f.partiel" | seul_archive_sure ) >/dev/null 2>&1; then ok=1; fi
  rm -f "$liste"
  (( ok )) || { rm -f "$f.partiel"; erreur "Copie impossible : rien n’est changé." "Regarde la place libre (df -h) et le journal de Docker."; }
  mv "$f.partiel" "$f"
}
seul_poser_copie() {  # archive : remplace les données et la configuration par celles de l’archive (conteneurs arrêtés)
  local c; tar --zstd -tf "$1" | seul_archive_sure || erreur "Cette archive n’est pas une sauvegarde de Hibou, ou elle est abîmée : $1"
  systemctl stop 'hibou-*' 2>/dev/null || true
  # shellcheck disable=SC2046
  c=$(seul_conteneurs | sort -u); [[ -z "$c" ]] || docker rm -fv $c >/dev/null
  seul_effacer
  tar -C / --numeric-owner --xattrs --acls --zstd -xpf "$1" || erreur "Archive illisible en cours de route : $1" "Regarde la place libre (df -h), puis relance. État d’avant : $SEUL_ETAT/avant-restauration.tar.zst"
  for c in "${SEUL_REFAITS[@]}"; do
    [[ ! -d "$SEUL_DOSSIER/extra/${c%:*}" ]] || { install -d "/srv/hibou/${c#*:}"; rsync -a "$SEUL_DOSSIER/extra/${c%:*}/" "/srv/hibou/${c#*:}/"; }
  done
  systemctl daemon-reload
}
seul_relancer() {
  local s c; c=$(seul_conteneurs | sort -u)
  # shellcheck disable=SC2086
  if [[ -n "$c" ]]; then docker start $c >/dev/null || erreur "Des conteneurs de Hibou ne démarrent pas." "sudo hibou seul diagnostic les nomme."
  else   # retirés par un retour à la version d’avant
    demarrer /srv/forgejo; demarrer /srv/hibou
    secrets "$SEUL_DOSSIER"; ADMIN=$HIBOU_ADMIN_NOM MDP=$HIBOU_ADMIN_MDP; recherche_installer
  fi
  systemctl reset-failed 'hibou-*' 2>/dev/null || true   # échecs de l’arrêt
  for s in $(cd /etc/systemd/system && ls -d hibou-*.service hibou-*.timer 2>/dev/null); do
    if [[ "$s" == *.timer ]] || grep -q '^Restart=' "/etc/systemd/system/$s"; then systemctl start "$s" 2>/dev/null || true; fi
  done
  seul_attendre
}
seul_attendre() {  # le chat est le dernier prêt : trois minutes au plus
  composant chat || return 0
  local i; for i in $(seq 1 60); do curl -fsS -m 5 -o /dev/null "https://chat.$HIBOU_DOMAINE/health" 2>/dev/null && return 0; sleep 3; done
  note "Le chat met plus de trois minutes à revenir : sudo hibou seul diagnostic dit pourquoi."
}

seul_sauvegarder() {
  seul_exiger
  local d="${1:-}"; [[ -n "$d" ]] || demander d "Dossier de la sauvegarde (un autre disque, si possible)" "" '^/.+'
  [[ -d "$d" ]] || erreur "Le dossier $d n’existe pas." "Branche le disque ou crée le dossier, puis relance."
  d=$(cd "$d" && pwd); [[ ! "$d" =~ ^(/srv/|/opt/hibou|/etc/hibou|/var/lib/(hibou|docker)) ]] || erreur "$d est dans Hibou : la désinstallation l’effacerait." "Choisis un autre dossier."
  etape "Sauvegarde (Hibou s’arrête quelques minutes)"
  local f; f="$d/hibou-$(date +%Y%m%d-%H%M).tar.zst"; seul_copier "$f"; date +%s > "$SEUL_ETAT/sauvegarde"
  seul_attendre
  fait "Sauvegarde : $f ($(du -h "$f" | cut -f1)). Pour la remettre : sudo hibou seul restaurer $f"
  note "Elle contient tes conversations, tes dépôts et les clés de Hibou, en clair : range-la en lieu sûr. Les modèles n’y sont pas."
}

seul_restaurer() {
  seul_exiger
  local f="${1:-}" c v; [[ -f "$f" ]] || erreur "Sauvegarde introuvable : ${f:-aucune donnée}." "sudo hibou seul restaurer /chemin/hibou-….tar.zst"
  tar --zstd -tf "$f" | seul_archive_sure || erreur "Ce fichier n’est pas une sauvegarde de Hibou, ou il est abîmé : $f"
  v=$(tar --zstd -xOf "$f" opt/hibou/config.env | sed -n 's/^# Réponses du menu Hibou \([0-9.]*\).*/\1/p') || erreur "Je ne peux pas lire la configuration de cette sauvegarde : $f"
  [[ -z "$v" || "$(printf '%s\n%s\n' "$v" "$VERSION_HIBOU" | sort -V | tail -1)" == "$VERSION_HIBOU" ]] || erreur "Sauvegarde faite avec Hibou $v, plus récent que celui-ci ($VERSION_HIBOU)." "Mets d’abord Hibou à jour : sudo hibou seul mettre-a-jour"
  [[ "${HIBOU_OUI:-}" == 1 ]] || { choisir c "Remplacer les conversations, dépôts et réglages actuels par ceux de $(basename "$f") ?" 2 "Oui, remplacer (l’état actuel est copié avant)" "Non"; [[ "$c" == 1 ]] || return 0; }
  etape "Copie de l’état actuel"; seul_copier "$SEUL_ETAT/avant-restauration.tar.zst"
  etape "Remise en place"
  # La carte est celle de cette machine, pas celle de la sauvegarde.
  local materiel; materiel=$(grep -E '^HIBOU_(PROFIL_|DOC_|DEV_G|DEV_N|SEUL_CONTEXTE)' "$SEUL_DOSSIER/config.env")
  seul_poser_copie "$f"
  sed -i -E '/^HIBOU_(PROFIL_|DOC_|DEV_G|DEV_N|SEUL_CONTEXTE)/d' "$SEUL_DOSSIER/config.env"; printf '%s\n' "$materiel" >> "$SEUL_DOSSIER/config.env"
  maj_empreintes "$SEUL_DOSSIER" config.env secrets.chiffre
  HIBOU_MAJ=1 exec env HIBOU_IMBRIQUE=1 "$SEUL_DOSSIER/hibou" seul poser
}

seul_garder_avant() {  # données, images, modèles et script d’avant une mise à jour
  local a=$SEUL_ETAT/avant x n=0; rm -rf "$a" /srv/models.avant; install -d -m 700 "$a"
  cp "$SEUL_ETAT/version" "$a/"
  seul_copier "$a/donnees.tar.zst"
  # Images : la version d’avant reste étiquetée hibou-avant/…, sinon Docker pourrait l’effacer.
  docker images --format '{{.Repository}}:{{.Tag}}' | { grep '^hibou-avant/' || true; } | xargs -r docker rmi >/dev/null 2>&1 || true
  while IFS= read -r x; do
    docker image inspect "$x" >/dev/null 2>&1 || continue; n=$((n + 1)); docker tag "$x" "hibou-avant/$n:avant"; echo "$n $x" >> "$a/images"
  done < "$SEUL_ETAT/images"
  cp -al /srv/models /srv/models.avant   # liens : aucune place prise tant que les modèles ne changent pas
  rsync -a --exclude /models --exclude /extra "$SEUL_DOSSIER/" "$a/code/"
  : > "$SEUL_ETAT/maj"   # retiré à la fin : une mise à jour coupée puis relancée ne remplace pas cette copie
}
seul_mettre_a_jour() {  # [dossier de la nouvelle version] ; sans dossier : dernière version publiée, téléchargée et vérifiée
  local neuf="${1:-}" x
  if [[ -z "$neuf" ]]; then exec bash "$SEUL_DOSSIER/site/installer.sh"; fi
  seul_exiger; neuf=$(cd "$neuf" && pwd); x=$(sed -n 's/^VERSION_HIBOU="\(.*\)"/\1/p' "$neuf/hibou")
  [[ "$(printf '%s\n' "$x" "$(cat "$SEUL_ETAT/version")" | sort -V | tail -1)" == "$x" ]] || erreur "Hibou $x est plus ancien que la version installée ($(cat "$SEUL_ETAT/version"))." "Pour revenir en arrière : sudo hibou seul revenir"
  etape "Mise à jour : $(cat "$SEUL_ETAT/version") vers $x"
  dire "Je garde d’abord l’état actuel : « sudo hibou seul revenir » y ramène."
  if [[ -f "$SEUL_ETAT/maj" ]]; then note "Mise à jour reprise : l’état d’avant est déjà gardé."; else seul_garder_avant; fi
  ICI_HIBOU=$neuf seul_code
  HIBOU_ACTUALISER=tout HIBOU_MAJ=1 exec 8>&- env HIBOU_IMBRIQUE=1 "$SEUL_DOSSIER/hibou" seul poser
}

seul_revenir() {
  seul_exiger
  local a=$SEUL_ETAT/avant n x c; [[ -f "$a/donnees.tar.zst" && -f "$a/images" ]] || erreur "Aucune version précédente gardée." "Le retour n’est possible qu’après une mise à jour."
  [[ "${HIBOU_OUI:-}" == 1 ]] || { choisir c "Revenir à Hibou $(cat "$a/version") du $(date -r "$a/donnees.tar.zst" '+%d/%m à %H:%M') ? Ce qui a été fait depuis sera perdu." 2 "Oui, revenir" "Non"; [[ "$c" == 1 ]] || return 0; }
  tar --zstd -tf "$a/donnees.tar.zst" | seul_archive_sure || erreur "La copie d’avant la mise à jour est abîmée : rien n’est changé." "Si tu as une sauvegarde : sudo hibou seul restaurer <fichier>"
  etape "Retour à Hibou $(cat "$a/version")"
  while read -r n x; do docker tag "hibou-avant/$n:avant" "$x"; done < "$a/images"
  rsync -a --delete --exclude /models --exclude /extra "$a/code/" "$SEUL_DOSSIER/"
  if [[ -d /srv/models.avant ]]; then rm -rf /srv/models.retour; cp -al /srv/models.avant /srv/models.retour; rm -rf /srv/models; mv /srv/models.retour /srv/models; fi
  seul_poser_copie "$a/donnees.tar.zst"
  cp "$a/version" "$SEUL_ETAT/version"; rm -f "$SEUL_ETAT/maj"
  fait "Hibou $(cat "$a/version") est revenu, avec ses données d’avant la mise à jour."
  exec 8>&- "$SEUL_DOSSIER/hibou" seul demarrer   # le script de la version revenue recrée ses conteneurs
}

seul_arreter() { seul_exiger; systemctl disable hibou-services >/dev/null 2>&1 || true
  systemctl stop 'hibou-*.timer' >/dev/null 2>&1 || true
  # shellcheck disable=SC2046
  docker stop -t 30 $(docker ps -q --filter name='^hibou-') >/dev/null 2>&1 || true
  fait "Hibou est arrêté : la carte graphique et la mémoire sont libres. Pour le relancer : sudo hibou seul demarrer"; }
seul_demarrer() { seul_exiger; systemctl enable hibou-services >/dev/null 2>&1 || true
  seul_compose   # noms remis dans /etc/hosts si un outil de la machine l’a réécrit
  seul_relancer; fait "Hibou est démarré : https://$DOMAINE"; }

seul_reseau() {  # ouvrir | fermer
  seul_exiger
  case "${1:-}" in ouvrir) HIBOU_SEUL_ACCES=reseau ;; fermer) HIBOU_SEUL_ACCES=poste ;; *) erreur "Dis-moi quoi faire." "sudo hibou seul reseau ouvrir | fermer" ;; esac
  ecrire_config "$SEUL_DOSSIER"; maj_empreintes "$SEUL_DOSSIER" config.env; seul_compose
  (cd /srv/forgejo && docker compose up -d caddy forgejo >/dev/null 2>&1) || erreur "Caddy ou Forgejo ne redémarre pas." "docker compose -f /srv/forgejo/compose.yaml logs --tail 50"
  if [[ "$1" == ouvrir ]]; then
    fait "Hibou répond sur le réseau local (ports 80, 443 et 2222), avec les mêmes comptes."
    note "Les autres machines doivent connaître ses noms : ajoute à leur fichier hosts, avec l’adresse de celle-ci ($(hostname -I | awk '{print $1}')) :"
    note "$(hostname -I | awk '{print $1}') $(for n in $(noms_dns); do printf '%s.%s ' "$n" "$DOMAINE"; done)$DOMAINE"
    note "Puis leur certificat : http://accueil.$DOMAINE"
  else fait "Hibou ne répond plus qu’à cette machine."; fi
}

# ─── Diagnostic ─────────────────────────────────────────────────────────────
seul_diagnostic() {
  exiger_root; seul_installe || erreur "Hibou n’est pas installé seul sur cette machine." "sudo ./hibou seul installer"
  local ko=0 n c e x; DOMAINE=$HIBOU_DOMAINE; secrets "$BUNDLE"
  ligne() { case $1 in ok) printf '  %sOK%s         %s\n' "$SUCCES" "$FIN" "$2" ;; att) printf '  %sAttention%s  %s\n' "$AMBRE" "$FIN" "$2" ;; *) printf '  %sÉchec%s      %s\n' "$DANGER" "$FIN" "$2"; ko=$((ko + 1)) ;; esac; }
  etape "Diagnostic de Hibou $VERSION_HIBOU"
  x=$(docker ps -a --filter name='^hibou-' --format '{{.Names}} {{.State}}' | awk '$2 != "running" {print $1}' | tr '\n' ' ')
  n=$(docker ps -q --filter name='^hibou-' | wc -l)
  if [[ -z "$x" && $n -gt 0 ]]; then ligne ok "$n conteneurs en marche"; else ligne ko "Conteneurs arrêtés : ${x:-tous}. Relance : sudo hibou seul demarrer"; fi
  if x=$(nvidia-smi --query-gpu=name,memory.used,memory.total,temperature.gpu --format=csv,noheader 2>/dev/null); then ligne ok "Carte : ${x//$'\n'/ ; }"; else ligne ko "nvidia-smi ne répond pas. Pilote mis à jour ? Redémarre la machine."; fi
  if docker exec hibou-doc-llama-swap-1 nvidia-smi -L >/dev/null 2>&1; then ligne ok "Le serveur de modèles voit la carte"; else ligne ko "Le serveur de modèles ne voit pas la carte : sudo docker restart hibou-doc-llama-swap-1"; fi
  profil doc; e=$(date +%s%N)
  if curl -fsS -m 300 http://127.0.0.1:8080/v1/chat/completions -H 'Host: hibou-doc' -H "Authorization: Bearer $HIBOU_CLE_WEBUI" -H 'Content-Type: application/json' \
      -d "$(jq -nc --arg m "$PRINCIPAL" '{model:$m,max_tokens:16,messages:[{role:"user",content:"Réponds juste : prêt."}]}')" 2>/dev/null | jq -e '.choices[0].message.content | length > 0' >/dev/null 2>&1
  then ligne ok "$PRINCIPAL répond en $(( ($(date +%s%N) - e) / 1000000 )) ms"; else ligne ko "$PRINCIPAL ne répond pas : sudo docker logs --tail 50 hibou-doc-llama-swap-1"; fi
  for n in $(noms_dns); do
    c=$(curl -s -o /dev/null -m 15 -w '%{http_code}' "https://$n.$DOMAINE/" || true)
    if [[ "$c" =~ ^[234] ]]; then ligne ok "https://$n.$DOMAINE ($c)"; else ligne ko "https://$n.$DOMAINE ne répond pas ($c)$(grep -q '^# >>> Hibou >>>$' /etc/hosts || echo ". Noms absents de /etc/hosts : sudo hibou seul demarrer")"; fi
  done
  if docker exec hibou-forge-caddy-1 wget -q --no-check-certificate -O /dev/null "https://forge.$DOMAINE/api/healthz" 2>/dev/null; then ligne ok "Les conteneurs trouvent forge.$DOMAINE"; else ligne ko "Les conteneurs ne trouvent pas forge.$DOMAINE : connexion unique en panne"; fi
  x=$(ss -Hltn | awk '{print $4}' | grep -vE '^(127\.|\[::1\]|172\.17\.)' | grep -E ':(80|443|2222|3000|8080|8081|9100|9835)$' | tr '\n' ' ' || true)
  if [[ -z "$x" ]]; then ligne ok "Rien d’ouvert au réseau"; elif [[ "${HIBOU_SEUL_ACCES:-poste}" == reseau ]]; then ligne ok "Ouvert au réseau local, à ta demande : $x"; else ligne ko "Ouvert au réseau alors que Hibou est réglé pour cette machine seule : $x"; fi
  x=$(systemctl list-units --failed --plain --no-legend 'hibou-*' | awk '{print $1}' | tr '\n' ' '); [[ -z "$x" ]] && ligne ok "Minuteries et services" || ligne ko "En échec : $x(journalctl -u <nom>)"
  n=$(df --output=avail -BG /srv | tail -1 | tr -dc 0-9); (( n >= 20 )) && ligne ok "$n Go libres" || ligne att "$n Go libres seulement"
  n=$(( ($(date +%s) - $(cat "$SEUL_ETAT/sauvegarde" 2>/dev/null || echo 0)) / 86400 )); (( n <= 31 )) && ligne ok "Dernière sauvegarde il y a $n jour(s)" || ligne att "Aucune sauvegarde depuis un mois : sudo hibou seul sauvegarder /chemin"
  (( ko == 0 )) && fait "Tout va bien." || { note "$ko contrôle(s) en échec."; return 1; }
}

# ─── Désinstallation ────────────────────────────────────────────────────────
seul_desinstaller() {
  exiger_root
  [[ -d "$SEUL_ETAT" ]] || erreur "Hibou n’est pas installé seul sur cette machine : rien à retirer."
  local c x p=()
  if [[ "${HIBOU_OUI:-}" != 1 ]]; then
    dire "Tes conversations, tes dépôts, les modèles et tous les réglages de Hibou vont être effacés de cette machine."
    choisir c "Que veux-tu faire ?" 3 "Tout effacer" "Garder une sauvegarde, puis tout effacer" "Ne rien toucher"
    case $c in 3) return 0 ;; 2) seul_sauvegarder "" ;; esac
  fi
  # À partir d’ici, chaque étape est faite même si la précédente échoue : une installation interrompue se retire aussi.
  set +e
  etape "Désinstallation"
  for x in $(cd /etc/systemd/system && ls -d hibou-*.timer hibou-*.service 2>/dev/null); do systemctl disable --now "$x" >/dev/null 2>&1; done
  local docker_la=""; systemctl start docker >/dev/null 2>&1; docker info >/dev/null 2>&1 && docker_la=1
  if [[ -n "$docker_la" ]]; then
    { seul_conteneurs; docker network inspect -f '{{range $k, $v := .Containers}}{{$k}} {{end}}' hibou-forge_default 2>/dev/null | tr ' ' '\n'; } | grep . | sort -u | xargs -r docker rm -fv >/dev/null 2>&1
    docker volume ls -q | grep -E '^hibou-(forge|doc)_' | xargs -r docker volume rm >/dev/null 2>&1
    docker network ls --format '{{.Name}}' | grep -E '^hibou-(forge|doc)_' | xargs -r docker network rm >/dev/null 2>&1
    # Images de Hibou, sauf celles d’avant et celles qu’un autre conteneur utilise (docker rmi les refuse).
    { cat "$SEUL_ETAT/images" 2>/dev/null; docker images --format '{{.Repository}}:{{.Tag}}' | grep '^hibou-avant/'; } | sort -u \
      | grep -vxFf <(cat "$SEUL_ETAT/images-avant" 2>/dev/null; echo -) | while IFS= read -r x; do docker rmi "$x" >/dev/null 2>&1; done
    fait "Conteneurs, volumes, réseaux et images de Hibou retirés."
  fi
  seul_navigateurs retirer
  seul_bloc /etc/hosts retirer < /dev/null
  [[ ! -f "$SEUL_ETAT/ufw" ]] || ufw delete allow from 172.16.0.0/12 to 172.17.0.1 port 8092:8094 proto tcp >/dev/null 2>&1
  fait "Noms, certificat et réglages des navigateurs retirés."
  # Paquets ajoutés : ceux dont rien d’autre ne dépend, et Docker seulement si plus personne ne s’en sert.
  if [[ -s "$SEUL_ETAT/paquets" ]]; then
    mapfile -t p < <(while IFS= read -r x; do dpkg -s "$x" >/dev/null 2>&1 && echo "$x"; done < "$SEUL_ETAT/paquets")
    local garde_docker=""
    if [[ -f "$SEUL_ETAT/docker" && -n "$docker_la" ]]; then
      { [[ -n "$(docker ps -aq)" ]] || [[ -n "$(docker volume ls -q)" ]]; } && garde_docker=1
    fi
    if [[ -n "$garde_docker" ]]; then
      note "Docker reste : d’autres conteneurs ou volumes que ceux de Hibou s’en servent."
      # shellcheck disable=SC2207
      p=($(printf '%s\n' "${p[@]}" | grep -vE '^(docker|containerd|runc|pigz|iptables|libip|libnf|libnetfilter|bridge-utils|tini|libsubid)'))
    fi
    # Tant qu’apt voudrait retirer un paquet qui n’est pas de la liste, celui qui l’entraîne reste.
    while (( ${#p[@]} )); do
      x=$(LC_ALL=C apt-get -s purge "${p[@]}" 2>/dev/null | awk '/^(Remv|Purg)/ {print $2}' | sort -u | grep -vxFf <(printf '%s\n' "${p[@]}") | head -1)
      [[ -n "$x" ]] || break
      c=$(LC_ALL=C apt-cache depends --installed --recurse --no-recommends --no-suggests --no-conflicts --no-breaks --no-replaces --no-enhances "$x" 2>/dev/null | grep -E '^[a-z0-9]' | sort -u)
      # shellcheck disable=SC2207
      p=($(printf '%s\n' "${p[@]}" | grep -vxFf <(printf '%s\n' "$c" "$x")))
      note "Gardé, car $x en a besoin : paquets dont il dépend."
    done
    if (( ${#p[@]} )); then
      DEBIAN_FRONTEND=noninteractive apt-get purge -y -qq "${p[@]}" >/dev/null 2>&1 && fait "Paquets ajoutés par Hibou retirés (${#p[@]})." \
        || note "apt n’a pas retiré : ${p[*]}. À la main : sudo apt-get purge ${p[*]}"
    fi
    if [[ -f "$SEUL_ETAT/docker" && -z "$garde_docker" ]] && ! command -v dockerd >/dev/null; then rm -rf /var/lib/docker /var/lib/containerd /etc/docker; fi
  fi
  rm -f /etc/apt/sources.list.d/hibou-nvidia-ctk.list /etc/apt/keyrings/hibou-nvidia-ctk.asc
  seul_effacer
  rm -rf "$SEUL_DOSSIER" /srv/models /srv/models.avant /srv/models.precedent /var/lib/hibou
  rm -f /usr/local/bin/hibou
  systemctl daemon-reload; systemctl reset-failed 'hibou-*' 2>/dev/null
  set -e
  printf '\n'; fait "Hibou est désinstallé. Ton pilote NVIDIA et tes fichiers n’ont pas été touchés."
  ! command -v docker >/dev/null || note "Docker garde un cache de construction : « docker builder prune » le vide (il peut aussi contenir le tien)."
}

seul_aide() {
  cat <<EOF
  ${GRAS}${BRUME}Hibou sur cette machine${FIN}
    sudo hibou seul installer               Installe Hibou ici (Ubuntu 26.04 ou Debian 13, carte NVIDIA), ou reprend une installation coupée.
    sudo hibou seul diagnostic              Contrôle tout, sans rien changer.
    sudo hibou seul arreter | demarrer      Rend la carte et la mémoire, puis relance Hibou.
    sudo hibou seul sauvegarder [dossier]   Conversations, dépôts et réglages dans un fichier.
    sudo hibou seul restaurer <fichier>     Remet une sauvegarde (l’état actuel est copié avant).
    sudo hibou seul mettre-a-jour           Dernière version publiée ; l’actuelle est gardée.
    sudo hibou seul revenir                 Revient à la version d’avant, avec ses données.
    sudo hibou seul reseau ouvrir | fermer  Répond au réseau local, ou à cette machine seule (réglage de départ).
    sudo hibou seul desinstaller            Retire tout ce que Hibou a ajouté, et seulement cela.
EOF
}
seul() {
  local a="${1:-aide}"; (( $# == 0 )) || shift
  umask 022   # celui de la personne peut être plus ouvert (sudo le garde) : /srv et /opt/hibou n’en dépendent pas
  case "$a" in
    installer) seul_installer ;; poser) seul_poser ;; diagnostic) seul_diagnostic ;; arreter) seul_arreter ;; demarrer) seul_demarrer ;;
    sauvegarder) seul_sauvegarder "$@" ;; restaurer) seul_restaurer "$@" ;; mettre-a-jour) seul_mettre_a_jour "$@" ;; revenir) seul_revenir ;;
    reseau) seul_reseau "$@" ;; desinstaller) seul_desinstaller ;; autotest) seul_autotest ;; aide) seul_aide ;;
    *) erreur "Action inconnue : $a." "hibou seul, pour voir la liste" ;;
  esac
}
