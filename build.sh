#!/usr/bin/env bash
set -euo pipefail

# Avoid applying deployment migrations from a local development shell.
if [[ "${RENDER:-}" != "true" ]]; then
    echo "The production build must run in the Render environment." >&2
    exit 1
fi

python -m pip install -r requirements.txt
python manage.py collectstatic --noinput
# Render's free web service has no separate pre-deploy command.
python manage.py migrate --noinput
