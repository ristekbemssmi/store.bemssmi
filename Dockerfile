# Stage 1: Build React + Tailwind frontend assets into static/dist
FROM node:22-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN mkdir -p /static/dist && npm run build

# Stage 2: Production Python runtime with Gunicorn
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    PORT=5000 \
    DATABASE_PATH=/app/data/ecommerce.db \
    UPLOAD_FOLDER=/app/static/uploads

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=frontend-builder /static/dist ./static/dist

RUN mkdir -p /app/data /app/static/uploads /app/static/images/products \
    && addgroup --system appgroup \
    && adduser --system --ingroup appgroup appuser \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"5000\")}/health', timeout=3)" || exit 1

CMD ["sh", "-c", "gunicorn --workers ${WEB_CONCURRENCY:-2} --threads ${GUNICORN_THREADS:-4} --worker-class gthread --preload --timeout 60 --access-logfile - --error-logfile - --bind 0.0.0.0:${PORT:-5000} app:app"]
