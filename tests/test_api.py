"""Test d'integrazione dell'API (esegue gli endpoint nel pool di thread, come in produzione)."""
import os, tempfile
os.environ["ASTRO_DB"] = os.path.join(tempfile.mkdtemp(), "t.sqlite3")
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from api.main import app

c = TestClient(app)
CH = {"year": 1985, "month": 7, "day": 14, "hour": 15, "minute": 30, "lat": 45.4642, "lon": 9.19, "tz": "Europe/Rome", "name": "Test"}


def test_meta():
    m = c.get("/api/meta").json()
    assert m["library"]["version"].startswith("2.10") and "P" in m["house_systems"]
    assert len(m["aspects"]) == 11 and len(m["orbs_natal"]["enabled_aspects"]) == 8   # 3 aspetti minori in più, spenti di default
    assert {"semisextile", "quintile", "biquintile"}.isdisjoint(m["orbs_natal"]["enabled_aspects"])


def test_chart_and_interpretation():
    r = c.post("/api/chart", json={"chart": CH}).json()
    assert r["chart"]["points"][0]["sign_name"] == "Cancro" and r["interpretation"]["core"]
    assert r["chart"]["time"]["utc"].startswith("1985-07-14T13:30")


def test_sidereal_chart():
    r = c.post("/api/chart", json={"chart": {**CH, "sidereal": True, "ayanamsa": "fagan_bradley", "house_system": "K"}}).json()["chart"]
    assert r["zodiac"]["sidereal"] and 24 < r["zodiac"]["ayanamsa_value"] < 25.5 and r["houses"]["system"] == "K"


def test_ingress_saturn_aries():
    r = c.post("/api/ingresses", json={"bodies": ["saturn"], "sign": 0, "range": {"start": "2025-01-01", "end": "2027-01-01"}}).json()
    assert [e["iso"][:10] for e in r] == ["2025-05-25", "2026-02-14"]


def test_threads_consistent():
    def f(_):
        return c.post("/api/positions", json={"when": {"datetime": "2026-11-28T19:00:00"}}).json()["positions"][0]["lon"]
    with ThreadPoolExecutor(8) as ex:
        vals = list(ex.map(f, range(24)))
    assert len(set(vals)) == 1


def test_transits_and_save_roundtrip():
    sid = c.post("/api/charts", json={"chart": CH}).json()["id"]
    assert any(x["name"] == "Test" for x in c.get("/api/charts").json())
    r = c.post("/api/transits", json={"chart_id": sid, "range": {"start": "2026-01-01", "end": "2026-12-31"}, "transit_bodies": ["saturn", "pluto"]}).json()
    assert r and all({"start", "end", "exact", "status", "duration_days"} <= set(t) for t in r if t["start"] and t["end"])
    c.delete(f"/api/charts/{sid}")
    assert not any(x["id"] == sid for x in c.get("/api/charts").json())


def test_aspect_search_natal_point():
    r = c.post("/api/aspects/search", json={"a": "saturn", "b": "sun", "aspects": ["conjunction", "square", "opposition", "trine"],
                                             "range": {"start": "2026-01-01", "end": "2030-12-31"}, "chart": CH}).json()
    assert isinstance(r, list)


def test_horoscopes_all_periods():
    for p in ("daily", "weekly", "monthly", "yearly"):
        r = c.post("/api/horoscope", json={"period": p, "date": "2026-12-01", "sign": 4}).json()
        assert r["events"] is not None and r["text"]["sky"]


def test_errors_are_400():
    assert c.post("/api/positions", json={"when": {"datetime": "0500-01-01T00:00:00"}}).status_code == 400
    assert c.post("/api/positions", json={"when": {"datetime": "2026-01-01T00:00:00", "tz": "Nope/Zone"}}).status_code == 400


def test_timezones_list():
    r = c.get("/api/timezones").json()
    assert r["ok"] and r["zones"][0] == "Europe/Rome" and "America/New_York" in r["zones"] and len(r["zones"]) > 300


def test_bad_timezone_message_is_helpful():
    r = c.post("/api/horoscope", json={"period": "daily", "date": "2026-12-01", "tz": "Roma"})
    assert r.status_code == 400 and "elenco" in r.json()["detail"]


def test_natal_aspect_details_for_every_aspect():
    from fastapi.testclient import TestClient
    r = TestClient(__import__("api.main", fromlist=["app"]).app).post("/api/chart", json={"chart": {
        "year": 1985, "month": 6, "day": 12, "hour": 8, "minute": 15, "lat": 45.4642, "lon": 9.19, "tz": "Europe/Rome"}}).json()
    det = r["interpretation"]["aspect_details"]
    assert det and all(f"{a['a']}|{a['b']}|{a['aspect']}" in det for a in r["chart"]["aspects"])
    d = next(iter(det.values()))
    assert {"lead", "general", "planets", "signs", "dynamics", "precision"} <= set(d)
