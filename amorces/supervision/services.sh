#!/bin/bash
# Hibou : le chat, la forge, l’agent et la documentation répondent-ils ? Chaque minute sur forge (hibou-services.timer) : un appel
# à chacun par Caddy, comme une personne, et le résultat dans Prometheus (alerte ServiceArrete).
# Usage : hibou-services <domaine> <fichier .prom> forge [chat] [agent] [documentation] [images=<adresse de doc>] [alertes]
# « alertes » : heure du dernier passage où Prometheus, Alertmanager et ntfy ont répondu, lue par doc et dev (secours.sh).
set -uo pipefail
domaine=$1 sortie=$2; shift 2
code() { curl -sk -o /dev/null -m 10 -w '%{http_code}' --resolve "$1.$domaine:443:127.0.0.1" "https://$1.$domaine$2"; }
note() {  # service détail commande… : 1 si la commande réussit, au second essai compris
  local s=$1 d=$2 v=0; shift 2
  if "$@" || { sleep 2; "$@"; }; then v=1; fi
  printf 'hibou_service_actif{service="%s",detail="%s"} %s\n' "$s" "$d" "$v"
}
repond() { [[ "$(code "$1" "$2")" == 200 ]]; }
connexion() { [[ "$(code "$1" /)" == [23]?? ]]; }   # page servie, ou renvoi vers la connexion (oauth2-proxy arrêté : 502)
pages() { [[ -s /srv/docs-site/index.html ]] && systemctl is-active --quiet hibou-docs-acces; }   # sans ce service, chaque page répond 502
comfyui() { curl -fsS -o /dev/null -m 10 "http://$1:8188/system_stats"; }
chaine() {  # une alerte irait-elle jusqu’au bout ?
  docker exec hibou-forge-prometheus-1 wget -qO /dev/null -T 5 http://localhost:9090/-/ready \
    && docker exec hibou-forge-alertmanager-1 wget -qO /dev/null -T 5 http://localhost:9093/-/ready \
    && docker exec hibou-forge-ntfy-1 wget -qO /dev/null -T 5 http://localhost/v1/health
}
vie=${HIBOU_VIE:-/srv/hibou/charte/caddy/accueil/alertes.txt}
instance() {  # conteneur OpenCode d’une personne
  local ip; ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$1") && [[ -n "$ip" ]] \
    && curl -fsS -o /dev/null -m 10 "http://$ip:4096/"
}
{
  for s in "$@"; do
    case $s in
      forge) note "La forge" "" repond forge /api/healthz ;;
      chat) note "Le chat" "" repond chat /health ;;
      documentation) note "La documentation" "" connexion docs; note "La documentation" " (pages du site)" pages ;;
      images=*) note "La création d’images" "" comfyui "${s#images=}" ;;   # N912 : ComfyUI de doc, quand il est installé
      agent)
        note "L’agent de code" "" connexion code
        for c in $(docker ps -a --filter name=^hibou-forge-opencode- --format '{{.Names}}'); do
          n=${c#hibou-forge-opencode-}; note "L’agent de code" " de ${n%-1}" instance "$c"
        done ;;
      alertes) [[ -s "$vie" ]] || echo 0 > "$vie"; ! chaine || date +%s > "$vie"; chmod 644 "$vie" ;;
    esac
  done
  echo "hibou_services_timestamp $(date +%s)"
} > "$sortie.tmp" 2>/dev/null
chmod 644 "$sortie.tmp" && mv "$sortie.tmp" "$sortie"
