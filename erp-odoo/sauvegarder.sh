#!/usr/bin/env bash
# Sauvegarde complète : base PostgreSQL + pièces jointes (filestore). Conserve JOURS_CONSERVATION jours.
# À planifier chaque nuit (crontab -e) :  30 2 * * * /chemin/erp-odoo/sauvegarder.sh >> /var/log/erp-sauvegarde.log 2>&1
# Copier aussi le dossier sauvegardes/ hors du serveur (NAS, stockage objet) : une sauvegarde sur le même disque ne protège de rien.
set -euo pipefail
cd "$(dirname "$0")"
. scripts/commun.sh; charger_env
DOSSIER="${DOSSIER_SAUVEGARDES:-./sauvegardes}"
mkdir -p "$DOSSIER" && chmod 700 "$DOSSIER"
horo=$(date +%Y%m%d_%H%M%S)
docker compose exec -T db pg_dump -U odoo -Fc "$NOM_BASE" > "$DOSSIER/${NOM_BASE}_${horo}.dump"
docker compose exec -T odoo tar czf - -C /var/lib/odoo "filestore/${NOM_BASE}" > "$DOSSIER/${NOM_BASE}_${horo}_filestore.tar.gz"
find "$DOSSIER" -name "${NOM_BASE}_*" -mtime +"${JOURS_CONSERVATION:-14}" -delete
echo "$(date '+%F %T') sauvegarde ${NOM_BASE}_${horo} : $(du -ch "$DOSSIER/${NOM_BASE}_${horo}"* | tail -1 | cut -f1)"
