"""Lettura dei singoli corpi: copertura completa dei testi e coerenza con il tema calcolato."""
from astrocore import chart, interpret, placements as pl

ALL = list(chart.BODIES)


def _chart(year=1990, month=3, day=15, bodies=None):
    ci = chart.ChartInput(name="t", year=year, month=month, day=day, hour=10, minute=30, second=0, tz="Europe/Rome",
                          lat=41.9, lon=12.5, bodies=bodies or ALL)
    return chart.compute_chart(ci)


def test_testi_completi_per_ogni_pianeta_e_segno():
    for k, v in pl.PLANET_SIGN.items():
        assert len(v) == 12, k
        assert all(len(t) > 60 and t.endswith(".") for t in v), k
        assert len(set(v)) == 12, k           # nessun testo ripetuto
    for name in ("ASC_SIGN", "MC_SIGN", "NODE_N", "NODE_S", "CHIRON_SIGN", "LILITH_SIGN"):
        assert len(getattr(pl, name)) == 12, name


def test_ogni_corpo_ha_lettura_segno_casa_e_consiglio():
    c = _chart(); res = pl.placements(c)
    keys = [r["key"] for r in res]
    assert keys[:2] == ["asc", "mc"] and set(p["key"] for p in c["points"]) <= set(keys)
    for r in res:
        assert r["sign"], r["key"]
        assert r["tip"], r["key"]
        if r["key"] not in ("asc", "mc"):
            assert len(r["house"]) == 3 and r["house_title"].endswith(str(c and next(p for p in c["points"] if p["key"] == r["key"])["house"]))


def test_dignita_e_reggente():
    # Sole in Leone = domicilio; Luna in Toro = esaltazione; Marte in Cancro = caduta; Venere in Scorpione = esilio
    assert pl._dignity("sun", 4) == "domicilio" and pl._dignity("moon", 1) == "esaltazione"
    assert pl._dignity("mars", 3) == "caduta" and pl._dignity("venus", 7) == "esilio"
    assert pl._dignity("mercury", 11) == "esilio" and pl._dignity("jupiter", 3) == "esaltazione"
    c = _chart(); asc = pl.placements(c)[0]
    assert asc["key"] == "asc" and any("reggente" in x for x in asc["extra"])


def test_retrogrado_e_grado_anaretico():
    p = {"key": "mercury", "name": "Mercurio", "glyph": "☿", "sign": 5, "sign_name": "Vergine", "deg_in_sign": 29.5,
         "formatted": "29°30' Vergine", "retrograde": True, "house": 3}
    r = pl.body_reading(p, {"mercury": p})
    txt = " ".join(r["extra"])
    assert "domicilio" in txt and "anaretico" in txt and "Retrogrado" in txt


def test_senza_case_non_si_rompe():
    c = _chart()
    for p in c["points"]:
        p["house"] = None
    res = pl.placements(c)
    assert all(r["house"] == [] for r in res if r["key"] not in ("asc", "mc"))


def test_incluso_nel_riepilogo_natale():
    it = interpret.natal_summary(_chart())
    assert it["placements"] and it["placements"][0]["key"] == "asc"
