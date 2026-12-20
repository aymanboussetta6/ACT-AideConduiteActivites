#!/usr/bin/env bash
# Installation ou mise à jour d'une instance ERP Télécom (développement, préproduction ou production).
#   scripts/deployment.sh            installe (première fois) ou met à jour les modules ERP Télécom
#   scripts/deployment.sh --no-backup   sans sauvegarde préalable (déconseillé en production)
# Relançable sans risque : une base existante est conservée et seulement mise à jour.
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
cd "$ROOT" || exit 1

if [ ! -f .env ]; then
  cp .env.example .env && chmod 600 .env
  echo "Fichier .env créé à partir de .env.example : l'adapter (SERVER_NAME, COMPANY_NAME…), puis relancer."
  exit 1
fi

# 1. Secrets générés une fois, conservés dans .env (jamais dans Git).
gen() { LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 32 || true; }
for v in POSTGRES_PASSWORD ODOO_MASTER_PASSWORD ADMIN_PASSWORD; do
  if grep -q "^$v=$" .env; then sed -i "s|^$v=$|$v=$(gen)|" .env; log "secret $v généré dans .env"; fi
done
chmod 600 .env
load_env

# 1 bis. Certificat HTTPS : auto-signé si aucun certificat n'est fourni (remplacé par celui de l'autorité interne,
# ou par Let's Encrypt après le démarrage si CERT_MODE=letsencrypt).
if [ ! -f docker/nginx/certs/server.crt ]; then
  log "certificat auto-signé pour ${SERVER_NAME}"
  openssl req -x509 -nodes -newkey rsa:2048 -days 825 -subj "/CN=${SERVER_NAME}" \
    -addext "subjectAltName=DNS:${SERVER_NAME}" \
    -keyout docker/nginx/certs/server.key -out docker/nginx/certs/server.crt 2>/dev/null
  chmod 600 docker/nginx/certs/server.key
fi

# 1 ter. Restriction facultative par adresse (ACCESS_ALLOW : CIDR séparés par des virgules ; vide = ouvert).
access_file=docker/nginx/access/allow.conf
if [ -n "${ACCESS_ALLOW:-}" ]; then
  : > "$access_file.tmp"
  IFS=',' read -ra ranges <<< "$ACCESS_ALLOW"
  for range in "${ranges[@]}"; do
    range="${range// /}"
    if [[ ! "$range" =~ ^[0-9A-Fa-f:.]+(/[0-9]{1,3})?$ ]]; then
      echo "✘ ACCESS_ALLOW : « ${range} » n'est pas une adresse ou une plage (ex. 203.0.113.0/24)." >&2
      rm -f "$access_file.tmp"; exit 1
    fi
    echo "allow ${range};" >> "$access_file.tmp"
  done
  echo "deny all;" >> "$access_file.tmp"
  mv "$access_file.tmp" "$access_file"
  log "accès limité à : ${ACCESS_ALLOW}"
else
  rm -f "$access_file"
fi

# 2. Image Odoo.
log "construction de l'image Odoo"
"${COMPOSE[@]}" build --quiet odoo

# 3. Configuration Odoo : le mot de passe maître n'y figure que haché (PBKDF2-SHA512), le clair reste dans .env.
master_hash=$(docker run --rm -i --entrypoint python3 "telecom-erp-odoo:${IMAGE_TAG:-local}" -c \
  "import sys; from passlib.context import CryptContext; print(CryptContext(['pbkdf2_sha512']).hash(sys.stdin.read().rstrip('\n')))" \
  <<< "$ODOO_MASTER_PASSWORD")
sed -e "s|__DB_NAME__|${DB_NAME}|g" -e "s|__ADMIN_PASSWD__|${master_hash}|" \
    -e "s|__WORKERS__|${ODOO_WORKERS:-4}|" config/odoo.conf.example > config/odoo.conf
chmod 644 config/odoo.conf

# 4. Base.
"${COMPOSE[@]}" up -d --wait db

exists=$("${COMPOSE[@]}" exec -T db psql -U odoo -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'")
odoo_run() { "${COMPOSE[@]}" run --rm -T -e COMPANY_NAME -e COMPANY_COUNTRY -e LANGUAGE -e TIMEZONE \
               -e ADMIN_LOGIN -e ADMIN_PASSWORD -e PASSWORD_MIN_LENGTH -e SESSION_MAX_INACTIVITY_HOURS \
               -e LOGIN_COOLDOWN_AFTER -e LOGIN_COOLDOWN_DURATION -e TOTP_POLICY odoo odoo "$@"; }

if [ "$exists" != "1" ]; then
  log "création de la base ${DB_NAME}"
  odoo_run -d "$DB_NAME" -i base --load-language "$LANGUAGE" --stop-after-init --no-http
  odoo_run shell -d "$DB_NAME" --no-http < scripts/odoo_shell/configure_company.py
else
  if [ "${1:-}" != "--no-backup" ]; then
    log "sauvegarde avant mise à jour"
    "$ROOT/scripts/backup.sh"
  fi
fi

# 5. Modules : installation des manquants, mise à jour des modules ERP Télécom.
log "installation des modules : ${ODOO_MODULES}"
odoo_run -d "$DB_NAME" -i "$ODOO_MODULES" --stop-after-init --no-http
missing=$("${COMPOSE[@]}" exec -T db psql -U odoo -d "$DB_NAME" -tAc \
  "SELECT string_agg(m, ',') FROM unnest(string_to_array('${ODOO_MODULES}', ',')) AS m
   WHERE trim(m) NOT IN (SELECT name FROM ir_module_module WHERE state = 'installed')")
if [ -n "$missing" ]; then
  echo "✘ Modules non installés : ${missing} (nom inconnu ou erreur d'installation, voir le journal ci-dessus)." >&2
  exit 1
fi
telecom_installed=$("${COMPOSE[@]}" exec -T db psql -U odoo -d "$DB_NAME" -tAc \
  "SELECT string_agg(name, ',') FROM ir_module_module WHERE name LIKE 'telecom\_%' AND state = 'installed'")
if [ -n "$telecom_installed" ]; then
  log "mise à jour : ${telecom_installed}"
  odoo_run -d "$DB_NAME" -u "$telecom_installed" --stop-after-init --no-http
fi

# 6. Paramètres de sécurité (.env) : mots de passe, sessions, tentatives de connexion, double authentification.
log "paramètres de sécurité"
odoo_run shell -d "$DB_NAME" --no-http < scripts/odoo_shell/security_settings.py

# 6 bis. Comptes nominatifs (config/users.csv, jamais versionné ; modèle : config/users.csv.example).
if [ -f config/users.csv ]; then
  log "comptes utilisateurs (config/users.csv)"
  { printf "USERS_B64 = '%s'\n" "$(base64 -w0 config/users.csv)"; cat scripts/odoo_shell/users.py; } \
    | odoo_run shell -d "$DB_NAME" --no-http
fi

# 7. Démarrage.
"${COMPOSE[@]}" up -d
if [ "${CERT_MODE:-selfsigned}" = "letsencrypt" ]; then
  "$ROOT/scripts/certificate.sh"
fi
log "ERP disponible : https://${SERVER_NAME} (sur le serveur : http://127.0.0.1:${ODOO_LOCAL_PORT:-8069})"
log "connexion ${ADMIN_LOGIN} / mot de passe ADMIN_PASSWORD de .env (à changer, puis activer la double authentification)"
