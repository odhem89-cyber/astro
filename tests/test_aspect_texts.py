"""Interpretazioni degli aspetti: copertura completa e coerenza."""
import itertools

import pytest

from astrocore import aspect_texts as at
from astrocore import interpret_compare as ic
from astrocore.chart import ChartInput, compute_chart
from astrocore.constants import ASPECTS, BODIES

CH = dict(year=1985, month=6, day=12, hour=8, minute=15, lat=45.4642, lon=9.19, tz="Europe/Rome")


def test_every_planet_pair_has_three_texts():
    for a, b in itertools.combinations(at.ORDER, 2):
        t = at.PAIRS[f"{a}|{b}"]
        assert len(t) == 3 and all(isinstance(x, str) and len(x) > 40 for x in t), (a, b)


@pytest.mark.parametrize("aspect", list(ASPECTS))
def test_every_pair_and_aspect_gives_reading(aspect):
    keys = list(BODIES) + ["asc", "mc", "dc", "ic"]
    for a, b in itertools.combinations(keys, 2):
        d = at.aspect_reading(a, b, aspect, 1.2, 8, True, False, False, None, "synastry")
        assert d["reading"] and d["integration"].startswith("Come lavorarci")
        for p in d["reading"]:
            assert p.strip() and "|CAP" not in p and "{" not in p and "None" not in p, (a, b, aspect, p)


def test_tone_differs_by_class():
    f = at.aspect_reading("venus", "saturn", "conjunction")["reading"][0]
    e = at.aspect_reading("venus", "saturn", "trine")["reading"][0]
    t = at.aspect_reading("venus", "saturn", "square")["reading"][0]
    assert len({f, e, t}) == 3
    assert at.aspect_reading("venus", "saturn", "square")["reading"][0] == at.aspect_reading("venus", "saturn", "opposition")["reading"][0]


def test_strength_retro_slow_notes():
    d = at.aspect_reading("sun", "saturn", "square", 0.01, 8, None, False, True, {"sun": "Sole", "saturn": "Saturno"})
    txt = " ".join(d["reading"])
    assert "esatto" in txt and "Saturno è retrogrado" in txt and "pianeta lento" in txt
    wide = " ".join(at.aspect_reading("sun", "moon", "trine", 7.5, 8)["reading"])
    assert "ampio" in wide


def test_natal_details_have_reading_for_all_aspects():
    c = compute_chart(ChartInput(**CH))
    det = ic.natal_details(c)
    assert len(det) == len(c["aspects"]) > 10
    assert all(v["reading"] and v["integration"] for v in det.values())


def test_api_has_reading():
    from fastapi.testclient import TestClient
    from api.main import app
    j = TestClient(app).post("/api/chart", json={"chart": CH}).json()
    d = next(iter(j["interpretation"]["aspect_details"].values())) if "interpretation" in j and "aspect_details" in j["interpretation"] else None
    d = d or next(iter(j["aspect_details"].values()))
    assert d["reading"]
