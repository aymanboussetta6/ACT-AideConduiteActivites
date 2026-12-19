#!/usr/bin/env bash
# Sauvegarde complète : base PostgreSQL (format custom) + pièces jointes (filestore) + empreintes SHA-256.
# Conserve BACKUP_RETENTION_DAYS jours et copie vers BACKUP_REMOTE (rsync) si renseigné.
# Planification conseillée (crontab -e) :  30 2 * * * /chemin/telecom-erp-2027/scripts/backup.sh >> /var/log/telecom-erp-backup.log 2>&1
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
load_env
dir="${BACKUP_DIR:-./backups}"; [[ "$dir" = /* ]] || dir="$ROOT/$dir"
mkdir -p "$dir" && chmod 700 "$dir"
stamp=$(date +%Y%m%d_%H%M%S)
base="$dir/${DB_NAME}_${stamp}"

"${COMPOSE[@]}" exec -T db pg_dump -U odoo -Fc "$DB_NAME" > "$base.dump"
"${COMPOSE[@]}" exec -T odoo sh -c "test -d /var/lib/odoo/filestore/${DB_NAME} \
  && tar czf - -C /var/lib/odoo filestore/${DB_NAME} || tar czf - -T /dev/null" > "${base}_filestore.tar.gz"
( cd "$dir" && sha256sum "$(basename "$base").dump" "$(basename "$base")_filestore.tar.gz" > "$(basename "$base").sha256" )

find "$dir" -maxdepth 1 -name "${DB_NAME}_*" -mtime +"${BACKUP_RETENTION_DAYS:-30}" -delete
log "sauvegarde $(basename "$base") : $(du -ch "$base"* | tail -1 | cut -f1)"

if [ -n "${BACKUP_REMOTE:-}" ]; then
  rsync -a "$base.dump" "${base}_filestore.tar.gz" "$base.sha256" "$BACKUP_REMOTE/"
  log "copie externe vers $BACKUP_REMOTE"
else
  log "ATTENTION : aucune copie hors serveur (BACKUP_REMOTE vide)"
fi
