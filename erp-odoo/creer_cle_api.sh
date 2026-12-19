#!/usr/bin/env bash
# Crée un utilisateur technique et une clé API pour une application (ACT, site web, appli de pointage…).
# Usage : ./creer_cle_api.sh [login] [nom affiché] [durée en jours]
#   ex. ./creer_cle_api.sh api-act@exemple.fr "API ACT" 365
# La clé n'est affichée qu'une seule fois : la ranger aussitôt dans le gestionnaire de secrets de l'application.
set -euo pipefail
cd "$(dirname "$0")"
. scripts/commun.sh; charger_env
export API_LOGIN="${1:-api@${DOMAINE}}" API_NOM="${2:-API applications}" API_DUREE_JOURS="${3:-365}"
docker compose run --rm -T -e API_LOGIN -e API_NOM -e API_DUREE_JOURS -e API_GROUPES_SUPPLEMENTAIRES -e LANGUE -e FUSEAU \
  odoo odoo shell -d "$NOM_BASE" --no-http --log-level=warn < scripts/creer_utilisateur_api.py | grep -E '^(UTILISATEUR_API|EXPIRATION|CLE_API)='
