"""Costanti condivise: corpi celesti, segni, aspetti, sistemi di case, ayanamsa.

Nessun calcolo qui: solo definizioni. Gli ID dei corpi sono quelli di Swiss Ephemeris.
"""
from __future__ import annotations

from dataclasses import dataclass

import swisseph as swe


@dataclass(frozen=True)
class BodyDef:
    key: str          # chiave stabile usata da API/DB
    swe_id: int       # id Swiss Ephemeris
    name_it: str
    glyph: str
    helio_ok: bool = True   # ha senso in coordinate eliocentriche
    derived_from: str | None = None   # punto calcolato (es. Nodo Sud = Nodo Nord + 180°)


BODIES: dict[str, BodyDef] = {b.key: b for b in [
    BodyDef("sun", swe.SUN, "Sole", "☉"),           # in eliocentrico viene sostituito dalla Terra
    BodyDef("moon", swe.MOON, "Luna", "☽", helio_ok=False),
    BodyDef("mercury", swe.MERCURY, "Mercurio", "☿"),
    BodyDef("venus", swe.VENUS, "Venere", "♀"),
    BodyDef("mars", swe.MARS, "Marte", "♂"),
    BodyDef("jupiter", swe.JUPITER, "Giove", "♃"),
    BodyDef("saturn", swe.SATURN, "Saturno", "♄"),
    BodyDef("uranus", swe.URANUS, "Urano", "♅"),
    BodyDef("neptune", swe.NEPTUNE, "Nettuno", "♆"),
    BodyDef("pluto", swe.PLUTO, "Plutone", "♇"),
    BodyDef("true_node", swe.TRUE_NODE, "Nodo Nord vero", "☊", helio_ok=False),
    BodyDef("mean_node", swe.MEAN_NODE, "Nodo Nord medio", "☊", helio_ok=False),
    BodyDef("true_south_node", swe.TRUE_NODE, "Nodo Sud vero", "☋", helio_ok=False, derived_from="true_node"),
    BodyDef("mean_south_node", swe.MEAN_NODE, "Nodo Sud medio", "☋", helio_ok=False, derived_from="mean_node"),
    BodyDef("chiron", swe.CHIRON, "Chirone", "⚷"),
    BodyDef("mean_lilith", swe.MEAN_APOG, "Lilith (media)", "⚸", helio_ok=False),
    BodyDef("ceres", swe.CERES, "Cerere", "⚳"),
    BodyDef("pallas", swe.PALLAS, "Pallade", "⚴"),
    BodyDef("juno", swe.JUNO, "Giunone", "⚵"),
    BodyDef("vesta", swe.VESTA, "Vesta", "⚶"),
]}

# Corpi calcolati di default (configurabile per richiesta)
DEFAULT_BODIES = ["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn",
                  "uranus", "neptune", "pluto", "true_node", "true_south_node", "chiron"]

# Punti del tema che non sono corpi (costanti nel tema natale)
ANGLES = {"asc": ("Ascendente", "AC"), "mc": ("Medio Cielo", "MC"),
          "dc": ("Discendente", "DC"), "ic": ("Fondo Cielo", "IC")}

SIGNS = ["Ariete", "Toro", "Gemelli", "Cancro", "Leone", "Vergine",
         "Bilancia", "Scorpione", "Sagittario", "Capricorno", "Acquario", "Pesci"]
SIGN_GLYPHS = [g + "\ufe0e" for g in "♈♉♊♋♌♍♎♏♐♑♒♓"]
ELEMENTS = ["Fuoco", "Terra", "Aria", "Acqua"]          # segno % 4
MODALITIES = ["Cardinale", "Fisso", "Mobile"]            # segno % 3


@dataclass(frozen=True)
class AspectDef:
    key: str
    angle: float
    name_it: str
    glyph: str
    default_orb_natal: float
    default_orb_transit: float
    nature: str  # "armonico" | "dinamico" | "neutro"
    major: bool = True   # aspetti maggiori (tolomaici) o minori


ASPECTS: dict[str, AspectDef] = {a.key: a for a in [
    AspectDef("conjunction", 0.0, "Congiunzione", "☌", 8.0, 1.5, "neutro"),
    AspectDef("opposition", 180.0, "Opposizione", "☍", 8.0, 1.5, "dinamico"),
    AspectDef("trine", 120.0, "Trigono", "△", 7.0, 1.5, "armonico"),
    AspectDef("square", 90.0, "Quadratura", "□", 7.0, 1.5, "dinamico"),
    AspectDef("sextile", 60.0, "Sestile", "⚹", 5.0, 1.0, "armonico"),
    AspectDef("quincunx", 150.0, "Quinconce", "⚻", 3.0, 1.0, "dinamico", False),
    AspectDef("semisquare", 45.0, "Semiquadratura", "∠", 2.0, 1.0, "dinamico", False),
    AspectDef("sesquisquare", 135.0, "Sesquiquadratura", "⚼", 2.0, 1.0, "dinamico", False),
    AspectDef("semisextile", 30.0, "Semisestile", "⚺", 2.0, 1.0, "neutro", False),
    AspectDef("quintile", 72.0, "Quintile", "Q", 1.5, 0.8, "neutro", False),
    AspectDef("biquintile", 144.0, "Biquintile", "bQ", 1.5, 0.8, "neutro", False),
]}

# Aspetti attivi di default nelle schede «Tema natale», «Transiti» e «Ricerca» (invariati rispetto
# alla prima versione). Gli aspetti aggiuntivi sono attivi di default solo nel «Confronto».
DEFAULT_ASPECTS = ["conjunction", "opposition", "trine", "square", "sextile", "quincunx",
                   "semisquare", "sesquisquare"]

# Sistemi di domificazione (codice Swiss Ephemeris)
HOUSE_SYSTEMS = {
    "P": "Placidus", "K": "Koch", "R": "Regiomontanus", "W": "Whole Sign (segni interi)",
    "C": "Campanus", "E": "Equal (Ascendente)", "O": "Porfirio", "B": "Alcabitius",
    "T": "Topocentrico (Polich/Page)", "M": "Morinus",
}

# Ayanamsa principali (id Swiss Ephemeris). L'elenco completo è disponibile via API.
AYANAMSAS = {
    "lahiri": swe.SIDM_LAHIRI,
    "fagan_bradley": swe.SIDM_FAGAN_BRADLEY,
    "raman": swe.SIDM_RAMAN,
    "krishnamurti": swe.SIDM_KRISHNAMURTI,
    "yukteshwar": swe.SIDM_YUKTESHWAR,
    "true_chitrapaksha": swe.SIDM_TRUE_CITRA,
    "true_revati": swe.SIDM_TRUE_REVATI,
    "galactic_center_0sag": swe.SIDM_GALCENT_0SAG,
    "deluce": swe.SIDM_DELUCE,
    "djwhal_khul": swe.SIDM_DJWHAL_KHUL,
}
