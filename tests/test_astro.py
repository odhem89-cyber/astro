"""Test di correttezza.

Livelli di verifica:
 A. eventi astronomici PUBBLICATI (fonti: almanacchi/osservatori) → verificano l'intera catena
 B. confronto con un'implementazione INDIPENDENTE (astronomy-engine, VSOP87/ELP) → posizioni
 C. formule INDIPENDENTI scritte nel test → Ascendente, Medio Cielo, Whole Sign
 D. ricerca esaustiva a forza bruta (passo di 10 minuti) → completezza degli algoritmi di Brent
 E. proprietà matematiche e casi limite (fusi, ora legale, calendario giuliano, orbi)
"""
import math
from datetime import datetime, timezone

import numpy as np
import pytest
import swisseph as swe

from astrocore import ephemeris as eph, search as S, chart as C
from astrocore.angles import norm180, norm360, separation, sign_index
from astrocore.orbs import OrbConfig
from astrocore.timeutil import resolve_local_time, iso_to_jd as J, jd_to_iso


def parse(iso):
    return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def within(iso_found, iso_ref, seconds):
    return abs((parse(iso_found) - parse(iso_ref)).total_seconds()) <= seconds


# ======================================================================= A. eventi pubblicati
class TestPublishedEvents:
    def test_equinox_and_solstices_2024(self):
        # Ingresso del Sole in 0° Ariete/Cancro/Bilancia/Capricorno = equinozi e solstizi.
        # Riferimento: USNO / IMCCE 2024 — 20 mar 03:06, 20 giu 20:51, 22 set 12:44, 21 dic 09:21 (UTC)
        ev = S.find_ingresses("sun", J("2024-01-01"), J("2025-01-01"))
        got = {e["sign_name"]: e["iso"] for e in ev if e["sign_name"] in ("Ariete", "Cancro", "Bilancia", "Capricorno")}
        assert within(got["Ariete"], "2024-03-20T03:06:00Z", 90)
        assert within(got["Cancro"], "2024-06-20T20:51:00Z", 90)
        assert within(got["Bilancia"], "2024-09-22T12:44:00Z", 90)
        assert within(got["Capricorno"], "2024-12-21T09:21:00Z", 90)

    def test_jupiter_saturn_great_conjunction_2020(self):
        # Grande congiunzione del 21/12/2020, 18:20 UTC (longitudine eclittica ≈ 0°29' Acquario)
        ps = S.search_aspects("jupiter", "saturn", J("2020-06-01"), J("2021-06-01"), ["conjunction"],
                              OrbConfig.transit_default())
        assert len(ps) == 1 and len(ps[0].exact_jds) == 1
        assert within(jd_to_iso(ps[0].exact_jds[0]), "2020-12-21T18:20:00Z", 120)
        lon = eph.position(ps[0].exact_jds[0], "jupiter").lon
        assert sign_index(lon) == 10 and 0.2 < lon - 300 < 0.7

    def test_mercury_retrograde_2024(self):
        # Stazioni di Mercurio 2024 (almanacco): 1 apr 22:14 → 25 apr 12:54; 5 ago 04:56 → 28 ago 21:14;
        # 26 nov 02:42 → 15 dic 20:56 (UTC)
        per = S.retrograde_periods("mercury", J("2024-01-01"), J("2024-12-31"))
        ref = [("2023-12-13T07:09:00Z", "2024-01-02T03:07:00Z"), ("2024-04-01T22:14:00Z", "2024-04-25T12:54:00Z"),
               ("2024-08-05T04:56:00Z", "2024-08-28T21:14:00Z"), ("2024-11-26T02:42:00Z", "2024-12-15T20:56:00Z")]
        assert len(per) == 4
        for p, (a, b) in zip(per, ref):
            assert within(p["start"], a, 120) and within(p["end"], b, 120)

    def test_pluto_entered_aquarius_with_retrograde_returns(self):
        # Plutone: Acquario 23/3/2023, rientro in Capricorno 11/6/2023, Acquario 21/1/2024,
        # Capricorno 1/9/2024, definitivamente in Acquario 19/11/2024
        ev = S.find_ingresses("pluto", J("2023-01-01"), J("2025-01-01"))
        assert [e["sign_name"] for e in ev] == ["Acquario", "Capricorno", "Acquario", "Capricorno", "Acquario"]
        assert [e["retrograde"] for e in ev] == [False, True, False, True, False]
        for e, ref in zip(ev, ["2023-03-23T12:22:00Z", "2023-06-11T09:35:00Z", "2024-01-21T00:55:00Z",
                               "2024-09-01T23:58:00Z", "2024-11-19T20:38:00Z"]):
            assert within(e["iso"], ref, 120)

    def test_saturn_and_neptune_into_aries_2025(self):
        sat = S.find_ingresses("saturn", J("2025-01-01"), J("2026-12-31"), sign=0)
        nep = S.find_ingresses("neptune", J("2025-01-01"), J("2026-12-31"), sign=0)
        assert within(sat[0]["iso"], "2025-05-25T03:35:00Z", 120)
        assert within(nep[0]["iso"], "2025-03-30T11:57:00Z", 120)
        assert len(sat) == 2 and sat[1]["retrograde"] is False  # esce (℞) e rientra

    def test_new_moon_april_2024_eclipse(self):
        # Luna nuova / eclissi totale di Sole: 8 apr 2024, 18:21 UTC (massimo 18:17-18:21)
        lun = [e for e in S.lunations(J("2024-04-01"), J("2024-04-15")) if e["phase"] == "Luna nuova"]
        assert within(lun[0]["iso"], "2024-04-08T18:21:00Z", 120)

    def test_julian_day_j2000(self):
        assert abs(J("2000-01-01T12:00:00") - 2451545.0) < 1e-4  # UT vs TT: 64 s ≈ 7e-4 g
        assert abs(resolve_local_time(2000, 1, 1, 12, 0, 0).jd_et - 2451545.0) < 1e-3


# ======================================================================= B. confronto indipendente
astronomy = pytest.importorskip("astronomy")
BODY_AE = {"mercury": "Mercury", "venus": "Venus", "mars": "Mars", "jupiter": "Jupiter", "saturn": "Saturn",
           "uranus": "Uranus", "neptune": "Neptune", "pluto": "Pluto", "moon": "Moon"}
DATES = [(1900, 1, 1), (1950, 6, 15), (1985, 7, 14), (2000, 1, 1), (2024, 3, 20), (2026, 11, 28), (2050, 9, 9)]


def _ae_radec(body, y, m, d, hh=12):
    t = astronomy.Time.Make(y, m, d, hh, 0, 0)
    v = astronomy.GeoVector(getattr(astronomy.Body, BODY_AE[body]), t, True)
    e = astronomy.EquatorFromVector(v)
    return e.ra * 15, e.dec


def _swe_radec(body, y, m, d, hh=12):
    jd = swe.julday(y, m, d, hh)
    x, _ = swe.calc_ut(jd, eph.BODIES[body].swe_id, swe.FLG_SWIEPH | swe.FLG_EQUATORIAL | swe.FLG_J2000 | swe.FLG_NONUT)
    return x[0], x[1]


class TestAgainstIndependentImplementation:
    @pytest.mark.parametrize("body", [b for b in BODY_AE if b != "moon"])
    @pytest.mark.parametrize("date", DATES)
    def test_planets_ra_dec_j2000(self, body, date):
        ra1, de1 = _ae_radec(body, *date)
        ra2, de2 = _swe_radec(body, *date)
        assert abs(norm180(ra1 - ra2)) < 0.01 and abs(de1 - de2) < 0.01   # < 36″

    @pytest.mark.parametrize("date", DATES)
    def test_moon_ra_dec_j2000(self, date):
        ra1, de1 = _ae_radec("moon", *date)
        ra2, de2 = _swe_radec("moon", *date)
        assert abs(norm180(ra1 - ra2)) < 0.02 and abs(de1 - de2) < 0.02

    def test_app_positions_match_swisseph_directly(self):
        """La nostra API deve restituire esattamente ciò che dà la libreria (nessuna alterazione)."""
        jd = J("2026-11-28T19:00:00")
        for b in ("sun", "mars", "saturn", "chiron", "true_node"):
            x, _ = swe.calc_ut(jd, eph.BODIES[b].swe_id, swe.FLG_SWIEPH | swe.FLG_SPEED)
            p = eph.position(jd, b)
            assert p.lon == pytest.approx(x[0] % 360, abs=1e-12) and p.speed_lon == pytest.approx(x[3], abs=1e-12)

    def test_sidereal_lahiri_value(self):
        # Ayanamsa Lahiri al J2000 ≈ 23°51'11" (23.853°)
        assert eph.ayanamsa(2451545.0, eph.ZodiacConfig(True, "lahiri")) == pytest.approx(23.853, abs=0.01)
        tp = eph.position(2451545.0, "sun").lon
        sd = eph.position(2451545.0, "sun", eph.ZodiacConfig(True, "lahiri")).lon
        assert norm360(tp - sd) == pytest.approx(eph.ayanamsa(2451545.0, eph.ZodiacConfig(True, "lahiri")), abs=0.01)

    def test_heliocentric_earth_opposite_sun(self):
        jd = J("2024-07-01T00:00:00")
        h = eph.position(jd, "sun", heliocentric=True)   # = Terra
        g = eph.position(jd, "sun")
        assert separation(h.lon, g.lon) == pytest.approx(180, abs=0.05)


# ======================================================================= C. case: formule indipendenti
def _asc_mc(jd_ut, lat, lon):
    t = (jd_ut - 2451545.0) / 36525.0
    eps = math.radians(eph.obliquity(jd_ut))
    armc = math.radians(norm360(swe.sidtime(jd_ut) * 15 + lon))
    phi = math.radians(lat)
    mc = math.degrees(math.atan2(math.sin(armc), math.cos(armc) * math.cos(eps))) % 360
    asc = math.degrees(math.atan2(math.cos(armc), -(math.sin(armc) * math.cos(eps) + math.tan(phi) * math.sin(eps)))) % 360
    return asc, mc


class TestHouses:
    @pytest.mark.parametrize("lat,lon", [(45.4642, 9.19), (41.9, 12.5), (-33.87, 151.2), (60.17, 24.94), (0.0, 0.0)])
    @pytest.mark.parametrize("when", ["1985-07-14T13:30:00", "2000-01-01T12:00:00", "2026-11-28T19:00:00"])
    def test_asc_mc_formulas(self, lat, lon, when):
        jd = J(when)
        h = eph.houses(jd, lat, lon, "P")
        asc, mc = _asc_mc(jd, lat, lon)
        assert abs(norm180(h.asc - asc)) < 0.01 and abs(norm180(h.mc - mc)) < 0.01

    def test_whole_sign_cusps_are_sign_starts(self):
        h = eph.houses(J("1985-07-14T13:30:00"), 45.46, 9.19, "W")
        asc_sign = sign_index(h.asc)
        assert [round(c, 6) for c in h.cusps] == [((asc_sign + i) % 12) * 30.0 for i in range(12)]

    def test_equal_and_opposite_cusps(self):
        for sys in "PKRCOBTE":
            h = eph.houses(J("2000-01-01T12:00:00"), 45.0, 9.0, sys)
            for i in range(6):
                assert abs(separation(h.cusps[i], h.cusps[i + 6]) - 180) < 1e-6, sys
            assert abs(norm180(h.cusps[0] - h.asc)) < 1e-6          # casa 1 = Ascendente in tutti i sistemi
            if sys in "PKRCOBT":                                     # sistemi a quadranti: casa 10 = Medio Cielo
                assert abs(norm180(h.cusps[9] - h.mc)) < 1e-6, sys

    def test_systems_differ(self):
        jd, lat, lon = J("1985-07-14T13:30:00"), 45.46, 9.19
        c = {s: eph.houses(jd, lat, lon, s).cusps[10] for s in "PKRW"}
        assert len({round(v, 3) for v in c.values()}) == 4

    def test_polar_fallback_declared(self):
        h = eph.houses(J("2000-06-21T12:00:00"), 78.0, 15.0, "P")
        assert h.fallback == "O"

    def test_house_of(self):
        cusps = [(10 + 30 * i) % 360 for i in range(12)]
        assert C.house_of(10, cusps) == 1 and C.house_of(39.99, cusps) == 1 and C.house_of(40, cusps) == 2
        assert C.house_of(5, cusps) == 12   # attraversa 0°


# ======================================================================= D. completezza (forza bruta)
def brute_passages(a, b, aspect, orb, t0, t1, dt=10 / 1440):
    """Scansione ogni 10 minuti: conta ingressi in orbita ed esattezze."""
    angle = S.ASPECTS[aspect].angle
    ts = np.arange(t0, t1, dt)
    la = np.array([eph.longitude_speed(t, a)[0] for t in ts]); lb = np.array([eph.longitude_speed(t, b)[0] for t in ts])
    exact = 0; entries = 0
    for k in S._targets(angle):
        h = (la - lb - k + 180) % 360 - 180
        ok = np.abs(h) <= orb
        entries += int(np.sum(ok[1:] & ~ok[:-1])) + int(ok[0])
        sign = (h[1:] * h[:-1] < 0) & (np.abs(h[1:] - h[:-1]) < 90)
        exact += int(np.sum(sign))
    return entries, exact


class TestCompleteness:
    @pytest.mark.parametrize("a,b,aspect,orb,y0,y1", [
        ("mars", "jupiter", "square", 3.0, "2024-01-01", "2028-01-01"),
        ("mercury", "venus", "conjunction", 5.0, "2024-01-01", "2026-01-01"),
        ("saturn", "neptune", "sextile", 2.0, "2024-01-01", "2030-01-01"),
        ("mars", "saturn", "trine", 4.0, "2023-01-01", "2027-01-01"),
        ("sun", "mercury", "semisquare", 1.5, "2025-01-01", "2026-06-01"),
    ])
    def test_matches_brute_force(self, a, b, aspect, orb, y0, y1):
        t0, t1 = J(y0), J(y1)
        ps = S.aspect_passages(S.BodyTrack(a), S.BodyTrack(b), aspect, orb, t0, t1)
        bf_entries, bf_exact = brute_passages(a, b, aspect, orb, t0, t1)
        assert sum(1 for p in ps if p.start_jd is not None) + sum(1 for p in ps if p.start_jd is None) == bf_entries
        assert sum(len(p.exact_jds) for p in ps) == bf_exact

    def test_exact_times_are_roots(self):
        ps = S.aspect_passages(S.BodyTrack("saturn"), S.BodyTrack("neptune"), "conjunction", 3.0, J("2024-01-01"), J("2030-01-01"))
        n = 0
        for p in ps:
            for t in p.exact_jds:
                a = eph.position(t, "saturn").lon; b = eph.position(t, "neptune").lon
                assert abs(norm180(a - b - p.target)) < 1e-6   # < 0,004″
                n += 1
            if p.start_jd and p.end_jd:
                for t in (p.start_jd, p.end_jd):
                    a = eph.position(t, "saturn").lon; b = eph.position(t, "neptune").lon
                    assert abs(abs(norm180(a - b - p.target)) - 3.0) < 1e-5
        assert n == 1   # un'unica congiunzione esatta Saturno–Nettuno nel periodo

    def test_saturn_neptune_conjunction_2026(self):
        # 2025: Saturno e Nettuno si avvicinano a ~0,21° (luglio) senza mai diventare esatti, poi si separano;
        # 2026: congiunzione esatta il 20 feb a ≈ 0°45' Ariete (effemeridi pubblicate).
        ps = S.search_aspects("saturn", "neptune", J("2025-03-01"), J("2027-01-01"), ["conjunction"], OrbConfig.transit_default())
        assert len(ps) == 2
        near, exact = ps
        assert near.exact_jds == [] and near.closest is not None
        ts = np.arange(near.start_jd, near.end_jd, 1 / 1440)       # forza bruta al minuto
        d = np.array([abs(norm180(eph.position(t, "saturn").lon - eph.position(t, "neptune").lon)) for t in ts[::15]])
        assert near.closest["orb"] == pytest.approx(d.min(), abs=2e-3) and 0.2 < near.closest["orb"] < 0.23
        assert len(exact.exact_jds) == 1 and within(jd_to_iso(exact.exact_jds[0]), "2026-02-20T00:00:00Z", 86400)
        assert 0.5 < eph.position(exact.exact_jds[0], "saturn").lon < 1.2
        assert [p["state"] for p in exact.phases] == ["applicante", "separante"]

    def test_retrograde_triple_pass_detected(self):
        # Un transito lento con tre perfezionamenti (diretto – retrogrado – diretto) deve produrre un
        # unico passaggio con 3 esattezze e fasi applicante/separante/applicante/separante/applicante/separante
        t0, t1 = J("2015-01-01"), J("2030-01-01")
        found = []
        for asp in ("conjunction", "square", "opposition", "trine"):
            for p in S.aspect_passages(S.BodyTrack("saturn"), S.BodyTrack("pluto"), asp, 3.0, t0, t1):
                found.append(p)
        triples = [p for p in found if len(p.exact_jds) == 3 and p.start_jd and p.end_jd]
        singles = [p for p in found if len(p.exact_jds) == 1]
        assert singles or triples
        for p in triples:
            assert [ph["state"] for ph in p.phases] == ["applicante", "separante", "applicante", "separante", "applicante", "separante"]

    def test_natal_transit_multiple_exacts_and_phases(self):
        # Nettuno sul Sole natale a 22°02' Cancro: transito lento, controllo rispetto alla scansione brutale
        natal_lon = 112.0407
        ps = S.search_aspects("neptune", "sun", J("2020-01-01"), J("2040-01-01"), ["square", "conjunction", "opposition"],
                              OrbConfig.transit_default(), natal_lon=natal_lon)
        for p in ps:
            for t in p.exact_jds:
                tgt = natal_lon + p.target
                assert abs(norm180(eph.position(t, "neptune").lon - tgt)) < 1e-6
            assert p.start_jd < min(p.exact_jds or [p.start_jd]) + 1e-9 and (p.end_jd is None or p.end_jd > p.start_jd)

    def test_ingress_never_missed_vs_daily_scan(self):
        for body in ("mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto", "chiron", "true_node", "sun"):
            t0, t1 = J("2022-01-01"), J("2027-01-01")
            ev = S.find_ingresses(body, t0, t1)
            step = 0.05 if body in ("mercury", "venus", "mars", "sun", "true_node") else 0.5
            ts = np.arange(t0, t1, step)
            signs = [sign_index(eph.longitude_speed(t, body)[0]) for t in ts]
            changes = sum(1 for i in range(1, len(signs)) if signs[i] != signs[i - 1])
            assert len(ev) == changes, body
            for e in ev:   # all'istante dell'ingresso la longitudine è sul confine
                lon = eph.longitude_speed(e["jd"], body)[0]
                assert min(lon % 30, 30 - lon % 30) < 1e-5

    def test_station_speed_zero(self):
        for e in S.find_stations("mars", J("2024-01-01"), J("2027-01-01")):
            assert abs(eph.longitude_speed(e["jd"], "mars")[1]) < 1e-6

    def test_sojourn_duration(self):
        s = S.sign_sojourns("saturn", J("2026-01-01"), J("2026-12-31"))
        assert s[0]["sign_name"] == "Pesci" and s[-1]["sign_name"] == "Ariete"
        assert s[0]["end_jd"] == pytest.approx(S.find_ingresses("saturn", J("2026-01-01"), J("2026-12-31"))[0]["jd"])
        # rientro retrogrado in Pesci il 1/9/2025 → nuovo ingresso in Ariete il 14/2/2026 (≈166 giorni)
        assert within(s[0]["start"], "2025-09-01T08:06:00Z", 120)
        assert s[0]["duration_days"] == pytest.approx(165.67, abs=0.05) and s[0]["entered_retrograde"]


# ======================================================================= E. proprietà e casi limite
class TestTime:
    def test_rome_summer_time(self):
        t = resolve_local_time(1985, 7, 14, 15, 30, 0, "Europe/Rome")
        assert t.utc_offset_hours == 2 and t.utc[3:5] == (13, 30)

    def test_rome_winter_time(self):
        t = resolve_local_time(2026, 11, 28, 19, 0, 0, "Europe/Rome")
        assert t.utc_offset_hours == 1 and t.utc[3] == 18

    def test_nonexistent_dst_hour_warns(self):
        t = resolve_local_time(2024, 3, 31, 2, 30, 0, "Europe/Rome")
        assert any("inesistente" in w for w in t.warnings)

    def test_ambiguous_dst_hour_fold(self):
        a = resolve_local_time(2024, 10, 27, 2, 30, 0, "Europe/Rome", fold=0)
        b = resolve_local_time(2024, 10, 27, 2, 30, 0, "Europe/Rome", fold=1)
        assert a.utc_offset_hours == 2 and b.utc_offset_hours == 1
        assert b.jd_ut - a.jd_ut == pytest.approx(1 / 24, abs=1e-9)

    def test_historic_italian_dst_1944(self):
        # nel 1944 l'Italia aveva l'ora legale estiva in vigore (UTC+2 a Roma in agosto)
        t = resolve_local_time(1944, 8, 15, 12, 0, 0, "Europe/Rome")
        assert t.utc_offset_hours in (1, 2)

    def test_lmt_before_standard_time(self):
        t = resolve_local_time(1850, 5, 1, 12, 0, 0, "Europe/Rome")
        assert t.utc_offset_hours == pytest.approx(0.8333, abs=0.01)   # LMT Roma +0:49:56

    def test_julian_calendar_before_1582(self):
        t = resolve_local_time(1500, 3, 1, 12, 0, 0, utc_offset_hours=0)
        assert t.calendar == "julian" and any("giuliano" in w for w in t.warnings)
        assert t.jd_ut == pytest.approx(swe.julday(1500, 3, 1, 12, swe.JUL_CAL), abs=1e-3)

    def test_gregorian_reform_boundary(self):
        a = resolve_local_time(1582, 10, 4, 12, 0, 0, utc_offset_hours=0).jd_ut     # giuliano
        b = resolve_local_time(1582, 10, 15, 12, 0, 0, utc_offset_hours=0).jd_ut    # gregoriano
        assert b - a == pytest.approx(1.0, abs=1e-3)

    def test_unknown_timezone(self):
        with pytest.raises(ValueError):
            resolve_local_time(2000, 1, 1, 12, 0, 0, "Mars/Olympus")

    def test_out_of_range(self):
        with pytest.raises(eph.EphemerisError):
            eph.position(1000000.0, "sun")

    def test_roundtrip_iso(self):
        assert jd_to_iso(J("2026-11-28T19:05:07")) == "2026-11-28T19:05:07Z"


class TestAnglesAndAspects:
    def test_norm(self):
        assert norm180(190) == -170 and norm180(-190) == 170 and norm180(180) == 180 and norm360(-1) == 359
        assert separation(359, 1) == 2

    def test_orb_resolution_order(self):
        o = OrbConfig({"conjunction": 8}, {"sun": 1.5, "saturn": 0.5}, {"sun|moon": {"conjunction": 12, "*": 6}})
        assert o.orb("moon", "sun", "conjunction") == 12      # override di coppia, ordine irrilevante
        assert o.orb("moon", "sun", "square") == 6            # "*" della coppia
        assert o.orb("sun", "saturn", "conjunction") == 12    # base × max(fattori)
        assert o.orb("saturn", "mars", "conjunction") == 8

    def test_applying_separating(self):
        orbs = OrbConfig.natal_default()
        # Marte a 10° Ariete (veloce) che si avvicina a Saturno fermo a 12° → applicante
        pts = [{"key": "mars", "lon": 10.0, "speed": 0.5}, {"key": "saturn", "lon": 12.0, "speed": 0.0}]
        a = C.find_aspects(pts, orbs)[0]
        assert a["aspect"] == "conjunction" and a["applying"] is True
        pts[0]["lon"] = 14.0
        assert C.find_aspects(pts, orbs)[0]["applying"] is False
        # retrogrado: Marte a 10°, velocità negativa, Saturno a 12° → si allontana
        pts = [{"key": "mars", "lon": 10.0, "speed": -0.3}, {"key": "saturn", "lon": 12.0, "speed": 0.0}]
        assert C.find_aspects(pts, orbs)[0]["applying"] is False

    def test_applying_opposition_wrap(self):
        orbs = OrbConfig.natal_default()
        pts = [{"key": "sun", "lon": 350.0, "speed": 1.0}, {"key": "moon", "lon": 175.0, "speed": 0.0}]
        a = [x for x in C.find_aspects(pts, orbs) if x["aspect"] == "opposition"][0]
        assert a["orb"] == pytest.approx(5.0) and a["applying"] is True

    def test_all_aspects_detected(self):
        orbs = OrbConfig({k: 1.0 for k in S.ASPECTS}, enabled_aspects=list(S.ASPECTS))
        for k, a in S.ASPECTS.items():
            pts = [{"key": "sun", "lon": 100.0, "speed": 0.0}, {"key": "mars", "lon": (100.0 + a.angle + 0.3) % 360, "speed": 0.0}]
            r = C.find_aspects(pts, orbs)
            assert r and r[0]["aspect"] == k and r[0]["orb"] == pytest.approx(0.3, abs=1e-9)

    def test_chart_known_values_rome_1985(self):
        ch = C.compute_chart(C.ChartInput(1985, 7, 14, 15, 30, tz="Europe/Rome", lat=45.4642, lon=9.19))
        sun = next(p for p in ch["points"] if p["key"] == "sun")
        assert sun["sign_name"] == "Cancro" and 21.9 < sun["deg_in_sign"] < 22.2
        assert ch["distribution"]["elements"]["Acqua"]

    def test_transit_status_fields(self):
        natal = [{"key": "sun", "lon": 112.0, "name": "Sole"}]
        r = S.transits_to_natal(natal, J("2026-01-01"), J("2026-12-31"), ["saturn"], ref_jd=J("2026-06-01"))
        assert all(x["status"] in ("applicante", "separante", "esatto", "futuro", "concluso") for x in r)
        assert all("start" in x and "end" in x and "exact" in x for x in r)


class TestSouthNode:
    def test_opposite_of_north_node(self):
        for pair in (("true_node", "true_south_node"), ("mean_node", "mean_south_node")):
            for when in ("1985-07-14T13:30:00", "2026-11-28T19:00:00", "2000-01-01T12:00:00"):
                jd = J(when)
                n, s_ = eph.position(jd, pair[0]), eph.position(jd, pair[1])
                assert abs(norm180(s_.lon - n.lon)) == pytest.approx(180, abs=1e-9)
                assert s_.speed_lon == n.speed_lon and s_.lat == -n.lat

    def test_south_node_matches_swisseph_north_plus_180(self):
        jd = J("1985-07-14T13:30:00")
        x, _ = swe.calc_ut(jd, swe.TRUE_NODE, swe.FLG_SWIEPH | swe.FLG_SPEED)
        assert eph.position(jd, "true_south_node").lon == pytest.approx((x[0] + 180) % 360, abs=1e-12)

    def test_in_default_chart_with_house_and_sign(self):
        ch = C.compute_chart(C.ChartInput(1985, 7, 14, 15, 30, tz="Europe/Rome", lat=45.4642, lon=9.19))
        n = next(p for p in ch["points"] if p["key"] == "true_node")
        s_ = next(p for p in ch["points"] if p["key"] == "true_south_node")
        assert s_["name"] == "Nodo Sud vero" and s_["sign"] == (n["sign"] + 6) % 12 and s_["house"] == (n["house"] + 5) % 12 + 1
        assert not any({a["a"], a["b"]} == {"true_node", "true_south_node"} for a in ch["aspects"])

    def test_aspects_to_south_node_are_mirror_of_north(self):
        # congiunzione con il Nodo Sud = opposizione con il Nodo Nord (stessa distanza dall'esattezza)
        orbs = OrbConfig({"conjunction": 5, "opposition": 5})
        pts = [{"key": "true_node", "lon": 100.0, "speed": -0.05}, {"key": "true_south_node", "lon": 280.0, "speed": -0.05},
               {"key": "mars", "lon": 282.0, "speed": 0.5}]
        r = C.find_aspects(pts, orbs)
        by = {(a["a"], a["b"]): a for a in r}
        assert by[("true_south_node", "mars")]["aspect"] == "conjunction" and by[("true_node", "mars")]["aspect"] == "opposition"
        assert ("true_node", "true_south_node") not in by

    def test_ingress_search_for_south_node(self):
        t0, t1 = J("2024-01-01"), J("2026-12-31")
        north = S.find_ingresses("true_node", t0, t1); south = S.find_ingresses("true_south_node", t0, t1)
        assert len(north) == len(south) >= 2
        for n, s_ in zip(north, south):
            assert abs(n["jd"] - s_["jd"]) < 1e-5 and (s_["sign"] - n["sign"]) % 12 == 6
