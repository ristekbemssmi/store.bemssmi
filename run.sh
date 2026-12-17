#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

export PORT="${PORT:-5000}"

if [ "${APP_ENV:-development}" = "production" ]; then
  echo "Menjalankan BEM SSMI Official Store (Production / Gunicorn) di port ${PORT}"
  exec gunicorn --workers "${WEB_CONCURRENCY:-2}" --threads "${GUNICORN_THREADS:-4}" --worker-class gthread --preload --timeout 60 --access-logfile - --error-logfile - --bind "0.0.0.0:${PORT}" app:app
fi

echo "Menjalankan BEM SSMI Official E-Commerce (Development) di http://127.0.0.1:${PORT}"
exec python3 app.py
