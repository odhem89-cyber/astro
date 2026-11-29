"""Aritmetica angolare pura (nessuna dipendenza dall'effemeride)."""
from __future__ import annotations

from .constants import SIGNS, SIGN_GLYPHS


def norm360(x: float) -> float:
    return x % 360.0


def norm180(x: float) -> float:
    """Riduce un angolo all'intervallo (-180, 180]."""
    y = (x + 180.0) % 360.0 - 180.0
    return 180.0 if y == -180.0 else y


def separation(a: float, b: float) -> float:
    """Distanza angolare minima 0..180."""
    return abs(norm180(a - b))


def sign_index(lon: float) -> int:
    return int(norm360(lon) // 30) % 12


def format_lon(lon: float, glyphs: bool = False) -> str:
    lon = norm360(lon)
    s = sign_index(lon)
    d = lon - s * 30
    deg = int(d); mf = (d - deg) * 60; mi = int(mf); sec = int(round((mf - mi) * 60))
    if sec == 60:
        sec = 0; mi += 1
    if mi == 60:
        mi = 0; deg += 1
    name = SIGN_GLYPHS[s] if glyphs else SIGNS[s]
    return f"{deg:02d}°{mi:02d}'{sec:02d}\" {name}"


def in_arc(x: float, start: float, end: float) -> bool:
    """x appartiene all'arco [start, end) percorso in senso diretto."""
    return norm360(x - start) < norm360(end - start) or (start == end)
