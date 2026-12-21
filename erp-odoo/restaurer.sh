#!/usr/bin/env bash
# Restauration d'une sauvegarde (REMPLACE la base actuelle).
# Usage : ./restaurer.sh sauvegardes/erp_AAAAMMJJ_HHMMSS.dump [sauvegardes/erp_AAAAMMJJ_HHMMSS_filestore.tar.gz]
set -euo pipefail
cd "$(dirname "$0")"
. scripts/commun.sh; charger_env
dump="${1:?Indiquer le fichier .dump}"; filestore="${2:-${dump%.dump}_filestore.tar.gz}"
read -r -p "La base « ${NOM_BASE} » va être remplacée par ${dump}. Taper OUI pour continuer : " ok
[ "$ok" = "OUI" ] || { echo "Abandon."; exit 1; }
docker compose stop odoo
docker compose exec -T db dropdb -U odoo --if-exists "$NOM_BASE"
docker compose exec -T db createdb -U odoo "$NOM_BASE"
docker compose exec -T db pg_restore -U odoo -d "$NOM_BASE" --no-owner < "$dump"
if [ -f "$filestore" ]; then
  docker compose run --rm -T --entrypoint sh odoo -c "rm -rf /var/lib/odoo/filestore/${NOM_BASE} && mkdir -p /var/lib/odoo/filestore && tar xzf - -C /var/lib/odoo" < "$filestore"
fi
docker compose up -d
echo "✔ Restauration terminée."
