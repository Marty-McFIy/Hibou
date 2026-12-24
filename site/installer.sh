#!/usr/bin/env bash
# Hibou : installation en ligne en une commande, en root :
#   curl -fsSL https://marty-mcfiy.github.io/Hibou/installer.sh | bash          sur l'hôte Proxmox qui portera forge
#   curl -fsSL https://marty-mcfiy.github.io/Hibou/installer.sh | sudo bash     sur une machine Ubuntu 26.04 ou Debian 13
# Une version précise :  curl -fsSL …/installer.sh | HIBOU_VERSION=0.25.0 bash
# Le script télécharge l'archive de la version publiée, vérifie son empreinte et ses signatures (ed25519, et ML-DSA-87 si
# OpenSSL la connaît) avec les clés publiques écrites ci-dessous, puis lance « hibou en-ligne » (Proxmox)
# ou « hibou seul installer » (Ubuntu, Debian ; installe ou met à jour). Au moindre écart, il
# s'arrête sans rien exécuter de l'archive. Tout est dans des fonctions, appelées à la dernière ligne : un téléchargement
# coupé n'exécute rien. Les questions sont posées au terminal (/dev/tty), même quand le script arrive par un tube.
set -euo pipefail

DEPOT="Marty-McFIy/Hibou"
SIGNATAIRES='hibou-releases namespaces="file,git" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIN4nqA95MTMCQS9vZ8a1nFNdRCdlCB2kk6Eh2ROqSN2A'
CLE_MLDSA='-----BEGIN PUBLIC KEY-----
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
a8/DAtwyZvESHUfj01gR1+ZVB2xfMQ==
-----END PUBLIC KEY-----'

# Mêmes couleurs que le script hibou : jetons ambre, succes, danger et pierre de charte/tokens.json (Nuit).
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
  AMBRE=$'\033[38;2;242;181;68m'; SUCCES=$'\033[38;2;92;200;184m'; DANGER=$'\033[38;2;240;135;107m'; PIERRE=$'\033[38;2;138;147;166m'; FIN=$'\033[0m'
else AMBRE=""; SUCCES=""; DANGER=""; PIERRE=""; FIN=""; fi
dire()    { printf '%s▸%s %s\n' "$AMBRE" "$FIN" "$*"; }
fait()    { printf '  %sFait%s  %s\n' "$SUCCES" "$FIN" "$*"; }
arreter() { printf '\n  %sErreur%s  %s\n' "$DANGER" "$FIN" "$1" >&2; [ -n "${2:-}" ] && printf '  %s%s%s\n' "$PIERRE" "$2" "$FIN" >&2; exit 1; }

# Vérifie l'archive $1 avec $1.sha256, $1.sig et $1.sig.mldsa ; signataires et clé ML-DSA en $2 et $3 (pour l'autotest).
verifier_archive() {
  local a="$1" sig="${2:-$SIGNATAIRES}" pem="${3:-$CLE_MLDSA}" d n
  d=$(dirname "$a"); n=$(basename "$a")
  [ "$(awk '{print $2}' "$a.sha256" | sed 's|^\*||; s|.*/||')" = "$n" ] || { echo "empreinte d'un autre fichier"; return 1; }
  (cd "$d" && sha256sum -c --quiet "$n.sha256" >/dev/null 2>&1) || { echo "empreinte différente"; return 1; }
  ssh-keygen -Y verify -f <(printf '%s\n' "$sig") -I hibou-releases -n file -s "$a.sig" < "$a" >/dev/null 2>&1 \
    || { echo "signature ed25519 invalide"; return 1; }
  if openssl list -public-key-algorithms 2>/dev/null | grep -qi 'ml-dsa-87'; then
    openssl pkeyutl -verify -rawin -pubin -inkey <(printf '%s\n' "$pem") -in "$a" -sigfile "$a.sig.mldsa" >/dev/null 2>&1 \
      || { echo "signature ML-DSA-87 invalide"; return 1; }
    echo "ed25519 + ML-DSA-87"
  else
    echo "ed25519 (OpenSSL trop ancien pour ML-DSA)"
  fi
}

principal() {
  [ "$(id -u)" = 0 ] || arreter "Lance-moi en root." "curl -fsSL https://marty-mcfiy.github.io/Hibou/installer.sh | sudo bash"
  local seul="" c
  if [ ! -f /etc/pve/.version ]; then
    case "$(. /etc/os-release 2>/dev/null; echo "${ID:-} ${VERSION_ID:-}")" in
      "ubuntu 26.04"|"debian 13") seul=1 ;;
      *) arreter "Hibou ne s'installe pas sur ce système." "Il faut Proxmox VE 8 ou 9, Ubuntu 26.04 ou Debian 13." ;;
    esac
  fi
  for c in curl tar sha256sum ssh-keygen; do command -v "$c" >/dev/null || arreter "Commande absente : $c." "apt install $([ "$c" = ssh-keygen ] && echo openssh-client || echo "$c")"; done
  [ -r /dev/tty ] || arreter "Pas de terminal pour poser les questions." "Lance la commande dans une console ou une session SSH."
  curl -fsS -m 20 -o /dev/null "https://api.github.com" || arreter "Cette machine n'accède pas à Internet (GitHub injoignable)." \
    "L'installation en ligne en a besoin. Sans Internet : archive et disque de transport (voir docs/installation.md)."
  local v="${HIBOU_VERSION:-}" dest=/var/lib/hibou t libre
  if [ -z "$v" ]; then
    v=$(curl -fsS -m 20 "https://api.github.com/repos/$DEPOT/releases/latest" | sed -n 's/.*"tag_name": *"v\([^"]*\)".*/\1/p' | head -1)
    [ -n "$v" ] || arreter "Je ne trouve pas la dernière version publiée." "Donne-la : HIBOU_VERSION=0.25.0"
  fi
  case "$v" in *[!0-9.]*|"") arreter "Version invalide : $v." "Exemple : HIBOU_VERSION=0.25.0" ;; esac
  install -d -m 750 "$dest"
  libre=$(df -Pk "$dest" | awk 'NR==2 {print int($4/1048576)}')
  [ "$libre" -ge 5 ] || arreter "Place insuffisante dans $dest (${libre} Go libres)." "Il faut au moins 5 Go ici ; les modèles et les images demandent davantage."
  dire "Hibou $v : téléchargement et vérification"
  t=$(mktemp -d "$dest/.amorce.XXXXXX")
  local a="$t/hibou-$v.tar.gz" u="https://github.com/$DEPOT/releases/download/v$v/hibou-$v.tar.gz" f r
  for f in "" .sha256 .sig .sig.mldsa; do
    curl -fsSL -m 300 -o "$a$f" "$u$f" || { rm -rf "$t"; arreter "Téléchargement impossible : hibou-$v.tar.gz$f." "Vérifie la version (page Releases du dépôt)."; }
  done
  r=$(verifier_archive "$a") || { rm -rf "$t"; arreter "Archive refusée : $r. Rien n'a été exécuté." "Réessaie ; si ça recommence, signale-le."; }
  fait "Empreinte et signature vérifiées ($r)."
  rm -rf "$dest/hibou-$v"; tar -xzf "$a" -C "$dest" || { rm -rf "$t"; arreter "Archive illisible."; }
  rm -rf "$t"
  fait "Hibou $v dans $dest/hibou-$v."
  cd "$dest/hibou-$v"
  if [ -n "$seul" ]; then
    [ -f amorces/seul/seul.sh ] || arreter "Hibou $v ne s'installe que sur Proxmox." "L'installation sur Ubuntu et Debian commence avec Hibou 0.29.0."
    exec ./hibou seul installer < /dev/tty
  fi
  dire "Installation en ligne (hibou en-ligne)"
  exec ./hibou en-ligne < /dev/tty
}

[ "${HIBOU_AMORCE_SOURCE:-}" = 1 ] || principal "$@"
