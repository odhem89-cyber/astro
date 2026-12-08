"""Livello dati su PostgreSQL reale (si salta se PostgreSQL non è installato)."""
import glob
import os
import shutil
import subprocess
import tempfile
import time

import pytest

BIN = (glob.glob("/usr/lib/postgresql/*/bin") or [None])[-1]
pytestmark = pytest.mark.skipif(not BIN or os.geteuid() != 0, reason="PostgreSQL locale non disponibile")


@pytest.fixture(scope="module")
def pgurl():
    d = tempfile.mkdtemp()
    shutil.chown(d, "postgres")
    data = os.path.join(d, "data")

    def pg(*a, **k):
        return subprocess.run(["su", "postgres", "-c", " ".join(a)], check=True, capture_output=True, **k)
    pg(f"{BIN}/initdb -D {data} -A trust")
    pg(f"{BIN}/pg_ctl -D {data} -o \"-p 54329 -k {d}\" -l {d}/log -w start")
    url = f"postgresql://postgres@127.0.0.1:54329/postgres"
    time.sleep(0.5)
    yield url
    pg(f"{BIN}/pg_ctl -D {data} -m fast stop")
    shutil.rmtree(d, ignore_errors=True)


def test_postgres_backend(pgurl, monkeypatch):
    from astrocore import db, userctx
    monkeypatch.setattr(db, "DATABASE_URL", pgurl)
    monkeypatch.setattr(db, "_pool", None)
    monkeypatch.setattr(db, "_ready", False)
    ch = {"name": "A", "year": 1990}
    t = userctx.set_user("alice")
    cid = db.save_chart("Alice", ch)
    assert db.get_chart(cid)["input"] == ch
    rid = db.save_return(cid, "sun", 2026, 0, {"place": "x"}, 2461000.5)
    assert db.save_return(cid, "sun", 2026, 0, {"place": "x"}, 2461000.6) == rid       # upsert
    db.save_orb_profile("p", "natal", {"a": 1})
    db.save_item("search", "s", {"q": 1})
    db.save_preferences({"t": 1})
    userctx.reset_user(t)
    t = userctx.set_user("bob")
    assert db.list_charts() == [] and db.get_chart(cid) is None and db.list_returns() == []
    assert db.list_items() == [] and db.get_preferences() == {} and db.list_orb_profiles() == []
    with pytest.raises(LookupError):
        db.save_chart("x", ch, cid)
    with pytest.raises(LookupError):
        db.save_return(cid, "sun", 2026, 1, {}, 1.0)
    db.delete_chart(cid)
    db.save_orb_profile("p", "transit", {"b": 2})                                       # stesso nome, altro utente
    userctx.reset_user(t)
    t = userctx.set_user("alice")
    assert len(db.list_charts()) == 1 and len(db.list_returns()) == 1
    assert db.get_orb_profile("p")["kind"] == "natal"
    db.delete_chart(cid)
    assert db.list_returns() == []                                                       # a cascata sull'archivio
    db.delete_user_data()
    assert db.export_user_data()["charts"] == [] and db.get_preferences() == {}
    userctx.reset_user(t)


def test_database_irraggiungibile_da_503(monkeypatch):
    """Host sbagliato → risposta 503 chiara (con CORS), non un 500 muto/timeout lungo."""
    import importlib, sys
    from astrocore import db
    monkeypatch.setattr(db, "DATABASE_URL", "postgresql://u:p@host-inesistente.invalid:6543/postgres")
    monkeypatch.setattr(db, "_pool", None)
    monkeypatch.setenv("ASTRO_PG_TIMEOUT", "2")
    import pytest
    with pytest.raises(db.DatabaseUnavailable):
        db.list_charts()
