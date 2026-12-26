#!/bin/bash
# Hibou : relevé d'une machine pour le rapport de panne (N704). Lecture seule. Lancé en root par « hibou diagnostic --panne » :
# releve.sh hote <numéros de VM> sur l'hôte Proxmox, releve.sh vm dans chaque VM. La sortie passe ensuite par anonymiser.py.
# Jamais lus : fichiers de configuration, variables des conteneurs, base du chat. Des journaux et des états seulement.
export LC_ALL=C.UTF-8
ERREURS='error|erreur|warn|fatal|panic|traceback|exception|fail|échec|killed|out of memory|refus|denied|timed? ?out|unable|cannot|unhealthy'
titre() { printf '\n== %s\n' "$*"; }
# voir <titre> <lignes gardées> <commande…> : chaque commande a 30 s ; lignes coupées à 300 caractères.
voir() {
  local t=$1 n=$2 s; shift 2
  titre "$t"
  s=$(timeout 30 bash -c "$*" 2>&1 | tail -n "$n" | cut -c1-300)
  printf '%s\n' "${s:-(rien)}"
}
commun() {
  voir "Système" 20 'uname -r; grep PRETTY_NAME /etc/os-release; uptime; free -m; df -h --output=size,used,avail,pcent,target -x tmpfs -x overlay -x devtmpfs -x efivarfs'
  voir "Démarrages" 6 'journalctl --list-boots --no-pager'
  voir "Services en échec" 20 'systemctl --failed --no-legend --plain'
  voir "Minuteries de Hibou" 40 "systemctl list-timers 'hibou-*' --all --no-legend --no-pager"
  local u
  for u in $(systemctl --failed --no-legend --plain 2>/dev/null | awk '{print $1}' | head -8); do
    voir "Journal de $u" 40 "journalctl -u '$u' -n 40 --no-pager -o short-iso"
  done
  voir "Noyau : cartes, mémoire, disques" 60 "journalctl -k -b --no-pager -o short-iso | grep -iE 'nvrm|xid|nvidia|vfio|iommu|dmar|aer:|pcie bus|oom|out of memory|i/o error|ext4-fs error|segfault|hung task|call trace'"
  voir "Journal du système depuis le démarrage (erreurs)" 80 'journalctl -b -p err --no-pager -o short-iso | grep -v pam_unix'
}
case "${1:-}" in
  hote)
    shift
    voir "Proxmox" 12 'pveversion -v | grep -E "^(proxmox-ve|pve-manager|proxmox-kernel|qemu-server|pve-qemu-kvm|proxmox-backup-client|zfsutils)"'
    commun
    voir "Stockages" 30 'pvesm status'
    [[ ! -f /etc/pve/corosync.conf ]] || voir "Cluster" 40 'pvecm status | grep -v ^Name:; ha-manager status'
    voir "Cartes de l’hôte" 40 'for c in $(lspci -Dn | awk "\$3 ~ /^10de:/ {print \$1}"); do lspci -nnks "$c"; done'
    for id in "$@"; do
      qm status "$id" >/dev/null 2>&1 || continue
      # Réglages choisis un par un : ni clé SSH, ni mot de passe cloud-init, ni description.
      voir "VM $id : état et réglages" 40 "qm status $id; qm config $id | grep -E '^(agent|balloon|bios|boot|cores|cpu|hostpci[0-9]+|hotplug|machine|memory|net[0-9]+|numa|onboot|ostype|scsi[0-9]+|scsihw|sockets|vga|lock):'"
      voir "VM $id : instantanés" 10 "qm listsnapshot $id | cut -c1-80"
      voir "VM $id : dernières tâches" 20 "pvesh get /nodes/$(hostname)/tasks --vmid $id --limit 20 --output-format json | jq -r '.[] | \"\\(.starttime | todate) \\(.type) \\(.status // \"en cours\")\"'"
    done
    for f in $(ls -t /var/log/hibou/maj-*.txt 2>/dev/null | head -4); do voir "Compte rendu ${f##*/}" 30 "cat '$f'"; done
    for u in hibou-essai-restauration hibou-hors-cluster hibou-essai-reprise hibou-admin-hote; do
      systemctl cat "$u" >/dev/null 2>&1 && voir "Journal de $u" 25 "journalctl -u $u -n 25 --no-pager -o short-iso"
    done ;;
  vm)
    commun
    if command -v nvidia-smi >/dev/null; then
      voir "Cartes" 60 'nvidia-smi'
      voir "Cartes : détail" 20 'nvidia-smi --query-gpu=index,name,driver_version,vbios_version,pstate,temperature.gpu,power.draw,memory.used,memory.total,pcie.link.gen.current,pcie.link.width.current --format=csv; cat /proc/driver/nvidia/version; ls -l /dev/nvidia*'
      # Un rechargement de systemd peut retirer les cartes à un conteneur déjà démarré (N186, N566) : dates à comparer.
      voir "Rechargements de systemd" 15 "journalctl -b --no-pager -o short-iso | grep -E 'Reloading|daemon-reload'"
    fi
    voir "Docker" 12 'docker version --format "{{.Server.Version}}"; runc --version | head -1; docker system df'
    voir "Conteneurs" 60 "docker ps -a --format '{{.Names}} | {{.Image}} | {{.Status}}'"
    voir "Conteneurs : démarrages et arrêts" 60 "docker ps -aq | xargs -r docker inspect -f '{{.Name}} démarré={{.State.StartedAt}} arrêté={{.State.FinishedAt}} redémarrages={{.RestartCount}} mémoire_épuisée={{.State.OOMKilled}} code={{.State.ExitCode}}{{with .State.Health}} santé={{.Status}}{{end}}'"
    for c in $(docker ps -a --format '{{.Names}}' 2>/dev/null | grep -E 'llama-swap|comfyui|exporter|exportateur'); do
      voir "Cartes vues par $c" 10 "docker exec $c nvidia-smi -L"
    done
    if docker ps -a --format '{{.Names}}' 2>/dev/null | grep -q comfyui; then
      voir "Création d’images : état" 40 'curl -sS -m 10 localhost:8188/system_stats | jq "{system: (.system | del(.argv)), devices}"; curl -sS -m 10 localhost:8188/queue | jq -c "{en_cours: (.queue_running | length), en_attente: (.queue_pending | length)}"; ls -lR /srv/models/comfy*'
      voir "Création d’images : journal" 150 "docker logs --tail 150 \$(docker ps -a --format '{{.Names}}' | grep -m1 comfyui)"
    fi
    for c in $(docker ps -a --format '{{.Names}}' 2>/dev/null | grep '^hibou-' | grep -v comfyui); do
      s=$(timeout 30 docker logs --since 72h --tail 5000 "$c" 2>&1 | grep -iE "$ERREURS" | tail -n 25 | cut -c1-300)
      [[ -z "$s" ]] || { titre "Erreurs de $c (3 jours)"; printf '%s\n' "$s"; }
    done ;;
  *) echo "releve.sh hote <numéros de VM> | vm" >&2; exit 2 ;;
esac
