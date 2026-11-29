"""PROGRESSIONI E DIREZIONI SIMBOLICHE — architettura a tecniche.

Ogni tecnica è un oggetto `Technique` con un metodo di calcolo distinto e dichiarato:

  Tecniche «da effemeride» (posizioni reali di un giorno simbolico → stesso motore di ricerca):
    secondary  Progressioni secondarie: 1 giorno dopo la nascita = 1 anno di vita.
    tertiary1  Terziarie (I): 1 giorno dopo la nascita = 1 mese lunare siderale (27,321582 g) di vita.
    tertiary2  Terziarie (II): 1 giorno = 1 mese sinodico (29,530589 g).
    minor      Minori: 1 mese lunare siderale dopo la nascita = 1 anno di vita.
  Tecniche «ad arco» (le posizioni natali ruotano di un arco; nessuna effemeride simbolica):
    solar_arc  Arco solare: arco = spostamento del Sole progredito (secondarie) dalla posizione natale.
    naibod_arc Arco di Naibod: arco = età × 0°59'08,33"/anno (0,98564736°).

Per le tecniche da effemeride le posizioni (anche Luna e pianeti veloci, stazioni e retrogradazioni)
sono quelle REALI del giorno simbolico: `ephemeris.position(natal_jd + offset)`. Nessuna moltiplicazione
della velocità media. L'età in anni usa l'anno tropicale (`year_length`, default 365,2422 g; configurabile).

Angoli e case (metodo configurabile, `angles_method`):
  ramc_naibod  ARMC natale + età × 0,98564736° (ascensione retta), case ricalcolate alla latitudine natale
  ramc_solar   ARMC natale + variazione dell'ascensione retta del Sole progredito
  solar_arc    tutti gli angoli e le cuspidi + arco del Sole progredito (longitudine eclittica)
  naibod       tutti gli angoli e le cuspidi + età × 0,98564736° (longitudine eclittica)
Aggiungere una tecnica = aggiungere una voce a TECHNIQUES e, se serve, un metodo angoli.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from scipy.optimize import brentq

from . import ephemeris as eph
from .angles import norm360, norm180, sign_index
from .chart import ChartInput, chart_distribution, find_aspects, point_info, house_of
from .constants import BODIES, DEFAULT_BODIES, HOUSE_SYSTEMS, SIGNS
from .orbs import OrbConfig
from .search import (BodyTrack, FixedPoint, XTOL, _grid, _grid_step, aspect_passages, find_ingresses,
                     find_stations, transits_to_natal)
from .timeutil import jd_to_iso

YEAR_TROPICAL = 365.2422
SIDEREAL_MONTH = 27.321582
SYNODIC_MONTH = 29.530589
NAIBOD = 0.98564736            # gradi/anno: moto medio del Sole (59'08,33")
PROG_BODIES = ["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"]
ANGLE_METHODS = {
    "ramc_naibod": "ARMC + età × Naibod (ascensione retta)",
    "ramc_solar": "ARMC + moto in ascensione retta del Sole progredito",
    "solar_arc": "Arco solare in longitudine eclittica",
    "naibod": "Arco di Naibod in longitudine eclittica",
}


@dataclass(frozen=True)
class Technique:
    key: str
    name: str
    rule: str
    kind: str                 # "ephemeris" | "arc"
    real_days_per_symbolic_day: str | float | None = None   # "year" = anno di vita; numero = giorni reali

    def scale(self, year_length: float) -> float | None:
        """Giorni reali di vita che corrispondono a un giorno simbolico (None per le tecniche ad arco)."""
        if self.kind != "ephemeris":
            return None
        v = self.real_days_per_symbolic_day
        return year_length if v == "year" else year_length / SIDEREAL_MONTH if v == "minor" else float(v)


TECHNIQUES = {t.key: t for t in [
    Technique("secondary", "Progressioni secondarie", "1 giorno dopo la nascita = 1 anno di vita", "ephemeris", "year"),
    Technique("tertiary1", "Progressioni terziarie (I)", "1 giorno dopo la nascita = 1 mese lunare siderale di vita", "ephemeris", SIDEREAL_MONTH),
    Technique("tertiary2", "Progressioni terziarie (II)", "1 giorno dopo la nascita = 1 mese sinodico di vita", "ephemeris", SYNODIC_MONTH),
    Technique("minor", "Progressioni minori", "1 mese lunare siderale dopo la nascita = 1 anno di vita", "ephemeris", "minor"),
    Technique("solar_arc", "Arco solare", "tutto il tema ruota dell'arco percorso dal Sole progredito", "arc"),
    Technique("naibod_arc", "Arco di Naibod", "tutto il tema ruota di età × 0,98564736°", "arc"),
]}


def technique(key: str) -> Technique:
    if key not in TECHNIQUES:
        raise ValueError(f"Tecnica sconosciuta: {key}")
    return TECHNIQUES[key]


class Progression:
    """Una tecnica applicata a un tema natale: mappa il tempo reale ↔ tempo simbolico."""

    def __init__(self, natal: ChartInput, tech: str = "secondary", angles_method: str = "ramc_naibod",
                 year_length: float = YEAR_TROPICAL, bodies: list[str] | None = None):
        if angles_method not in ANGLE_METHODS:
            raise ValueError(f"Metodo degli angoli sconosciuto: {angles_method}")
        self.natal, self.tech, self.method, self.year = natal, technique(tech), angles_method, year_length
        self.zod = natal.zodiac()
        self.natal_jd = natal.resolve().jd_ut
        self.bodies = [b for b in (bodies or PROG_BODIES) if b in BODIES]
        self.scale = self.tech.scale(year_length)
        self._nat_houses = eph.houses(self.natal_jd, natal.lat, natal.lon, natal.house_system, self.zod) if natal.with_houses else None

    # ---- tempo
    def age(self, target_jd: float) -> float:
        return (target_jd - self.natal_jd) / self.year

    def target_from_age(self, age: float) -> float:
        return self.natal_jd + age * self.year

    def symbolic_jd(self, target_jd: float) -> float:
        """JD del giorno simbolico (la data a cui leggere le posizioni progredite)."""
        if self.scale is None:                      # tecniche ad arco: l'ephemeride usata è quella delle secondarie
            return self.natal_jd + (target_jd - self.natal_jd) / self.year
        return self.natal_jd + (target_jd - self.natal_jd) / self.scale

    def real_jd(self, symbolic_jd: float) -> float:
        """Inverso di symbolic_jd: data reale in cui il giorno simbolico viene «vissuto»."""
        return self.natal_jd + (symbolic_jd - self.natal_jd) * (self.scale if self.scale else self.year)

    # ---- posizioni
    def arc_at(self, target_jd: float) -> float:
        if self.tech.key == "naibod_arc" or self.method == "naibod":
            return self.age(target_jd) * NAIBOD
        sj = self.natal_jd + (target_jd - self.natal_jd) / self.year      # Sole delle secondarie per l'arco solare
        if self.scale is not None:
            sj = self.symbolic_jd(target_jd)
        return norm180(eph.position(sj, "sun", self.zod).lon - eph.position(self.natal_jd, "sun", self.zod).lon)

    def houses_at(self, target_jd: float):
        """Case/angoli progrediti secondo il metodo scelto (None se il tema non ha luogo)."""
        nh = self._nat_houses
        if nh is None:
            return None
        n = self.natal
        method = self.method
        if self.tech.kind == "arc":
            method = "naibod" if self.tech.key == "naibod_arc" else "solar_arc"
        if method in ("solar_arc", "naibod"):
            arc = self.age(target_jd) * NAIBOD if method == "naibod" else self._solar_arc(target_jd)
            return replace(nh, cusps=[norm360(c + arc) for c in nh.cusps], asc=norm360(nh.asc + arc),
                           mc=norm360(nh.mc + arc), armc=norm360(nh.armc + arc), vertex=norm360(nh.vertex + arc))
        if method == "ramc_naibod":
            d = self.age(target_jd) * NAIBOD
        else:
            sj = self.symbolic_jd(target_jd) if self.scale is not None else self.natal_jd + (target_jd - self.natal_jd) / self.year
            d = norm180(eph.right_ascension(sj, "sun") - eph.right_ascension(self.natal_jd, "sun"))
        return eph.houses_from_armc(nh.armc + d, n.lat, self.natal_jd, n.house_system, self.zod)

    def _solar_arc(self, target_jd: float) -> float:
        sj = self.natal_jd + (target_jd - self.natal_jd) / (self.scale or self.year) if self.scale else \
            self.natal_jd + (target_jd - self.natal_jd) / self.year
        return norm180(eph.position(sj, "sun", self.zod).lon - eph.position(self.natal_jd, "sun", self.zod).lon)

    def positions(self, target_jd: float, cusps=None) -> list[dict]:
        out = []
        if self.tech.kind == "arc":
            arc = self.age(target_jd) * NAIBOD if self.tech.key == "naibod_arc" else self._solar_arc(target_jd)
            for b in self.bodies:
                p = eph.position(self.natal_jd, b, self.zod)
                info = point_info(b, norm360(p.lon + arc), p.speed_lon, p.lat, cusps)
                out.append(info)
            return out
        sj = self.symbolic_jd(target_jd)
        for b in self.bodies:
            p = eph.position(sj, b, self.zod)
            out.append(point_info(b, p.lon, p.speed_lon, p.lat, cusps))
        return out

    def chart(self, target_jd: float, orbs: OrbConfig | None = None) -> dict:
        """Carta progressa all'istante reale `target_jd` (stessa struttura di compute_chart)."""
        orbs = orbs or progression_orbs()
        hs = self.houses_at(target_jd)
        cusps = hs.cusps if hs else None
        pts = self.positions(target_jd, cusps)
        angles = [point_info("asc", hs.asc, None, cusps=cusps), point_info("mc", hs.mc, None, cusps=cusps)] if hs else []
        sj = self.symbolic_jd(target_jd)
        return {
            "technique": self.tech.key, "technique_name": self.tech.name, "rule": self.tech.rule,
            "angles_method": self.method if self.tech.kind == "ephemeris" else ("naibod" if self.tech.key == "naibod_arc" else "solar_arc"),
            "year_length": self.year,
            "target_jd": target_jd, "target_iso": jd_to_iso(target_jd), "age_years": self.age(target_jd),
            "symbolic_jd": sj, "symbolic_iso": jd_to_iso(sj),
            "arc": self.arc_at(target_jd) if (self.tech.kind == "arc" or self.method in ("solar_arc", "naibod")) else None,
            "zodiac": {"sidereal": self.natal.sidereal, "ayanamsa": self.natal.ayanamsa if self.natal.sidereal else None},
            "houses": ({**hs.as_dict(), "system_name": HOUSE_SYSTEMS[hs.system]} if hs else None),
            "points": pts, "angles": angles, "aspects": find_aspects(pts + angles, orbs),
            "distribution": chart_distribution(pts, angles, bool(hs)),
        }


def progression_orbs(major=1.0, minor=0.5) -> OrbConfig:
    """Orbi stretti, d'uso per le progressioni (1° maggiori, 0,5° minori); modificabili dall'utente."""
    from .constants import ASPECTS
    o = OrbConfig.transit_default()
    o.aspect_orbs = {k: (major if a.major else minor) for k, a in ASPECTS.items()}
    o.body_factors = {}
    o.enabled_aspects = [k for k, a in ASPECTS.items() if a.major]
    return o


# --------------------------------------------------------------------------- ricerca temporale
def _to_real(P: Progression, d: dict) -> dict:
    """Converte i campi *_jd di un evento dal tempo simbolico al tempo reale (e aggiunge età/date)."""
    out = dict(d)
    for k, iso_k, age_k in (("jd", "iso", "age"), ("start_jd", "start", "start_age"), ("end_jd", "end", "end_age")):
        if out.get(k) is not None:
            out[k] = P.real_jd(out[k])
            out[iso_k] = jd_to_iso(out[k])
            out[age_k] = P.age(out[k])
            if out[age_k] < 0:                      # prima della nascita il tempo simbolico non esiste
                out[k] = None; out[iso_k] = None; out[age_k] = None; out["before_birth"] = True
    if out.get("exact"):
        out["exact"] = [{"jd": P.real_jd(e["jd"]), "iso": jd_to_iso(P.real_jd(e["jd"])), "age": P.age(P.real_jd(e["jd"]))} for e in out["exact"]
                        if P.real_jd(e["jd"]) >= P.natal_jd]
        out["passes"] = len(out["exact"])
    if out.get("closest"):
        c = dict(out["closest"])
        if c.get("jd") is not None:
            c["jd"] = P.real_jd(c["jd"]); c["iso"] = jd_to_iso(c["jd"])
        out["closest"] = c
    for ph in out.get("phases") or []:
        if isinstance(ph, dict) and ph.get("jd") is not None:
            ph["jd"] = P.real_jd(ph["jd"]); ph["iso"] = jd_to_iso(ph["jd"])
    return out


def _need_ephemeris(P: Progression):
    if P.tech.kind != "ephemeris":
        raise ValueError(f"«{P.tech.name}» è una tecnica ad arco: gli eventi nel tempo sono definiti solo per le tecniche da effemeride.")


def aspects_to_natal(P: Progression, t0: float, t1: float, orbs: OrbConfig | None = None, natal_points=None,
                     bodies=None) -> list[dict]:
    """Aspetti tra pianeti progressi e punti natali nell'intervallo reale [t0, t1]: ingresso in orbita,
    esattezza (anche multipla per le stazioni), uscita. Il motore è quello dei transiti, applicato al tempo simbolico.
    I punti natali di riferimento sono quelli del tema (pianeti + AC/MC)."""
    _need_ephemeris(P)
    orbs = orbs or progression_orbs()
    s0, s1 = P.symbolic_jd(t0), P.symbolic_jd(t1)
    res = transits_to_natal(natal_points, s0, s1, bodies or P.bodies, orbs, P.zod, None, ref_jd=s0)
    return sorted((_to_real(P, d) for d in res), key=lambda d: d["start_jd"] or t0)


def sign_ingresses(P: Progression, t0: float, t1: float, bodies=None) -> list[dict]:
    _need_ephemeris(P)
    out = []
    for b in bodies or P.bodies:
        out += [_to_real(P, e) for e in find_ingresses(b, P.symbolic_jd(t0), P.symbolic_jd(t1), P.zod)]
    return sorted(out, key=lambda e: e["jd"])


def direction_changes(P: Progression, t0: float, t1: float, bodies=None) -> list[dict]:
    """Stazioni (cambi di direzione apparente) dei pianeti progressi."""
    _need_ephemeris(P)
    out = []
    for b in [x for x in (bodies or P.bodies) if x not in ("sun",)]:
        out += [_to_real(P, e) for e in find_stations(b, P.symbolic_jd(t0), P.symbolic_jd(t1), P.zod)]
    return sorted(out, key=lambda e: e["jd"])


def house_changes(P: Progression, t0: float, t1: float, bodies=None) -> list[dict]:
    """Passaggi dei pianeti progressi da una casa all'altra (cuspidi progresse, quindi mobili col metodo scelto)."""
    if P._nat_houses is None:
        return []
    out = []
    for b in bodies or P.bodies:
        tr = BodyTrack(b, P.zod)
        step = min(_grid_step(tr, FixedPoint("x", 0)), 5.0)       # in giorni reali di vita (l'asse è quello reale)
        ts = _grid(t0, t1, (P.scale or P.year) * step)

        def lon_at(t):
            return tr.at(P.symbolic_jd(t))[0]

        def cusps_at(t):
            return P.houses_at(t).cusps

        prev_h = None
        prev_t = None
        for t in ts:
            h = house_of(lon_at(t), cusps_at(t))
            if prev_h is not None and h != prev_h:
                # radice della cuspide attraversata nel tratto [prev_t, t]
                for i in (prev_h % 12, prev_h - 1, h - 1, h % 12):
                    f = lambda x, i=i: norm180(lon_at(x) - cusps_at(x)[i])
                    fa, fb = f(prev_t), f(t)
                    if fa * fb <= 0 and abs(fa) + abs(fb) < 90:
                        te = brentq(f, prev_t, t, xtol=XTOL * (P.scale or P.year))
                        out.append({"type": "house_change", "body": b, "body_name": BODIES[b].name_it, "jd": te, "iso": jd_to_iso(te),
                                    "age": P.age(te), "from_house": prev_h, "to_house": h,
                                    "retrograde": tr.at(P.symbolic_jd(te))[1] < 0,
                                    "label": f"{BODIES[b].name_it} progresso passa dalla casa {prev_h} alla casa {h}"})
                        break
            prev_h, prev_t = h, t
    return sorted(out, key=lambda e: e["jd"])


def series(P: Progression, t0: float, t1: float, step_years: float = 1.0) -> list[dict]:
    """Posizioni progresse a intervalli regolari (evoluzione nel tempo)."""
    n = max(1, int(math.floor((t1 - t0) / (step_years * P.year) + 1e-9)) + 1)
    rows = []
    for i in range(min(n, 1200)):
        t = t0 + i * step_years * P.year
        hs = P.houses_at(t)
        cusps = hs.cusps if hs else None
        rows.append({"jd": t, "iso": jd_to_iso(t), "age": P.age(t), "points": [
            {"key": p["key"], "lon": p["lon"], "formatted": p["formatted"], "sign": p["sign"], "retrograde": p["retrograde"], "house": p["house"]}
            for p in P.positions(t, cusps)],
            "asc": hs.asc if hs else None, "mc": hs.mc if hs else None})
    return rows
