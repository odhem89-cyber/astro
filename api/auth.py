"""AUTENTICAZIONE — verifica del token di accesso emesso da Supabase Auth (login con Google).

Modalità (variabile ASTRO_AUTH):
  · "off"      (default) sviluppo locale: nessun login, utente fisso 'local'.
  · "supabase" produzione: ogni richiesta /api/* (tranne /api/health e /api/config) richiede
               «Authorization: Bearer <access_token>». Il token viene verificato qui (firma, scadenza,
               emittente, audience); l'identità dell'utente è il campo `sub` del token, mai un dato
               inviato dal client.

Configurazione (solo variabili d'ambiente, nessun segreto nel codice o nel frontend):
  SUPABASE_URL          https://<progetto>.supabase.co     (pubblico)
  SUPABASE_ANON_KEY     chiave «anon/publishable»          (pubblica per progetto, serve al browser)
  SUPABASE_JWT_SECRET   solo per progetti con segreto HS256 legacy (SEGRETO, solo server)
  Senza JWT_SECRET le chiavi pubbliche vengono lette da <SUPABASE_URL>/auth/v1/.well-known/jwks.json.
"""
from __future__ import annotations

import os
import time

import jwt
from fastapi import HTTPException, Request

from astrocore.userctx import LOCAL_USER, reset_user, set_user

PUBLIC_PATHS = {"/api/health", "/api/config"}
_jwks_client = None


def mode() -> str:
    return os.environ.get("ASTRO_AUTH", "off").strip().lower()


def public_config() -> dict:
    """Solo valori pubblici per il browser."""
    on = mode() == "supabase"
    return {"auth": "supabase" if on else "off",
            "supabase_url": os.environ.get("SUPABASE_URL", "").rstrip("/") if on else "",
            "supabase_anon_key": os.environ.get("SUPABASE_ANON_KEY", "") if on else "",
            "source_url": os.environ.get("ASTRO_SOURCE_URL", ""),
            "license": "AGPL-3.0"}


def _issuer() -> str:
    return os.environ.get("SUPABASE_URL", "").rstrip("/") + "/auth/v1"


def _jwks():
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = jwt.PyJWKClient(_issuer() + "/.well-known/jwks.json", cache_keys=True, lifespan=3600)
    return _jwks_client


def verify_token(token: str) -> dict:
    """Restituisce i claim se il token è valido, altrimenti solleva HTTPException(401)."""
    try:
        hdr = jwt.get_unverified_header(token)
        alg = hdr.get("alg", "")
        secret = os.environ.get("SUPABASE_JWT_SECRET", "")
        if alg == "HS256":
            if not secret:
                raise jwt.InvalidTokenError("HS256 non configurato")
            key = secret
        elif alg in ("RS256", "ES256", "EdDSA"):
            key = _jwks().get_signing_key_from_jwt(token).key
        else:                       # esclude 'none' e algoritmi inattesi
            raise jwt.InvalidTokenError("algoritmo non ammesso")
        claims = jwt.decode(token, key, algorithms=[alg], audience="authenticated", issuer=_issuer(),
                            options={"require": ["exp", "sub", "aud", "iss"]}, leeway=10)
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Sessione scaduta: accedi di nuovo", headers={"WWW-Authenticate": "Bearer"})
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(401, "Accesso non valido", headers={"WWW-Authenticate": "Bearer"})
    except Exception:               # JWKS irraggiungibile ecc.: mai un 500 con dettagli
        raise HTTPException(401, "Impossibile verificare l'accesso", headers={"WWW-Authenticate": "Bearer"})
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        raise HTTPException(401, "Accesso non valido")
    return claims


# ---- limitazione della frequenza (finestra scorrevole, per utente; in memoria per istanza)
_hits: dict[str, list[float]] = {}
RATE_LIMIT = int(os.environ.get("ASTRO_RATE_LIMIT", "120"))        # richieste
RATE_WINDOW = int(os.environ.get("ASTRO_RATE_WINDOW", "60"))       # secondi


def rate_check(key: str, limit: int | None = None, window: int | None = None):
    limit, window = limit or RATE_LIMIT, window or RATE_WINDOW
    now = time.monotonic()
    q = [t for t in _hits.get(key, []) if now - t < window]
    if len(q) >= limit:
        _hits[key] = q
        raise HTTPException(429, "Troppe richieste: riprova tra qualche istante",
                            headers={"Retry-After": str(window)})
    q.append(now)
    _hits[key] = q
    if len(_hits) > 20000:          # evita crescita illimitata
        for k in [k for k, v in _hits.items() if not v or now - v[-1] > window]:
            _hits.pop(k, None)


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")) or "?"


async def authenticate(request: Request):
    """Dipendenza globale: imposta l'utente corrente e applica il limite di frequenza."""
    path = request.url.path
    if mode() != "supabase":
        tok = set_user(LOCAL_USER)          # sviluppo locale: nessun login, nessun limite
    elif not path.startswith("/api/") or path in PUBLIC_PATHS:
        rate_check("ip:" + client_ip(request), limit=RATE_LIMIT * 3)
        yield
        return
    else:
        rate_check("ip:" + client_ip(request), limit=RATE_LIMIT * 3)      # anche prima di verificare
        h = request.headers.get("authorization", "")
        if not h.lower().startswith("bearer ") or len(h) > 8192:
            raise HTTPException(401, "Accesso richiesto", headers={"WWW-Authenticate": "Bearer"})
        claims = verify_token(h[7:].strip())
        rate_check("u:" + claims["sub"])
        request.state.user = claims
        tok = set_user(claims["sub"])
    try:
        yield
    finally:
        reset_user(tok)
