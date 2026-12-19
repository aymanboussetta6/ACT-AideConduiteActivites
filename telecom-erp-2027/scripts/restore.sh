#!/usr/bin/env bash
# Restauration d'une sauvegarde.
#   scripts/restore.sh --verify backups/telecom_erp_AAAAMMJJ_HHMMSS.dump
#       restaure dans une base temporaire, contrôle son contenu, puis la supprime (test de restauration mensuel)
#   scripts/restore.sh backups/telecom_erp_AAAAMMJJ_HHMMSS.dump
#       REMPLACE la base de l'instance (confirmation demandée ; une sauvegarde de l'état actuel est faite avant)
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
load_env
verify=0
[ "${1:-}" = "--verify" ] && { verify=1; shift; }
dump="${1:?Indiquer le fichier .dump}"
filestore="${dump%.dump}_filestore.tar.gz"
checksums="${dump%.dump}.sha256"

if [ -f "$checksums" ]; then
  ( cd "$(dirname "$dump")" && sha256sum --quiet -c "$(basename "$checksums")" ) || { echo "✘ Empreintes SHA-256 invalides : sauvegarde corrompue." >&2; exit 1; }
  log "empreintes SHA-256 vérifiées"
fi

if [ "$verify" = 1 ]; then
  tmp="restore_check_$(date +%s)"
  "${COMPOSE[@]}" exec -T db createdb -U odoo "$tmp"
  trap '"${COMPOSE[@]}" exec -T db dropdb -U odoo --if-exists "$tmp"' EXIT
  "${COMPOSE[@]}" exec -T db pg_restore -U odoo -d "$tmp" --no-owner --exit-on-error < "$dump"
  q() { "${COMPOSE[@]}" exec -T db psql -U odoo -d "$tmp" -tAc "$1"; }
  modules=$(q "SELECT count(*) FROM ir_module_module WHERE state='installed'")
  users=$(q "SELECT count(*) FROM res_users WHERE active")
  audit=$(q "SELECT count(*) FROM telecom_audit_log" 2>/dev/null || echo "n/a")
  [ "$modules" -gt 0 ] || { echo "✘ Base restaurée vide." >&2; exit 1; }
  [ -f "$filestore" ] && tar tzf "$filestore" > /dev/null
  log "✔ restauration vérifiée : ${modules} modules installés, ${users} utilisateurs actifs, ${audit} lignes d'audit, archive des pièces jointes lisible"
  exit 0
fi

read -r -p "La base « ${DB_NAME} » va être REMPLACÉE par ${dump}. Taper OUI pour continuer : " ok
[ "$ok" = "OUI" ] || { echo "Abandon."; exit 1; }
log "sauvegarde de l'état actuel avant restauration"
"$ROOT/scripts/backup.sh"
"${COMPOSE[@]}" stop odoo nginx
"${COMPOSE[@]}" exec -T db dropdb -U odoo --if-exists "$DB_NAME"
"${COMPOSE[@]}" exec -T db createdb -U odoo "$DB_NAME"
"${COMPOSE[@]}" exec -T db pg_restore -U odoo -d "$DB_NAME" --no-owner --exit-on-error < "$dump"
if [ -f "$filestore" ]; then
  "${COMPOSE[@]}" run --rm -T --entrypoint sh odoo -c \
    "rm -rf /var/lib/odoo/filestore/${DB_NAME} && mkdir -p /var/lib/odoo/filestore && tar xzf - -C /var/lib/odoo" < "$filestore"
fi
"${COMPOSE[@]}" up -d
log "✔ restauration terminée"
