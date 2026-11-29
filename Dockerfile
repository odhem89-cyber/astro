# Astro — immagine di produzione (Cloud Run / qualunque host Docker)
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 \
    ASTRO_AUTH=supabase ASTRO_EPHE_PATH=/app/ephe ASTRO_PLACES=/app/data/places.sqlite3
WORKDIR /app

COPY requirements-prod.txt .
RUN pip install -r requirements-prod.txt

COPY astrocore ./astrocore
COPY api ./api
COPY web ./web
COPY ephe ./ephe
COPY data/places.sqlite3 ./data/places.sqlite3
COPY LICENSE README.md ./

RUN useradd --system --uid 10001 astro && chown -R astro /app
USER astro

# Cloud Run imposta $PORT. Un solo processo con più thread: il motore tiene lo stato per thread.
CMD exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*' --no-server-header
