#!/usr/bin/env python3
"""Prepara la cartella `space/` da caricare su un Hugging Face Space (SDK Docker, piano gratuito).

Uso: python tools/build_space.py
Poi carica il contenuto di `space/` nel repository del Space (git push o "Upload files").
Segreti da impostare nel Space (Settings > Variables and secrets):
  DATABASE_URL, SUPABASE_URL, SUPABASE_JWT_SECRET (o JWKS), ASTRO_CORS_ORIGINS=https://astro-calcoli.web.app
"""
import os, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(ROOT, "space")
shutil.rmtree(out, ignore_errors=True)
os.makedirs(os.path.join(out, "data"))
for d in ("astrocore", "api", "web", "ephe"):
    shutil.copytree(os.path.join(ROOT, d), os.path.join(out, d), ignore=shutil.ignore_patterns("__pycache__"))
shutil.copy(os.path.join(ROOT, "data", "places.sqlite3"), os.path.join(out, "data"))
for f in ("requirements-prod.txt", "LICENSE"):
    shutil.copy(os.path.join(ROOT, f), out)
open(os.path.join(out, "README.md"), "w").write("""---
title: Astro
emoji: ✨
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
license: agpl-3.0
---

Backend di Astro (Swiss Ephemeris). Codice: https://github.com/odhem89-cyber/astro — creato con Claude.
""")
open(os.path.join(out, "Dockerfile"), "w").write("""FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 \\
    ASTRO_AUTH=supabase ASTRO_EPHE_PATH=/app/ephe ASTRO_PLACES=/app/data/places.sqlite3
WORKDIR /app
COPY requirements-prod.txt .
RUN pip install -r requirements-prod.txt
COPY . .
RUN useradd -m -u 1000 user && chown -R user /app
USER user
CMD ["uvicorn","api.main:app","--host","0.0.0.0","--port","7860","--proxy-headers","--forwarded-allow-ips=*","--no-server-header"]
""")
print("Creata la cartella space/")
