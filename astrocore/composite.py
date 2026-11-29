"""TEMA COMPOSITO (e, a parte, carta di Davison).

Il composito NON è una sinastria: è una carta autonoma i cui punti sono i PUNTI MEDI dei punti omologhi.

Punto medio circolare
---------------------
Per due longitudini a, b: m = a + norm180(b − a)/2, cioè il punto medio sull'arco zodiacale più BREVE
(il passaggio 0°/360° è gestito: 350° e 10° → 0°, non 180°). Con due punti esattamente opposti (180°) i due
punti medi sono entrambi validi: si prende a + 90° e il caso è segnalato (`ambiguous`).
Per n > 2 persone: media circolare (direzione del vettore somma dei versori); coincide col punto medio per n = 2.
Il Nodo Sud è l'opposto del Nodo Nord composito (il punto medio di due opposti è l'opposto del punto medio).

Angoli e case (`angles_method`, il testo originale della richiesta è troncato su questo punto: i metodi
sono quindi tutti dichiarati e selezionabili)
  armc_midpoint  ARMC composito = punto medio circolare degli ARMC; latitudine = media delle latitudini
                 (punto medio delle coordinate geografiche); case ricalcolate da ARMC e latitudine. [default]
  mc_midpoint    MC composito = punto medio degli MC; ARMC dedotto da quel MC; ASC e case alla latitudine media.
  angles_midpoint ASC e MC compositi = punti medi di ASC e MC (indipendenti); case a segni uguali dall'ASC
                 (sistema "E"): con punti medi indipendenti i sistemi a quadranti non sarebbero coerenti.
Altre tecniche: `davison` (carta reale per l'istante medio e il luogo medio) in `davison_chart`.
"""
from __future__ import annotations

import math
from dataclasses import replace

from . import ephemeris as eph
from .angles import norm180, norm360, sign_index
from .chart import ChartInput, chart_distribution, compute_chart, find_aspects, point_info
from .constants import BODIES, DEFAULT_BODIES, HOUSE_SYSTEMS
from .orbs import OrbConfig
from .timeutil import jd_to_iso

ANGLE_METHODS = {
    "armc_midpoint": "ARMC medio + latitudine media (punto medio delle coordinate geografiche)",
    "mc_midpoint": "MC medio; ASC e case alla latitudine media",
    "angles_midpoint": "Punti medi indipendenti di ASC e MC; case uguali",
}


def midpoint2(a: float, b: float) -> tuple[float, bool]:
    """Punto medio sull'arco più breve; (lon, ambiguo)."""
    d = norm180(b - a)
    return norm360(a + d / 2.0), abs(abs(d) - 180.0) < 1e-9


def circular_mean(lons: list[float]) -> tuple[float, bool]:
    if len(lons) == 2:
        return midpoint2(lons[0], lons[1])
    x = sum(math.cos(math.radians(v)) for v in lons)
    y = sum(math.sin(math.radians(v)) for v in lons)
    if math.hypot(x, y) < 1e-9 * len(lons):
        return norm360(lons[0]), True
    return norm360(math.degrees(math.atan2(y, x))), False


def mean_lat(lats: list[float]) -> float:
    return sum(lats) / len(lats)


def _mc_to_armc(mc: float, eps: float) -> float:
    """ARMC a partire da una longitudine eclittica del MC (stesso quadrante)."""
    return norm360(math.degrees(math.atan2(math.sin(math.radians(mc)) * math.cos(math.radians(eps)), math.cos(math.radians(mc)))))


def composite_chart(charts: list[ChartInput], bodies: list[str] | None = None, angles_method: str = "armc_midpoint",
                    house_system: str = "P", orbs: OrbConfig | None = None) -> dict:
    if len(charts) < 2:
        raise ValueError("Il tema composito richiede almeno due temi natali.")
    if angles_method not in ANGLE_METHODS:
        raise ValueError(f"Metodo degli angoli sconosciuto: {angles_method}")
    if len({(c.sidereal, c.ayanamsa if c.sidereal else None) for c in charts}) != 1:
        raise ValueError("I temi devono usare lo stesso zodiaco (tropicale o siderale con la stessa ayanamsa).")
    orbs = orbs or OrbConfig.natal_default()
    zod = charts[0].zodiac()
    jds = [c.resolve().jd_ut for c in charts]
    requested = [b for b in (bodies or DEFAULT_BODIES) if b in BODIES]
    bodies = [b for b in requested if not BODIES[b].derived_from]
    south = {BODIES[k].derived_from: k for k in BODIES if BODIES[k].derived_from}
    ambiguous = []
    houses = None
    if all(c.with_houses for c in charts):
        hs = [eph.houses(j, c.lat, c.lon, house_system, zod) for j, c in zip(jds, charts)]
        lat = mean_lat([c.lat for c in charts])
        ref_jd = circular_mean_jd(jds)
        eps = eph.obliquity(ref_jd)
        if angles_method == "armc_midpoint":
            armc, amb = circular_mean([h.armc for h in hs])
            houses = eph.houses_from_armc(armc, lat, ref_jd, house_system, zod)
        elif angles_method == "mc_midpoint":
            mc, amb = circular_mean([h.mc for h in hs])
            armc = _mc_to_armc(mc + (eph.ayanamsa(ref_jd, zod) if zod.sidereal else 0.0), eps)
            houses = eph.houses_from_armc(armc, lat, ref_jd, house_system, zod)
        else:
            asc, a1 = circular_mean([h.asc for h in hs]); mc, a2 = circular_mean([h.mc for h in hs]); amb = a1 or a2
            houses = replace(hs[0], system="E", cusps=[norm360(asc + 30 * i) for i in range(12)], asc=asc, mc=mc,
                             armc=_mc_to_armc(mc + (eph.ayanamsa(ref_jd, zod) if zod.sidereal else 0.0), eps), vertex=norm360(asc + 180))
        if amb:
            ambiguous.append("angoli")
    cusps = houses.cusps if houses else None
    pts = []
    for b in bodies:
        ps = [eph.position(j, b, zod) for j in jds]
        lon, amb = circular_mean([p.lon for p in ps])
        # velocità: media delle velocità (informativa: il composito non è una carta nel tempo)
        info = point_info(b, lon, sum(p.speed_lon for p in ps) / len(ps), sum(p.lat for p in ps) / len(ps), cusps)
        info["ambiguous"] = amb
        info["sources"] = [p.lon for p in ps]
        if amb:
            ambiguous.append(b)
        pts.append(info)
        if b in south and south[b] in requested:
            k = south[b]
            s_info = point_info(k, norm360(lon + 180), info["speed"], -info["lat"], cusps)
            s_info["ambiguous"] = amb; s_info["sources"] = [norm360(x + 180) for x in info["sources"]]
            pts.append(s_info)
    angles = [point_info("asc", houses.asc, None, cusps=cusps), point_info("mc", houses.mc, None, cusps=cusps)] if houses else []
    return {
        "kind": "composite", "n": len(charts), "labels": [c.name or f"Tema {i + 1}" for i, c in enumerate(charts)],
        "angles_method": angles_method, "angles_method_name": ANGLE_METHODS[angles_method],
        "reference": {"jd_mean": circular_mean_jd(jds), "lat_mean": mean_lat([c.lat for c in charts]) if houses else None,
                      "armc": houses.armc if houses else None},
        "zodiac": {"sidereal": charts[0].sidereal, "ayanamsa": charts[0].ayanamsa if charts[0].sidereal else None},
        "houses": ({**houses.as_dict(), "system_name": HOUSE_SYSTEMS[houses.system],
                    "requested_system": house_system} if houses else None),
        "points": pts, "angles": angles, "aspects": find_aspects(pts + angles, orbs),
        "distribution": chart_distribution(pts, angles, bool(houses)),
        "ambiguous": ambiguous, "orbs": orbs.as_dict(),
    }


def circular_mean_jd(jds: list[float]) -> float:
    return sum(jds) / len(jds)


def davison_chart(charts: list[ChartInput], house_system: str = "P") -> ChartInput:
    """Carta di Davison: istante medio (UTC) e luogo medio. È una carta reale (compute_chart)."""
    jd = circular_mean_jd([c.resolve().jd_ut for c in charts])
    lat = mean_lat([c.lat for c in charts])
    x = sum(math.cos(math.radians(c.lon)) for c in charts); y = sum(math.sin(math.radians(c.lon)) for c in charts)
    lon = math.degrees(math.atan2(y, x)) if math.hypot(x, y) > 1e-9 else charts[0].lon
    return replace(charts[0], jd_ut=jd, lat=lat, lon=lon, house_system=house_system, tz="UTC", utc_offset_hours=None,
                   name="Davison", place="Punto medio")
