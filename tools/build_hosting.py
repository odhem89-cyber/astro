#!/usr/bin/env python3
"""Prepara la cartella `hosting/` per Firebase Hosting (sito statico) — solo valori PUBBLICI.

Uso:
  python tools/build_hosting.py --api https://astro-xxxxx-ew.a.run.app \
      --supabase-url https://<ref>.supabase.co --supabase-anon-key <chiave anon> \
      --source-url https://github.com/<utente>/astro
"""
import argparse, json, os, re, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--api", required=True)
ap.add_argument("--supabase-url", required=True)
ap.add_argument("--supabase-anon-key", required=True)
ap.add_argument("--source-url", default="")
a = ap.parse_args()
for v in (a.api, a.supabase_url):
    if not re.match(r"^https://[\w.\-]+(:\d+)?/?$", v):
        raise SystemExit(f"URL non valido (serve https://...): {v}")
out = os.path.join(ROOT, "hosting")
shutil.rmtree(out, ignore_errors=True)
shutil.copytree(os.path.join(ROOT, "web"), os.path.join(out, "static"))
shutil.move(os.path.join(out, "static", "index.html"), os.path.join(out, "index.html"))
cfg = {"apiBase": a.api.rstrip("/"), "supabaseUrl": a.supabase_url.rstrip("/"),
       "supabaseAnonKey": a.supabase_anon_key, "sourceUrl": a.source_url}
with open(os.path.join(out, "static", "config.js"), "w") as f:
    f.write("window.ASTRO_CONFIG = " + json.dumps(cfg, indent=1) + ";\n")
# intestazioni di sicurezza (CSP con i soli due host necessari) dentro firebase.json
fj = os.path.join(ROOT, "firebase.json")
conf = json.load(open(fj))
csp = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; "
       f"connect-src 'self' {cfg['apiBase']} {cfg['supabaseUrl']}; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
conf["hosting"]["headers"] = [{"source": "**", "headers": [
    {"key": "Content-Security-Policy", "value": csp}, {"key": "X-Content-Type-Options", "value": "nosniff"},
    {"key": "X-Frame-Options", "value": "DENY"}, {"key": "Referrer-Policy", "value": "strict-origin-when-cross-origin"},
    {"key": "Strict-Transport-Security", "value": "max-age=31536000; includeSubDomains"}]},
    {"source": "**/*.@(js|css|html)", "headers": [{"key": "Cache-Control", "value": "no-cache"}]}]
json.dump(conf, open(fj, "w"), indent=2)
print("Creata la cartella hosting/ e aggiornato firebase.json")
