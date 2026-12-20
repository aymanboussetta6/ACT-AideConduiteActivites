#!/usr/bin/env bash
# Tests automatisés des modules ERP Télécom, dans des conteneurs jetables (base créée puis supprimée).
#   scripts/run_tests.sh                         tous les modules ERP Télécom présents dans addons/telecom
#   scripts/run_tests.sh telecom_core            un module (et son module de test s'il existe)
#   scripts/run_tests.sh test_telecom_acceptance recette de bout en bout (installe tous les modules)
# KEEP_LOG=/chemin/journal.log conserve le journal complet.
# Ne touche à aucune base existante : réseau, PostgreSQL et base de test dédiés.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ODOO_VERSION="${ODOO_VERSION:-20.0}"
POSTGRES_VERSION="${POSTGRES_VERSION:-16}"
RUN_ID="telecom-test-$$"
IMAGE="telecom-erp-odoo:test"

if [ $# -gt 0 ]; then
  modules=("$@")
else
  mapfile -t modules < <(find "$ROOT/addons/telecom" -mindepth 2 -maxdepth 2 -name __manifest__.py -printf '%h\n' | xargs -n1 basename | sort)
fi
# Ajoute les modules de test correspondants (tests/addons/test_<module>).
all=("${modules[@]}")
for m in "${modules[@]}"; do [ -d "$ROOT/tests/addons/test_$m" ] && all+=("test_$m"); done
# Sans argument : la recette de bout en bout (tests/addons/test_telecom_acceptance) est jouée en plus.
# Seule : scripts/run_tests.sh test_telecom_acceptance
if [ $# -eq 0 ] && [ -d "$ROOT/tests/addons/test_telecom_acceptance" ]; then all+=("test_telecom_acceptance"); fi
list=$(IFS=,; echo "${all[*]}")
tags=$(printf '/%s,' "${all[@]}"); tags=${tags%,}

cleanup() {
  docker rm -f "$RUN_ID-db" >/dev/null 2>&1 || true
  docker network rm "$RUN_ID" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "▶ Image Odoo ${ODOO_VERSION}"
docker build -q -t "$IMAGE" --build-arg ODOO_VERSION="$ODOO_VERSION" -f "$ROOT/docker/Dockerfile" "$ROOT" >/dev/null
docker network create "$RUN_ID" >/dev/null
docker run -d --name "$RUN_ID-db" --network "$RUN_ID" \
  -e POSTGRES_USER=odoo -e POSTGRES_PASSWORD=odoo -e POSTGRES_DB=postgres "postgres:${POSTGRES_VERSION}" >/dev/null
for _ in $(seq 1 60); do
  docker exec "$RUN_ID-db" pg_isready -U odoo -d postgres >/dev/null 2>&1 && break; sleep 1
done

echo "▶ Installation et tests : ${list}"
log_file="$(mktemp)"
set +e
docker run --rm --network "$RUN_ID" -e HOST="$RUN_ID-db" -e USER=odoo -e PASSWORD=odoo \
  -v "$ROOT/addons/telecom:/mnt/telecom-addons:ro" \
  -v "$ROOT/tests/addons:/mnt/telecom-test-addons:ro" \
  "$IMAGE" odoo -d telecom_test --addons-path=/mnt/telecom-addons,/mnt/telecom-test-addons \
  -i "$list" --test-enable --test-tags "$tags" --stop-after-init --no-http --log-level=info \
  2>&1 | tee "$log_file" | grep -E "ERROR|FAIL|WARNING|odoo.tests.result|Ran [0-9]+ tests|Modules loaded|tests? in" 
rc=${PIPESTATUS[0]}
set -e

summary=$(grep -oE "[0-9]+ failed, [0-9]+ error\(s\) of [0-9]+ tests" "$log_file" | tail -1 || true)
errors=$(grep -cE " (ERROR|CRITICAL) " "$log_file" || true)
echo
echo "Résumé : ${summary:-aucun résumé de tests trouvé}  |  lignes ERROR/CRITICAL : ${errors}  |  code retour Odoo : ${rc}"
if [ "$rc" -ne 0 ] || [ -z "$summary" ] || [ "$errors" -ne 0 ] || ! [[ "$summary" =~ ^0\ failed,\ 0\ error ]]; then
  echo "✘ Échec (journal complet : $log_file)"
  exit 1
fi
if [ -n "${KEEP_LOG:-}" ]; then cp "$log_file" "$KEEP_LOG"; fi   # journal complet conservé sur demande
rm -f "$log_file"
echo "✔ Tous les tests passent."
