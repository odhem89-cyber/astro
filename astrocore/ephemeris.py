"""MOTORE ASTRONOMICO — unica fonte delle posizioni planetarie e delle case.

Tutti gli altri moduli ottengono longitudini, velocità e cuspidi esclusivamente da qui.
Usa Swiss Ephemeris con i file ufficiali .se1 (cartella `ephe/`) e rifiuta il ripiego
silenzioso sull'effemeride analitica di Moshier: se un file manca, viene sollevato un errore.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, asdict

import swisseph as swe

from .constants import BODIES, AYANAMSAS, HOUSE_SYSTEMS

EPHE_PATH = os.environ.get("ASTRO_EPHE_PATH",
                           os.path.join(os.path.dirname(os.path.dirname(__file__)), "ephe"))
_TLS = threading.local()


def _ensure_thread():
    """Swiss Ephemeris tiene lo stato (percorso file, modo siderale) per thread:
    va configurato in ogni thread che lo usa (es. il pool di FastAPI)."""
    if not getattr(_TLS, "ready", False):
        swe.set_ephe_path(EPHE_PATH)
        _TLS.ready = True


_ensure_thread()


class _Lock:
    """Lock rientrante che inizializza anche il thread chiamante."""
    def __init__(self):
        self._l = threading.RLock()

    def __enter__(self):
        self._l.acquire()
        _ensure_thread()

    def __exit__(self, *a):
        self._l.release()


_LOCK = _Lock()

# Copertura dei file installati (sepl_12/18/24): 1200-01-01 ... 2999-12-31 circa
JD_MIN = 2159358.5   # 1200-01-01 (giul.)
JD_MAX = 2816787.5   # 3000-01-01


class EphemerisError(RuntimeError):
    pass


@dataclass(frozen=True)
class ZodiacConfig:
    """Zodiaco tropicale o siderale (con ayanamsa)."""
    sidereal: bool = False
    ayanamsa: str = "lahiri"

    def flags(self) -> int:
        return swe.FLG_SIDEREAL if self.sidereal else 0

    def sid_mode(self) -> int:
        if self.ayanamsa not in AYANAMSAS:
            raise EphemerisError(f"Ayanamsa sconosciuta: {self.ayanamsa}")
        return AYANAMSAS[self.ayanamsa]


TROPICAL = ZodiacConfig()


@dataclass(frozen=True)
class Position:
    body: str
    jd_ut: float
    lon: float        # longitudine eclittica (gradi, 0-360)
    lat: float        # latitudine eclittica
    dist: float       # distanza (UA)
    speed_lon: float  # gradi/giorno
    speed_lat: float
    speed_dist: float

    @property
    def retrograde(self) -> bool:
        return self.speed_lon < 0

    def as_dict(self):
        d = asdict(self)
        d["retrograde"] = self.retrograde
        return d


def _check_range(jd_ut: float):
    if not (JD_MIN <= jd_ut <= JD_MAX):
        raise EphemerisError("Data fuori dall'intervallo coperto dai file di effemeridi installati "
                             "(1200–3000). Aggiungere altri file .se1 in ephe/ per estenderlo.")


def _calc(jd_ut: float, swe_id: int, flags: int, zodiac: ZodiacConfig):
    with _LOCK:
        if zodiac.sidereal:
            swe.set_sid_mode(zodiac.sid_mode(), 0, 0)
        try:
            xx, ret = swe.calc_ut(jd_ut, swe_id, flags)
        except swe.Error as e:
            raise EphemerisError(str(e)) from e
    # i nodi/apogei medi sono analitici: non richiedono file
    analytic = swe_id in (swe.MEAN_NODE, swe.TRUE_NODE, swe.MEAN_APOG)
    if not analytic and not (ret & swe.FLG_SWIEPH):
        raise EphemerisError("Swiss Ephemeris ha ripiegato su un'effemeride approssimata: "
                             "file .se1 mancanti per questa data/corpo.")
    return xx


def position(jd_ut: float, body: str, zodiac: ZodiacConfig = TROPICAL,
             heliocentric: bool = False) -> Position:
    """Posizione apparente geocentrica (o eliocentrica) di un corpo."""
    _check_range(jd_ut)
    if body not in BODIES:
        raise EphemerisError(f"Corpo sconosciuto: {body}")
    bd = BODIES[body]
    if bd.derived_from:
        # Nodo Sud: opposto esatto del Nodo Nord (stessa velocità, latitudine invertita)
        b = position(jd_ut, bd.derived_from, zodiac, heliocentric)
        return Position(body, jd_ut, (b.lon + 180.0) % 360.0, -b.lat, b.dist, b.speed_lon, -b.speed_lat, b.speed_dist)
    flags = swe.FLG_SWIEPH | swe.FLG_SPEED | zodiac.flags()
    swe_id = bd.swe_id
    if heliocentric:
        if not bd.helio_ok:
            raise EphemerisError(f"{bd.name_it} non ha posizione eliocentrica")
        flags |= swe.FLG_HELCTR
        if body == "sun":
            swe_id = swe.EARTH
    xx = _calc(jd_ut, swe_id, flags, zodiac)
    return Position(body, jd_ut, xx[0] % 360.0, xx[1], xx[2], xx[3], xx[4], xx[5])


def longitude_speed(jd_ut: float, body: str, zodiac: ZodiacConfig = TROPICAL,
                    heliocentric: bool = False) -> tuple[float, float]:
    """Scorciatoia per il motore di ricerca: (longitudine, velocità)."""
    p = position(jd_ut, body, zodiac, heliocentric)
    return p.lon, p.speed_lon


@dataclass
class Houses:
    system: str
    cusps: list[float]      # 12 cuspidi, indice 0 = casa 1
    asc: float
    mc: float
    armc: float
    vertex: float
    fallback: str | None = None

    def as_dict(self):
        return asdict(self)


def houses(jd_ut: float, lat: float, lon: float, system: str = "P",
           zodiac: ZodiacConfig = TROPICAL) -> Houses:
    """Cuspidi delle case, Ascendente e Medio Cielo.

    Placidus e Koch non sono definiti oltre i circoli polari: in quel caso si ripiega su
    Porfirio e lo si dichiara nel campo `fallback`.
    """
    _check_range(jd_ut)
    if system not in HOUSE_SYSTEMS:
        raise EphemerisError(f"Sistema di case sconosciuto: {system}")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise EphemerisError("Coordinate geografiche non valide")
    fallback = None
    with _LOCK:
        if zodiac.sidereal:
            swe.set_sid_mode(zodiac.sid_mode(), 0, 0)
        try:
            cusps, ascmc = swe.houses_ex(jd_ut, lat, lon, system.encode(), zodiac.flags())
        except swe.Error:
            fallback = "O"
            cusps, ascmc = swe.houses_ex(jd_ut, lat, lon, b"O", zodiac.flags())
    if system in ("P", "K") and abs(lat) > 66.56 and fallback is None:
        # swisseph può restituire Porfirio senza errore: lo verifichiamo
        with _LOCK:
            c2, _ = swe.houses_ex(jd_ut, lat, lon, b"O", zodiac.flags())
        if all(abs(a - b) < 1e-9 for a, b in zip(cusps, c2)):
            fallback = "O"
    return Houses(system, [c % 360 for c in cusps[:12]], ascmc[0] % 360, ascmc[1] % 360,
                  ascmc[2] % 360, ascmc[3] % 360, fallback)


def houses_from_armc(armc: float, lat: float, jd_ut: float, system: str = "P",
                     zodiac: ZodiacConfig = TROPICAL) -> Houses:
    """Case, Ascendente e MC a partire da un ARMC (ascensione retta del MC) assegnato.

    Serve alle tecniche che spostano l'ARMC (progressioni, composito) invece dell'istante.
    L'obliquità è quella vera di `jd_ut`; per lo zodiaco siderale si sottrae l'ayanamsa."""
    _check_range(jd_ut)
    if system not in HOUSE_SYSTEMS:
        raise EphemerisError(f"Sistema di case sconosciuto: {system}")
    eps = obliquity(jd_ut)
    fallback = None
    with _LOCK:
        try:
            cusps, ascmc = swe.houses_armc(armc % 360.0, lat, eps, system.encode())
        except swe.Error:
            fallback = "O"
            cusps, ascmc = swe.houses_armc(armc % 360.0, lat, eps, b"O")
    ay = ayanamsa(jd_ut, zodiac) if zodiac.sidereal else 0.0
    return Houses(system, [(c - ay) % 360 for c in cusps[:12]], (ascmc[0] - ay) % 360, (ascmc[1] - ay) % 360,
                  armc % 360.0, (ascmc[3] - ay) % 360, fallback)


def right_ascension(jd_ut: float, body: str) -> float:
    """Ascensione retta apparente (gradi) di un corpo."""
    _check_range(jd_ut)
    with _LOCK:
        xx, _ = swe.calc_ut(jd_ut, BODIES[body].swe_id, swe.FLG_SWIEPH | swe.FLG_EQUATORIAL)
    return xx[0] % 360.0


def ayanamsa(jd_ut: float, zodiac: ZodiacConfig) -> float:
    with _LOCK:
        swe.set_sid_mode(zodiac.sid_mode(), 0, 0)
        return swe.get_ayanamsa_ut(jd_ut)


def obliquity(jd_ut: float) -> float:
    """Obliquità vera dell'eclittica (usata nei test di verifica indipendente)."""
    with _LOCK:
        xx, _ = swe.calc_ut(jd_ut, swe.ECL_NUT, 0)
    return xx[0]


def sidereal_time(jd_ut: float) -> float:
    """Tempo siderale apparente di Greenwich in ore."""
    with _LOCK:
        return swe.sidtime(jd_ut)


def library_info() -> dict:
    return {"library": "Swiss Ephemeris", "version": swe.version, "ephe_path": EPHE_PATH,
            "files": sorted(f for f in os.listdir(EPHE_PATH) if f.endswith(".se1"))
            if os.path.isdir(EPHE_PATH) else [],
            "jd_range": [JD_MIN, JD_MAX], "date_range": ["1200-01-01", "2999-12-31"]}
