#!/usr/bin/env bash
# shellcheck disable=SC2034  # COMPOSE est utilisé par les scripts qui sourcent ce fichier
# Fonctions communes aux scripts (à sourcer). Les scripts se lancent depuis n'importe quel dossier.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE=(docker compose --project-directory "$ROOT/docker" --env-file "$ROOT/.env" -f "$ROOT/docker/docker-compose.yml")

# Lit .env ligne à ligne (VARIABLE=valeur) : les valeurs peuvent contenir espaces et parenthèses.
load_env() {
  [ -f "$ROOT/.env" ] || { echo "Fichier .env absent : copier .env.example en .env puis l'adapter." >&2; exit 1; }
  local key value line
  while IFS= read -r line || [ -n "$line" ]; do
    [[ "$line" =~ ^[[:space:]]*# || "$line" != *=* ]] && continue
    key="${line%%=*}"; value="${line#*=}"
    [[ "$key" =~ ^[A-Z_][A-Z0-9_]*$ ]] || continue
    value="${value%\"}"; value="${value#\"}"
    export "$key=$value"
  done < "$ROOT/.env"
}

log() { echo "$(date '+%F %T') ▶ $*"; }
