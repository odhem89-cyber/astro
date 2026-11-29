"""MOTORE ASTROLOGICO — tema natale (o tema di qualsiasi istante).

Riceve posizioni e case dal motore astronomico (ephemeris) e calcola: segni, case occupate,
aspetti con orbi configurabili (applicanti/separanti), elementi, modalità, distribuzioni.
Non chiama Swiss Ephemeris direttamente.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import ephemeris as eph
from .angles import norm180, separation, sign_index, format_lon, in_arc, norm360
from .constants import (ASPECTS, BODIES, ANGLES, DEFAULT_BODIES, SIGNS, ELEMENTS,
                        MODALITIES, HOUSE_SYSTEMS)
from .orbs import OrbConfig
from .timeutil import resolve_local_time, ResolvedTime, resolved_from_jd


@dataclass
class ChartInput:
    year: int
    month: int
    day: int
    hour: int = 12
    minute: int = 0
    second: float = 0.0
    tz: str | None = "Europe/Rome"
    utc_offset_hours: float | None = None
    fold: int = 0
    lat: float = 41.9028
    lon: float = 12.4964
    place: str = ""
    name: str = ""
    house_system: str = "P"
    sidereal: bool = False
    ayanamsa: str = "lahiri"
    heliocentric: bool = False
    bodies: list[str] = field(default_factory=lambda: list(DEFAULT_BODIES))
    with_houses: bool = True   # False per un «momento» senza luogo (solo posizioni, niente case/angoli)
    jd_ut: float | None = None  # se dato, l'istante è questo JD UT (rivoluzioni, progressioni): data/ora civili ignorate

    def zodiac(self) -> eph.ZodiacConfig:
        return eph.ZodiacConfig(self.sidereal, self.ayanamsa)

    def resolve(self) -> ResolvedTime:
        if self.jd_ut is not None:
            return resolved_from_jd(self.jd_ut)
        return resolve_local_time(self.year, self.month, self.day, self.hour, self.minute,
                                  self.second, self.tz, self.utc_offset_hours, self.fold)


def house_of(lon: float, cusps: list[float]) -> int:
    for i in range(12):
        if in_arc(lon, cusps[i], cusps[(i + 1) % 12]):
            return i + 1
    return 12


def point_info(key, lon, speed, lat=0.0, cusps=None):
    s = sign_index(lon)
    name, glyph = (BODIES[key].name_it, BODIES[key].glyph) if key in BODIES else ANGLES[key]
    return {
        "key": key, "name": name, "glyph": glyph, "lon": lon, "lat": lat, "speed": speed,
        "retrograde": speed is not None and speed < 0,
        "sign": s, "sign_name": SIGNS[s], "deg_in_sign": lon - 30 * s,
        "formatted": format_lon(lon),
        "element": ELEMENTS[s % 4], "modality": MODALITIES[s % 3],
        "house": house_of(lon, cusps) if cusps else None,
    }


def _same_axis(a: str, b: str) -> bool:
    """Nodo Nord e Nodo Sud sono sempre opposti: l'aspetto sarebbe banale e viene omesso."""
    return (a in BODIES and BODIES[a].derived_from == b) or (b in BODIES and BODIES[b].derived_from == a)


def find_aspects(points: list[dict], orbs: OrbConfig, points_b: list[dict] | None = None):
    """Aspetti tra punti (o tra due insiemi, per sinastrie/transiti istantanei).

    `applying`: True se l'aspetto si sta stringendo, False se si separa, None se una delle due
    velocità è ignota (angoli).
    """
    res = []
    pairs = []
    if points_b is None:
        for i in range(len(points)):
            for j in range(i + 1, len(points)):
                pairs.append((points[i], points[j]))
    else:
        pairs = [(a, b) for a in points for b in points_b]
    for a, b in pairs:
        if a["key"] == b["key"] and points_b is None:
            continue
        if _same_axis(a["key"], b["key"]) and a.get("set") == b.get("set"):
            continue   # Nodo Nord–Nodo Sud dello stesso tema (nel confronto tra temi diversi invece conta)
        d = norm180(a["lon"] - b["lon"])
        sep = abs(d)
        for k in orbs.enabled_aspects:
            asp = ASPECTS[k]
            orb = orbs.orb(a["key"], b["key"], k)
            dev = sep - asp.angle
            if abs(dev) <= orb:
                applying = None
                if a.get("speed") is not None and b.get("speed") is not None:
                    dsep = (1 if d >= 0 else -1) * (a["speed"] - b["speed"])
                    rate = (1 if dev >= 0 else -1) * dsep
                    applying = rate < 0
                item = {"a": a["key"], "b": b["key"], "aspect": k, "aspect_name": asp.name_it,
                        "glyph": asp.glyph, "angle": asp.angle, "separation": sep,
                        "orb": abs(dev), "orb_allowed": orb, "applying": applying,
                        "nature": asp.nature, "major": asp.major}
                if "ref" in a or "ref" in b:     # confronto tra configurazioni: tema di ciascun corpo
                    item.update(a_ref=a.get("ref"), b_ref=b.get("ref"), a_set=a.get("set"), b_set=b.get("set"))
                res.append(item)
    res.sort(key=lambda x: x["orb"])
    return res


def chart_distribution(pts: list[dict], angles: list[dict], has_houses: bool) -> dict:
    """Elementi, modalità, segni, case ed emisferi: usata da ogni tipo di carta (natale, rivoluzione, progressa, composita)."""
    # distribuzioni: si contano i 10 pianeti classici (+ AC, MC a parte)
    classic = [p for p in pts if p["key"] in DEFAULT_BODIES[:10]]
    el = {e: [] for e in ELEMENTS}; mo = {m: [] for m in MODALITIES}
    signs = {s: [] for s in SIGNS}; hcount = {i: [] for i in range(1, 13)}
    for p in classic:
        el[p["element"]].append(p["key"]); mo[p["modality"]].append(p["key"])
    for p in pts:
        signs[p["sign_name"]].append(p["key"])
        if p["house"]:
            hcount[p["house"]].append(p["key"])
    # punteggio pesato (Sole, Luna, Ascendente = 2 punti; altri = 1)
    weights = {"sun": 2, "moon": 2}
    el_w = {e: 0 for e in ELEMENTS}; mo_w = {m: 0 for m in MODALITIES}
    for p in classic:
        w = weights.get(p["key"], 1)
        el_w[p["element"]] += w; mo_w[p["modality"]] += w
    for a in angles[:1]:
        el_w[a["element"]] += 2; mo_w[a["modality"]] += 2
    hemis = {"nord (sotto l'orizzonte)": 0, "sud (sopra l'orizzonte)": 0, "est": 0, "ovest": 0}
    if has_houses:
        for p in classic:
            h = p["house"]
            hemis["nord (sotto l'orizzonte)" if h <= 6 else "sud (sopra l'orizzonte)"] += 1
            hemis["est" if h in (10, 11, 12, 1, 2, 3) else "ovest"] += 1

    return {"elements": el, "modalities": mo, "elements_weighted": el_w,
            "modalities_weighted": mo_w, "signs": signs, "houses": hcount, "hemispheres": hemis}


def compute_chart(ci: ChartInput, orbs: OrbConfig | None = None) -> dict:
    orbs = orbs or OrbConfig.natal_default()
    t = ci.resolve()
    zod = ci.zodiac()
    hs = None
    if ci.with_houses and not ci.heliocentric:
        hs = eph.houses(t.jd_ut, ci.lat, ci.lon, ci.house_system, zod)
    cusps = hs.cusps if hs else None
    pts = []
    for b in ci.bodies:
        if ci.heliocentric and not BODIES[b].helio_ok:
            continue
        p = eph.position(t.jd_ut, b, zod, ci.heliocentric)
        info = point_info(b, p.lon, p.speed_lon, p.lat, cusps)
        info.update(dist=p.dist)
        if ci.heliocentric and b == "sun":
            info["name"] = "Terra"; info["glyph"] = "⊕"
        pts.append(info)
    angles = []
    if hs:
        angles = [point_info("asc", hs.asc, None, cusps=cusps), point_info("mc", hs.mc, None, cusps=cusps)]
    all_pts = pts + angles
    aspects = find_aspects(all_pts, orbs)

    distribution = chart_distribution(pts, angles, bool(hs))

    return {
        "input": {k: v for k, v in ci.__dict__.items()},
        "time": t.as_dict(),
        "zodiac": {"sidereal": ci.sidereal, "ayanamsa": ci.ayanamsa if ci.sidereal else None,
                   "ayanamsa_value": eph.ayanamsa(t.jd_ut, zod) if ci.sidereal else None},
        "houses": ({**hs.as_dict(), "system_name": HOUSE_SYSTEMS[hs.system],
                    "cusps_formatted": [format_lon(c) for c in hs.cusps]} if hs else None),
        "points": pts,
        "angles": angles,
        "aspects": aspects,
        "distribution": distribution,
        "orbs": orbs.as_dict(),
    }


def positions_at(jd_ut: float, bodies=None, zodiac: eph.ZodiacConfig = eph.TROPICAL,
                 heliocentric=False) -> list[dict]:
    """Effemeride istantanea (senza case)."""
    out = []
    for b in bodies or DEFAULT_BODIES:
        if heliocentric and not BODIES[b].helio_ok:
            continue
        p = eph.position(jd_ut, b, zodiac, heliocentric)
        info = point_info(b, p.lon, p.speed_lon, p.lat)
        info.update(dist=p.dist)
        out.append(info)
    return out
