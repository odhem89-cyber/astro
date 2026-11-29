"""Gestione del tempo: ora locale + fuso IANA (con ora legale storica) -> Giorno Giuliano UT.

Regole:
- Il fuso orario si risolve con il database IANA (zoneinfo/tzdata), che contiene la storia
  dell'ora legale (es. Italia 1916-1920, 1940-1948, dal 1966 in poi) e il tempo medio locale
  (LMT) prima dell'adozione dei fusi.
- Gli orari inesistenti (salto in avanti) o ambigui (ritorno all'ora solare) vengono segnalati;
  per gli ambigui si può scegliere `fold` (0 = prima occorrenza/ora legale, 1 = seconda).
- In alternativa si può fornire un offset UTC esplicito in ore (prevale sul fuso).
- Le date anteriori al 15/10/1582 sono interpretate nel calendario giuliano.
- La conversione UTC -> UT1 (Delta T e secondi intercalari) è delegata a Swiss Ephemeris
  (swe.utc_to_jd), così l'unica fonte resta la libreria astronomica.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import swisseph as swe

from . import ephemeris as _eph

GREGORIAN_START = (1582, 10, 15)


class TimeError(ValueError):
    pass


@dataclass
class ResolvedTime:
    jd_ut: float
    jd_et: float
    utc: tuple            # (Y, M, D, h, m, s)
    utc_offset_hours: float
    calendar: str         # "gregorian" | "julian"
    warnings: list[str] = field(default_factory=list)

    def as_dict(self):
        y, mo, d, h, mi, s = self.utc
        return {"jd_ut": self.jd_ut, "jd_et": self.jd_et,
                "utc": f"{y:04d}-{mo:02d}-{d:02d}T{h:02d}:{mi:02d}:{s:06.3f}Z",
                "utc_offset_hours": self.utc_offset_hours, "calendar": self.calendar,
                "warnings": self.warnings}


def _is_gregorian(y, m, d):
    return (y, m, d) >= GREGORIAN_START


def _tz_offset(tzname: str, y, mo, d, h, mi, s, fold: int, warnings: list) -> float:
    try:
        tz = ZoneInfo(tzname)
    except Exception as e:  # noqa: BLE001
        raise TimeError(f"Fuso orario non riconosciuto: «{tzname}». Sceglilo dall'elenco; se l'elenco è vuoto "
                        "esegui «pip install tzdata» e riavvia il server.") from e
    # datetime è nel calendario gregoriano prolettico: per date pre-1582 il fuso è comunque LMT costante
    yy = max(y, 1)
    naive = datetime(yy, mo, d, h, mi, int(s), int(round((s % 1) * 1e6)) % 1000000)
    a = naive.replace(tzinfo=tz, fold=0)
    b = naive.replace(tzinfo=tz, fold=1)
    oa, ob = a.utcoffset(), b.utcoffset()
    if oa != ob:
        # round-trip per distinguere inesistente da ambiguo
        back = a.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
        if back != naive:
            warnings.append("Orario inesistente in questo fuso (salto dell'ora legale): "
                            "usato l'offset precedente al cambio.")
            return oa.total_seconds() / 3600.0
        warnings.append("Orario ambiguo (ritorno all'ora solare): "
                        f"usata {'la seconda' if fold else 'la prima'} occorrenza.")
        return (ob if fold else oa).total_seconds() / 3600.0
    return oa.total_seconds() / 3600.0


def resolve_local_time(year: int, month: int, day: int, hour: int = 12, minute: int = 0,
                       second: float = 0.0, tz: str | None = None,
                       utc_offset_hours: float | None = None, fold: int = 0) -> ResolvedTime:
    """Converte un istante civile locale in JD UT/ET.

    Esattamente uno tra `tz` (nome IANA, es. 'Europe/Rome') e `utc_offset_hours` va usato;
    se nessuno è dato, l'orario è considerato UTC.
    """
    warnings: list[str] = []
    if not (1 <= month <= 12 and 1 <= day <= 31 and 0 <= hour <= 23 and 0 <= minute <= 59
            and 0 <= second < 61):
        raise TimeError("Data/ora non valida")
    if utc_offset_hours is not None:
        off = float(utc_offset_hours)
    elif tz:
        off = _tz_offset(tz, year, month, day, hour, minute, second, fold, warnings)
    else:
        off = 0.0

    greg = _is_gregorian(year, month, day)
    cal = swe.GREG_CAL if greg else swe.JUL_CAL
    if not greg:
        warnings.append("Data anteriore al 15/10/1582: interpretata nel calendario giuliano.")
    # da locale a UTC lavorando sul giorno giuliano (vale per entrambi i calendari)
    jd_local = swe.julday(year, month, day, hour + minute / 60 + second / 3600, cal)
    jd_utc_civil = jd_local - off / 24.0
    y, mo, d, hh = swe.revjul(jd_utc_civil, cal)
    tot = hh * 3600.0
    h_i = int(tot // 3600); m_i = int((tot - h_i * 3600) // 60); s_f = tot - h_i * 3600 - m_i * 60
    if s_f >= 59.9999995:
        s_f = 59.999999
    with _eph._LOCK:
        jd_et, jd_ut = swe.utc_to_jd(y, mo, d, h_i, m_i, s_f, cal)
    return ResolvedTime(jd_ut, jd_et, (y, mo, d, h_i, m_i, s_f), off,
                        "gregorian" if greg else "julian", warnings)


def jd_to_utc(jd_ut: float) -> datetime | tuple:
    """JD UT -> datetime UTC (calendario gregoriano; per date pre-1582 restituisce tupla giuliana)."""
    cal = swe.GREG_CAL if jd_ut >= 2299160.5 else swe.JUL_CAL
    with _eph._LOCK:
        y, mo, d, h, mi, s = swe.jdut1_to_utc(jd_ut, cal)
    if cal == swe.JUL_CAL or y < 1:
        return (y, mo, d, h, mi, s)
    sec = int(s); us = int(round((s - sec) * 1e6))
    if us >= 1000000:
        sec += 1; us -= 1000000
    base = datetime(y, mo, d, h, mi, 0, tzinfo=timezone.utc)
    return base + timedelta(seconds=sec, microseconds=us)


def jd_to_iso(jd_ut: float) -> str:
    v = jd_to_utc(jd_ut)
    if isinstance(v, tuple):
        y, mo, d, h, mi, s = v
        return f"{y:04d}-{mo:02d}-{d:02d}T{h:02d}:{mi:02d}:{int(s):02d}Z (giul.)"
    return v.strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_to_jd(iso: str) -> float:
    """'YYYY-MM-DD' o 'YYYY-MM-DDTHH:MM[:SS]' interpretato come UTC -> JD UT."""
    iso = iso.strip().rstrip("Z")
    date, _, t = iso.partition("T")
    y, mo, d = (int(x) for x in date.split("-")) if not date.startswith("-") else (None, None, None)
    if y is None:
        raise TimeError("Anni negativi: usare resolve_local_time")
    parts = [float(x) for x in t.split(":")] if t else [0.0]
    h = parts[0]; mi = parts[1] if len(parts) > 1 else 0; s = parts[2] if len(parts) > 2 else 0
    return resolve_local_time(y, mo, d, int(h), int(mi), s).jd_ut


def resolved_from_jd(jd_ut: float) -> ResolvedTime:
    """ResolvedTime per un istante dato come JD UT (nessuna conversione di fuso: l'istante è assoluto)."""
    with _eph._LOCK:
        jd_et = jd_ut + swe.deltat(jd_ut)
    cal = swe.GREG_CAL if jd_ut >= 2299160.5 else swe.JUL_CAL
    with _eph._LOCK:
        y, mo, d, h, mi, s = swe.jdut1_to_utc(jd_ut, cal)
    return ResolvedTime(jd_ut, jd_et, (y, mo, d, h, mi, s), 0.0, "gregorian" if cal == swe.GREG_CAL else "julian", [])
