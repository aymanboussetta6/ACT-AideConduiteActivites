# Fonctions communes aux scripts shell (à sourcer).
# Lit .env ligne à ligne (VARIABLE=valeur) : les valeurs peuvent contenir espaces et parenthèses.
charger_env() {
  local cle valeur
  while IFS= read -r ligne || [ -n "$ligne" ]; do
    [[ "$ligne" =~ ^[[:space:]]*# || "$ligne" != *=* ]] && continue
    cle="${ligne%%=*}"; valeur="${ligne#*=}"
    [[ "$cle" =~ ^[A-Z_][A-Z0-9_]*$ ]] || continue
    valeur="${valeur%\"}"; valeur="${valeur#\"}"
    export "$cle=$valeur"
  done < .env
}
