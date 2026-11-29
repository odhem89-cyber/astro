"""CONFRONTO TRA CONFIGURAZIONI ASTROLOGICHE.

Modalità (stesso motore per tutte, nessun calcolo duplicato):
  A. sinastria          — due temi natali
  B. tema + oroscopo    — un tema natale e un momento (transiti istantanei)
  C. due oroscopi       — due momenti
  D. confronto multiplo — da 2 a 4 configurazioni qualsiasi

Ogni configurazione è un oggetto indipendente (id A–D, data/ora, luogo, zodiaco, case, posizioni)
costruito da `chart.compute_chart`, cioè dalla stessa fonte di posizioni usata ovunque
(`ephemeris`). I corpi portano sempre un riferimento al tema di appartenenza («A:sun» ≠ «B:sun»).
Gli aspetti incrociati usano `chart.find_aspects` (stessa geometria e stessi orbi
dell'applicazione); qui si aggiungono solo etichette, case incrociate e angoli.
Nessuna interpretazione in questo modulo: vedi `interpret_compare`.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import combinations

from . import ephemeris as eph
from .angles import norm360, separation, in_arc
from .chart import ChartInput, compute_chart, point_info, find_aspects
from .constants import ASPECTS, HOUSE_SYSTEMS
from .orbs import OrbConfig

MAX_CONFIGS = 4
LETTERS = "ABCD"
_EPS = 1e-7      # un punto a un'incollatura sotto una cuspide (errore di arrotondamento) appartiene alla casa che inizia lì


@dataclass
class ConfigSpec:
    kind: str                # "natal" | "moment"  (decide solo quale configurazione «si muove», vedi moving_flags)
    chart: ChartInput        # con `prebuilt`, serve solo per luogo/nome
    label: str = ""
    prebuilt: dict | None = None   # carta già calcolata (rivoluzione, progressione, composito): struttura di compute_chart
    tag: str = ""                  # "return" | "progressed" | "composite" | ""
    note: str = ""                 # descrizione breve mostrata al posto dell'ora


def parse_datetime(s: str) -> tuple[int, int, int, int, int, float]:
    """'YYYY-MM-DD[THH:MM[:SS]]' -> (anno, mese, giorno, ore, minuti, secondi)."""
    d, _, t = s.strip().partition("T")
    try:
        y, mo, dd = (int(x) for x in d.split("-"))
        hh = [float(x) for x in t.split(":")] if t else [0.0]
    except ValueError as e:
        raise ValueError(f"Data/ora non valida: «{s}»") from e
    hh += [0.0] * (3 - len(hh))
    return y, mo, dd, int(hh[0]), int(hh[1]), hh[2]


def house_in(lon: float, cusps: list[float]) -> int:
    """Casa (1-12) che contiene `lon`, con le cuspidi di una qualsiasi domificazione."""
    x = norm360(lon + _EPS)
    for i in range(12):
        if in_arc(x, cusps[i], cusps[(i + 1) % 12]):
            return i + 1
    return 12


# ------------------------------------------------------------------ configurazioni
def build_configuration(spec: ConfigSpec, cid: str, zodiac: eph.ZodiacConfig) -> dict:
    ci = replace(spec.chart, sidereal=zodiac.sidereal, ayanamsa=zodiac.ayanamsa)
    ch = spec.prebuilt if spec.prebuilt is not None else compute_chart(ci)
    hs = ch["houses"]
    cusps = hs["cusps"] if hs else None
    points = [{**p, "set": cid, "ref": f"{cid}:{p['key']}"} for p in ch["points"]]
    angles = []
    if hs:
        asc, mc = hs["asc"], hs["mc"]
        for key, lon in (("asc", asc), ("dc", norm360(asc + 180)), ("mc", mc), ("ic", norm360(mc + 180))):
            q = point_info(key, lon, None)
            # AC e DC definiscono per costruzione le case 1 e 7 in ogni sistema; MC e IC dipendono dalla domificazione
            q["house"] = 1 if key == "asc" else 7 if key == "dc" else house_in(lon, cusps)
            q.update(set=cid, ref=f"{cid}:{key}")
            angles.append(q)
    label = spec.label or (ci.name if spec.kind == "natal" and ci.name else
                           f"{'Tema' if spec.kind == 'natal' else 'Momento'} {cid}")
    return {"id": cid, "label": label, "kind": spec.kind, "tag": spec.tag, "note": spec.note,
            "time": ch.get("time") or {"utc": "", "jd_ut": None}, "zodiac": ch["zodiac"],
            "place": ci.place, "lat": ci.lat, "lon": ci.lon,
            "has_houses": bool(hs), "house_system": hs["system"] if hs else None,
            "house_system_name": HOUSE_SYSTEMS[hs["system"]] if hs else None,
            "houses": hs, "points": points, "angles": angles, "distribution": ch.get("distribution")}


# ------------------------------------------------------------------ applicante / separante
def moving_flags(X: dict, Y: dict, override: list[str] | None = None) -> tuple[bool, bool]:
    """Quale configurazione si muove, ai fini di applicante/separante.

    Un tema natale è una posizione ferma; un «momento» (oroscopo) scorre nel tempo.
      natale–natale  → nessuna si muove: applicante/separante NON definito
      natale–momento → si muove il momento
      momento–momento→ si muove la seconda, la prima è tenuta ferma (convenzione dichiarata)
    """
    if override is not None:
        return X["id"] in override, Y["id"] in override
    if X["kind"] == "moment" and Y["kind"] == "moment":
        return False, True
    return X["kind"] == "moment", Y["kind"] == "moment"


def _basis(X, Y, mx, my) -> str:
    if mx and my:
        return "Applicante/separante: entrambe le configurazioni sono considerate in movimento."
    if mx or my:
        mv, fx = (X, Y) if mx else (Y, X)
        return (f"Applicante/separante: si muove «{mv['label']}» ({mv['id']}), "
                f"«{fx['label']}» ({fx['id']}) è tenuto fermo.")
    return ("Applicante/separante non definito: due temi natali sono posizioni ferme "
            "(serve almeno una configurazione che scorre nel tempo).")


def _aspect_points(cfg: dict, moving: bool, other_moving: bool) -> list[dict]:
    out = []
    for p in cfg["points"] + cfg["angles"]:
        q = dict(p)
        q["speed"] = p["speed"] if moving else (0.0 if other_moving else None)
        out.append(q)
    return out


# ------------------------------------------------------------------ case incrociate e angoli
def overlay(X: dict, Y: dict) -> dict | None:
    """Corpi della configurazione X nelle case della configurazione Y (con la domificazione di Y)."""
    if not Y["has_houses"]:
        return None
    cusps = Y["houses"]["cusps"]

    def row(p):
        return {"ref": p["ref"], "key": p["key"], "name": p["name"], "glyph": p["glyph"], "lon": p["lon"],
                "formatted": p["formatted"], "sign_name": p["sign_name"], "house": house_in(p["lon"], cusps)}
    planets = [row(p) for p in X["points"]]
    angles = [row(p) for p in X["angles"] if p["key"] in ("asc", "mc")]
    by_house: dict[int, list[str]] = {h: [] for h in range(1, 13)}
    for r in planets:
        by_house[r["house"]].append(r["ref"])
    return {"from": X["id"], "into": Y["id"], "system": Y["house_system"],
            "system_name": Y["house_system_name"], "planets": planets, "angles": angles, "by_house": by_house}


def angle_overlap(X: dict, Y: dict) -> dict | None:
    if not (X["angles"] and Y["angles"]):
        return None
    ax = {p["key"]: p for p in X["angles"]}
    ay = {p["key"]: p for p in Y["angles"]}
    cx, cy = X["houses"]["cusps"], Y["houses"]["cusps"]
    return {"asc_asc": separation(ax["asc"]["lon"], ay["asc"]["lon"]),
            "mc_mc": separation(ax["mc"]["lon"], ay["mc"]["lon"]),
            "asc_of_a_in_b": house_in(ax["asc"]["lon"], cy), "asc_of_b_in_a": house_in(ay["asc"]["lon"], cx),
            "mc_of_a_in_b": house_in(ax["mc"]["lon"], cy), "mc_of_b_in_a": house_in(ay["mc"]["lon"], cx)}


# ------------------------------------------------------------------ confronto
def comparison_mode(configs: list[dict]) -> str:
    kinds = [c["kind"] for c in configs]
    if len(kinds) == 2:
        if kinds == ["natal", "natal"]:
            return "synastry"
        if sorted(kinds) == ["moment", "natal"]:
            return "transit"
        return "moments"
    return "multi"


def compare(specs: list[ConfigSpec], zodiac: eph.ZodiacConfig = eph.TROPICAL,
            orbs: OrbConfig | None = None, moving: list[str] | None = None,
            aspects: list[str] | None = None) -> dict:
    if not 2 <= len(specs) <= MAX_CONFIGS:
        raise ValueError(f"Servono da 2 a {MAX_CONFIGS} configurazioni (ricevute {len(specs)}).")
    configs = [build_configuration(s, LETTERS[i], zodiac) for i, s in enumerate(specs)]
    mode = comparison_mode(configs)
    for c in configs:     # aspetti all'interno di ciascuna configurazione (carta autonoma): orbi stretti per le progressioni
        from .progressions import progression_orbs
        io = progression_orbs() if c["tag"] == "progressed" else OrbConfig.natal_default()
        c["aspects"] = find_aspects(c["points"] + [a for a in c["angles"] if a["key"] in ("asc", "mc")], io)
    orbs = orbs or (OrbConfig.natal_default() if all(c["kind"] == "natal" for c in configs)
                    else OrbConfig.transit_default())
    orbs = replace(orbs, enabled_aspects=[k for k in (aspects or orbs.enabled_aspects) if k in ASPECTS])

    pairs, flat = [], []
    for i, j in combinations(range(len(configs)), 2):
        X, Y = configs[i], configs[j]
        mx, my = moving_flags(X, Y, moving)
        items = find_aspects(_aspect_points(X, mx, my), orbs, _aspect_points(Y, my, mx))
        byref = {p["ref"]: p for c in (X, Y) for p in c["points"] + c["angles"]}
        own = {X["id"]: X, Y["id"]: Y}
        for it in items:
            pa, pb = byref[it["a_ref"]], byref[it["b_ref"]]
            for side, p, cfg_id in (("a", pa, it["a_set"]), ("b", pb, it["b_set"])):
                other = Y if cfg_id == X["id"] else X
                it.update({f"{side}_name": p["name"], f"{side}_glyph": p["glyph"], f"{side}_lon": p["lon"],
                           f"{side}_formatted": p["formatted"], f"{side}_sign_name": p["sign_name"],
                           f"{side}_retro": p["retrograde"], f"{side}_house_own": p["house"],
                           f"{side}_house_in_other": house_in(p["lon"], other["houses"]["cusps"])
                           if other["has_houses"] else None})
            it["id"] = f"{it['a_ref']}|{it['b_ref']}|{it['aspect']}"
            it["pair"] = f"{X['id']}-{Y['id']}"
        pairs.append({"key": f"{X['id']}-{Y['id']}", "a": X["id"], "b": Y["id"],
                      "moving": [c["id"] for c, m in ((X, mx), (Y, my)) if m],
                      "applying_basis": _basis(X, Y, mx, my), "aspects": items,
                      "overlay_a_in_b": overlay(X, Y), "overlay_b_in_a": overlay(Y, X),
                      "angles": angle_overlap(X, Y)})
        flat += items
    flat.sort(key=lambda a: (a["orb"], a["id"]))
    return {"mode": mode, "configs": configs, "pairs": pairs, "aspects": flat,
            "orbs": orbs.as_dict(),
            "aspect_types": [{"key": k, "name": a.name_it, "glyph": a.glyph, "angle": a.angle,
                              "major": a.major, "nature": a.nature} for k, a in ASPECTS.items()]}
