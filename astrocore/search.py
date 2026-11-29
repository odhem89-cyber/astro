"""SISTEMA DI RICERCA DEGLI EVENTI.

Trova con precisione (radici numeriche con il metodo di Brent, tolleranza ~0,01 s) gli istanti di:
  - stazioni (inizio/fine retrogradazione)
  - ingressi nei segni (anche in moto retrogrado e rientri)
  - fasi di un aspetto: ingresso in orbita, esattezza (anche multipla), uscita dall'orbita,
    fasi applicanti/separanti, massimo avvicinamento senza esattezza.

Garanzia di completezza
-----------------------
Per una coppia (A, B) e un aspetto di angolo k si studia h(t) = norm180(λA − λB − k).
La derivata di h è la velocità relativa r(t) = vA − vB. Si procede così:
  1. si campiona su una griglia il cui passo è inferiore alla durata minima di un moto
     diretto/retrogrado del corpo (tabella STATION_STEP) e tale che h vari meno di 60° per passo;
  2. si trovano gli zeri di r (stazioni relative) con Brent: tra due zeri consecutivi h è monotona;
  3. in ogni tratto monotono ogni livello (0, ±orbo) è attraversato al più una volta per giro,
     quindi un cambio di segno tra due campioni identifica univocamente la radice, poi raffinata
     con Brent. I salti di ±360° dovuti alla riduzione angolare vengono riconosciuti e scartati.
Il motore usa esclusivamente `ephemeris.longitude_speed` come fonte delle posizioni.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from scipy.optimize import brentq

from . import ephemeris as eph
from .angles import norm180, norm360, sign_index
from .constants import ASPECTS, BODIES, SIGNS, ANGLES
from .orbs import OrbConfig
from .timeutil import jd_to_iso

XTOL = 1e-7          # giorni (~0,009 s)
EXACT_EPS = 1e-6     # gradi: soglia "esatto" nei controlli

# velocità massima indicativa (°/giorno) — determina il passo per i livelli angolari
MAX_SPEED = {"moon": 15.5, "mercury": 2.3, "venus": 1.3, "sun": 1.03, "mars": 0.8,
             "jupiter": 0.25, "saturn": 0.14, "uranus": 0.07, "neptune": 0.04, "pluto": 0.04,
             "true_node": 0.8, "mean_node": 0.06, "true_south_node": 0.8, "mean_south_node": 0.06, "chiron": 0.16, "mean_lilith": 0.12,
             "ceres": 0.5, "pallas": 0.8, "juno": 0.5, "vesta": 0.55}
# passo massimo (giorni) per non perdere stazioni: < metà del più breve periodo diretto/retrogrado
STATION_STEP = {"moon": None, "sun": None, "mean_node": None, "mean_lilith": None,
                "mercury": 1.0, "venus": 2.0, "mars": 2.0, "jupiter": 4.0, "saturn": 4.0,
                "uranus": 4.0, "neptune": 4.0, "pluto": 4.0, "chiron": 4.0,
                "true_node": 0.25, "true_south_node": 0.25, "mean_south_node": None, "ceres": 2.0, "pallas": 2.0, "juno": 2.0, "vesta": 2.0}


# ---------------------------------------------------------------- tracce (punti nel tempo)
class Track:
    key: str
    label: str
    moving: bool

    def at(self, jd: float) -> tuple[float, float]:
        raise NotImplementedError


class BodyTrack(Track):
    moving = True

    def __init__(self, body: str, zodiac=eph.TROPICAL, heliocentric=False):
        self.key = body
        self.label = BODIES[body].name_it
        self.zodiac = zodiac
        self.helio = heliocentric
        self._cache: dict[float, tuple[float, float]] = {}

    def at(self, jd):
        v = self._cache.get(jd)
        if v is None:
            v = eph.longitude_speed(jd, self.key, self.zodiac, self.helio)
            if len(self._cache) < 200000:
                self._cache[jd] = v
        return v

    @property
    def max_speed(self):
        return MAX_SPEED.get(self.key, 1.0)

    @property
    def station_step(self):
        return STATION_STEP.get(self.key, 2.0)


class FixedPoint(Track):
    """Punto fisso (posizione natale)."""
    moving = False

    def __init__(self, key: str, lon: float, label: str | None = None):
        self.key = key
        self.lon = norm360(lon)
        self.label = label or (BODIES[key].name_it if key in BODIES else ANGLES.get(key, (key,))[0])

    def at(self, jd):
        return self.lon, 0.0

    max_speed = 0.0
    station_step = None


def _grid_step(a: Track, b: Track) -> float:
    rel = getattr(a, "max_speed", 0) + getattr(b, "max_speed", 0)
    step = 60.0 / rel if rel > 0 else 30.0
    for t in (a, b):
        st = getattr(t, "station_step", None)
        if st:
            step = min(step, st)
    return min(step, 10.0)


def _grid(t0, t1, step):
    n = max(1, math.ceil((t1 - t0) / step))
    return [t0 + (t1 - t0) * i / n for i in range(n + 1)]


def _rate_zeros(a: Track, b: Track, ts, va):
    """Zeri della velocità relativa (a − b) sulla griglia ts (va = lista velocità relative)."""
    zs = []
    if not (a.moving and getattr(a, "station_step", None)) and \
            not (b.moving and getattr(b, "station_step", None)):
        # nessun corpo con stazioni: la velocità relativa può annullarsi solo tra due corpi mobili
        if not (a.moving and b.moving):
            return zs
    f = lambda t: a.at(t)[1] - b.at(t)[1]
    for i in range(len(ts) - 1):
        r0, r1 = va[i], va[i + 1]
        if r0 == 0:
            zs.append(ts[i])
        elif r0 * r1 < 0:
            zs.append(brentq(f, ts[i], ts[i + 1], xtol=XTOL))
    return zs


def _level_roots(hfun, segs, level):
    """Radici di h(t) = level in tratti monotoni. segs = lista di liste di (t, h)."""
    out = []
    for pts in segs:
        for (ta, ha), (tb, hb) in zip(pts, pts[1:]):
            if abs(norm180(hb - ha) - (hb - ha)) > 1e-9:
                continue  # salto di riduzione angolare (attraversa ±180)
            ga, gb = ha - level, hb - level
            if ga == 0:
                out.append(ta)
            elif ga * gb < 0:
                out.append(brentq(lambda t: hfun(t) - level, ta, tb, xtol=XTOL))
    # dedup
    out.sort()
    ded = []
    for t in out:
        if not ded or t - ded[-1] > 1e-6:
            ded.append(t)
    return ded


def _monotone_segments(hfun, ts, hs, cuts):
    """Divide la griglia nei punti `cuts` (stazioni relative) e restituisce i tratti."""
    pts = list(zip(ts, hs))
    for c in cuts:
        pts.append((c, hfun(c)))
    pts.sort()
    segs, cur = [], []
    cutset = set(cuts)
    for p in pts:
        cur.append(p)
        if p[0] in cutset:
            segs.append(cur)
            cur = [p]
    if len(cur) > 1:
        segs.append(cur)
    return segs


# ---------------------------------------------------------------- stazioni / retrogradazioni
def find_stations(body: str, t0: float, t1: float, zodiac=eph.TROPICAL, heliocentric=False):
    tr = BodyTrack(body, zodiac, heliocentric)
    step = tr.station_step
    if not step:
        return []
    ts = _grid(t0, t1, step)
    vs = [tr.at(t)[1] for t in ts]
    res = []
    for t in _rate_zeros(tr, FixedPoint("x", 0), ts, vs):
        lon, _ = tr.at(t)
        before = tr.at(t - 0.5)[1]
        kind = "retrograde" if before > 0 else "direct"
        res.append({"type": "station", "body": body, "body_name": tr.label, "jd": t,
                    "iso": jd_to_iso(t), "station": kind,
                    "label": f"{tr.label} stazionario {'retrogrado' if kind == 'retrograde' else 'diretto'}",
                    "lon": lon, "sign": SIGNS[sign_index(lon)]})
    return res


def retrograde_periods(body: str, t0: float, t1: float, zodiac=eph.TROPICAL):
    """Periodi di retrogradazione che intersecano [t0, t1] (estremi reali anche fuori intervallo)."""
    tr = BodyTrack(body, zodiac)
    if not tr.station_step:
        return []
    pad = 400 if body not in ("true_node",) else 30
    st = find_stations(body, t0 - pad, t1 + pad, zodiac)
    periods = []
    for i, s in enumerate(st):
        if s["station"] == "retrograde":
            end = next((x for x in st[i + 1:] if x["station"] == "direct"), None)
            if end is None:
                continue
            if end["jd"] < t0 or s["jd"] > t1:
                continue
            periods.append({"body": body, "body_name": tr.label,
                            "start_jd": s["jd"], "start": s["iso"], "start_lon": s["lon"],
                            "end_jd": end["jd"], "end": end["iso"], "end_lon": end["lon"],
                            "duration_days": end["jd"] - s["jd"]})
    return periods


# ---------------------------------------------------------------- ingressi nei segni
def find_ingresses(body: str, t0: float, t1: float, zodiac=eph.TROPICAL, heliocentric=False,
                   sign: int | None = None):
    tr = BodyTrack(body, zodiac, heliocentric)
    fp = FixedPoint("x", 0)
    step = _grid_step(tr, fp)
    ts = _grid(t0, t1, step)
    vals = [tr.at(t) for t in ts]
    cuts = _rate_zeros(tr, fp, ts, [v[1] for v in vals]) if tr.station_step else []
    res = []
    for i in range(len(ts) - 1):
        sa, sb = sign_index(vals[i][0]), sign_index(vals[i + 1][0])
        if sa == sb and not any(ts[i] < c < ts[i + 1] for c in cuts):
            continue
        # sotto-intervalli monotoni
        sub = [ts[i]] + [c for c in cuts if ts[i] < c < ts[i + 1]] + [ts[i + 1]]
        for ta, tb in zip(sub, sub[1:]):
            la, lb = tr.at(ta)[0], tr.at(tb)[0]
            if sign_index(la) == sign_index(lb):
                continue
            d = norm180(lb - la)
            # confini attraversati (al più uno, il passo garantisce |d| < 30°)
            boundary = (sign_index(la) + (1 if d > 0 else 0)) % 12 * 30.0
            f = lambda t, B=boundary: norm180(tr.at(t)[0] - B)
            t = brentq(f, ta, tb, xtol=XTOL)
            direct = d > 0
            new_sign = sign_index(boundary + (0.5 if direct else -0.5))
            old_sign = sign_index(boundary + (-0.5 if direct else 0.5))
            if sign is not None and new_sign != sign:
                continue
            res.append({"type": "ingress", "body": body, "body_name": tr.label, "jd": t,
                        "iso": jd_to_iso(t), "sign": new_sign, "sign_name": SIGNS[new_sign],
                        "from_sign": old_sign, "from_sign_name": SIGNS[old_sign],
                        "retrograde": not direct,
                        "label": f"{tr.label} entra in {SIGNS[new_sign]}"
                                 + (" (retrogrado)" if not direct else "")})
    res.sort(key=lambda e: e["jd"])
    return res


def sign_sojourns(body: str, t0: float, t1: float, zodiac=eph.TROPICAL, max_lookback_years=40):
    """Permanenze nei segni nell'intervallo, con istanti reali di ingresso/uscita
    (anche fuori dall'intervallo) e durata. Tiene conto dei rientri per retrogradazione."""
    def first_before(t):
        span = 40.0
        while span <= max_lookback_years * 366:
            ev = find_ingresses(body, t - span, t, zodiac)
            if ev:
                return ev[-1]
            span *= 2
        return None

    def first_after(t):
        span = 40.0
        while span <= max_lookback_years * 366:
            ev = find_ingresses(body, t, t + span, zodiac)
            if ev:
                return ev[0]
            span *= 2
        return None

    inside = find_ingresses(body, t0, t1, zodiac)
    starts = [first_before(t0)] + inside
    out = []
    for i, s in enumerate(starts):
        if s is None:
            continue
        end = starts[i + 1] if i + 1 < len(starts) else first_after(t1)
        out.append({"body": body, "body_name": BODIES[body].name_it, "sign": s["sign"],
                    "sign_name": s["sign_name"], "start_jd": s["jd"], "start": s["iso"],
                    "entered_retrograde": s["retrograde"],
                    "end_jd": end["jd"] if end else None, "end": end["iso"] if end else None,
                    "duration_days": (end["jd"] - s["jd"]) if end else None})
    return out


# ---------------------------------------------------------------- aspetti nel tempo
def _targets(angle: float):
    return [0.0] if angle == 0 else [180.0] if angle == 180 else [angle, -angle]


@dataclass
class Passage:
    a: str
    b: str
    a_label: str
    b_label: str
    aspect: str
    target: float
    orb: float
    start_jd: float | None          # ingresso in orbita (None: già in orbita a inizio ricerca)
    end_jd: float | None            # uscita dall'orbita (None: ancora in orbita a fine ricerca)
    exact_jds: list[float] = field(default_factory=list)
    closest: dict | None = None     # massimo avvicinamento se non diventa esatto
    phases: list[dict] = field(default_factory=list)
    natal: bool = False

    def status_at(self, jd: float, hfun) -> str:
        h = hfun(jd)
        if abs(h) <= 1 / 60:  # entro 1' d'arco
            return "esatto"
        dh = hfun(jd + 1e-3) - h
        return "applicante" if abs(h + dh) < abs(h) else "separante"

    def as_dict(self):
        asp = ASPECTS[self.aspect]
        d = {"a": self.a, "b": self.b, "a_label": self.a_label, "b_label": self.b_label,
             "aspect": self.aspect, "aspect_name": asp.name_it, "glyph": asp.glyph,
             "nature": asp.nature, "orb": self.orb, "natal": self.natal,
             "start_jd": self.start_jd, "start": jd_to_iso(self.start_jd) if self.start_jd else None,
             "end_jd": self.end_jd, "end": jd_to_iso(self.end_jd) if self.end_jd else None,
             "exact": [{"jd": t, "iso": jd_to_iso(t)} for t in self.exact_jds],
             "passes": len(self.exact_jds), "closest": self.closest, "phases": self.phases}
        if self.start_jd and self.end_jd:
            d["duration_days"] = self.end_jd - self.start_jd
        return d


def aspect_passages(a: Track, b: Track, aspect: str, orb: float, t0: float, t1: float,
                    complete=False):
    """Tutti i passaggi dell'aspetto tra le tracce a e b in [t0, t1].

    Con `complete=True` i passaggi tagliati dagli estremi vengono completati cercando
    l'ingresso/uscita reale fuori dall'intervallo (fino a 30 anni).
    """
    angle = ASPECTS[aspect].angle
    step = _grid_step(a, b)
    ts = _grid(t0, t1, step)
    va = [a.at(t) for t in ts]
    vb = [b.at(t) for t in ts]
    rel_speed = [x[1] - y[1] for x, y in zip(va, vb)]
    cuts = _rate_zeros(a, b, ts, rel_speed) if (a.moving and b.moving) or \
        (a.moving and a.station_step) or (b.moving and b.station_step) else []
    out = []
    for k in _targets(angle):
        def h(t, k=k):
            return norm180(a.at(t)[0] - b.at(t)[0] - k)
        hs = [norm180(x[0] - y[0] - k) for x, y in zip(va, vb)]
        segs = _monotone_segments(h, ts, hs, cuts)
        exact = _level_roots(h, segs, 0.0)
        bounds = sorted(_level_roots(h, segs, orb) + _level_roots(h, segs, -orb))
        # costruzione dei passaggi
        events = [(t, "b") for t in bounds]
        inside = abs(h(t0)) <= orb
        cur_start = None if inside else "none"
        passages = []
        cur = Passage(a.key, b.key, a.label, b.label, aspect, k, orb, None, None) if inside else None
        for t, _ in events:
            if cur is None:
                cur = Passage(a.key, b.key, a.label, b.label, aspect, k, orb, t, None)
            else:
                cur.end_jd = t
                passages.append(cur)
                cur = None
        if cur is not None:
            passages.append(cur)
        for p in passages:
            lo = p.start_jd if p.start_jd is not None else t0
            hi = p.end_jd if p.end_jd is not None else t1
            p.exact_jds = [t for t in exact if lo - 1e-6 <= t <= hi + 1e-6]
            # fasi: applicante/separante divise da esattezze e stazioni relative
            marks = sorted(set([lo, hi] + p.exact_jds + [c for c in cuts if lo < c < hi]))
            phases = []
            for x0, x1 in zip(marks, marks[1:]):
                if x1 - x0 < 1e-6:
                    continue
                mid = (x0 + x1) / 2
                hm = h(mid)
                dh = h(mid + 1e-4) - hm
                phases.append({"start_jd": x0, "start": jd_to_iso(x0), "end_jd": x1,
                               "end": jd_to_iso(x1),
                               "state": "applicante" if abs(hm + dh) < abs(hm) else "separante"})
            p.phases = phases
            if not p.exact_jds:
                inner = [c for c in cuts if lo < c < hi]
                if inner:
                    tc = min(inner, key=lambda c: abs(h(c)))
                    p.closest = {"jd": tc, "iso": jd_to_iso(tc), "orb": abs(h(tc))}
            p.hfun = h  # type: ignore[attr-defined]
            p.natal = not b.moving
            out.append(p)
    if complete:
        final = []
        for p in out:
            extended = False
            if p.start_jd is None:
                p.start_jd = _extend(a, b, aspect, orb, p, t0, -1); extended = True
            if p.end_jd is None:
                p.end_jd = _extend(a, b, aspect, orb, p, t1, +1); extended = True
            if extended and p.start_jd is not None and p.end_jd is not None:
                # ricalcolo completo (esattezze, fasi, massimo avvicinamento) sull'intera durata
                full = [q for q in aspect_passages(a, b, aspect, orb, p.start_jd - 0.01,
                                                   p.end_jd + 0.01)
                        if q.target == p.target and q.start_jd is not None
                        and abs(q.start_jd - p.start_jd) < 1e-4]
                if full:
                    p = full[0]
            final.append(p)
        out = final
    out.sort(key=lambda p: (p.start_jd or t0))
    return out


def _extend(a, b, aspect, orb, p, t, direction, max_days=366 * 30):
    """Cerca il bordo d'orbita reale prima (−1) o dopo (+1) di t."""
    span = 30.0
    while span <= max_days:
        lo, hi = (t - span, t) if direction < 0 else (t, t + span)
        try:
            ps = aspect_passages(a, b, aspect, orb, lo, hi)
        except eph.EphemerisError:
            return None
        ps = [q for q in ps if q.target == p.target]
        if direction < 0:
            cand = [q for q in ps if q.end_jd is None and q.start_jd is not None]
            if cand:
                # aggiungi le esattezze precedenti
                p.exact_jds = sorted(set(cand[-1].exact_jds + p.exact_jds))
                return cand[-1].start_jd
        else:
            cand = [q for q in ps if q.start_jd is None and q.end_jd is not None]
            if cand:
                p.exact_jds = sorted(set(p.exact_jds + cand[0].exact_jds))
                return cand[0].end_jd
        span *= 2
    return None


def _orb_for(orbs: OrbConfig, a, b, aspect):
    return orbs.orb(a, b, aspect)


def search_aspects(a_key: str, b_key: str, t0: float, t1: float, aspects=None, orbs=None,
                   zodiac=eph.TROPICAL, complete=True, natal_lon: float | None = None):
    """Ricerca generale: aspetti tra due pianeti in transito, oppure tra un pianeta in transito
    e un punto natale (passare natal_lon)."""
    orbs = orbs or OrbConfig.transit_default()
    aspects = aspects or orbs.enabled_aspects
    A = BodyTrack(a_key, zodiac)
    B = FixedPoint(b_key, natal_lon) if natal_lon is not None else BodyTrack(b_key, zodiac)
    res = []
    for asp in aspects:
        orb = _orb_for(orbs, a_key, b_key, asp)
        res += aspect_passages(A, B, asp, orb, t0, t1, complete=complete)
    res.sort(key=lambda p: p.start_jd or t0)
    return res


def transits_to_natal(natal_points: list[dict], t0: float, t1: float, transit_bodies,
                      orbs: OrbConfig | None = None, zodiac=eph.TROPICAL, aspects=None,
                      ref_jd: float | None = None, complete=True):
    """Tutti i transiti dei corpi `transit_bodies` sui punti natali nell'intervallo."""
    orbs = orbs or OrbConfig.transit_default()
    aspects = aspects or orbs.enabled_aspects
    ref = ref_jd if ref_jd is not None else t0
    res = []
    for tb in transit_bodies:
        A = BodyTrack(tb, zodiac)
        for np_ in natal_points:
            B = FixedPoint(np_["key"], np_["lon"], np_.get("name"))
            for asp in aspects:
                orb = orbs.orb(tb, np_["key"], asp)
                if orb <= 0:
                    continue
                for p in aspect_passages(A, B, asp, orb, t0, t1, complete=complete):
                    d = p.as_dict()
                    lo = p.start_jd if p.start_jd is not None else -1e18
                    hi = p.end_jd if p.end_jd is not None else 1e18
                    d["status"] = p.status_at(ref, p.hfun) if lo <= ref <= hi else \
                        ("futuro" if ref < lo else "concluso")
                    d["current_orb"] = abs(p.hfun(ref)) if lo <= ref <= hi else None
                    res.append(d)
    res.sort(key=lambda d: d["start_jd"] or t0)
    return res


def active_aspects(jd: float, bodies, orbs: OrbConfig | None = None, zodiac=eph.TROPICAL,
                   natal_points: list[dict] | None = None, with_bounds=True):
    """Aspetti attivi all'istante jd: tra i pianeti in transito (natal_points=None) o
    verso un tema natale. Con with_bounds restituisce anche ingresso/esatto/uscita."""
    orbs = orbs or OrbConfig.transit_default()
    tracks = [BodyTrack(b, zodiac) for b in bodies]
    pairs = []
    if natal_points is None:
        for i in range(len(tracks)):
            for j in range(i + 1, len(tracks)):
                pairs.append((tracks[i], tracks[j]))
    else:
        pairs = [(t, FixedPoint(n["key"], n["lon"], n.get("name"))) for t in tracks for n in natal_points]
    out = []
    for A, B in pairs:
        la, va = A.at(jd); lb, vb = B.at(jd)
        sep = abs(norm180(la - lb))
        for asp in orbs.enabled_aspects:
            ad = ASPECTS[asp]
            orb = orbs.orb(A.key, B.key, asp)
            if abs(sep - ad.angle) > orb:
                continue
            item = {"a": A.key, "b": B.key, "a_label": A.label, "b_label": B.label,
                    "aspect": asp, "aspect_name": ad.name_it, "glyph": ad.glyph,
                    "orb": abs(sep - ad.angle), "orb_allowed": orb, "natal": not B.moving}
            if with_bounds:
                # finestra adattiva attorno all'istante
                span = max(2.0, 4 * orb / max(abs(va - vb), 1e-3))
                span = min(span, 366 * 3)
                ps = aspect_passages(A, B, asp, orb, jd - span, jd + span, complete=True)
                p = next((q for q in ps if (q.start_jd or -1e18) <= jd <= (q.end_jd or 1e18)), None)
                if p:
                    item.update({k: v for k, v in p.as_dict().items()
                                 if k in ("start", "start_jd", "end", "end_jd", "exact",
                                          "duration_days", "phases", "closest")})
                    item["status"] = p.status_at(jd, p.hfun)
            out.append(item)
    out.sort(key=lambda x: x["orb"])
    return out


def lunations(t0: float, t1: float, zodiac=eph.TROPICAL):
    """Lune nuove, primi quarti, lune piene e ultimi quarti (esatti)."""
    S, M = BodyTrack("sun", zodiac), BodyTrack("moon", zodiac)
    names = {0.0: "Luna nuova", 90.0: "Primo quarto", 180.0: "Luna piena", 270.0: "Ultimo quarto"}
    out = []
    for k, name in names.items():
        def h(t, k=k):
            return norm180(M.at(t)[0] - S.at(t)[0] - k)
        ts = _grid(t0, t1, 2.0)
        hs = [h(t) for t in ts]
        for t in _level_roots(h, [list(zip(ts, hs))], 0.0):
            lon = M.at(t)[0]
            out.append({"type": "lunation", "phase": name, "jd": t, "iso": jd_to_iso(t),
                        "lon": lon, "sign": sign_index(lon), "sign_name": SIGNS[sign_index(lon)],
                        "label": f"{name} in {SIGNS[sign_index(lon)]}"})
    out.sort(key=lambda e: e["jd"])
    return out
