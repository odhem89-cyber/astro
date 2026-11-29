"""Piccolo atlante offline (città, latitudine, longitudine, fuso IANA).

Per luoghi non presenti si inseriscono coordinate e fuso a mano. In produzione si può
collegare un geocoder (es. GeoNames) mantenendo la stessa interfaccia `search_cities`.
"""
CITIES = [
    # Italia
    ("Roma", 41.9028, 12.4964, "Europe/Rome"), ("Milano", 45.4642, 9.1900, "Europe/Rome"),
    ("Napoli", 40.8518, 14.2681, "Europe/Rome"), ("Torino", 45.0703, 7.6869, "Europe/Rome"),
    ("Palermo", 38.1157, 13.3615, "Europe/Rome"), ("Genova", 44.4056, 8.9463, "Europe/Rome"),
    ("Bologna", 44.4949, 11.3426, "Europe/Rome"), ("Firenze", 43.7696, 11.2558, "Europe/Rome"),
    ("Bari", 41.1171, 16.8719, "Europe/Rome"), ("Catania", 37.5079, 15.0830, "Europe/Rome"),
    ("Venezia", 45.4408, 12.3155, "Europe/Rome"), ("Verona", 45.4384, 10.9916, "Europe/Rome"),
    ("Messina", 38.1938, 15.5540, "Europe/Rome"), ("Padova", 45.4064, 11.8768, "Europe/Rome"),
    ("Trieste", 45.6495, 13.7768, "Europe/Rome"), ("Brescia", 45.5416, 10.2118, "Europe/Rome"),
    ("Parma", 44.8015, 10.3279, "Europe/Rome"), ("Taranto", 40.4644, 17.2470, "Europe/Rome"),
    ("Prato", 43.8777, 11.1022, "Europe/Rome"), ("Modena", 44.6471, 10.9252, "Europe/Rome"),
    ("Reggio Calabria", 38.1113, 15.6473, "Europe/Rome"), ("Reggio Emilia", 44.6989, 10.6297, "Europe/Rome"),
    ("Perugia", 43.1107, 12.3908, "Europe/Rome"), ("Livorno", 43.5485, 10.3106, "Europe/Rome"),
    ("Ravenna", 44.4184, 12.2035, "Europe/Rome"), ("Cagliari", 39.2238, 9.1217, "Europe/Rome"),
    ("Foggia", 41.4622, 15.5446, "Europe/Rome"), ("Rimini", 44.0678, 12.5695, "Europe/Rome"),
    ("Salerno", 40.6824, 14.7681, "Europe/Rome"), ("Ferrara", 44.8381, 11.6198, "Europe/Rome"),
    ("Sassari", 40.7259, 8.5557, "Europe/Rome"), ("Latina", 41.4676, 12.9036, "Europe/Rome"),
    ("Monza", 45.5845, 9.2744, "Europe/Rome"), ("Pescara", 42.4618, 14.2161, "Europe/Rome"),
    ("Bergamo", 45.6983, 9.6773, "Europe/Rome"), ("Trento", 46.0748, 11.1217, "Europe/Rome"),
    ("Bolzano", 46.4983, 11.3548, "Europe/Rome"), ("Vicenza", 45.5455, 11.5354, "Europe/Rome"),
    ("Ancona", 43.6158, 13.5189, "Europe/Rome"), ("L'Aquila", 42.3498, 13.3995, "Europe/Rome"),
    ("Potenza", 40.6404, 15.8056, "Europe/Rome"), ("Campobasso", 41.5603, 14.6627, "Europe/Rome"),
    ("Catanzaro", 38.9098, 16.5877, "Europe/Rome"), ("Aosta", 45.7370, 7.3201, "Europe/Rome"),
    ("Udine", 46.0711, 13.2346, "Europe/Rome"), ("Pisa", 43.7228, 10.4017, "Europe/Rome"),
    ("Lecce", 40.3515, 18.1750, "Europe/Rome"), ("Siracusa", 37.0755, 15.2866, "Europe/Rome"),
    ("Cosenza", 39.2983, 16.2537, "Europe/Rome"), ("Novara", 45.4469, 8.6220, "Europe/Rome"),
    ("Como", 45.8081, 9.0852, "Europe/Rome"), ("Siena", 43.3188, 11.3308, "Europe/Rome"),
    ("San Marino", 43.9424, 12.4578, "Europe/San_Marino"), ("Città del Vaticano", 41.9029, 12.4534, "Europe/Vatican"),
    ("Lugano", 46.0037, 8.9511, "Europe/Zurich"),
    # Mondo
    ("Londra", 51.5074, -0.1278, "Europe/London"), ("Parigi", 48.8566, 2.3522, "Europe/Paris"),
    ("Berlino", 52.5200, 13.4050, "Europe/Berlin"), ("Madrid", 40.4168, -3.7038, "Europe/Madrid"),
    ("Barcellona", 41.3874, 2.1686, "Europe/Madrid"), ("Lisbona", 38.7223, -9.1393, "Europe/Lisbon"),
    ("Vienna", 48.2082, 16.3738, "Europe/Vienna"), ("Zurigo", 47.3769, 8.5417, "Europe/Zurich"),
    ("Ginevra", 46.2044, 6.1432, "Europe/Zurich"), ("Bruxelles", 50.8503, 4.3517, "Europe/Brussels"),
    ("Amsterdam", 52.3676, 4.9041, "Europe/Amsterdam"), ("Monaco di Baviera", 48.1351, 11.5820, "Europe/Berlin"),
    ("Atene", 37.9838, 23.7275, "Europe/Athens"), ("Istanbul", 41.0082, 28.9784, "Europe/Istanbul"),
    ("Mosca", 55.7558, 37.6173, "Europe/Moscow"), ("Varsavia", 52.2297, 21.0122, "Europe/Warsaw"),
    ("Praga", 50.0755, 14.4378, "Europe/Prague"), ("Budapest", 47.4979, 19.0402, "Europe/Budapest"),
    ("Stoccolma", 59.3293, 18.0686, "Europe/Stockholm"), ("Oslo", 59.9139, 10.7522, "Europe/Oslo"),
    ("Copenaghen", 55.6761, 12.5683, "Europe/Copenhagen"), ("Helsinki", 60.1699, 24.9384, "Europe/Helsinki"),
    ("Dublino", 53.3498, -6.2603, "Europe/Dublin"), ("Reykjavik", 64.1466, -21.9426, "Atlantic/Reykjavik"),
    ("New York", 40.7128, -74.0060, "America/New_York"), ("Los Angeles", 34.0522, -118.2437, "America/Los_Angeles"),
    ("Chicago", 41.8781, -87.6298, "America/Chicago"), ("Toronto", 43.6532, -79.3832, "America/Toronto"),
    ("Città del Messico", 19.4326, -99.1332, "America/Mexico_City"), ("Buenos Aires", -34.6037, -58.3816, "America/Argentina/Buenos_Aires"),
    ("San Paolo", -23.5505, -46.6333, "America/Sao_Paulo"), ("Rio de Janeiro", -22.9068, -43.1729, "America/Sao_Paulo"),
    ("Tokyo", 35.6762, 139.6503, "Asia/Tokyo"), ("Pechino", 39.9042, 116.4074, "Asia/Shanghai"),
    ("Nuova Delhi", 28.6139, 77.2090, "Asia/Kolkata"), ("Mumbai", 19.0760, 72.8777, "Asia/Kolkata"),
    ("Dubai", 25.2048, 55.2708, "Asia/Dubai"), ("Gerusalemme", 31.7683, 35.2137, "Asia/Jerusalem"),
    ("Il Cairo", 30.0444, 31.2357, "Africa/Cairo"), ("Johannesburg", -26.2041, 28.0473, "Africa/Johannesburg"),
    ("Sydney", -33.8688, 151.2093, "Australia/Sydney"), ("Melbourne", -37.8136, 144.9631, "Australia/Melbourne"),
    ("Singapore", 1.3521, 103.8198, "Asia/Singapore"), ("Bangkok", 13.7563, 100.5018, "Asia/Bangkok"),
]


def _search_curated(q: str, limit: int):
    q = q.strip().lower()
    res = [c for c in CITIES if c[0].lower().startswith(q)] + \
          [c for c in CITIES if q in c[0].lower() and not c[0].lower().startswith(q)]
    return [{"name": n, "label": n, "lat": la, "lon": lo, "tz": tz, "country": "", "pop": 0}
            for n, la, lo, tz in res[:limit]]


# ---------------------------------------------------------------------------------------------
# Atlante completo: ~200.000 località (GeoNames cities500, CC BY 4.0), costruito da
# tools/build_places.py in data/places.sqlite3. Senza il file si usa l'elenco ridotto sopra.
import os
import sqlite3
import threading
import unicodedata

PLACES_DB = os.environ.get("ASTRO_PLACES", os.path.join(os.path.dirname(os.path.dirname(__file__)),
                                                       "data", "places.sqlite3"))
_tls = threading.local()


def available() -> bool:
    return os.path.exists(PLACES_DB)


def _conn():
    c = getattr(_tls, "c", None)
    if c is None:
        c = sqlite3.connect(f"file:{PLACES_DB}?mode=ro", uri=True)
        _tls.c = c
    return c


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())


_SMALL = {"di", "de", "del", "della", "dei", "la", "le", "il", "lo", "da", "du", "des", "of", "the"}


def _cap(s: str) -> str:
    w = s.split()
    return " ".join(x if (i and x in _SMALL) else x.capitalize() for i, x in enumerate(w))


def _label(name, cc, a1, a2, country, alias=None, exact_alias=False):
    region = a2 if cc == "IT" else (a1 if (a1.isalpha() and len(a1) <= 3) else "")
    if alias and exact_alias:
        s = f"{alias} ({name})"        # nome italiano per primo: «Roma (Rome)»
    else:
        s = name + (f" ({alias})" if alias else "")
    if region:
        s += f" ({region})"
    return f"{s}, {country}" if country else s


def search_cities(q: str, limit: int = 12):
    """Cerca per nome (senza accenti/maiuscole), anche con nomi alternativi italiani (Londra, Monaco di Baviera).
    Si può precisare con la virgola: «Rovereto, TN», «Springfield, Stati Uniti», «Vienna, AT»."""
    if not available():
        return _search_curated(q, limit)
    name_part, _, hint = q.partition(",")
    nq, nh = norm(name_part), norm(hint)
    if len(nq) < 2:
        return []
    hi = nq + "\uffff"
    db = _conn()
    rows = {}
    base = ("SELECT p.id,p.name,p.nname,p.lat,p.lon,p.cc,p.a1,p.a2,p.pop,p.tz,c.name,{alias} "
            "FROM places p JOIN countries c ON c.cc=p.cc {join} WHERE {cond} ")
    for sql, args in (
        (base.format(alias="NULL", join="", cond="p.nname>=? AND p.nname<?"), (nq, hi)),
        (base.format(alias="a.nname", join="JOIN alt a ON a.place=p.id", cond="a.nname>=? AND a.nname<?"), (nq, hi)),
        (base.format(alias="NULL", join="", cond="p.nname LIKE ?") + "AND p.nname NOT LIKE ?", ("% " + nq + "%", nq + "%")),
    ):
        for r in db.execute(sql + "ORDER BY p.pop DESC LIMIT 400", args):
            rows.setdefault(r[0], r)
    out = []
    for r in rows.values():
        gid, name, nname, lat, lon, cc, a1, a2, pop, tz, country, alias = r
        if nh:
            hints = {norm(country), cc.lower(), a1.lower(), a2.lower()}
            if not any(h.startswith(nh) for h in hints if h):
                continue
        exact = (nname == nq) or (alias == nq)
        out.append(((not exact, (alias is not None) and not exact), -pop, {"name": name, "label": _label(name, cc, a1, a2, country, alias and _cap(alias), bool(alias) and exact),
                                      "lat": lat, "lon": lon, "tz": tz, "country": country, "pop": pop}))
    out.sort(key=lambda x: (x[0], x[1]))
    return [o[2] for o in out[:limit]]
