#!/usr/bin/env bash
# Backup logico del database di produzione (utile col piano Supabase Free, che non ha backup giornalieri).
# Uso:  DATABASE_URL='postgresql://...' tools/backup_pg.sh  [cartella]     (es. da cron o da un workflow GitHub)
set -euo pipefail
: "${DATABASE_URL:?imposta DATABASE_URL}"
OUT="${1:-backups}"; mkdir -p "$OUT"
F="$OUT/astro-$(date -u +%Y%m%dT%H%M%SZ).sql.gz"
pg_dump --no-owner --no-privileges "$DATABASE_URL" | gzip -9 > "$F"
echo "Backup scritto in $F"
find "$OUT" -name 'astro-*.sql.gz' -mtime +30 -delete      # conserva 30 giorni
