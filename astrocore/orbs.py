"""Configurazione degli orbi: per aspetto, per corpo e per coppia di pianeti.

Regola di risoluzione dell'orbo per (corpo A, corpo B, aspetto):
  1. override di coppia (indipendente dall'ordine): pair_overrides["sun|moon"]["conjunction"]
  2. override di coppia valido per tutti gli aspetti:  pair_overrides["sun|moon"]["*"]
  3. orbo base dell'aspetto × max(fattore A, fattore B)
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .constants import ASPECTS, DEFAULT_ASPECTS


def pair_key(a: str, b: str) -> str:
    return "|".join(sorted((a, b)))


@dataclass
class OrbConfig:
    aspect_orbs: dict[str, float]
    body_factors: dict[str, float] = field(default_factory=dict)
    pair_overrides: dict[str, dict[str, float]] = field(default_factory=dict)
    enabled_aspects: list[str] = field(default_factory=lambda: list(DEFAULT_ASPECTS))

    def __post_init__(self):
        # le chiavi di coppia sono indipendenti dall'ordine: normalizzazione sempre applicata
        self.pair_overrides = {pair_key(*k.split("|")): v for k, v in self.pair_overrides.items()}

    def orb(self, a: str, b: str, aspect: str) -> float:
        po = self.pair_overrides.get(pair_key(a, b))
        if po:
            if aspect in po:
                return float(po[aspect])
            if "*" in po:
                return float(po["*"])
        base = self.aspect_orbs.get(aspect, 0.0)
        fa = self.body_factors.get(a, 1.0)
        fb = self.body_factors.get(b, 1.0)
        return base * max(fa, fb)

    @classmethod
    def natal_default(cls):
        return cls({k: a.default_orb_natal for k, a in ASPECTS.items()},
                   {"sun": 1.25, "moon": 1.25, "asc": 1.0, "mc": 1.0,
                    "true_node": 0.6, "mean_node": 0.6, "true_south_node": 0.6, "mean_south_node": 0.6, "chiron": 0.6, "mean_lilith": 0.5,
                    "ceres": 0.5, "pallas": 0.5, "juno": 0.5, "vesta": 0.5})

    @classmethod
    def transit_default(cls):
        return cls({k: a.default_orb_transit for k, a in ASPECTS.items()},
                   {"moon": 1.0})

    @classmethod
    def from_dict(cls, d: dict | None, kind: str = "natal"):
        base = cls.natal_default() if kind == "natal" else cls.transit_default()
        if not d:
            return base
        return cls({**base.aspect_orbs, **d.get("aspect_orbs", {})},
                   {**base.body_factors, **d.get("body_factors", {})},
                   {pair_key(*k.split("|")): v for k, v in d.get("pair_overrides", {}).items()},
                   d.get("enabled_aspects", base.enabled_aspects))

    def as_dict(self):
        return {"aspect_orbs": self.aspect_orbs, "body_factors": self.body_factors,
                "pair_overrides": self.pair_overrides, "enabled_aspects": self.enabled_aspects}
