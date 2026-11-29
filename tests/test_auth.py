"""Autenticazione JWT (Supabase), isolamento per utente, limiti, sicurezza HTTP."""
import importlib
import json
import os
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

URL = "https://proj.supabase.co"
SECRET = "s" * 40
CH = {"name": "Mario", "year": 1985, "month": 6, "day": 12, "hour": 8, "minute": 15,
      "lat": 45.4642, "lon": 9.19, "tz": "Europe/Rome"}


def tok(sub="u1", secret=SECRET, exp=3600, aud="authenticated", iss=URL + "/auth/v1", alg="HS256", key=None, **extra):
    p = {"sub": sub, "aud": aud, "iss": iss, "exp": int(time.time()) + exp, "email": f"{sub}@x.it", **extra}
    return jwt.encode(p, key or secret, algorithm=alg)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ASTRO_AUTH", "supabase")
    monkeypatch.setenv("SUPABASE_URL", URL)
    monkeypatch.setenv("SUPABASE_JWT_SECRET", SECRET)
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon-public")
    from astrocore import db
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "t.sqlite3"))
    monkeypatch.setattr(db, "DATABASE_URL", "")
    import importlib.util
    spec = importlib.util.spec_from_file_location("api.main_prod", os.path.join(os.path.dirname(__file__), "..", "api", "main.py"))
    m = importlib.util.module_from_spec(spec)           # copia isolata: non tocca l'app usata dagli altri test
    import sys
    sys.modules["api.main_prod"] = m
    spec.loader.exec_module(m)
    from api import auth
    auth._hits.clear()
    yield TestClient(m.app)


def H(t):
    return {"Authorization": "Bearer " + t}


def test_public_endpoints_and_config_hide_secrets(client):
    assert client.get("/api/health").json() == {"ok": True}
    c = client.get("/api/config").json()
    assert c["auth"] == "supabase" and c["supabase_url"] == URL and c["supabase_anon_key"] == "anon-public"
    assert SECRET not in json.dumps(c)
    assert client.get("/").status_code == 200


def test_protected_requires_valid_token(client):
    assert client.get("/api/charts").status_code == 401
    assert client.get("/api/charts", headers={"Authorization": "Bearer xxx"}).status_code == 401
    assert client.get("/api/charts", headers=H(tok())).status_code == 200


@pytest.mark.parametrize("bad", [
    lambda: tok(exp=-100),                                  # scaduto
    lambda: tok(secret="x" * 40),                           # firma errata
    lambda: tok(aud="anon"),                                # audience errata
    lambda: tok(iss="https://evil.example/auth/v1"),        # emittente errato
    lambda: jwt.encode({"sub": "u1", "aud": "authenticated", "iss": URL + "/auth/v1"}, SECRET, "HS256"),  # senza exp
])
def test_bad_tokens_rejected(client, bad):
    assert client.get("/api/charts", headers=H(bad())).status_code == 401


def test_alg_none_rejected(client):
    t = jwt.encode({"sub": "u1", "aud": "authenticated", "iss": URL + "/auth/v1", "exp": int(time.time()) + 99},
                   None, algorithm="none")
    assert client.get("/api/charts", headers=H(t)).status_code == 401


def test_rs256_via_jwks(client, monkeypatch):
    monkeypatch.delenv("SUPABASE_JWT_SECRET")
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class FakeJwk:
        def __init__(self, k): self.key = k

    class FakeClient:
        def get_signing_key_from_jwt(self, t): return FakeJwk(key.public_key())
    from api import auth
    monkeypatch.setattr(auth, "_jwks_client", FakeClient())
    t = tok(alg="RS256", key=key)
    assert client.get("/api/charts", headers=H(t)).status_code == 200
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    assert client.get("/api/charts", headers=H(tok(alg="RS256", key=other))).status_code == 401


def test_per_user_isolation(client):
    a, b = H(tok("alice")), H(tok("bob"))
    cid = client.post("/api/charts", json={"chart": CH}, headers=a).json()["id"]
    assert [c["id"] for c in client.get("/api/charts", headers=a).json()] == [cid]
    assert client.get("/api/charts", headers=b).json() == []
    # Bob non può usare, modificare, archiviare né cancellare il tema di Alice
    r = client.post("/api/compare", json={"configs": [{"kind": "natal", "chart_id": cid}]}, headers=b)
    assert r.status_code == 404
    assert client.post("/api/charts", json={"chart": CH, "id": cid}, headers=b).status_code == 404
    r = client.post("/api/returns/archive", json={"chart_id": cid, "body": "sun", "year": 2026, "index": 0}, headers=b)
    assert r.status_code == 404
    client.delete(f"/api/charts/{cid}", headers=b)
    assert len(client.get("/api/charts", headers=a).json()) == 1
    # archivio rivoluzioni, profili, elementi, preferenze: separati
    rid = client.post("/api/returns/archive", json={"chart_id": cid, "body": "sun", "year": 2026, "index": 0}, headers=a).json()["id"]
    assert client.get("/api/returns/archive", headers=b).json() == []
    client.delete(f"/api/returns/archive/{rid}", headers=b)
    assert len(client.get("/api/returns/archive", headers=a).json()) == 1
    iid = client.post("/api/items", json={"kind": "synastry", "name": "S1", "data": {"x": 1}}, headers=a).json()["id"]
    assert client.get("/api/items", headers=b).json() == []
    client.delete(f"/api/items/{iid}", headers=b)
    assert len(client.get("/api/items", headers=a).json()) == 1
    client.put("/api/preferences", json={"theme": "dark"}, headers=a)
    assert client.get("/api/preferences", headers=b).json() == {}
    assert client.get("/api/preferences", headers=a).json() == {"theme": "dark"}
    # i profili di orbi hanno lo stesso nome ma sono distinti per utente
    cfg = {"orbs": {}}
    for h in (a, b):
        client.put("/api/orb-profiles", json={"name": "mio", "kind": "natal", "config": cfg}, headers=h)
    assert len(client.get("/api/orb-profiles", headers=a).json()) == 1


def test_identity_comes_from_token_not_client(client):
    cid = client.post("/api/charts", json={"chart": CH}, headers=H(tok("alice"))).json()["id"]
    # un eventuale user_id inviato dal client è ignorato
    r = client.get(f"/api/charts?user_id=alice", headers=H(tok("bob")))
    assert r.json() == [] and cid


def test_me_export_and_delete(client):
    a = H(tok("alice", user_metadata={"full_name": "Alice R"}))
    client.post("/api/charts", json={"chart": CH}, headers=a)
    me = client.get("/api/me", headers=a).json()
    assert me["id"] == "alice" and me["email"] == "alice@x.it" and me["name"] == "Alice R"
    assert len(client.get("/api/account/export", headers=a).json()["charts"]) == 1
    client.delete("/api/account/data", headers=a)
    assert client.get("/api/charts", headers=a).json() == []


def test_validation_and_limits(client):
    a = H(tok("alice"))
    bad = dict(CH, lat=95)
    assert client.post("/api/charts", json={"chart": bad}, headers=a).status_code == 422
    assert client.post("/api/charts", json={"chart": dict(CH, name="x" * 500)}, headers=a).status_code == 422
    assert client.post("/api/items", json={"kind": "boh", "name": "a", "data": {}}, headers=a).status_code == 400
    big = {"k": "x" * 70000}
    assert client.post("/api/items", json={"kind": "search", "name": "a", "data": big}, headers=a).status_code == 400
    assert client.get("/api/cities?q=" + "a" * 200, headers=a).status_code == 422
    assert client.post("/api/charts", content=b"x" * 300000, headers={**a, "content-length": "300000"}).status_code == 413


def test_rate_limit(client, monkeypatch):
    from api import auth
    monkeypatch.setattr(auth, "RATE_LIMIT", 5)
    a = H(tok("alice"))
    codes = [client.get("/api/charts", headers=a).status_code for _ in range(8)]
    assert codes[:5] == [200] * 5 and 429 in codes[5:]
    assert client.get("/api/charts", headers=H(tok("bob"))).status_code == 200   # limite per utente


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert "strict-transport-security" in r.headers and r.headers["cache-control"] == "no-store"
    assert client.get("/docs").status_code == 404 and client.get("/openapi.json").status_code == 404
