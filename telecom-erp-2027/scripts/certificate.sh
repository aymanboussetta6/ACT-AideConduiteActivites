#!/usr/bin/env bash
# Certificat HTTPS Let's Encrypt (CERT_MODE=letsencrypt dans .env) : obtention, puis renouvellement.
#   scripts/certificate.sh      demande le certificat s'il manque ou expire dans moins de 30 jours, puis recharge Nginx
# Prérequis : SERVER_NAME (ex. erp.pj-telecom.com) pointe vers ce serveur, port 80 ouvert depuis Internet,
# LETSENCRYPT_EMAIL renseigné (alertes d'expiration). Appelé par deployment.sh ; à planifier chaque jour :
#   17 3 * * * /opt/telecom-erp-2027/scripts/certificate.sh >> /var/log/telecom-erp-cert.log 2>&1
# LETSENCRYPT_STAGING=1 : autorité de test de Let's Encrypt (certificat non reconnu, pour un premier essai).
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
load_env
if [ "${CERT_MODE:-selfsigned}" != "letsencrypt" ]; then
  log "CERT_MODE=${CERT_MODE:-selfsigned} : rien à faire"
  exit 0
fi
: "${LETSENCRYPT_EMAIL:?LETSENCRYPT_EMAIL manquant dans .env}"
options=(--webroot -w /var/www/certbot -d "$SERVER_NAME" --cert-name "$SERVER_NAME" --email "$LETSENCRYPT_EMAIL"
         --agree-tos --no-eff-email --non-interactive --keep-until-expiring)
[ "${LETSENCRYPT_STAGING:-0}" = "1" ] && options+=(--staging)
[ -n "${ACME_SERVER:-}" ] && options+=(--server "$ACME_SERVER")   # autorité ACME de test (développement)

log "certificat Let's Encrypt pour ${SERVER_NAME}"
# Nginx doit répondre sur le port 80 avant la validation (il vient parfois d'être démarré par deployment.sh).
for _ in $(seq 1 30); do
  curl -s -o /dev/null --max-time 2 "http://127.0.0.1:${HTTP_PORT:-80}/.well-known/acme-challenge/" && break
  sleep 2
done
"${COMPOSE[@]}" --profile letsencrypt run --rm --entrypoint certbot certbot certonly "${options[@]}"
# Copie (liens résolus) aux noms attendus par Nginx ; la clé reste lisible par root seulement.
"${COMPOSE[@]}" --profile letsencrypt run --rm --entrypoint sh certbot -c \
  "cp -L /etc/letsencrypt/live/\"\$1\"/fullchain.pem /certs/server.crt && cp -L /etc/letsencrypt/live/\"\$1\"/privkey.pem /certs/server.key && chmod 600 /certs/server.key" \
  sh "$SERVER_NAME"
if [ -n "$("${COMPOSE[@]}" ps -q nginx 2>/dev/null)" ]; then
  "${COMPOSE[@]}" exec -T nginx nginx -s reload
fi
log "certificat en place : $(openssl x509 -enddate -noout -in "$ROOT/docker/nginx/certs/server.crt")"
