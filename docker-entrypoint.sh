#!/bin/sh
set -eu

APP_DIR="${APP_DIR:-/app}"   # inny tylko przy próbie poza kontenerem
ENV_FILE="${APP_DIR}/instance/.env"

cd "$APP_DIR"

# Tworzy bazę i klucz sesji, zanim wystartuje kilka procesów gunicorna, a w nowej wiki
# losuje hasło i pokazuje je raz w logach. Bezpieczne przy każdym starcie.
python manage.py init

# GUNICORN_* z instance/.env – gunicorn czyta je ze zmiennych środowiska, nie z pliku
# (zmienne podane kontenerowi mają pierwszeństwo).
settings="$(python - "$ENV_FILE" <<'PY'
import os, shlex, sys
from dotenv import dotenv_values
for key, value in dotenv_values(sys.argv[1]).items():
    if key.startswith("GUNICORN_") and value and key not in os.environ:
        print(f"export {key}={shlex.quote(value)}")
PY
)"
eval "$settings"

exec "$@"
