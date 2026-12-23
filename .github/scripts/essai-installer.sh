#!/usr/bin/env bash
# Autotest de l'amorce site/installer.sh : bonne archive acceptée, archive modifiée refusée, signature d'une autre clé refusée.
# Usage : essai-installer.sh <dossier contenant hibou-X.tar.gz et ses .sha256, .sig, .sig.mldsa>
set -euo pipefail
src=$1; ici=$(cd "$(dirname "$0")/../.." && pwd)
HIBOU_AMORCE_SOURCE=1 source "$ici/site/installer.sh"
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
a=$(ls "$src"/hibou-*.tar.gz | head -1); n=$(basename "$a")
ko=0
mkdir "$t/bon" && cp "$a"* "$t/bon/"
r=$(verifier_archive "$t/bon/$n") && echo "OK    bonne archive acceptée ($r)" || { echo "ÉCHEC bonne archive refusée : $r"; ko=1; }
# Archive modifiée d'un octet, empreinte d'origine : refusée.
mkdir "$t/mod" && cp "$a"* "$t/mod/" && printf 'x' >> "$t/mod/$n"
r=$(verifier_archive "$t/mod/$n") && { echo "ÉCHEC archive modifiée acceptée"; ko=1; } || echo "OK    archive modifiée refusée ($r)"
# Même archive modifiée, empreinte recalculée : la signature doit la refuser.
(cd "$t/mod" && sha256sum "$n" > "$n.sha256")
r=$(verifier_archive "$t/mod/$n") && { echo "ÉCHEC archive modifiée (empreinte refaite) acceptée"; ko=1; } || echo "OK    archive modifiée, empreinte refaite : refusée ($r)"
# Archive signée par une autre clé : refusée.
mkdir "$t/cle" && cp "$a"* "$t/cle/" && ssh-keygen -q -t ed25519 -N '' -f "$t/autre" && rm -f "$t/cle/$n.sig"
ssh-keygen -q -Y sign -f "$t/autre" -n file "$t/cle/$n"
r=$(verifier_archive "$t/cle/$n") && { echo "ÉCHEC signature d'une autre clé acceptée"; ko=1; } || echo "OK    signature d'une autre clé refusée ($r)"
exit $ko
