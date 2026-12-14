"""INTERPRETAZIONE DEL CONFRONTO — modulo separato dal calcolo.

Riceve il risultato di `compare.compare` (che non modifica mai) e restituisce solo testi.
Per ogni aspetto: significato generale, per i pianeti coinvolti, per i segni, per le case
(quando disponibili) e, in sinastria, la dinamica relazionale. Le descrizioni sono tendenze
dell'astrologia tradizionale, non giudizi sulla relazione né previsioni.
"""
from __future__ import annotations

from .constants import SIGNS
from .interpret import PLANET, HOUSE, SIGN_STYLE, ASPECT_TONE
from .aspect_texts import aspect_reading
from .placements import placements as _placements, cross_house_text

DISCLAIMER = ("Interpretazioni basate su regole tradizionali: descrivono tendenze e temi, non giudizi assoluti "
              "sulla relazione né previsioni. I numeri (posizioni, orbi, case) sono calcolati separatamente "
              "con Swiss Ephemeris e non dipendono da questi testi.")

THEME = {**{k: v[0] for k, v in PLANET.items()},
         "dc": "relazioni, partner e confronto con l'altro", "ic": "radici, famiglia e fondamenta emotive"}

GENERAL = {
    "conjunction": "I due punti sono quasi nello stesso grado: le loro energie si fondono e si amplificano. "
                   "È l'aspetto più evidente, nel bene e nel male dipende da cosa si fonde.",
    "opposition": "I due punti si trovano ai lati opposti dello zodiaco: si fronteggiano e si specchiano. "
                  "Suggerisce polarità da bilanciare, spesso con una forte consapevolezza dell'altro.",
    "trine": "Angolo di 120° nello stesso elemento: le energie scorrono con naturalezza e collaborano senza sforzo.",
    "square": "Angolo di 90° tra segni in disaccordo: crea attrito e tensione che stimolano l'azione e la crescita.",
    "sextile": "Angolo di 60° tra segni compatibili: offre opportunità che richiedono però di essere colte.",
    "quincunx": "Angolo di 150° tra segni senza affinità: le due parti faticano a comprendersi e chiedono continui aggiustamenti.",
    "semisquare": "Angolo di 45°: piccola frizione, irritazione di fondo che spinge a muoversi.",
    "sesquisquare": "Angolo di 135°: irrequietezza e tensione che chiedono correzioni.",
    "semisextile": "Angolo di 30° tra segni adiacenti: un legame sottile, non sempre evidente, di vicinanza senza affinità.",
    "quintile": "Angolo di 72°: associato a talento creativo e a un modo personale di combinare le due energie.",
    "biquintile": "Angolo di 144°: variante del quintile, legata a creatività e abilità espressiva.",
}

NATURE_SYN = {
    "armonico": "Aspetto armonico: tende a favorire un'intesa fluida in questa area, che però può restare sullo sfondo "
                "se non viene coltivata.",
    "dinamico": "Aspetto dinamico: porta stimolo e frizione; può risultare vivace e motivante oppure impegnativo, "
                "a seconda di come viene vissuto da entrambi.",
    "neutro": "Aspetto neutro: la sua qualità dipende dai pianeti coinvolti e dal resto del quadro.",
}
NATURE_TR = {
    "armonico": "Contatto armonico: il momento tende a sostenere questo tema senza forzature.",
    "dinamico": "Contatto dinamico: il momento sollecita questo tema e chiede di muoversi.",
    "neutro": "Contatto neutro: l'effetto dipende dai pianeti coinvolti.",
}

PAIR_NOTES = {
    frozenset(["sun", "moon"]): "Sole–Luna: collegamento classico di affinità; l'identità di uno incontra i bisogni emotivi dell'altro.",
    frozenset(["sun"]): "Sole–Sole: confronto tra due identità e due volontà.",
    frozenset(["moon"]): "Luna–Luna: sintonia (o meno) nelle abitudini emotive e nel bisogno di sicurezza.",
    frozenset(["venus", "mars"]): "Venere–Marte: attrazione e polarità tra ricevere e agire; spesso indicato come aspetto di intesa fisica.",
    frozenset(["venus"]): "Venere–Venere: gusti, valori e modo di dare e ricevere affetto.",
    frozenset(["mars"]): "Marte–Marte: come si agisce insieme; energia, competizione e collaborazione.",
    frozenset(["sun", "venus"]): "Sole–Venere: apprezzamento reciproco e simpatia.",
    frozenset(["moon", "venus"]): "Luna–Venere: tenerezza e comfort emotivo.",
    frozenset(["sun", "mars"]): "Sole–Marte: stimolo, vivacità e possibile competizione.",
    frozenset(["moon", "mars"]): "Luna–Marte: reazioni emotive rapide; passione ma anche irritabilità.",
    frozenset(["mercury"]): "Mercurio–Mercurio: facilità o difficoltà di comprensione e di dialogo.",
    frozenset(["sun", "saturn"]): "Sole–Saturno: senso di serietà e responsabilità; può dare stabilità o sentirsi come un freno.",
    frozenset(["moon", "saturn"]): "Luna–Saturno: bisogno di solidità e rischio di freddezza emotiva; può diventare un legame duraturo.",
    frozenset(["venus", "saturn"]): "Venere–Saturno: affetto che si misura con impegno, limiti e tempo.",
    frozenset(["sun", "jupiter"]): "Sole–Giove: generosità, incoraggiamento e senso di espansione.",
    frozenset(["asc", "sun"]): "Ascendente–Sole: l'identità di uno è molto visibile all'altro; spesso dà immediato riconoscimento.",
    frozenset(["asc", "moon"]): "Ascendente–Luna: familiarità emotiva immediata.",
    frozenset(["asc", "venus"]): "Ascendente–Venere: simpatia e attrazione al primo impatto.",
    frozenset(["dc", "sun"]): "Discendente–Sole: l'altro incarna ciò che si cerca in un partner.",
    frozenset(["mc", "sun"]): "Medio Cielo–Sole: incoraggiamento negli obiettivi e nell'immagine pubblica.",
    frozenset(["true_node", "sun"]): "Nodo–Sole: senso di incontro significativo, di direzione condivisa.",
    frozenset(["true_south_node", "sun"]): "Nodo Sud–Sole: sensazione di già noto, di legame col passato.",
    frozenset(["pluto", "sun"]): "Plutone–Sole: intensità e trasformazione; può essere coinvolgente o logorante.",
    frozenset(["pluto", "moon"]): "Plutone–Luna: legame emotivo profondo e intenso.",
    frozenset(["uranus", "venus"]): "Urano–Venere: attrazione improvvisa e bisogno di libertà.",
}


def _pair_note(a_key: str, b_key: str) -> str | None:
    for k in (frozenset([a_key, b_key]), frozenset([a_key]) if a_key == b_key else None):
        if k and k in PAIR_NOTES:
            return PAIR_NOTES[k]
    return None


def _style(sign_name: str) -> str:
    return SIGN_STYLE[SIGNS.index(sign_name)]


def interpret_aspect(a: dict, cfgs: dict[str, dict], mode: str) -> dict:
    la, lb = cfgs[a["a_set"]]["label"], cfgs[a["b_set"]]["label"]
    sa, sb = a["a_set"], a["b_set"]
    ta, tb = THEME.get(a["a"], ""), THEME.get(a["b"], "")
    na, nb = f"{a['a_name']} di {la} ({sa})", f"{a['b_name']} di {lb} ({sb})"
    if mode == "synastry":
        lead = f"Nella relazione tra {la} e {lb}: {na} è in {a['aspect_name'].lower()} con {nb}."
    elif mode == "transit":
        mc_ = next(c for c in cfgs.values() if c["kind"] == "moment")
        moving = mc_["id"]
        when = {"return": f"Nella rivoluzione «{mc_['label']}»", "progressed": f"Nella progressione «{mc_['label']}»"}.get(mc_.get("tag"), "Nel momento considerato")
        who = na if sa == moving else nb
        other = nb if sa == moving else na
        lead = f"{when}, {who} è in {a['aspect_name'].lower()} con {other}."
    else:
        lead = f"{na} è in {a['aspect_name'].lower()} con {nb}."
    out = {
        "lead": lead,
        "general": GENERAL[a["aspect"]],
        "planets": f"{a['a_name']} riguarda {ta}; {a['b_name']} riguarda {tb}. Insieme, queste aree "
                   f"{ASPECT_TONE[a['aspect']]}.",
        "signs": f"{a['a_name']} in {a['a_sign_name']} agisce {_style(a['a_sign_name'])}; "
                 f"{a['b_name']} in {a['b_sign_name']} agisce {_style(a['b_sign_name'])}.",
        "houses": None,
        "pair_note": _pair_note(a["a"], a["b"]),
        "dynamics": (NATURE_SYN if mode in ("synastry", "multi") else NATURE_TR)[a["nature"]],
        "precision": ("esatto" if a["orb"] < 1 / 60 else f"orbo {a['orb']:.2f}° su {a['orb_allowed']:.2f}° ammessi"),
    }
    hs = []
    if a["a_house_in_other"]:
        hs.append(f"{a['a_name']} di {la} cade nella casa {a['a_house_in_other']} di {lb}: "
                  f"{HOUSE[a['a_house_in_other'] - 1]}.")
    if a["b_house_in_other"]:
        hs.append(f"{a['b_name']} di {lb} cade nella casa {a['b_house_in_other']} di {la}: "
                  f"{HOUSE[a['b_house_in_other'] - 1]}.")
    out["houses"] = " ".join(hs) or None
    out.update(aspect_reading(a["a"], a["b"], a["aspect"], a["orb"], a["orb_allowed"], a.get("applying"),
                              bool(a.get("a_retro")), bool(a.get("b_retro")),
                              {a["a"]: a["a_name"], a["b"]: a["b_name"]}, "natal" if mode == "multi" and False else mode))
    return out


def interpret_overlay(ov: dict | None, cfgs: dict[str, dict]) -> list[str]:
    if not ov:
        return []
    fx, fy = cfgs[ov["from"]]["label"], cfgs[ov["into"]]["label"]
    return [f"{p['name']} di {fx} cade nella casa {p['house']} di {fy} ({HOUSE[p['house'] - 1]})."
            for p in ov["planets"] + ov["angles"]]


def build(result: dict) -> dict:
    """Interpretazione completa. Non modifica `result`."""
    mode = result["mode"]
    cfgs = {c["id"]: c for c in result["configs"]}
    aspects = {a["id"]: interpret_aspect(a, cfgs, mode) for a in result["aspects"]}
    overlays = {}
    for p in result["pairs"]:
        overlays[f"{p['a']}-{p['b']}:a_in_b"] = interpret_overlay(p["overlay_a_in_b"], cfgs)
        overlays[f"{p['a']}-{p['b']}:b_in_a"] = interpret_overlay(p["overlay_b_in_a"], cfgs)
    summary = []
    allasp = result["aspects"]
    if allasp:
        nat = {k: sum(1 for a in allasp if a["nature"] == k) for k in ("armonico", "dinamico", "neutro")}
        summary.append(f"Trovati {len(allasp)} aspetti: {nat['armonico']} armonici, {nat['dinamico']} dinamici, "
                       f"{nat['neutro']} neutri. Il conteggio non misura la qualità di un legame: conta cosa "
                       f"coinvolgono gli aspetti.")
        for a in [x for x in allasp if x["major"]][:5]:
            summary.append(f"Tra i più precisi: {a['a_name']} ({a['a_set']}) {a['glyph']} {a['b_name']} ({a['b_set']}), "
                           f"orbo {a['orb']:.2f}°.")
    # lettura individuale di ogni corpo di ogni configurazione (segno, casa, dignità, reggente…)
    plac = {cid: _placements(c) for cid, c in cfgs.items()}
    cross: dict[str, list] = {}                      # corpo → in quali case degli altri temi cade, con il testo
    for pr in result["pairs"]:
        for o in (pr["overlay_a_in_b"], pr["overlay_b_in_a"]):
            if not o:
                continue
            owner, into = cfgs[o["from"]], cfgs[o["into"]]
            for r in o["planets"] + o["angles"]:
                cross.setdefault(r["ref"], []).append({
                    "into": into["id"], "into_label": into["label"], "house": r["house"], "system": o["system_name"],
                    "text": cross_house_text(r["key"], r["name"], r["house"], owner["label"], into["label"], owner["kind"], mode)})
    return {"aspects": aspects, "overlays": overlays, "placements": plac, "cross_houses": cross, "summary": summary, "disclaimer": DISCLAIMER}


NATURE_NATAL = {
    "armonico": "Aspetto armonico: questa area tende a funzionare con naturalezza, ma può restare un talento non coltivato.",
    "dinamico": "Aspetto dinamico: porta tensione e stimolo; è spesso una fonte di energia e di crescita se viene riconosciuto.",
    "neutro": "Aspetto neutro: la qualità dipende dai punti coinvolti e dal resto del tema.",
}


def natal_details(chart: dict) -> dict:
    """Spiegazione di ogni aspetto di un tema (o di una carta composita/progressa): chiave «a|b|aspetto».
    Solo testi: i valori numerici sono quelli già calcolati nella carta."""
    pts = {p["key"]: p for p in chart["points"] + chart["angles"]}
    out = {}
    for a in chart["aspects"]:
        pa, pb = pts[a["a"]], pts[a["b"]]
        d = {
            "lead": f"{pa['name']} in {pa['sign_name']} è in {a['aspect_name'].lower()} con {pb['name']} in {pb['sign_name']}.",
            "general": GENERAL[a["aspect"]],
            "planets": f"{pa['name']} riguarda {THEME.get(a['a'], '')}; {pb['name']} riguarda {THEME.get(a['b'], '')}. "
                       f"Insieme, queste aree {ASPECT_TONE[a['aspect']]}.",
            "signs": f"{pa['name']} in {pa['sign_name']} agisce {_style(pa['sign_name'])}; "
                     f"{pb['name']} in {pb['sign_name']} agisce {_style(pb['sign_name'])}.",
            "pair_note": _pair_note(a["a"], a["b"]),
            "dynamics": NATURE_NATAL[a["nature"]],
            "precision": "esatto" if a["orb"] < 1 / 60 else f"orbo {a['orb']:.2f}° su {a['orb_allowed']:.2f}° ammessi",
            "houses": " ".join(f"{p['name']} cade nella casa {p['house']}: {HOUSE[p['house'] - 1]}."
                               for p in (pa, pb) if p.get("house") and p["key"] not in ("asc", "mc", "dc", "ic")) or None,
        }
        d.update(aspect_reading(a["a"], a["b"], a["aspect"], a["orb"], a["orb_allowed"], a.get("applying"),
                                bool(pa.get("retrograde")), bool(pb.get("retrograde")),
                                {a["a"]: pa["name"], a["b"]: pb["name"]}, "natal"))
        out[f"{a['a']}|{a['b']}|{a['aspect']}"] = d
    return out
