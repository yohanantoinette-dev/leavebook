#!/bin/sh
# Runs every time the container starts. Both preparation steps are safe to repeat:
# migrate skips what is already applied, seed_demo does nothing if the accounts exist.
set -e

python manage.py migrate --noinput
if [ "$SEED_DEMO_DATA" = "true" ]; then
  python manage.py seed_demo
fi

# One process with several threads, so the in-memory sign-in limit counts every attempt.
exec gunicorn config.wsgi --bind 0.0.0.0:8000 --workers 1 --threads 8 --no-control-socket --access-logfile -
