"""SISTEMA DI INTERPRETAZIONE — trasforma eventi già calcolati in testo.

Non calcola né modifica posizioni: riceve dizionari prodotti da chart/search/horoscope e
restituisce testi. Le regole sono tradizionali (significati di pianeti, case, segni, aspetti)
e sono raccolte qui per poter essere sostituite o tradotte senza toccare i calcoli.
"""
from __future__ import annotations

from .constants import SIGNS, ASPECTS
from .placements import placements as _placements

PLANET = {
    "sun": ("identità, vitalità e volontà", "affermarti"),
    "moon": ("emozioni, bisogni e umore", "sentire"),
    "mercury": ("pensiero, comunicazione e spostamenti", "comunicare"),
    "venus": ("affetti, piacere, denaro ed estetica", "amare e apprezzare"),
    "mars": ("energia, iniziativa e conflitti", "agire"),
    "jupiter": ("crescita, fiducia e opportunità", "espanderti"),
    "saturn": ("responsabilità, limiti e struttura", "consolidare"),
    "uranus": ("cambiamenti improvvisi, libertà e innovazione", "rinnovarti"),
    "neptune": ("intuizione, ideali e confusione", "immaginare"),
    "pluto": ("trasformazioni profonde e potere", "trasformarti"),
    "true_node": ("direzione evolutiva e incontri", "orientarti"),
    "mean_node": ("direzione evolutiva e incontri", "orientarti"),
    "true_south_node": ("talenti acquisiti, abitudini e passato", "lasciare andare ciò che è familiare"),
    "mean_south_node": ("talenti acquisiti, abitudini e passato", "lasciare andare ciò che è familiare"),
    "chiron": ("ferite e capacità di guarigione", "guarire"),
    "mean_lilith": ("istinto e parti rifiutate", "riconoscere ciò che reprimi"),
    "ceres": ("cura e nutrimento", "prenderti cura"),
    "pallas": ("strategia e intelligenza creativa", "pianificare"),
    "juno": ("impegni e partnership", "impegnarti"),
    "vesta": ("dedizione e focalizzazione", "concentrarti"),
    "asc": ("modo di presentarti e corpo", "mostrarti"),
    "mc": ("carriera, obiettivi e immagine pubblica", "realizzarti"),
}

HOUSE = ["la persona e l'aspetto", "il denaro e le risorse", "la comunicazione e i fratelli",
         "la casa e la famiglia", "la creatività, l'amore e il divertimento",
         "il lavoro quotidiano e la salute", "il partner e i contratti",
         "le crisi, i beni condivisi e la sessualità", "i viaggi, gli studi e le convinzioni",
         "la carriera e la reputazione", "gli amici e i progetti", "l'interiorità e il ritiro"]

SIGN_STYLE = ["con slancio e impulsività", "con concretezza e lentezza", "con curiosità e leggerezza",
              "con sensibilità e protezione", "con generosità e orgoglio", "con precisione e senso critico",
              "con diplomazia e ricerca di equilibrio", "con intensità e profondità",
              "con ottimismo e desiderio di libertà", "con disciplina e ambizione",
              "con originalità e distacco", "con empatia e fantasia"]

ASPECT_TONE = {
    "conjunction": "si fondono e si intensificano a vicenda",
    "opposition": "si fronteggiano e chiedono un equilibrio",
    "square": "entrano in attrito, e la tensione spinge ad agire",
    "trine": "collaborano con facilità e naturalezza",
    "sextile": "si sostengono: c'è un'opportunità da cogliere",
    "quincunx": "faticano a capirsi e richiedono aggiustamenti",
    "semisquare": "producono piccole frizioni",
    "sesquisquare": "generano irrequietezza e richiedono correzioni",
    "semisextile": "si influenzano in modo sottile, senza trovare subito un punto d'incontro",
    "quintile": "danno luogo a un talento particolare, creativo e fuori dagli schemi",
    "biquintile": "danno luogo a un'attitudine creativa che si esprime con tecnica e originalità",
}
SOLAR_TONE = {
    "conjunction": "è al centro della scena per te",
    "opposition": "ti mette di fronte agli altri e chiede equilibrio",
    "square": "porta sfide che spingono ad agire",
    "trine": "ti favorisce con fluidità",
    "sextile": "ti offre opportunità da cogliere",
    "quincunx": "chiede aggiustamenti",
}

# Peso per ordinare gli eventi per importanza (pianeti lenti = effetti più marcati)
WEIGHT = {"pluto": 10, "neptune": 9, "uranus": 9, "saturn": 8, "jupiter": 7, "chiron": 5,
          "true_node": 5, "mean_node": 5, "true_south_node": 4, "mean_south_node": 4, "mars": 4, "sun": 4, "venus": 3, "mercury": 3,
          "moon": 1, "mean_lilith": 2, "ceres": 2, "pallas": 2, "juno": 2, "vesta": 2}

SOLAR_RELATION = {0: ("conjunction", "nel tuo segno"), 2: ("sextile", "in sestile al tuo segno"),
                  10: ("sextile", "in sestile al tuo segno"), 3: ("square", "in quadratura al tuo segno"),
                  9: ("square", "in quadratura al tuo segno"), 4: ("trine", "in trigono al tuo segno"),
                  8: ("trine", "in trigono al tuo segno"), 6: ("opposition", "opposto al tuo segno"),
                  5: ("quincunx", "in quinconce al tuo segno"), 7: ("quincunx", "in quinconce al tuo segno")}


def planet_in_sign(p: dict) -> str:
    th, verb = PLANET.get(p["key"], ("", ""))
    txt = f"{p['name']} in {p['sign_name']}: il bisogno di {verb} si esprime {SIGN_STYLE[p['sign']]}."
    if p.get("house"):
        txt += f" In casa {p['house']} riguarda soprattutto {HOUSE[p['house'] - 1]}."
    if p.get("retrograde") and "node" not in p["key"]:
        txt += " Il moto retrogrado indica un'espressione più interiore e riflessiva."
    return txt


def natal_aspect(a: dict, names: dict) -> str:
    ta = PLANET.get(a["a"], ("",))[0]; tb = PLANET.get(a["b"], ("",))[0]
    return (f"{names.get(a['a'], a['a'])} {a['aspect_name'].lower()} {names.get(a['b'], a['b'])}: "
            f"{ta} da una parte, {tb} dall'altra {ASPECT_TONE[a['aspect']]}.")


def natal_summary(chart: dict) -> dict:
    pts = {p["key"]: p for p in chart["points"] + chart["angles"]}
    names = {k: v["name"] for k, v in pts.items()}
    out = {"core": [], "planets": [], "aspects": [], "balance": ""}
    for k in ("sun", "moon", "asc"):
        if k in pts:
            p = pts[k]
            lab = {"sun": "Sole", "moon": "Luna", "asc": "Ascendente"}[k]
            out["core"].append(f"{lab} in {p['sign_name']}: {SIGN_STYLE[p['sign']]}.")
    out["planets"] = [planet_in_sign(p) for p in chart["points"]]
    out["placements"] = _placements(chart)          # lettura individuale di ogni corpo (segno, casa, dignità, reggente…)
    out["aspects"] = [natal_aspect(a, names) for a in chart["aspects"][:15]]
    ew = chart["distribution"]["elements_weighted"]; mw = chart["distribution"]["modalities_weighted"]
    de = max(ew, key=ew.get); le = min(ew, key=ew.get); dm = max(mw, key=mw.get)
    out["balance"] = (f"Elemento dominante: {de}; elemento più debole: {le}. "
                      f"Modalità prevalente: {dm}.")
    return out


def transit_text(t: dict, natal_house: int | None = None) -> str:
    ta = PLANET.get(t["a"], ("", ""))
    tb = PLANET.get(t["b"], ("", ""))
    s = (f"{t['a_label']} in {t['aspect_name'].lower()} a {t['b_label']} natale: "
         f"il transito {ASPECT_TONE[t['aspect']]} {tb[0]} attraverso {ta[0]}.")
    if natal_house:
        s += f" Coinvolge {HOUSE[natal_house - 1]}."
    if t.get("passes", 1) > 1:
        s += f" Per la retrogradazione l'aspetto si perfeziona {t['passes']} volte."
    return s


def sky_event_text(e: dict, sign: int | None = None) -> str:
    """Testo per un evento del cielo (ingresso, stazione, lunazione, aspetto tra transiti)."""
    if e["type"] == "ingress":
        s = f"{e['body_name']} entra in {e['sign_name']}"
        th = PLANET.get(e["body"], ("",))[0]
        s += f": i temi di {th} si colorano {SIGN_STYLE[e['sign']]}."
        if sign is not None:
            h = (e["sign"] - sign) % 12
            s += f" Per te transita nella {h + 1}ª casa solare: {HOUSE[h]}."
        return s
    if e["type"] == "station":
        th = PLANET.get(e["body"], ("",))[0]
        if e["station"] == "retrograde":
            return f"{e['label']} in {e['sign']}: tempo di rivedere {th}."
        return f"{e['label']} in {e['sign']}: i temi di {th} riprendono a procedere."
    if e["type"] == "lunation":
        s = f"{e['label']}."
        if sign is not None:
            h = (e["sign"] - sign) % 12
            s += (" Semina nuove intenzioni" if "nuova" in e["phase"] else
                  " Si raccolgono i frutti" if "piena" in e["phase"] else " Momento di verifica")
            s += f" nell'ambito della {h + 1}ª casa solare: {HOUSE[h]}."
        return s
    if e["type"] == "aspect":
        ta = PLANET.get(e["a"], ("",))[0]; tb = PLANET.get(e["b"], ("",))[0]
        state = " (esatto)" if e.get("exact_in_period", True) else ""
        return (f"{e['a_label']} {e['aspect_name'].lower()} {e['b_label']}{state}: "
                f"{ta} da una parte, {tb} dall'altra {ASPECT_TONE[e['aspect']]}.")
    return e.get("label", "")


def solar_position_text(p: dict, sign: int) -> str | None:
    rel = (p["sign"] - sign) % 12
    h = rel
    th = PLANET.get(p["key"], ("",))[0]
    s = f"{p['name']} in {p['sign_name']} ({h + 1}ª casa solare)"
    if rel in SOLAR_RELATION:
        asp, desc = SOLAR_RELATION[rel]
        s += f", {desc}: {th} — {SOLAR_TONE[asp]}"
    else:
        s += f": {th}"
    s += f". Riguarda {HOUSE[h]}."
    return s


def score_event(e: dict) -> float:
    if e["type"] == "transit":
        w = WEIGHT.get(e["a"], 1) + (2 if e["b"] in ("sun", "moon", "asc", "mc") else 0)
        return w
    if e["type"] in ("ingress", "station"):
        return WEIGHT.get(e["body"], 1)
    if e["type"] == "aspect":
        return (WEIGHT.get(e["a"], 1) + WEIGHT.get(e["b"], 1)) / 2
    if e["type"] == "lunation":
        return 4
    return 1
