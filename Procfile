web: gunicorn --workers ${WEB_CONCURRENCY:-2} --threads ${GUNICORN_THREADS:-4} --worker-class gthread --preload --timeout 60 --access-logfile - --error-logfile - --bind 0.0.0.0:${PORT:-5000} app:app
