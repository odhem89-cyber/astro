"""Composizione degli oroscopi per periodo (giornaliero, settimanale, mensile, annuale).

1. raccoglie gli EVENTI calcolati (search) nel periodo — dati astronomici esatti;
2. li passa al modulo di interpretazione per il testo.
Le due parti restano separate anche nell'output: `events` (dati) e `text` (interpretazione).
"""
from __future__ import annotations

from datetime import date, timedelta

from . import ephemeris as eph
from . import search
from . import interpret as it
from .chart import positions_at, house_of
from .constants import DEFAULT_BODIES, SIGNS
from .orbs import OrbConfig
from .timeutil import resolve_local_time, jd_to_iso

PERIOD_DAYS = {"daily": 1, "weekly": 7, "monthly": None, "yearly": None}
PLANETS10 = DEFAULT_BODIES[:10]


def period_bounds(period: str, start: date, tz: str = "Europe/Rome"):
    if period == "daily":
        end = start + timedelta(days=1)
    elif period == "weekly":
        end = start + timedelta(days=7)
    elif period == "monthly":
        end = date(start.year + (start.month == 12), start.month % 12 + 1, 1) \
            if start.day == 1 else start + timedelta(days=30)
    elif period == "yearly":
        end = date(start.year + 1, start.month, min(start.day, 28))
    else:
        raise ValueError("Periodo non valido")
    j0 = resolve_local_time(start.year, start.month, start.day, 0, 0, 0, tz).jd_ut
    j1 = resolve_local_time(end.year, end.month, end.day, 0, 0, 0, tz).jd_ut
    return j0, j1, end


def sky_events(j0: float, j1: float, period: str, zodiac=eph.TROPICAL):
    """Eventi generali del cielo nel periodo (validi per tutti)."""
    fast_ok = period in ("daily", "weekly")
    ev = []
    bodies = PLANETS10 if fast_ok else [b for b in PLANETS10 if b != "moon"]
    for b in bodies + ["true_node", "chiron"]:
        ev += search.find_ingresses(b, j0, j1, zodiac)
    for b in ["mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto", "chiron"]:
        ev += search.find_stations(b, j0, j1, zodiac)
    ev += [e for e in search.lunations(j0, j1, zodiac)
           if period != "yearly" or e["phase"] in ("Luna nuova", "Luna piena")]
    # aspetti esatti tra pianeti (escluse lunazioni già contate)
    orbs = OrbConfig.transit_default()
    major = ["conjunction", "opposition", "square", "trine", "sextile"]
    pb = PLANETS10 if fast_ok else PLANETS10[2:] + ["sun"]
    for i in range(len(pb)):
        for k in range(i + 1, len(pb)):
            a, b = pb[i], pb[k]
            if {a, b} == {"sun", "moon"}:
                continue
            if period == "yearly" and (a in ("sun", "mercury", "venus") or b in ("sun", "mercury", "venus")):
                continue
            for p in search.search_aspects(a, b, j0, j1, aspects=major, orbs=orbs, zodiac=zodiac,
                                           complete=False):
                for t in p.exact_jds:
                    if j0 <= t <= j1:
                        d = p.as_dict()
                        ev.append({"type": "aspect", "jd": t, "iso": jd_to_iso(t), "a": a, "b": b,
                                   "a_label": d["a_label"], "b_label": d["b_label"],
                                   "aspect": d["aspect"], "aspect_name": d["aspect_name"],
                                   "glyph": d["glyph"],
                                   "label": f"{d['a_label']} {d['glyph']} {d['b_label']}"})
    ev.sort(key=lambda e: e["jd"])
    return ev


def horoscope(period: str, start: date, sign: int | None = None, natal_chart: dict | None = None,
              tz: str = "Europe/Rome", zodiac=eph.TROPICAL):
    j0, j1, end = period_bounds(period, start, tz)
    events = sky_events(j0, j1, period, zodiac)
    mid = (j0 + j1) / 2
    positions = positions_at(mid, PLANETS10 + ["true_node", "chiron"], zodiac)
    result = {"period": period, "start": start.isoformat(), "end": end.isoformat(),
              "start_jd": j0, "end_jd": j1, "tz": tz,
              "positions_mid_period": positions, "events": events, "transits": [], "text": {}}

    text = {"sky": [], "personal": [], "positions": []}
    ranked = sorted(events, key=lambda e: -it.score_event(e))
    limit = {"daily": 8, "weekly": 12, "monthly": 15, "yearly": 25}[period]
    for e in sorted(ranked[:limit], key=lambda e: e["jd"]):
        text["sky"].append({"iso": e["iso"], "text": it.sky_event_text(e, sign)})

    if period in ("daily", "weekly"):
        act = search.active_aspects(mid, PLANETS10, OrbConfig.transit_default(), zodiac,
                                    with_bounds=False)
        act = [a for a in act if {a["a"], a["b"]} != {"sun", "moon"}
               and (period == "daily" or "moon" not in (a["a"], a["b"]))]
        result["active_aspects_mid_period"] = act
        for a in act[:6]:
            text["sky"].append({"iso": None, "text": "In orbita: " + it.sky_event_text(
                {**a, "type": "aspect", "exact_in_period": False}, sign)})

    if sign is not None:
        result["sign"] = sign; result["sign_name"] = SIGNS[sign]
        for p in positions:
            if p["key"] == "moon" and period != "daily":
                continue
            if period == "yearly" and p["key"] in ("sun", "mercury", "venus", "mars"):
                continue
            text["positions"].append(it.solar_position_text(p, sign))

    if natal_chart is not None:
        natal_pts = natal_chart["points"] + natal_chart["angles"]
        tb = PLANETS10 if period in ("daily", "weekly") else PLANETS10[1:] if period == "monthly" \
            else PLANETS10[4:]
        if period != "daily":
            tb = [b for b in tb if b != "moon"]
        trs = search.transits_to_natal(natal_pts, j0, j1, tb, OrbConfig.transit_default(), zodiac,
                                       ref_jd=mid)
        cusps = natal_chart["houses"]["cusps"] if natal_chart.get("houses") else None
        for t in trs:
            t["type"] = "transit"
        result["transits"] = trs
        for t in sorted(trs, key=lambda t: -it.score_event(t))[:limit]:
            nh = None
            bpt = next((p for p in natal_pts if p["key"] == t["b"]), None)
            if bpt and cusps:
                nh = house_of(bpt["lon"], cusps)
            text["personal"].append({"text": it.transit_text(t, nh),
                                     "exact": [x["iso"] for x in t["exact"]],
                                     "start": t["start"], "end": t["end"]})
    result["text"] = text
    result["disclaimer"] = ("I testi sono interpretazioni astrologiche tradizionali generate da regole; "
                            "posizioni e istanti degli eventi sono calcolati con Swiss Ephemeris.")
    return result
