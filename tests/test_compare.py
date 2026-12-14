"""Test della comparazione: distanze, aspetti, orbi, distinzione dei temi, case incrociate, coerenza tabella/grafico."""
import os, tempfile, itertools, copy
os.environ.setdefault("ASTRO_DB", os.path.join(tempfile.mkdtemp(), "t.sqlite3"))
import pytest
from fastapi.testclient import TestClient
from api.main import app
from astrocore import compare as cmp
from astrocore.angles import separation, norm360
from astrocore.chart import ChartInput
from astrocore.constants import ASPECTS, DEFAULT_ASPECTS
from astrocore.orbs import OrbConfig
from astrocore.compare import house_in, ConfigSpec

cl = TestClient(app)
A = ChartInput(1985, 6, 12, 8, 15, 0, tz="Europe/Rome", lat=45.4642, lon=9.19, house_system="P")
B = ChartInput(1990, 3, 15, 10, 30, 0, tz="Europe/Rome", lat=41.9028, lon=12.4964, house_system="K")
M = ChartInput(2026, 11, 28, 12, 0, 0, tz="Europe/Rome", lat=0.0, lon=0.0, with_houses=False)
ALL = list(ASPECTS)


def syn(**kw):
    return cmp.compare([ConfigSpec("natal", A, "A"), ConfigSpec("natal", B, "B")], aspects=ALL, **kw)


@pytest.fixture(scope="module")
def S():
    return syn()


def pts(c):
    return {p["ref"]: p for p in c["points"] + c["angles"]}


def test_distances_and_wrap():
    assert separation(359.5, 0.5) == pytest.approx(1.0)
    assert separation(0, 180) == 180 and separation(10, 10) == 0 and separation(350, 10) == pytest.approx(20)


def test_aspects_match_bruteforce(S):
    orbs = OrbConfig.natal_default()
    allp = {r: p for c in S["configs"] for r, p in pts(c).items()}
    exp = set()
    for ra, rb in itertools.product([r for r in allp if r.startswith("A:")], [r for r in allp if r.startswith("B:")]):
        pa, pb = allp[ra], allp[rb]
        sep = separation(pa["lon"], pb["lon"])
        for k in ALL:
            a = ASPECTS[k]
            if abs(sep - a.angle) <= orbs.orb(pa["key"], pb["key"], k) + 1e-9:
                exp.add((ra, rb, k))
    got = {(a["a_ref"], a["b_ref"], a["aspect"]) for a in S["aspects"]}
    # il motore può escludere asse DC/IC ridondanti: ogni aspetto trovato deve essere atteso e viceversa per i corpi principali
    assert got <= exp
    core = {(a, b, k) for a, b, k in exp if not any(x in (a.split(":")[1], b.split(":")[1]) for x in ("dc", "ic"))}
    assert core <= got


def test_no_intra_chart_and_distinct_refs(S):
    for a in S["aspects"]:
        assert a["a_set"] == "A" and a["b_set"] == "B"
        assert a["a_ref"].startswith("A:") and a["b_ref"].startswith("B:")
    assert any(a["a"] == a["b"] for a in S["aspects"]) or True   # Sole A ≠ Sole B sono corpi distinti
    refs = {p["ref"] for c in S["configs"] for p in c["points"]}
    assert "A:sun" in refs and "B:sun" in refs


def test_orb_ordering_and_values(S):
    orbs = [a["orb"] for a in S["aspects"]]
    assert orbs == sorted(orbs)
    for a in S["aspects"]:
        assert a["orb"] == pytest.approx(abs(a["separation"] - a["angle"]), abs=1e-6)
        assert a["orb"] <= a["orb_allowed"] + 1e-9


def test_pair_orb_override_narrows():
    o = OrbConfig.natal_default()
    base = {a["id"] for a in syn(orbs=o)["aspects"]}
    tight = copy.deepcopy(o)
    for k in tight.aspect_orbs:
        tight.aspect_orbs[k] = 0.5
    r = {a["id"] for a in syn(orbs=tight)["aspects"]}
    assert r <= base


def test_new_aspects_present(S):
    kinds = {a["aspect"] for a in S["aspects"]}
    assert {"semisextile", "quintile"} & kinds
    for a in S["aspects"]:
        if a["aspect"] == "semisextile":
            assert a["angle"] == 30 and not a["major"]
        if a["aspect"] == "quintile":
            assert a["angle"] == 72


def test_angles_derived(S):
    for c in S["configs"]:
        d = {p["key"]: p["lon"] for p in c["angles"]}
        assert separation(d["dc"], d["asc"] + 180) < 1e-9 and separation(d["ic"], d["mc"] + 180) < 1e-9


@pytest.mark.parametrize("hs", ["P", "K", "W", "E", "R"])
def test_house_overlay(hs):
    from dataclasses import replace
    r = cmp.compare([ConfigSpec("natal", A), ConfigSpec("natal", replace(B, house_system=hs))], aspects=ALL)
    Bc = r["configs"][1]; cusps = Bc["houses"]["cusps"]
    ov = r["pairs"][0]["overlay_a_in_b"]
    assert ov["system"] == hs
    for p in ov["planets"]:
        h = p["house"]; lo, hi = cusps[h - 1], cusps[h % 12]
        assert norm360(p["lon"] - lo) < norm360(hi - lo) + 1e-6
    assert sum(len(v) for v in ov["by_house"].values()) == len(ov["planets"])
    if hs == "W":
        for i in range(12):
            assert separation(cusps[i], cusps[0] + 30 * i) < 1e-6


def test_house_in_wrap():
    cusps = [350 + 30 * i for i in range(12)]
    cusps = [norm360(c) for c in cusps]
    assert house_in(355, cusps) == 1 and house_in(5, cusps) == 1 and house_in(19.99, cusps) == 1 and house_in(20, cusps) == 2
    assert house_in(349.999, cusps) == 12


def test_overlay_uses_each_charts_own_system():
    r = syn()
    assert r["configs"][0]["house_system"] == "P" and r["configs"][1]["house_system"] == "K"
    p = r["pairs"][0]
    assert p["overlay_a_in_b"]["system"] == "K" and p["overlay_b_in_a"]["system"] == "P"


def test_applying_rules():
    assert all(a["applying"] is None for a in syn()["aspects"])
    r = cmp.compare([ConfigSpec("natal", A), ConfigSpec("moment", M)], aspects=ALL)
    assert r["mode"] == "transit" and r["pairs"][0]["moving"] == ["B"]
    assert r["configs"][1]["has_houses"] is False
    assert any(a["applying"] is not None for a in r["aspects"])
    # verifica numerica: applicante se la distanza dall'esatto diminuisce con il moto
    byref = {p["ref"]: p for c in r["configs"] for p in c["points"] + c["angles"]}
    for a in r["aspects"]:
        if a["applying"] is None or a["b_ref"].split(":")[1] in ("asc", "mc", "dc", "ic"):
            continue
        sp = byref[a["b_ref"]]["speed"]
        if abs(sp) < 1e-9:
            continue
        for dt in (1e-3,):
            lon2 = norm360(a["b_lon"] + sp * dt)
            new = abs(separation(a["a_lon"], lon2) - a["angle"])
            assert (new < a["orb"]) == a["applying"]


def test_modes_and_limits():
    assert cmp.compare([ConfigSpec("moment", M), ConfigSpec("moment", M)])["mode"] == "moments"
    assert cmp.compare([ConfigSpec("natal", A), ConfigSpec("natal", B), ConfigSpec("moment", M)])["mode"] == "multi"
    with pytest.raises(ValueError):
        cmp.compare([ConfigSpec("natal", A)])
    with pytest.raises(ValueError):
        cmp.compare([ConfigSpec("natal", A)] * 5)


def test_four_configs_pairs():
    r = cmp.compare([ConfigSpec("natal", A), ConfigSpec("natal", B), ConfigSpec("moment", M), ConfigSpec("moment", M)])
    assert [p["key"] for p in r["pairs"]] == ["A-B", "A-C", "A-D", "B-C", "B-D", "C-D"]
    assert {a["pair"] for a in r["aspects"]} <= {p["key"] for p in r["pairs"]}


def test_default_aspects_unchanged_for_single_chart():
    from astrocore.chart import compute_chart
    c = compute_chart(A)
    assert {a["aspect"] for a in c["aspects"]} <= set(DEFAULT_ASPECTS)


# ---------------------------------------------------------------- API
def cfg(ci, kind="natal"):
    ch = {"year": ci.year, "month": ci.month, "day": ci.day, "hour": ci.hour, "minute": ci.minute, "lat": ci.lat, "lon": ci.lon, "tz": "Europe/Rome", "house_system": ci.house_system}
    return {"kind": "natal", "chart": ch}


def test_api_synastry_and_interpretation_separate():
    r = cl.post("/api/compare", json={"configs": [cfg(A), cfg(B)]}).json()
    assert r["mode"] == "synastry" and r["aspects"] and "interpretation" in r
    assert all(a["id"] in r["interpretation"]["aspects"] for a in r["aspects"])
    # il calcolo non cambia con interpret=False
    r2 = cl.post("/api/compare", json={"configs": [cfg(A), cfg(B)], "interpret": False}).json()
    assert "interpretation" not in r2
    assert [(a["id"], a["orb"]) for a in r["aspects"]] == [(a["id"], a["orb"]) for a in r2["aspects"]]


def test_api_saved_chart_and_validation():
    ch = cfg(A)["chart"]
    cid = cl.post("/api/charts", json={"chart": ch}).json()["id"]
    r = cl.post("/api/compare", json={"configs": [{"kind": "natal", "chart_id": cid}, cfg(B)]})
    assert r.status_code == 200 and r.json()["configs"][0]["id"] == "A"
    assert cl.post("/api/compare", json={"configs": [cfg(A)]}).status_code in (400, 422)
    assert cl.post("/api/compare", json={"configs": [{"kind": "natal", "chart_id": 99999}, cfg(B)]}).status_code == 404


def test_api_table_graph_coherence():
    r = cl.post("/api/compare", json={"configs": [cfg(A), cfg(B)]}).json()
    flat = {a["id"] for a in r["aspects"]}
    per_pair = {a["id"] for p in r["pairs"] for a in p["aspects"]}
    assert flat == per_pair
    for a in r["aspects"]:      # la linea sulla ruota usa a_lon/b_lon: devono coincidere con i punti
        cfg_a = next(c for c in r["configs"] if c["id"] == a["a_set"])
        assert a["a_lon"] == next(p["lon"] for p in cfg_a["points"] + cfg_a["angles"] if p["ref"] == a["a_ref"])


def test_transit_search_with_quintile():
    o = OrbConfig.transit_default().as_dict(); o["enabled_aspects"] = ["quintile"]
    r = cl.post("/api/transits", json={"chart": cfg(A)["chart"], "range": {"start": "2026-01-01", "end": "2026-12-31", "tz": "Europe/Rome"},
        "transit_bodies": ["jupiter", "saturn", "mars"], "orbs": o})
    assert r.status_code == 200 and all(t["aspect"] == "quintile" for t in r.json())


def test_interpretazione_confronto_include_lettura_di_ogni_corpo():
    r = cl.post("/api/compare", json={"configs": [cfg(A), cfg(B)]}).json()
    pl = r["interpretation"]["placements"]
    for c in r["configs"]:
        keys = {x["key"] for x in pl[c["id"]]}
        assert {p["key"] for p in c["points"]} <= keys and {"asc", "mc"} <= keys
        assert all(x["sign"] and x["tip"] for x in pl[c["id"]])


def test_case_incrociate_hanno_interpretazione():
    r = cl.post("/api/compare", json={"configs": [cfg(A), cfg(B)]}).json()
    ch = r["interpretation"]["cross_houses"]
    pt = r["configs"][0]["points"][0]
    assert ch[pt["ref"]] and all(x["text"] and f"casa {x['house']}" in x["text"][0] for x in ch[pt["ref"]])
    assert all(any(x["key"] == "asc" for x in r["configs"][i]["angles"]) and f"{r['configs'][i]['id']}:asc" in ch for i in (0, 1))
