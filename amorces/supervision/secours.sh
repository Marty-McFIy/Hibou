#!/bin/bash
# Hibou : forge est-elle debout, et ses alertes partent-elles ? Chaque minute sur doc et dev (hibou-secours.timer). Les alertes
# ordinaires partent de forge : quand elle tombe, celle-ci part d’ici, dans le ntfy de secours de la VM (sujet « forge »).
# Usage : hibou-secours [essai] ; domaine, adresse de forge et conteneur ntfy : /etc/hibou/secours.conf
set -uo pipefail
# shellcheck disable=SC1090
source "${HIBOU_SECOURS_CONF:-/etc/hibou/secours.conf}"   # domaine, ip, conteneur
etat_f=${HIBOU_SECOURS_ETAT:-/srv/hibou/etat/secours} maintenant=$(date +%s)
publier() {  # priorité titre texte ; le jeton d’écriture reste dans le conteneur
  docker exec "$conteneur" sh -c 'NTFY_TOKEN="$HIBOU_JETON" exec ntfy publish --quiet --priority "$1" --title "$2" http://localhost/forge "$3"' - "$@" > /dev/null
}
if [[ "${1:-}" == essai ]]; then
  publier default "Hibou · essai" "Si tu lis ceci, tu seras prévenu quand forge tombera." && echo "Message d’essai envoyé (sujet forge)."; exit
fi
# Forge allumée : Caddy répond, même par une erreur (un seul service arrêté est annoncé par forge elle-même, ServiceArrete).
mesurer() {  # → ok, muette (ses alertes ne partent plus) ou arretee
  local vie
  [[ "$(curl -sk -o /dev/null -m 10 -w '%{http_code}' --resolve "forge.$domaine:443:$ip" "https://forge.$domaine/")" != 000 ]] || { echo arretee; return; }
  # alertes.txt : heure du dernier contrôle réussi de la chaîne d’alerte (services.sh) ; absent sans supervision ou avant cette version.
  vie=$(curl -fs -m 10 --resolve "accueil.$domaine:80:$ip" "http://accueil.$domaine/alertes.txt") || vie=""
  if [[ "$vie" =~ ^[0-9]+$ ]] && (( maintenant - vie > 600 )); then echo muette; else echo ok; fi
}
mesure=$(mesurer)
avant=ok depuis=0 annonce=0
[[ ! -s "$etat_f" ]] || read -r avant depuis annonce < "$etat_f"
if [[ "$mesure" == ok ]]; then
  if (( annonce )); then
    publier default "Hibou · forge est revenue" "Forge répond de nouveau et ses alertes repartent, après $(( (maintenant - depuis + 59) / 60 )) minutes." || exit 1   # réessayé à la minute suivante
  fi
  echo "ok $maintenant 0" > "$etat_f"; exit
fi
[[ "$avant" != ok ]] || { depuis=$maintenant; annonce=0; }
if (( maintenant - depuis >= 300 && maintenant - annonce >= 4 * 3600 )); then
  minutes=$(( (maintenant - depuis) / 60 )) titre="Hibou · forge est en panne"
  if [[ "$mesure" == muette ]]; then
    titre="Hibou · alertes de forge coupées"
    texte="Forge répond, mais ses alertes ne partent plus depuis $minutes minutes : une panne passerait inaperçue. Sur forge : docker ps -a, puis journalctl -u hibou-services."
  elif ping -c 1 -W 3 "$ip" > /dev/null 2>&1; then
    texte="Forge ne répond plus depuis $minutes minutes, mais sa machine répond au réseau : ses services sont arrêtés. Sur l’hôte de forge : hibou diagnostic."
  else
    texte="Forge ne répond plus depuis $minutes minutes, ni sa machine : VM arrêtée, hôte éteint ou réseau coupé. Sur l’hôte de forge : qm list, puis qm start si elle est arrêtée."
  fi
  if publier urgent "$titre" "$texte Si une mise à jour ou une restauration est en cours, attends qu’elle finisse."; then annonce=$maintenant; fi
fi
echo "$mesure $depuis $annonce" > "$etat_f"
