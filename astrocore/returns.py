"""RIVOLUZIONI SOLARI E PLANETARIE.

Il ritorno di un corpo è l'istante in cui la sua longitudine eclittica torna uguale a quella natale.
L'istante è trovato astronomicamente (radice di Brent, tolleranza ~0,01 s) con lo stesso motore di
ricerca degli aspetti (`search.aspect_passages`, congiunzione con un punto fisso = longitudine natale):
niente scorciatoie sul compleanno e nessuna approssimazione con la velocità media.

Il luogo scelto serve solo ad Ascendente, MC e case: non sposta l'istante del ritorno.
Per i pianeti retrogradi un anno può contenere più ritorni (o nessuno): vengono restituiti tutti.
Zodiaco tropicale o siderale: il ritorno è calcolato nello stesso zodiaco del tema natale.
"""
from __future__ import annotations

from dataclasses import replace
from zoneinfo import ZoneInfo
from datetime import timezone

from . import ephemeris as eph
from .chart import ChartInput, compute_chart
from .constants import BODIES
from .search import BodyTrack, FixedPoint, aspect_passages
from .timeutil import iso_to_jd, jd_to_utc, jd_to_iso, resolve_local_time


def natal_longitude(ci: ChartInput, body: str) -> float:
    return eph.position(ci.resolve().jd_ut, body, ci.zodiac(), ci.heliocentric).lon


def return_times(ci: ChartInput, body: str, t0: float, t1: float) -> list[float]:
    """Tutti gli istanti (JD UT) in [t0, t1] in cui `body` ha la longitudine natale."""
    target = natal_longitude(ci, body)
    tr, fp = BodyTrack(body, ci.zodiac(), ci.heliocentric), FixedPoint(body, target)
    out = []
    for p in aspect_passages(tr, fp, "conjunction", 0.5, t0, t1, complete=False):
        out += [t for t in p.exact_jds if t0 <= t < t1]
    return sorted(out)


def local_iso(jd_ut: float, tz: str | None) -> str | None:
    v = jd_to_utc(jd_ut)
    if isinstance(v, tuple) or not tz:
        return None
    return v.astimezone(ZoneInfo(tz)).strftime("%Y-%m-%dT%H:%M:%S%z")


def return_chart_input(ci: ChartInput, jd: float, lat: float, lon: float, place: str,
                       house_system: str | None = None) -> ChartInput:
    return replace(ci, jd_ut=jd, lat=lat, lon=lon, place=place, house_system=house_system or ci.house_system,
                   tz="UTC", utc_offset_hours=None, name="")


def returns_for_year(ci: ChartInput, body: str, year: int) -> list[float]:
    """Ritorni del corpo nell'anno civile `year` (UTC)."""
    return return_times(ci, body, iso_to_jd(f"{year}-01-01"), iso_to_jd(f"{year + 1}-01-01"))


def build_return(ci: ChartInput, body: str, jd: float, lat: float, lon: float, place: str, tz: str,
                 house_system: str | None = None, with_chart=True) -> dict:
    """Descrizione di un ritorno; `chart` è la carta della rivoluzione nel luogo scelto."""
    target = natal_longitude(ci, body)
    got = eph.position(jd, body, ci.zodiac(), ci.heliocentric).lon
    err = ((got - target + 180) % 360 - 180)
    rc = return_chart_input(ci, jd, lat, lon, place, house_system)
    d = {"body": body, "body_name": BODIES[body].name_it, "jd": jd, "utc": jd_to_iso(jd),
         "local": local_iso(jd, tz), "tz": tz, "place": place, "lat": lat, "lon": lon,
         "target_lon": target, "check_error_arcsec": abs(err) * 3600}
    if with_chart:
        d["chart"] = compute_chart(rc)
    d["input"] = rc
    return d
