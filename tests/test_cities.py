"""Atlante delle località (GeoNames cities500): ricerca, alias italiani, località minuscole, fusi validi."""
import sqlite3
from zoneinfo import ZoneInfo
import pytest
from astrocore import cities as C

pytestmark = pytest.mark.skipif(not C.available(), reason="data/places.sqlite3 non costruito")


def top(q):
    r = C.search_cities(q)
    return r[0] if r else None


def test_size():
    n = sqlite3.connect(C.PLACES_DB).execute("select count(*) from places").fetchone()[0]
    assert n > 190_000


def test_tiny_italian_villages():
    r = top("Ronzone")
    assert r and r["country"] == "Italia" and r["tz"] == "Europe/Rome" and 46.3 < r["lat"] < 46.5 and r["pop"] < 1000
    assert top("Moena")["label"].endswith("(TN), Italia")


def test_accents_and_case_insensitive():
    assert top("sao paulo")["name"] == "São Paulo" and top("REYKJAVIK")["name"] == "Reykjavík"


def test_italian_exonyms():
    assert top("Londra")["name"] == "London" and top("Monaco di Baviera")["name"] == "Munich"
    assert top("Pechino")["tz"] == "Asia/Shanghai"


def test_disambiguation_with_comma():
    assert top("Rovereto, TN")["label"].startswith("Rovereto (TN)")
    assert "(MO)" in top("Rovereto, MO")["label"]
    assert top("Vienna, Austria")["country"] == "Austria" and top("Vienna, US")["country"] == "Stati Uniti"


def test_ranking_prefers_big_places():
    r = top("Roma")
    assert r["pop"] > 2_000_000 and r["label"].startswith("Roma (Rome) (RM)") and r["country"] == "Italia"
    assert top("Milano")["label"].startswith("Milano") and top("Milano")["pop"] > 1_000_000


def test_all_timezones_are_valid_iana():
    tzs = {r[0] for r in sqlite3.connect(C.PLACES_DB).execute("select distinct tz from places")}
    for tz in tzs:
        ZoneInfo(tz)
    assert len(tzs) > 350


def test_short_query_empty_and_fast():
    assert C.search_cities("a") == []
    import time
    t = time.time(); C.search_cities("san"); assert time.time() - t < 0.5
