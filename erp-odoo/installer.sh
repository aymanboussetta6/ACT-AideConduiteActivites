#!/usr/bin/env bash
# Installation (ou reprise) de l'ERP Odoo : secrets, configuration, base, modules, démarrage.
# Usage : ./installer.sh   (relançable sans risque : une base existante n'est pas réinitialisée)
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  cp .env.exemple .env && chmod 600 .env
  echo "Fichier .env créé à partir de .env.exemple : renseignez DOMAINE, NOM_SOCIETE, ADMIN_LOGIN… puis relancez."
  exit 1
fi

genere() { LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 32; }
for v in POSTGRES_PASSWORD MOT_DE_PASSE_MAITRE ADMIN_MOT_DE_PASSE; do
  if grep -q "^$v=$" .env; then sed -i "s|^$v=$|$v=$(genere)|" .env; echo "Secret $v généré dans .env"; fi
done
chmod 600 .env
. scripts/commun.sh; charger_env

sed -e "s|__MOT_DE_PASSE_MAITRE__|${MOT_DE_PASSE_MAITRE}|" -e "s|__NOM_BASE__|${NOM_BASE}|g" odoo.conf.modele > odoo.conf
chmod 644 odoo.conf   # lu par le conteneur Odoo ; contient le mot de passe maître : ne pas versionner

echo "▶ Images…"
docker compose pull --quiet
docker compose up -d --wait db

existe=$(docker compose exec -T db psql -U odoo -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${NOM_BASE}'")
odoo_cmd() { docker compose run --rm -T -e NOM_SOCIETE -e PAYS -e LANGUE -e FUSEAU -e ADMIN_LOGIN -e ADMIN_MOT_DE_PASSE odoo odoo "$@"; }

if [ "$existe" != "1" ]; then
  echo "▶ Création de la base « ${NOM_BASE} »…"
  odoo_cmd -d "$NOM_BASE" -i base --load-language "$LANGUE" --stop-after-init --no-http
  echo "▶ Société et administrateur…"
  odoo_cmd shell -d "$NOM_BASE" --no-http < scripts/configurer_societe.py
else
  echo "▶ Base « ${NOM_BASE} » déjà présente : conservée."
fi

echo "▶ Modules : ${MODULES}"
odoo_cmd -d "$NOM_BASE" -i "$MODULES" --stop-after-init --no-http
odoo_cmd shell -d "$NOM_BASE" --no-http < scripts/finaliser.py

echo "▶ Démarrage…"
docker compose up -d
echo
echo "✔ ERP disponible sur https://${DOMAINE} (localement : http://127.0.0.1:${PORT_LOCAL:-8069})"
echo "  Connexion : ${ADMIN_LOGIN} / mot de passe ADMIN_MOT_DE_PASSE dans .env (à changer à la première connexion)"
echo "  Clé API pour vos applications : ./creer_cle_api.sh"
