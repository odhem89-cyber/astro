"""Costruisce data/places.sqlite3 dal dump GeoNames «cities500.txt» (CC BY 4.0, geonames.org).

Uso:   python tools/build_places.py percorso/cities500.txt
Il file si scarica da https://download.geonames.org/export/dump/cities500.zip
(oppure: `npm pack cities-500-structured` e prendere package/dist/cities500.txt).
Contiene ~200.000 località con almeno 500 abitanti (e capoluoghi di divisioni), con fuso IANA.
"""
import csv, gettext, os, sqlite3, sys, unicodedata

import pycountry

ALT_MIN_POP = 10_000        # nomi alternativi (es. «Londra») per le località più grandi...
ALT_ALWAYS = {"IT", "SM", "VA", "CH"}  # ...e per tutte quelle di Italia, San Marino, Vaticano, Svizzera


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in s).split())


def main(src, dst):
    t = gettext.translation("iso3166-1", pycountry.LOCALES_DIR, languages=["it"], fallback=True)
    countries = {}
    for c in pycountry.countries:
        countries[c.alpha_2] = t.gettext(c.name)
    countries.setdefault("XK", "Kosovo")
    if os.path.exists(dst):
        os.remove(dst)
    db = sqlite3.connect(dst)
    db.executescript("""
    CREATE TABLE places(id INTEGER PRIMARY KEY, name TEXT, nname TEXT, lat REAL, lon REAL, cc TEXT,
                        a1 TEXT, a2 TEXT, pop INTEGER, tz TEXT);
    CREATE TABLE alt(nname TEXT, place INTEGER);
    CREATE TABLE countries(cc TEXT PRIMARY KEY, name TEXT, nname TEXT);
    """)
    n = 0
    with open(src, encoding="utf8", newline="") as f:
        for r in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            gid, name, ascii_, alts, lat, lon, _, fcode, cc, _, a1, a2, _, _, pop, _, _, tz, _ = r
            if not tz:
                continue
            pop = int(pop or 0)
            nn = norm(name)
            db.execute("INSERT INTO places VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (int(gid), name, nn, float(lat), float(lon), cc, a1, a2, pop, tz))
            names = {norm(ascii_)}
            if pop >= ALT_MIN_POP or cc in ALT_ALWAYS:
                names |= {norm(a) for a in alts.split(",") if a and a.isascii() or any(ch.isalpha() and ord(ch) < 0x250 for ch in a)}
            for a in names - {nn, ""}:
                db.execute("INSERT INTO alt VALUES (?,?)", (a, int(gid)))
            n += 1
    for cc, nm in countries.items():
        db.execute("INSERT INTO countries VALUES (?,?,?)", (cc, nm, norm(nm)))
    db.executescript("""CREATE INDEX i_n ON places(nname); CREATE INDEX i_a ON alt(nname);
                        CREATE INDEX i_cc ON places(cc); VACUUM;""")
    db.commit()
    print(n, "località ->", dst, round(os.path.getsize(dst) / 1e6, 1), "MB")


if __name__ == "__main__":
    main(sys.argv[1], os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "places.sqlite3"))
