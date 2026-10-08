#!/bin/sh
# Container entrypoint for the API. Kept as a script so hosts don't have to deal with shell quoting
# in their "start command" fields (Render passes those through with the quotes intact).
set -e

if [ "${MIGRATE_ON_START:-1}" = "1" ]; then
  python manage.py migrate --noinput
fi

exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --threads "${GUNICORN_THREADS:-4}" \
  --timeout 120 \
  --access-logfile -
