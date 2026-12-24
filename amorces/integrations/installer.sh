#!/bin/bash
# Hibou : « Demander à Hibou » dans LibreOffice, Edge et Firefox ESR. Lancer :
#   (curl -fsSL http://accueil.@DOMAINE@/integrations/installer.sh || wget -qO- http://accueil.@DOMAINE@/integrations/installer.sh) | bash
# Tout vient de la page d’accueil de Hibou, rien d’Internet. Relancer met à jour. Retirer : … | bash -s -- retirer
set -eu
echo "Hibou · Tes données restent chez toi. Tes IA aussi."
conf=${XDG_CONFIG_HOME:-$HOME/.config}/hibou
unopkg=$(command -v unopkg || ls -d /opt/libreoffice*/program/unopkg /usr/lib/libreoffice/program/unopkg 2>/dev/null | tail -1 || true)
edge=$(command -v microsoft-edge-stable || command -v microsoft-edge || true)
firefox=$(command -v firefox-esr || command -v firefox || true)
root() { if [ "$(id -u)" = 0 ]; then "$@"; else sudo "$@"; fi; }
lo_ferme() {
  while pgrep -x soffice.bin >/dev/null 2>&1; do read -rp 'LibreOffice est ouvert : enregistre, ferme-le, puis appuie sur Entrée. ' _ < /dev/tty; done
}
politique_firefox() {  # ajouter | retirer : /etc/firefox/policies/policies.json, sans toucher aux autres réglages
  root python3 -I - "$1" <<'PY'
import json, os, sys
f = "/etc/firefox/policies/policies.json"; os.makedirs(os.path.dirname(f), exist_ok=True)
j = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
p = j.setdefault("policies", {})
if sys.argv[1] == "ajouter":
    p.setdefault("ExtensionSettings", {})["@FIREFOX@"] = {"installation_mode": "force_installed", "install_url": "https://accueil.@DOMAINE@/integrations/navigateur/hibou-firefox.xpi"}
    p.setdefault("Preferences", {})["xpinstall.signatures.required"] = {"Value": False, "Status": "default"}
    c = p.setdefault("Certificates", {}).setdefault("Install", [])
    if "/etc/firefox/policies/hibou-ca.crt" not in c: c.append("/etc/firefox/policies/hibou-ca.crt")
else:
    p.get("ExtensionSettings", {}).pop("@FIREFOX@", None)
    p.get("Preferences", {}).pop("xpinstall.signatures.required", None)
    c = p.get("Certificates", {}).get("Install", [])
    if "/etc/firefox/policies/hibou-ca.crt" in c: c.remove("/etc/firefox/policies/hibou-ca.crt")
with open(f + ".n", "w", encoding="utf-8") as s: json.dump(j, s, ensure_ascii=False, indent=2)
os.chmod(f + ".n", 0o644); os.replace(f + ".n", f)
PY
}

if [ "${1:-}" = retirer ]; then
  if [ -n "$unopkg" ] && "$unopkg" list 2>/dev/null | grep -q fr.hibou.libreoffice; then lo_ferme; "$unopkg" remove fr.hibou.libreoffice; echo "LibreOffice : extension retirée."; fi
  rm -f "$conf/libreoffice.cle"
  if [ -f /etc/opt/edge/policies/managed/hibou.json ]; then root rm -f /etc/opt/edge/policies/managed/hibou.json; echo "Edge : extension retirée au prochain démarrage."; fi
  if grep -q '@FIREFOX@' /etc/firefox/policies/policies.json 2>/dev/null; then politique_firefox retirer; root rm -f /etc/firefox/policies/hibou-ca.crt; echo "Firefox : extension retirée au prochain démarrage."; fi
  exit 0
fi

t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
tele() { if command -v curl >/dev/null 2>&1; then curl -fsS "${@:3}" -o "$2" "$1"; else wget -q "${@:3}" -O "$2" "$1"; fi; }
tele "http://accueil.@DOMAINE@/hibou-ca.crt" "$t/ca"
emp=$(sed '/-----/d' "$t/ca" | tr -d '\r\n' | base64 -d | sha256sum | cut -c1-64 | tr a-f A-F | sed 's/../&:/g; s/:$//')
[ "$emp" = "@EMPREINTE@" ] || { echo "Empreinte inattendue ($emp) : certificat refusé, rien n’est installé."; exit 1; }
echo "Certificat de Hibou, empreinte SHA-256 : $emp (la même que sur la page d’accueil)"
ca=--cacert; command -v curl >/dev/null 2>&1 || ca=--ca-certificate
[ -n "$unopkg$edge$firefox" ] || { echo "Ni LibreOffice, ni Edge, ni Firefox sur ce poste : rien à installer."; exit 0; }

if [ -n "$unopkg" ]; then
  echo "LibreOffice : ta clé personnelle est demandée à la forge avec ton compte."
  read -rp 'Identifiant de la forge : ' nom < /dev/tty
  read -rsp 'Mot de passe (ou jeton) de la forge : ' mdp < /dev/tty; echo > /dev/tty
  umask 077; mkdir -p "$conf"
  # Identifiants jamais en argument (ni historique, ni liste des processus) : fichier temporaire 600
  if [ "$ca" = --cacert ]; then
    q=${mdp//\\/\\\\}; printf 'user = "%s:%s"\n' "$nom" "${q//\"/\\\"}" > "$t/auth"
    code=$(curl -sS -K "$t/auth" --cacert "$t/ca" -o "$t/cle" -w '%{http_code}' "https://accueil.@DOMAINE@/integrations/cle") || code=000
  else
    printf 'user=%s\npassword=%s\nauth_no_challenge=on\n' "$nom" "$mdp" > "$t/auth"; code=200
    WGETRC="$t/auth" wget -q --content-on-error --ca-certificate="$t/ca" -O "$t/cle" "https://accueil.@DOMAINE@/integrations/cle" || code=000
  fi
  mdp=; q=; rm -f "$t/auth"
  if [ "$code" = 200 ]; then
    sed -n 's/.*"cle": *"\(sk-[^"]*\)".*/\1/p' "$t/cle" > "$conf/libreoffice.cle"; cp "$t/ca" "$conf/hibou-ca.crt"; umask 022
    tele "https://accueil.@DOMAINE@/integrations/libreoffice/hibou.oxt" "$t/hibou.oxt" "$ca" "$t/ca"
    lo_ferme
    if "$unopkg" add --force --suppress-license "$t/hibou.oxt"; then echo "LibreOffice : prêt. Le menu Hibou est dans Writer et Calc."
    else echo "LibreOffice : extension refusée (message ci-dessus)."; fi
  else
    umask 022; e=$(sed -n 's/.*"erreur": *"\([^"]*\)".*/\1/p' "$t/cle" 2>/dev/null || true)
    echo "LibreOffice : non installé. ${e:-La page d’accueil de Hibou ne répond pas.}"
  fi
fi

if [ -n "$edge$firefox" ]; then
  read -rp "Installer l’extension du navigateur pour tous les comptes de ce poste (sudo) ? [O/n] " r < /dev/tty
  case "$r" in n*|N*) edge=; firefox= ;; esac
fi
if [ -n "$edge" ]; then
  printf '{"ExtensionInstallForcelist": ["%s"], "CACertificates": ["%s"]}\n' "@EDGE@;https://accueil.@DOMAINE@/integrations/navigateur/edge.xml" "@CA_DER@" > "$t/edge.json"
  root install -D -m 644 "$t/edge.json" /etc/opt/edge/policies/managed/hibou.json
  echo "Edge : l’extension arrive au prochain démarrage."
fi
if [ -n "$firefox" ]; then
  if ! "$firefox" --version 2>/dev/null | grep -qi esr; then echo "Firefox : version ordinaire, qui refuse une extension non signée par Mozilla. Prends Firefox ESR, puis relance."
  elif ! command -v python3 >/dev/null 2>&1; then echo "Firefox : python3 manque pour compléter sa configuration. Installe-le, puis relance."
  else
    root install -D -m 644 "$t/ca" /etc/firefox/policies/hibou-ca.crt; politique_firefox ajouter
    echo "Firefox : l’extension arrive au prochain démarrage."
  fi
fi
