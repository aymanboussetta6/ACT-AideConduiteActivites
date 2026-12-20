#!/usr/bin/env bash
# Supervision de l'instance ERP Télécom : à lancer toutes les 5 à 15 minutes (cron, Zabbix, Nagios, Centreon…).
#   scripts/healthcheck.sh            affiche chaque contrôle ; code retour 0 = OK, 1 = avertissement, 2 = critique
# Exemple de crontab (alerte par courriel si un contrôle échoue, MAILTO défini dans la crontab) :
#   */10 * * * * /chemin/telecom-erp-2027/scripts/healthcheck.sh > /tmp/erp-health.txt || cat /tmp/erp-health.txt
# Seuils modifiables dans .env : HEALTH_DISK_MIN_PCT (15), HEALTH_BACKUP_MAX_HOURS (26), HEALTH_CERT_MIN_DAYS (30).
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
load_env
status=0
ok()   { echo "OK        $*"; }
warn() { echo "ATTENTION $*"; [ "$status" -lt 1 ] && status=1; }
crit() { echo "CRITIQUE  $*"; status=2; }
sql()  { "${COMPOSE[@]}" exec -T db psql -U odoo -d "$DB_NAME" -tAc "$1" 2>/dev/null; }

# 1. Conteneurs.
for service in db odoo nginx; do
  state=$("${COMPOSE[@]}" ps --format '{{.Service}} {{.State}}' 2>/dev/null | awk -v s="$service" '$1 == s {print $2}')
  if [ "$state" = "running" ]; then ok "conteneur $service démarré"; else crit "conteneur $service : ${state:-absent}"; fi
done

# 2. Odoo répond (directement, puis à travers Nginx en HTTPS).
code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "http://127.0.0.1:${ODOO_LOCAL_PORT:-8069}/web/health" || true)
if [ "$code" = "200" ]; then ok "Odoo répond (/web/health)"; else crit "Odoo ne répond pas (/web/health : ${code})"; fi
code=$(curl -sk -o /dev/null -w '%{http_code}' --max-time 10 --resolve "${SERVER_NAME}:${HTTPS_PORT:-443}:127.0.0.1" \
  "https://${SERVER_NAME}:${HTTPS_PORT:-443}/web/health" || true)
if [ "$code" = "200" ]; then ok "accès HTTPS par Nginx"; else crit "accès HTTPS par Nginx en échec (${code})"; fi

# 3. Espace disque (données Docker et sauvegardes).
backup_dir="${BACKUP_DIR:-./backups}"; [[ "$backup_dir" = /* ]] || backup_dir="$ROOT/$backup_dir"
backup_dir=$(realpath -m "$backup_dir")
docker_dir=$(docker info --format '{{.DockerRootDir}}' 2>/dev/null || echo /var/lib/docker)
for path in "$docker_dir" "$backup_dir"; do
  [ -d "$path" ] || continue
  free=$(df -P "$path" | awk 'NR == 2 {print 100 - $5}')
  if [ "$free" -ge "${HEALTH_DISK_MIN_PCT:-15}" ]; then ok "disque $path : ${free} % libre"
  else crit "disque $path : ${free} % libre seulement"; fi
done

# 4. Dernière sauvegarde.
latest=$(find "$backup_dir" -maxdepth 1 -name "${DB_NAME}_*.sha256" -printf '%T@\n' 2>/dev/null | sort -n | tail -1)
if [ -z "$latest" ]; then
  crit "aucune sauvegarde dans $backup_dir"
else
  age=$(( ($(date +%s) - ${latest%.*}) / 3600 ))
  if [ "$age" -le "${HEALTH_BACKUP_MAX_HOURS:-26}" ]; then ok "dernière sauvegarde il y a ${age} h"
  else crit "dernière sauvegarde il y a ${age} h"; fi
fi

# 5. PostgreSQL : connexions.
connections=$(sql "SELECT count(*) FROM pg_stat_activity")
if [ -z "$connections" ]; then crit "PostgreSQL ne répond pas"
elif [ "$connections" -lt 80 ]; then ok "PostgreSQL : ${connections} connexions (max 100)"
else warn "PostgreSQL : ${connections} connexions (max 100)"; fi

# 6. Tâches planifiées d'Odoo en échec (photographie des marges, files de courriels…).
failing=$(sql "SELECT string_agg(cron_name->>'fr_FR', ', ') FROM ir_cron WHERE active AND failure_count > 0" || true)
if [ -z "$failing" ]; then ok "tâches planifiées sans échec"; else warn "tâches planifiées en échec : $failing"; fi
snapshot=$(sql "SELECT COALESCE(EXTRACT(EPOCH FROM now() - max(create_date)) / 3600, -1)::int
                FROM telecom_margin_snapshot" || true)
if [ -n "$snapshot" ] && [ "$snapshot" -ge 0 ] && [ "$snapshot" -gt 26 ]; then
  warn "dernière photographie des marges il y a ${snapshot} h"
elif [ -n "$snapshot" ] && [ "$snapshot" -ge 0 ]; then ok "photographie des marges il y a ${snapshot} h"
elif [ "$snapshot" = "-1" ]; then ok "aucune photographie des marges encore (normal avant la première nuit)"; fi

# 7. Certificat HTTPS.
cert="$ROOT/docker/nginx/certs/server.crt"
if [ -f "$cert" ]; then
  end=$(date -d "$(openssl x509 -enddate -noout -in "$cert" | cut -d= -f2)" +%s)
  days=$(( (end - $(date +%s)) / 86400 ))
  if [ "$days" -ge "${HEALTH_CERT_MIN_DAYS:-30}" ]; then ok "certificat HTTPS valide encore ${days} jours"
  else warn "certificat HTTPS : expire dans ${days} jours"; fi
fi

exit "$status"
