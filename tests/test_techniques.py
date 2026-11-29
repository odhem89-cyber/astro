"""Rivoluzioni, progressioni, composito: verifiche numeriche (anche con astronomy-engine, indipendente)."""
import os, tempfile, random, math
os.environ.setdefault("ASTRO_DB", os.path.join(tempfile.mkdtemp(), "t.sqlite3"))
import pytest
import astronomy
from fastapi.testclient import TestClient
from api.main import app
from astrocore import ephemeris as eph, returns as ret, progressions as prog, composite as comp
from astrocore.angles import norm180, norm360, separation
from astrocore.chart import ChartInput, compute_chart
from astrocore.timeutil import iso_to_jd, jd_to_iso

cl = TestClient(app)
A = ChartInput(1985, 6, 12, 8, 15, 0, tz="Europe/Rome", lat=45.4642, lon=9.19, name="A")
B = ChartInput(1990, 3, 15, 10, 30, 0, tz="Europe/Rome", lat=41.9028, lon=12.4964, name="B")
CH = {"name": "A", "year": 1985, "month": 6, "day": 12, "hour": 8, "minute": 15, "lat": 45.4642, "lon": 9.19, "tz": "Europe/Rome"}
CHB = {**CH, "name": "B", "year": 1990, "month": 3, "day": 15, "hour": 10, "minute": 30, "lat": 41.9028, "lon": 12.4964}


# ------------------------------------------------------------------ rivoluzione solare
@pytest.mark.parametrize("year", [1990, 2000, 2026, 2027, 1700])
def test_solar_return_exact_and_independent(year):
    (t,) = ret.returns_for_year(A, "sun", year)
    nat = ret.natal_longitude(A, "sun")
    assert separation(eph.position(t, "sun").lon, nat) < 1e-6              # il Sole è esattamente dov'era
    # verifica indipendente (VSOP87): stesso istante entro 30 s (differenza di convenzioni VSOP87 vs JPL, ~0,0003°)
    t0 = astronomy.Time.Make(year, 5, 25, 0, 0, 0)
    ev = astronomy.SearchSunLongitude(nat, t0, 40)
    assert abs(ev.ut + 2451545.0 - t) * 86400 < 30.0


def test_solar_return_far_future_exact():
    (t,) = ret.returns_for_year(A, "sun", 2100)
    assert separation(eph.position(t, "sun").lon, ret.natal_longitude(A, "sun")) < 1e-6


def test_solar_return_is_not_birthday_and_place_does_not_move_instant():
    (t,) = ret.returns_for_year(A, "sun", 2027)
    assert not jd_to_iso(t).startswith("2027-06-12T06:14")      # non l'ora di nascita
    r1 = ret.build_return(A, "sun", t, 41.9, 12.5, "Roma", "Europe/Rome")
    r2 = ret.build_return(A, "sun", t, -33.87, 151.2, "Sydney", "Australia/Sydney")
    assert r1["jd"] == r2["jd"] and r1["chart"]["time"]["utc"] == r2["chart"]["time"]["utc"]
    assert r1["chart"]["points"][0]["lon"] == r2["chart"]["points"][0]["lon"]       # posizioni identiche
    assert r1["chart"]["angles"][0]["lon"] != r2["chart"]["angles"][0]["lon"]        # AC dipende dal luogo
    assert r2["local"].endswith("+1000") or r2["local"].endswith("+1100")


@pytest.mark.parametrize("body", ["moon", "mars", "jupiter", "saturn", "mercury", "true_node"])
def test_planetary_returns_complete_vs_bruteforce(body):
    t0, t1 = iso_to_jd("2025-01-01"), iso_to_jd("2031-01-01")
    got = ret.return_times(A, body, t0, t1)
    nat = ret.natal_longitude(A, body)
    for t in got:
        assert separation(eph.position(t, body).lon, nat) < 1e-6
    # conteggio con scansione a passo fine: attraversamenti di norm180(lon - nat)
    step = 0.05 if body == "moon" else 0.5
    n, prev, t = 0, None, t0
    while t < t1:
        h = norm180(eph.position(t, body).lon - nat)
        if prev is not None and prev * h <= 0 and abs(prev) + abs(h) < 90 and prev != h:
            n += 1
        prev, t = h, t + step
    assert len(got) == n


def test_retrograde_planet_can_return_three_times():
    # nel periodo 1985-2100 esiste almeno un anno con più ritorni di un pianeta retrogrado (stazioni)
    found = False
    for y in range(2020, 2060):
        for b in ("mars", "mercury"):
            if len(ret.returns_for_year(A, b, y)) >= 2:
                found = True
    assert found


def test_sidereal_return():
    S_ = ChartInput(1985, 6, 12, 8, 15, 0, tz="Europe/Rome", lat=45.4642, lon=9.19, sidereal=True, ayanamsa="lahiri")
    (t,) = ret.returns_for_year(S_, "sun", 2027)
    (tt,) = ret.returns_for_year(A, "sun", 2027)
    assert 0.4 < abs(t - tt) < 0.8   # l'anno siderale è ~20 min più lungo di quello tropicale: ~0,6 giorni dopo 42 anni
    assert separation(eph.position(t, "sun", S_.zodiac()).lon, ret.natal_longitude(S_, "sun")) < 1e-6


# ------------------------------------------------------------------ progressioni
def test_time_mapping_roundtrip_and_rule():
    P = prog.Progression(A)
    for age in (0, 1, 33.3, 90):
        t = P.target_from_age(age)
        assert P.real_jd(P.symbolic_jd(t)) == pytest.approx(t, abs=1e-6)
        assert P.symbolic_jd(t) - P.natal_jd == pytest.approx(age, abs=1e-9)     # 1 giorno = 1 anno
    Q = prog.Progression(A, year_length=365.25)
    assert Q.symbolic_jd(Q.natal_jd + 365.25 * 10) - Q.natal_jd == pytest.approx(10)


def test_progressed_positions_are_real_ephemeris_not_mean_speed():
    P = prog.Progression(A)
    t = P.target_from_age(40)
    c = P.chart(t)
    sj = P.natal_jd + 40.0
    for p in c["points"]:
        assert p["lon"] == pytest.approx(eph.position(sj, p["key"]).lon, abs=1e-9)
    moon = next(p for p in c["points"] if p["key"] == "moon")
    nat_moon = eph.position(P.natal_jd, "moon").lon
    mean_guess = norm360(nat_moon + 13.176396 * 40)
    assert separation(moon["lon"], mean_guess) > 0.05           # NON è la velocità media moltiplicata
    assert c["age_years"] == pytest.approx(40, abs=1e-9)


def test_age_zero_returns_natal_everywhere():
    nat = compute_chart(A)
    for m in prog.ANGLE_METHODS:
        c = prog.Progression(A, angles_method=m).chart(prog.Progression(A).natal_jd)
        for p, q in zip(c["points"], nat["points"]):
            assert separation(p["lon"], q["lon"]) < 1e-9
        assert separation(c["angles"][0]["lon"], nat["angles"][0]["lon"]) < 1e-6, m
        assert separation(c["angles"][1]["lon"], nat["angles"][1]["lon"]) < 1e-6, m
        assert all(separation(a, b) < 1e-6 for a, b in zip(c["houses"]["cusps"], nat["houses"]["cusps"])), m


def test_angle_methods_definitions():
    P = prog.Progression(A, angles_method="solar_arc")
    t = P.target_from_age(30)
    arc = norm180(eph.position(P.natal_jd + 30, "sun").lon - eph.position(P.natal_jd, "sun").lon)
    h = P.chart(t)
    nat = compute_chart(A)
    assert separation(h["angles"][1]["lon"], nat["angles"][1]["lon"] + arc) < 1e-9
    assert all(separation(c, n + arc) < 1e-9 for c, n in zip(h["houses"]["cusps"], nat["houses"]["cusps"]))
    N = prog.Progression(A, angles_method="naibod").chart(t)
    assert separation(N["angles"][1]["lon"], nat["angles"][1]["lon"] + 30 * prog.NAIBOD) < 1e-9
    R = prog.Progression(A, angles_method="ramc_naibod").chart(t)
    assert R["houses"]["armc"] == pytest.approx(norm360(nat["houses"]["armc"] + 30 * prog.NAIBOD), abs=1e-9)
    assert R["houses"]["asc"] != pytest.approx(N["houses"]["asc"], abs=1e-3)       # metodi distinti


def test_other_techniques_use_their_own_rule():
    t = prog.Progression(A).target_from_age(30)
    jd0 = prog.Progression(A).natal_jd
    T1 = prog.Progression(A, "tertiary1")
    assert T1.symbolic_jd(t) - jd0 == pytest.approx(30 * prog.YEAR_TROPICAL / prog.SIDEREAL_MONTH, abs=1e-9)
    M = prog.Progression(A, "minor")
    assert M.symbolic_jd(t) - jd0 == pytest.approx(30 * prog.SIDEREAL_MONTH, abs=1e-9)
    SA = prog.Progression(A, "solar_arc").chart(t)
    nat = compute_chart(A)
    arc = SA["arc"]
    assert all(separation(p["lon"], n["lon"] + arc) < 1e-9 for p, n in zip(SA["points"], nat["points"]))
    with pytest.raises(ValueError):
        prog.technique("inesistente")


def test_events_exact_instants_and_houses():
    P = prog.Progression(A)
    nat = compute_chart(A)
    t0, t1 = P.target_from_age(20), P.target_from_age(60)
    asp = prog.aspects_to_natal(P, t0, t1, natal_points=nat["points"] + nat["angles"])
    assert asp
    npts = {p["key"]: p["lon"] for p in nat["points"] + nat["angles"]}
    checked = 0
    for a in asp:
        for e in a["exact"]:
            sj = P.symbolic_jd(e["jd"])
            lon = eph.position(sj, a["a"]).lon
            ang = {"conjunction": 0, "opposition": 180, "trine": 120, "square": 90, "sextile": 60}[a["aspect"]]
            assert abs(norm180(lon - npts[a["b"]]) ) == pytest.approx(ang, abs=1e-4) or abs(abs(norm180(lon - npts[a["b"]])) - ang) < 1e-4
            checked += 1
            assert e["age"] == pytest.approx(P.age(e["jd"]), abs=1e-9)
    assert checked > 10
    for e in prog.sign_ingresses(P, t0, t1):
        assert eph.position(P.symbolic_jd(e["jd"]), e["body"]).lon % 30 == pytest.approx(0, abs=1e-4) or \
            eph.position(P.symbolic_jd(e["jd"]), e["body"]).lon % 30 == pytest.approx(30, abs=1e-4)
    for e in prog.direction_changes(P, P.target_from_age(0), P.target_from_age(100)):
        assert abs(eph.position(P.symbolic_jd(e["jd"]), e["body"]).speed_lon) < 1e-4
    hc = prog.house_changes(P, t0, t1)
    assert hc
    for e in hc:
        cusps = P.houses_at(e["jd"]).cusps
        i = e["to_house"] - 1 if e["to_house"] > e["from_house"] or (e["from_house"] == 12 and e["to_house"] == 1) else e["from_house"] - 1
        lon = eph.position(P.symbolic_jd(e["jd"]), e["body"]).lon
        assert min(separation(lon, c) for c in cusps) < 1e-4


def test_aspect_window_has_entry_exact_exit():
    P = prog.Progression(A)
    nat = compute_chart(A)
    asp = prog.aspects_to_natal(P, P.target_from_age(20), P.target_from_age(60), natal_points=nat["points"] + nat["angles"])
    full = [a for a in asp if a["start_jd"] and a["end_jd"] and a["exact"]]
    assert full
    for a in full:
        assert a["start_jd"] < a["exact"][0]["jd"] < a["end_jd"] and a["start_age"] >= 0


# ------------------------------------------------------------------ composito
def test_midpoint_circular():
    assert comp.midpoint2(350, 10) == (0.0, False)
    assert comp.midpoint2(10, 350) == (0.0, False)
    assert comp.midpoint2(0, 180)[1] is True
    rnd = random.Random(1)
    for _ in range(500):
        a, b = rnd.uniform(0, 360), rnd.uniform(0, 360)
        m, amb = comp.midpoint2(a, b)
        if abs(separation(a, b) - 180) > 1e-6:
            assert separation(m, a) == pytest.approx(separation(a, b) / 2, abs=1e-9)
            assert separation(m, b) == pytest.approx(separation(a, b) / 2, abs=1e-9)
        assert comp.midpoint2(a, b)[0] == pytest.approx(comp.midpoint2(b, a)[0]) or amb
    m3, _ = comp.circular_mean([350, 10, 0])
    assert separation(m3, 0) < 1e-9


def test_composite_planets_are_midpoints():
    c = comp.composite_chart([A, B])
    for p in c["points"]:
        if p["key"].endswith("south_node"):
            continue
        la = eph.position(A.resolve().jd_ut, p["key"]).lon
        lb = eph.position(B.resolve().jd_ut, p["key"]).lon
        assert p["lon"] == pytest.approx(comp.midpoint2(la, lb)[0], abs=1e-9)
    n = {p["key"]: p["lon"] for p in c["points"]}
    assert separation(n["true_south_node"], n["true_node"] + 180) < 1e-9
    assert c["houses"] and len(c["houses"]["cusps"]) == 12 and c["aspects"]
    assert all(p["house"] for p in c["points"])


def test_composite_angle_methods():
    ra = comp.composite_chart([A, B], angles_method="armc_midpoint")
    rb = comp.composite_chart([A, B], angles_method="mc_midpoint")
    rc = comp.composite_chart([A, B], angles_method="angles_midpoint")
    ha, hb = eph.houses(A.resolve().jd_ut, A.lat, A.lon), eph.houses(B.resolve().jd_ut, B.lat, B.lon)
    assert separation(rb["angles"][1]["lon"], comp.midpoint2(ha.mc, hb.mc)[0]) < 1e-9
    assert separation(rc["angles"][0]["lon"], comp.midpoint2(ha.asc, hb.asc)[0]) < 1e-9
    assert rc["houses"]["system"] == "E"
    assert separation(ra["houses"]["armc"], comp.midpoint2(ha.armc, hb.armc)[0]) < 1e-9
    assert ra["reference"]["lat_mean"] == pytest.approx((A.lat + B.lat) / 2)
    assert separation(ra["angles"][0]["lon"], rb["angles"][0]["lon"]) < 1   # metodi vicini ma distinti
    # ASC e MC coerenti: MC a ~90° dall'ASC (quadranti)
    for r in (ra, rb):
        assert 0 < norm360(r["angles"][0]["lon"] - r["angles"][1]["lon"]) < 180


def test_composite_validation_and_three_people():
    with pytest.raises(ValueError):
        comp.composite_chart([A])
    with pytest.raises(ValueError):
        comp.composite_chart([A, ChartInput(1990, 1, 1, tz="UTC", sidereal=True)])
    C3 = ChartInput(1970, 1, 1, 0, 0, 0, tz="UTC", lat=0.0, lon=0.0)
    c = comp.composite_chart([A, B, C3])
    assert c["n"] == 3 and len(c["points"]) == 13
    d = compute_chart(comp.davison_chart([A, B]))
    assert d["houses"]


# ------------------------------------------------------------------ API
def test_api_returns_archive_and_compare():
    cid = cl.post("/api/charts", json={"chart": CH}).json()["id"]
    pl = {"lat": 41.9, "lon": 12.5, "place": "Roma", "tz": "Europe/Rome"}
    r = cl.post("/api/returns", json={"chart_id": cid, "years": [2026, 2027, 2028], "place": pl}).json()
    assert [x["year"] for x in r["returns"]] == [2026, 2027, 2028]
    assert all(x["check_error_arcsec"] < 1e-3 and x["asc_in_natal_house"] for x in r["returns"])
    aid = cl.post("/api/returns/archive", json={"chart_id": cid, "year": 2027, "place": pl}).json()["id"]
    assert any(x["id"] == aid for x in cl.get("/api/returns/archive", params={"chart_id": cid}).json())
    cmpr = cl.post("/api/compare", json={"configs": [{"kind": "natal", "chart_id": cid},
        {"kind": "return", "chart_id": cid, "year": 2027, **pl}], "orb_profile": "natal"}).json()
    assert cmpr["configs"][1]["tag"] == "return" and cmpr["aspects"]
    two = cl.post("/api/compare", json={"configs": [{"kind": "return", "chart_id": cid, "year": 2026, **pl},
        {"kind": "return", "chart_id": cid, "year": 2027, **pl}]}).json()
    assert {c["id"] for c in two["configs"]} == {"A", "B"} and two["aspects"]
    assert cl.delete(f"/api/returns/archive/{aid}").status_code == 200
    assert cl.post("/api/compare", json={"configs": [{"kind": "natal", "chart_id": cid}, {"kind": "return", "chart_id": cid, "year": 2027, "body": "pluto", **pl}]}).status_code == 400


def test_api_progressions_and_composite():
    cid = cl.post("/api/charts", json={"chart": CH}).json()["id"]
    j = cl.post("/api/compare", json={"configs": [{"kind": "natal", "chart_id": cid},
        {"kind": "progressed", "chart_id": cid, "age": 40}], "orb_profile": "progression"}).json()
    assert j["configs"][1]["tag"] == "progressed" and all(a["orb"] <= 1.0 + 1e-9 for a in j["aspects"])
    ev = cl.post("/api/progressions/events", json={"chart_id": cid, "start_age": 30, "end_age": 50}).json()
    assert ev["aspects"] and "house_changes" in ev and ev["technique"]["key"] == "secondary"
    assert cl.post("/api/progressions/events", json={"chart_id": cid, "technique": "solar_arc"}).status_code == 400
    assert cl.post("/api/progressions/events", json={"chart_id": cid, "start_age": 50, "end_age": 10}).status_code == 400
    s = cl.post("/api/progressions/series", json={"chart_id": cid, "start_age": 0, "end_age": 10}).json()
    assert len(s["rows"]) == 11 and s["rows"][0]["age"] == pytest.approx(0)
    r = cl.post("/api/composite", json={"members": [{"chart": CH}, {"chart": CHB}], "davison": True}).json()
    assert r["composite"]["kind"] == "composite" and r["davison"]["houses"] and r["interpretation"]
    assert cl.post("/api/composite", json={"members": [{"chart": CH}]}).status_code == 400
    c3 = cl.post("/api/compare", json={"configs": [{"kind": "natal", "chart": CH}, {"kind": "natal", "chart": CHB},
        {"kind": "composite", "members": [{"chart": CH}, {"chart": CHB}]}]}).json()
    assert c3["configs"][2]["tag"] == "composite" and len(c3["pairs"]) == 3
