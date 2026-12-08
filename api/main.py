"""API HTTP (FastAPI). Strato sottile: valida l'input, chiama i motori, restituisce JSON.

Avvio:  uvicorn api.main:app --reload     poi apri http://127.0.0.1:8000
Documentazione interattiva delle API:  http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import os
from dataclasses import replace
from datetime import date
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from astrocore import (db, ephemeris as eph, search, horoscope as hor, interpret, compare as cmp, interpret_compare as icmp,
                       returns as ret, progressions as prog, composite as comp)
from astrocore.chart import ChartInput, compute_chart, positions_at
from astrocore.cities import search_cities
from astrocore.constants import (BODIES, ASPECTS, HOUSE_SYSTEMS, AYANAMSAS, SIGNS, DEFAULT_BODIES,
                                 ANGLES)
from astrocore.orbs import OrbConfig
from astrocore.timeutil import resolve_local_time, TimeError

from . import auth

_PROD = auth.mode() == "supabase"
app = FastAPI(title="Astro — motore astrologico su Swiss Ephemeris", version="0.2.0",
              dependencies=[Depends(auth.authenticate)],
              docs_url=None if _PROD else "/docs", redoc_url=None, openapi_url=None if _PROD else "/openapi.json")
WEB = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web")


@app.exception_handler(LookupError)
async def _nf(_: Request, exc: Exception):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(db.DatabaseUnavailable)
async def _dbdown(_: Request, exc: Exception):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(eph.EphemerisError)
@app.exception_handler(TimeError)
@app.exception_handler(ValueError)
async def _err(_: Request, exc: Exception):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


# ------------------------------------------------------------------ modelli
class Zodiac(BaseModel):
    sidereal: bool = False
    ayanamsa: str = "lahiri"

    def cfg(self):
        return eph.ZodiacConfig(self.sidereal, self.ayanamsa)


class LocalDT(BaseModel):
    """Istante civile: 'YYYY-MM-DDTHH:MM[:SS]' nel fuso `tz` (oppure offset esplicito)."""
    datetime: str
    tz: Optional[str] = "Europe/Rome"
    utc_offset_hours: Optional[float] = None
    fold: int = 0

    def jd(self) -> float:
        d, _, t = self.datetime.partition("T")
        y, m, dd = (int(x) for x in d.split("-"))
        hh = [float(x) for x in t.split(":")] if t else [0.0]
        hh += [0.0] * (3 - len(hh))
        return resolve_local_time(y, m, dd, int(hh[0]), int(hh[1]), hh[2], self.tz,
                                  self.utc_offset_hours, self.fold).jd_ut


class ChartIn(BaseModel):
    name: str = Field("", max_length=120)
    year: int = Field(ge=-13000, le=17000)
    month: int = Field(ge=1, le=12)
    day: int = Field(ge=1, le=31)
    hour: int = Field(12, ge=0, le=23)
    minute: int = Field(0, ge=0, le=59)
    second: float = Field(0, ge=0, lt=61)
    tz: Optional[str] = Field("Europe/Rome", max_length=64)
    utc_offset_hours: Optional[float] = None
    fold: int = Field(0, ge=0, le=1)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    place: str = Field("", max_length=200)
    house_system: str = Field("P", max_length=2)
    sidereal: bool = False
    ayanamsa: str = Field("lahiri", max_length=40)
    heliocentric: bool = False
    bodies: list[str] = Field(default_factory=lambda: list(DEFAULT_BODIES), max_length=40)

    def to_input(self):
        return ChartInput(**self.model_dump())


class Range(BaseModel):
    start: str           # data locale YYYY-MM-DD[THH:MM]
    end: str
    tz: Optional[str] = "Europe/Rome"

    def jds(self):
        j0 = LocalDT(datetime=self.start, tz=self.tz).jd()
        j1 = LocalDT(datetime=self.end, tz=self.tz).jd()
        if j1 <= j0:
            raise ValueError("La data finale deve seguire quella iniziale")
        if j1 - j0 > 366 * 200:
            raise ValueError("Intervallo massimo: 200 anni")
        return j0, j1


def _natal(chart_in: Optional[ChartIn], chart_id: Optional[int]):
    if chart_id:
        rec = db.get_chart(chart_id)
        if not rec:
            raise HTTPException(404, "Tema non trovato")
        chart_in = ChartIn(**rec["input"])
    if chart_in is None:
        return None, None
    ch = compute_chart(chart_in.to_input())
    return ch, ch["points"] + ch["angles"]


# ------------------------------------------------------------------ meta
@app.get("/api/meta")
def meta():
    return {"library": eph.library_info(),
            "bodies": [{"key": b.key, "name": b.name_it, "glyph": b.glyph} for b in BODIES.values()],
            "default_bodies": DEFAULT_BODIES,
            "angles": [{"key": k, "name": v[0]} for k, v in ANGLES.items()],
            "aspects": [{"key": a.key, "name": a.name_it, "angle": a.angle, "glyph": a.glyph,
                         "orb_natal": a.default_orb_natal, "orb_transit": a.default_orb_transit}
                        for a in ASPECTS.values()],
            "house_systems": HOUSE_SYSTEMS, "ayanamsas": list(AYANAMSAS), "signs": SIGNS,
            "orbs_natal": OrbConfig.natal_default().as_dict(),
            "orbs_transit": OrbConfig.transit_default().as_dict(),
            "techniques": [{"key": t.key, "name": t.name, "rule": t.rule, "kind": t.kind} for t in prog.TECHNIQUES.values()],
            "progression_angle_methods": prog.ANGLE_METHODS, "composite_angle_methods": comp.ANGLE_METHODS,
            "prog_bodies": prog.PROG_BODIES}


_REGION_ORDER = ["Europe", "America", "Asia", "Africa", "Australia", "Pacific", "Atlantic", "Indian",
                 "Antarctica", "Arctic"]


@app.get("/api/timezones")
def timezones():
    """Elenco dei fusi IANA disponibili. `ok=False` se manca il database (su Windows: pip install tzdata)."""
    from zoneinfo import available_timezones, ZoneInfo
    zones = sorted(z for z in available_timezones() if "/" in z and not z.startswith(("Etc/", "posix", "right")))
    zones += [z for z in ("UTC",) if z in available_timezones()]
    try:
        ZoneInfo("Europe/Rome")
        ok = True
    except Exception:  # noqa: BLE001
        ok = False
    def key(z):
        r = z.split("/")[0]
        return (_REGION_ORDER.index(r) if r in _REGION_ORDER else 99, z != "Europe/Rome", z)
    return {"ok": ok and bool(zones), "zones": sorted(zones, key=key), "default": "Europe/Rome",
            "error": None if ok and zones else
            "Database dei fusi orari non trovato: esegui «pip install tzdata» e riavvia il server."}


@app.get("/api/cities")
def cities(q: str = Query("", max_length=80)):
    return search_cities(q) if q else []


@app.get("/api/cities/info")
def cities_info():
    from astrocore import cities as _c
    return {"full_atlas": _c.available()}


# ------------------------------------------------------------------ tema e posizioni
class ChartReq(BaseModel):
    chart: ChartIn
    orbs: Optional[dict] = None


@app.post("/api/chart")
def chart(req: ChartReq):
    ch = compute_chart(req.chart.to_input(), OrbConfig.from_dict(req.orbs, "natal"))
    it = interpret.natal_summary(ch) if ch["angles"] else None
    if it is not None:
        it["aspect_details"] = icmp.natal_details(ch)       # una spiegazione per ogni aspetto (finestra al clic)
        it["disclaimer"] = icmp.DISCLAIMER
    return {"chart": ch, "interpretation": it}


class PositionsReq(BaseModel):
    when: LocalDT
    zodiac: Zodiac = Zodiac()
    heliocentric: bool = False
    bodies: Optional[list[str]] = None


@app.post("/api/positions")
def positions(req: PositionsReq):
    jd = req.when.jd()
    return {"jd_ut": jd, "utc": search.jd_to_iso(jd),
            "positions": positions_at(jd, req.bodies or DEFAULT_BODIES, req.zodiac.cfg(),
                                      req.heliocentric)}


# ------------------------------------------------------------------ eventi
class BodyRangeReq(BaseModel):
    bodies: list[str]
    range: Range
    zodiac: Zodiac = Zodiac()
    sign: Optional[int] = None


@app.post("/api/ingresses")
def ingresses(req: BodyRangeReq):
    j0, j1 = req.range.jds()
    ev = []
    for b in req.bodies:
        ev += search.find_ingresses(b, j0, j1, req.zodiac.cfg(), sign=req.sign)
    return sorted(ev, key=lambda e: e["jd"])


@app.post("/api/sojourns")
def sojourns(req: BodyRangeReq):
    j0, j1 = req.range.jds()
    return {b: search.sign_sojourns(b, j0, j1, req.zodiac.cfg()) for b in req.bodies}


@app.post("/api/retrogrades")
def retrogrades(req: BodyRangeReq):
    j0, j1 = req.range.jds()
    return {b: search.retrograde_periods(b, j0, j1, req.zodiac.cfg()) for b in req.bodies}


@app.post("/api/lunations")
def lunations(req: BodyRangeReq):
    j0, j1 = req.range.jds()
    return search.lunations(j0, j1, req.zodiac.cfg())


class AspectSearchReq(BaseModel):
    a: str
    b: str                       # corpo in transito oppure punto natale (con chart/chart_id)
    aspects: Optional[list[str]] = None
    range: Range
    zodiac: Zodiac = Zodiac()
    orbs: Optional[dict] = None
    chart: Optional[ChartIn] = None
    chart_id: Optional[int] = None


@app.post("/api/aspects/search")
def aspect_search(req: AspectSearchReq):
    j0, j1 = req.range.jds()
    natal_lon = None
    _, pts = _natal(req.chart, req.chart_id)
    if pts is not None:
        p = next((x for x in pts if x["key"] == req.b), None)
        if p is None:
            raise HTTPException(400, f"Punto natale {req.b} non presente nel tema")
        natal_lon = p["lon"]
    res = search.search_aspects(req.a, req.b, j0, j1, req.aspects,
                                OrbConfig.from_dict(req.orbs, "transit"), req.zodiac.cfg(),
                                complete=True, natal_lon=natal_lon)
    return [p.as_dict() for p in res]


class TransitsReq(BaseModel):
    chart: Optional[ChartIn] = None
    chart_id: Optional[int] = None
    range: Range
    transit_bodies: list[str] = Field(default_factory=lambda: DEFAULT_BODIES[:10])
    natal_points: Optional[list[str]] = None
    aspects: Optional[list[str]] = None
    orbs: Optional[dict] = None
    ref: Optional[LocalDT] = None


@app.post("/api/transits")
def transits(req: TransitsReq):
    j0, j1 = req.range.jds()
    ch, pts = _natal(req.chart, req.chart_id)
    if pts is None:
        raise HTTPException(400, "Serve un tema natale")
    if req.natal_points:
        pts = [p for p in pts if p["key"] in req.natal_points]
    zod = eph.ZodiacConfig(ch["zodiac"]["sidereal"], ch["input"]["ayanamsa"])
    ref = req.ref.jd() if req.ref else None
    res = search.transits_to_natal(pts, j0, j1, req.transit_bodies,
                                   OrbConfig.from_dict(req.orbs, "transit"), zod, req.aspects, ref)
    cusps = ch["houses"]["cusps"] if ch.get("houses") else None
    from astrocore.chart import house_of
    for t in res:
        bp = next((p for p in pts if p["key"] == t["b"]), None)
        t["text"] = interpret.transit_text(t, house_of(bp["lon"], cusps) if (bp and cusps) else None)
    return res


class ActiveReq(BaseModel):
    when: LocalDT
    bodies: list[str] = Field(default_factory=lambda: DEFAULT_BODIES[:10])
    chart: Optional[ChartIn] = None
    chart_id: Optional[int] = None
    orbs: Optional[dict] = None
    zodiac: Zodiac = Zodiac()


@app.post("/api/active")
def active(req: ActiveReq):
    jd = req.when.jd()
    _, pts = _natal(req.chart, req.chart_id)
    return {"jd_ut": jd, "utc": search.jd_to_iso(jd),
            "aspects": search.active_aspects(jd, req.bodies, OrbConfig.from_dict(req.orbs, "transit"),
                                             req.zodiac.cfg(), pts)}


class HoroscopeReq(BaseModel):
    period: str = "daily"
    date: date
    sign: Optional[int] = None
    chart: Optional[ChartIn] = None
    chart_id: Optional[int] = None
    tz: str = "Europe/Rome"
    zodiac: Zodiac = Zodiac()


@app.post("/api/horoscope")
def horoscope(req: HoroscopeReq):
    ch, _ = _natal(req.chart, req.chart_id)
    return hor.horoscope(req.period, req.date, req.sign, ch, req.tz, req.zodiac.cfg())


# ------------------------------------------------------------------ confronto (sinastria e altro)
class ConfigIn(BaseModel):
    """Una configurazione: un tema natale (salvato o inserito) oppure un momento (oroscopo)."""
    kind: str = "natal"                    # "natal" | "moment"
    label: str = ""
    chart_id: Optional[int] = None         # tema salvato
    chart: Optional[ChartIn] = None        # tema inserito al volo
    when: Optional[LocalDT] = None         # momento
    lat: Optional[float] = None            # luogo del momento (facoltativo: serve solo per le case)
    lon: Optional[float] = None
    place: str = ""
    house_system: Optional[str] = "P"
    # --- kind "return": rivoluzione del tema (chart/chart_id) per il corpo `body` nell'anno `year`
    body: str = "sun"
    year: Optional[int] = None
    index: int = 0                         # quale ritorno nell'anno (i pianeti retrogradi ne hanno 0, 1 o più)
    tz: Optional[str] = "Europe/Rome"      # fuso del luogo (solo per mostrare l'ora locale)
    # --- kind "progressed": tecnica applicata al tema
    technique: str = "secondary"
    target_date: Optional[str] = None      # 'YYYY-MM-DD[THH:MM]' (ora locale nel fuso `tz`) oppure
    age: Optional[float] = None            # età in anni
    angles_method: Optional[str] = None
    year_length: float = prog.YEAR_TROPICAL
    # --- kind "composite": due o più temi natali
    members: Optional[list["ConfigIn"]] = None
    bodies: Optional[list[str]] = None


ConfigIn.model_rebuild()


class CompareReq(BaseModel):
    configs: list[ConfigIn]
    zodiac: Zodiac = Zodiac()
    orb_profile: str = "auto"              # "auto" | "natal" | "transit" | "progression"
    orbs: Optional[dict] = None            # orbi personalizzati (stesso formato delle impostazioni)
    aspects: Optional[list[str]] = None    # tipi di aspetto da cercare (default: tutti)
    moving: Optional[list[str]] = None     # id delle configurazioni «in movimento» (default: automatico)
    interpret: bool = True


def _natal_input(c: ConfigIn, zod: eph.ZodiacConfig | None = None) -> ChartInput:
    if c.chart_id:
        rec = db.get_chart(c.chart_id)
        if not rec:
            raise HTTPException(404, f"Tema salvato {c.chart_id} non trovato")
        ci = ChartIn(**rec["input"]).to_input()
    elif c.chart:
        ci = c.chart.to_input()
    else:
        raise ValueError("Indicare un tema salvato o i dati di nascita")
    if zod is not None:
        ci = replace(ci, sidereal=zod.sidereal, ayanamsa=zod.ayanamsa)
    return ci


def _place(c: ConfigIn, ci: ChartInput):
    has = c.lat is not None and c.lon is not None
    return (c.lat, c.lon, c.place) if has else (ci.lat, ci.lon, ci.place)


def _spec(c: ConfigIn, zod: eph.ZodiacConfig | None = None) -> cmp.ConfigSpec:
    zod = zod or eph.TROPICAL
    if c.kind == "natal":
        return cmp.ConfigSpec("natal", _natal_input(c), c.label)
    if c.kind == "moment":
        if not c.when:
            raise ValueError("Momento: indicare data e ora")
        y, mo, d, h, mi, sec = cmp.parse_datetime(c.when.datetime)
        has_place = c.lat is not None and c.lon is not None
        ci = ChartInput(y, mo, d, h, mi, sec, tz=c.when.tz, utc_offset_hours=c.when.utc_offset_hours, fold=c.when.fold,
                        lat=c.lat if has_place else 0.0, lon=c.lon if has_place else 0.0, place=c.place,
                        house_system=c.house_system or "P", with_houses=has_place)
        return cmp.ConfigSpec("moment", ci, c.label or f"Momento {c.when.datetime[:16].replace('T', ' ')}")
    if c.kind == "return":
        ci = _natal_input(c, zod)
        if c.year is None:
            raise ValueError("Rivoluzione: indicare l'anno")
        times = ret.returns_for_year(ci, c.body, c.year)
        if not times:
            raise ValueError(f"{BODIES[c.body].name_it} non ha un ritorno natale nel {c.year}.")
        if not 0 <= c.index < len(times):
            raise ValueError(f"Nel {c.year} {BODIES[c.body].name_it} ha {len(times)} ritorni: indice non valido.")
        lat, lon, place = _place(c, ci)
        r = ret.build_return(ci, c.body, times[c.index], lat, lon, place, c.tz or "UTC", c.house_system or ci.house_system)
        name = {"sun": "Rivoluzione solare"}.get(c.body, f"Rivoluzione di {BODIES[c.body].name_it}")
        label = c.label or f"{name} {c.year}" + (f" ({c.index + 1}°)" if len(times) > 1 else "")
        note = f"{r['utc'][:16].replace('T', ' ')} UTC" + (f" · {place}" if place else "")
        return cmp.ConfigSpec("moment", r["input"], label, r["chart"], "return", note)
    if c.kind == "progressed":
        ci = _natal_input(c, zod)
        P = prog.Progression(ci, c.technique, c.angles_method or "ramc_naibod", c.year_length)
        if c.age is not None:
            tj = P.target_from_age(c.age)
        elif c.target_date:
            tj = LocalDT(datetime=c.target_date, tz=c.tz).jd()
        else:
            raise ValueError("Progressione: indicare età o data")
        ch = P.chart(tj)
        ch["time"] = {"utc": ch["symbolic_iso"], "jd_ut": ch["symbolic_jd"]}
        label = c.label or f"{P.tech.name} a {ch['age_years']:.1f} anni"
        note = f"giorno simbolico {ch['symbolic_iso'][:10]} · {jd_date(tj)}"
        return cmp.ConfigSpec("moment", ci, label, ch, "progressed", note)
    if c.kind == "composite":
        if not c.members or len(c.members) < 2:
            raise ValueError("Composito: servono almeno due temi natali")
        cis = [_natal_input(m, zod) for m in c.members]
        ch = comp.composite_chart(cis, c.bodies, c.angles_method or "armc_midpoint", c.house_system or "P")
        ch["time"] = {"utc": "", "jd_ut": None}
        dummy = replace(cis[0], name="Composito", place="Punto medio", lat=ch["reference"]["lat_mean"] or 0.0, lon=0.0)
        return cmp.ConfigSpec("natal", dummy, c.label or "Composito " + " + ".join(ch["labels"]), ch, "composite",
                              "punti medi di " + ", ".join(ch["labels"]))
    raise ValueError(f"Tipo di configurazione sconosciuto: {c.kind}")


def jd_date(jd: float) -> str:
    from astrocore.timeutil import jd_to_iso
    return jd_to_iso(jd)[:10]


@app.post("/api/compare")
def compare(req: CompareReq):
    zod = req.zodiac.cfg()
    specs = [_spec(c, zod) for c in req.configs]
    all_natal = all(s.kind == "natal" for s in specs)
    prof = req.orb_profile
    if prof == "progression":
        base, d = prog.progression_orbs(), req.orbs or {}
        orbs = OrbConfig({**base.aspect_orbs, **d.get("aspect_orbs", {})}, d.get("body_factors", {}),
                         d.get("pair_overrides", {}), d.get("enabled_aspects", list(ASPECTS)))
    else:
        kind = "natal" if (prof == "natal" or (prof == "auto" and all_natal)) else "transit"
        orbs = OrbConfig.from_dict(req.orbs, kind)
        if not (req.orbs and "enabled_aspects" in req.orbs):
            orbs.enabled_aspects = list(ASPECTS)          # nel confronto tutti gli aspetti sono attivi
    res = cmp.compare(specs, zod, orbs, req.moving, req.aspects)
    if req.interpret:
        res["interpretation"] = icmp.build(res)       # testi in una chiave a parte: i numeri non cambiano
    return res


# ------------------------------------------------------------------ rivoluzioni solari e planetarie
class PlaceIn(BaseModel):
    lat: Optional[float] = None
    lon: Optional[float] = None
    place: str = ""
    tz: Optional[str] = "Europe/Rome"
    house_system: Optional[str] = None


class NatalRef(BaseModel):
    chart: Optional[ChartIn] = None
    chart_id: Optional[int] = None
    zodiac: Optional[Zodiac] = None

    def ci(self) -> ChartInput:
        return _natal_input(ConfigIn(chart=self.chart, chart_id=self.chart_id), self.zodiac.cfg() if self.zodiac else None)


class ReturnsReq(NatalRef):
    body: str = "sun"
    years: list[int]
    place: PlaceIn = PlaceIn()


def _return_row(ci, nat_cusps, body, year, idx, jd, pl: PlaceIn):
    from astrocore.chart import house_of
    lat, lon, place = (pl.lat, pl.lon, pl.place) if pl.lat is not None and pl.lon is not None else (ci.lat, ci.lon, ci.place)
    r = ret.build_return(ci, body, jd, lat, lon, place, pl.tz or "UTC", pl.house_system or ci.house_system)
    ch = r["chart"]
    P = {p["key"]: p for p in ch["points"]}
    A = {p["key"]: p for p in ch["angles"]}
    row = {"body": body, "body_name": r["body_name"], "year": year, "index": idx, "jd": jd, "utc": r["utc"], "local": r["local"], "tz": pl.tz,
           "place": place, "lat": lat, "lon": lon, "check_error_arcsec": r["check_error_arcsec"],
           "asc": A["asc"]["formatted"], "asc_sign": A["asc"]["sign_name"], "mc": A["mc"]["formatted"], "mc_sign": A["mc"]["sign_name"],
           "asc_in_natal_house": house_of(A["asc"]["lon"], nat_cusps) if nat_cusps else None,
           "mc_in_natal_house": house_of(A["mc"]["lon"], nat_cusps) if nat_cusps else None,
           "sun_house": P["sun"]["house"] if "sun" in P else None,
           "moon_sign": P["moon"]["sign_name"] if "moon" in P else None, "moon_house": P["moon"]["house"] if "moon" in P else None}
    return row


@app.post("/api/returns")
def returns_list(req: ReturnsReq):
    """Ritorni di `body` negli anni indicati (cronologia): istante esatto, AC/MC e case nel luogo scelto."""
    if req.body not in BODIES or BODIES[req.body].derived_from:
        raise ValueError("Corpo non valido per un ritorno")
    if not req.years or len(req.years) > 200:
        raise ValueError("Indicare da 1 a 200 anni")
    ci = req.ci()
    nat = compute_chart(ci)
    cusps = nat["houses"]["cusps"] if nat["houses"] else None
    rows = []
    for y in sorted(set(req.years)):
        for i, jd in enumerate(ret.returns_for_year(ci, req.body, y)):
            rows.append(_return_row(ci, cusps, req.body, y, i, jd, req.place))
    return {"natal": {"name": ci.name, "sun": next(p["formatted"] for p in nat["points"] if p["key"] == "sun"),
                      "target_lon": ret.natal_longitude(ci, req.body)}, "returns": rows}


class ReturnArchiveReq(BaseModel):
    chart_id: int
    body: str = "sun"
    year: int
    index: int = 0
    place: PlaceIn = PlaceIn()


@app.post("/api/returns/archive")
def returns_archive_save(req: ReturnArchiveReq):
    ci = _natal_input(ConfigIn(chart_id=req.chart_id))
    times = ret.returns_for_year(ci, req.body, req.year)
    if not 0 <= req.index < len(times):
        raise ValueError("Ritorno inesistente per quell'anno")
    return {"id": db.save_return(req.chart_id, req.body, req.year, req.index, req.place.model_dump(), times[req.index])}


@app.get("/api/returns/archive")
def returns_archive_list(chart_id: Optional[int] = None):
    return db.list_returns(chart_id)


@app.delete("/api/returns/archive/{rid}")
def returns_archive_delete(rid: int):
    db.delete_return(rid)
    return {"ok": True}


# ------------------------------------------------------------------ progressioni
class ProgReq(NatalRef):
    technique: str = "secondary"
    angles_method: str = "ramc_naibod"
    year_length: float = prog.YEAR_TROPICAL
    start_age: float = 0.0
    end_age: float = 100.0
    tz: Optional[str] = "Europe/Rome"
    kinds: list[str] = Field(default_factory=lambda: ["aspects", "ingresses", "stations", "houses"])
    bodies: Optional[list[str]] = None
    orb_major: float = 1.0
    orb_minor: float = 0.5
    minor_aspects: bool = False
    step_years: float = 1.0


def _prog(req: ProgReq):
    ci = req.ci()
    if req.end_age <= req.start_age or req.end_age - req.start_age > 150 or req.start_age < 0:
        raise ValueError("Intervallo di età non valido (0–150 anni)")
    P = prog.Progression(ci, req.technique, req.angles_method, req.year_length, req.bodies)
    return ci, P, P.target_from_age(req.start_age), P.target_from_age(req.end_age)


@app.post("/api/progressions/events")
def progressions_events(req: ProgReq):
    """Eventi delle progressioni nell'intervallo di età: aspetti ai punti natali (con ingresso/esatto/uscita),
    ingressi nei segni, stazioni (cambi di direzione), cambi di casa."""
    ci, P, t0, t1 = _prog(req)
    nat = compute_chart(ci)
    out = {"technique": {"key": P.tech.key, "name": P.tech.name, "rule": P.tech.rule, "kind": P.tech.kind},
           "range": {"start_age": req.start_age, "end_age": req.end_age, "start_jd": t0, "end_jd": t1}}
    if P.tech.kind != "ephemeris":
        raise ValueError(f"«{P.tech.name}» è una tecnica ad arco: la ricerca di eventi è disponibile per le tecniche da effemeride.")
    if "aspects" in req.kinds:
        o = prog.progression_orbs(req.orb_major, req.orb_minor)
        if req.minor_aspects:
            o.enabled_aspects = list(ASPECTS)
        asp = prog.aspects_to_natal(P, t0, t1, o, nat["points"] + nat["angles"])
        for t in asp:
            t["a_label"] = t["a_label"] + " progr."; t["b_label"] = t["b_label"] + " nat."
        out["aspects"] = asp
    if "ingresses" in req.kinds:
        out["ingresses"] = prog.sign_ingresses(P, t0, t1)
    if "stations" in req.kinds:
        out["stations"] = prog.direction_changes(P, t0, t1)
    if "houses" in req.kinds:
        out["house_changes"] = prog.house_changes(P, t0, t1)
    return out


@app.post("/api/progressions/series")
def progressions_series(req: ProgReq):
    ci, P, t0, t1 = _prog(req)
    return {"technique": P.tech.key, "rows": prog.series(P, t0, t1, req.step_years)}


# ------------------------------------------------------------------ tema composito
class CompositeReq(BaseModel):
    members: list[NatalRef]
    bodies: Optional[list[str]] = None
    angles_method: str = "armc_midpoint"
    house_system: str = "P"
    orbs: Optional[dict] = None
    zodiac: Optional[Zodiac] = None
    davison: bool = False


@app.post("/api/composite")
def composite(req: CompositeReq):
    zod = req.zodiac.cfg() if req.zodiac else None
    cis = [_natal_input(ConfigIn(chart=m.chart, chart_id=m.chart_id), zod) for m in req.members]
    ch = comp.composite_chart(cis, req.bodies, req.angles_method, req.house_system, OrbConfig.from_dict(req.orbs, "natal"))
    it = interpret.natal_summary(ch) if ch["angles"] else None
    if it is not None:
        it["aspect_details"] = icmp.natal_details(ch); it["disclaimer"] = icmp.DISCLAIMER
    res = {"composite": ch, "interpretation": it,
           "members": [{"name": c.name, "place": c.place} for c in cis]}
    if req.davison:
        res["davison"] = compute_chart(comp.davison_chart(cis, req.house_system))
    return res


# ------------------------------------------------------------------ database
class SaveChartReq(BaseModel):
    chart: ChartIn
    id: Optional[int] = None


@app.get("/api/charts")
def charts_list():
    return db.list_charts()


@app.post("/api/charts")
def charts_save(req: SaveChartReq):
    compute_chart(req.chart.to_input())  # valida prima di salvare
    return {"id": db.save_chart(req.chart.name or "Senza nome", req.chart.model_dump(), req.id)}


@app.delete("/api/charts/{cid}")
def charts_delete(cid: int):
    db.delete_chart(cid)
    return {"ok": True}


class OrbProfileReq(BaseModel):
    name: str
    kind: str
    config: dict


@app.get("/api/orb-profiles")
def orb_profiles():
    return db.list_orb_profiles()


@app.put("/api/orb-profiles")
def orb_profile_save(req: OrbProfileReq):
    OrbConfig.from_dict(req.config, req.kind)
    db.save_orb_profile(req.name, req.kind, req.config)
    return {"ok": True}


# ------------------------------------------------------------------ archivio personale, preferenze, account
class ItemReq(BaseModel):
    kind: str = Field(max_length=20)
    name: str = Field("", max_length=120)
    data: dict


@app.get("/api/items")
def items_list(kind: Optional[str] = Query(None, max_length=20)):
    return db.list_items(kind)


@app.post("/api/items")
def items_save(req: ItemReq):
    return {"id": db.save_item(req.kind, req.name, req.data)}


@app.delete("/api/items/{iid}")
def items_delete(iid: int):
    db.delete_item(iid)
    return {"ok": True}


@app.get("/api/preferences")
def prefs_get():
    return db.get_preferences()


@app.put("/api/preferences")
def prefs_put(data: dict):
    db.save_preferences(data)
    return {"ok": True}


@app.get("/api/me")
def me(request: Request):
    c = getattr(request.state, "user", None) or {}
    meta = c.get("user_metadata") or {}
    return {"id": c.get("sub", "local"), "email": c.get("email", ""), "name": meta.get("full_name") or meta.get("name") or "",
            "auth": auth.mode()}


@app.get("/api/account/export")
def account_export():
    return db.export_user_data()


@app.delete("/api/account/data")
def account_delete_data():
    """Cancella TUTTI i dati dell'utente corrente (temi, archivi, preferenze). Irreversibile."""
    db.delete_user_data()
    return {"ok": True}


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/config")
def config():
    return auth.public_config()


# ------------------------------------------------------------------ sicurezza HTTP
_ORIGINS = [o.strip() for o in os.environ.get("ASTRO_CORS_ORIGINS", "").split(",") if o.strip()]
if _ORIGINS:
    from fastapi.middleware.cors import CORSMiddleware
    app.add_middleware(CORSMiddleware, allow_origins=_ORIGINS, allow_methods=["GET", "POST", "PUT", "DELETE"],
                       allow_headers=["Authorization", "Content-Type"], allow_credentials=False, max_age=600)


@app.middleware("http")
async def _security_headers(request: Request, call_next):
    if request.method in ("POST", "PUT") and int(request.headers.get("content-length") or 0) > 256 * 1024:
        return JSONResponse(status_code=413, content={"detail": "Richiesta troppo grande"})
    r = await call_next(request)
    sb = os.environ.get("SUPABASE_URL", "").rstrip("/")
    csp = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
           f"img-src 'self' data: https:; connect-src 'self' {sb}; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
    r.headers.setdefault("Content-Security-Policy", csp)
    r.headers.setdefault("X-Content-Type-Options", "nosniff")
    r.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    r.headers.setdefault("X-Frame-Options", "DENY")
    r.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
    if _PROD:
        r.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    return r


# ------------------------------------------------------------------ interfaccia
@app.get("/")
def index():
    return FileResponse(os.path.join(WEB, "index.html"))


class _NoCacheStatic(StaticFiles):
    """Evita che il browser usi una versione vecchia di app.js/compare.js dopo un aggiornamento."""
    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        r.headers["Cache-Control"] = "no-cache, must-revalidate"
        return r


app.mount("/static", _NoCacheStatic(directory=WEB), name="static")
