"""Score d'opportunité sur 100, avec pondération propre à chaque catégorie.

Le score est une aide à la décision : il ne garantit ni une revente ni un bénéfice.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..analyzers.base import Analysis
from ..analyzers.text_utils import CONDITION_SCORE
from ..app_settings import CategoryConfig

LABELS = [(90, "Opportunité exceptionnelle"), (75, "Très bonne opportunité"),
          (60, "Opportunité intéressante"), (40, "Annonce moyenne"), (0, "Peu intéressante")]


def label_for(score: int) -> str:
    return next(lbl for threshold, lbl in LABELS if score >= threshold)


@dataclass
class ScoreResult:
    score: int
    label: str
    components: dict = field(default_factory=dict)
    adjustments: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"score": self.score, "label": self.label, "components": self.components,
                "adjustments": self.adjustments}


def price_component(price: float, gap_pct: float | None, max_price: float | None) -> float:
    """1.0 = très en dessous du marché. Sans comparable, on se sert du budget configuré."""
    if gap_pct is not None:
        # prix du marché -> 0.30 ; -25 % -> 0.65 ; -50 % ou mieux -> 1.0 ; +21 % ou plus -> 0.0
        return max(0.0, min(1.0, 0.3 - gap_pct / 100 * 1.4))
    if max_price:
        # au budget max -> 0.30 ; moitié du budget -> 0.70
        return max(0.0, min(1.0, 1.1 - price / max_price * 0.8))
    return 0.3


# Plafonds : le niveau atteignable dépend d'abord du prix (une annonce au prix du marché ne peut
# pas être une « opportunité », même en parfait état).
PRICE_CAPS = [(0.45, 59), (0.60, 74), (0.85, 89)]


def price_cap(price_comp: float) -> int:
    for threshold, cap in PRICE_CAPS:
        if price_comp < threshold:
            return cap
    return 100


def score_listing(*, price: float, a: Analysis, cfg: CategoryConfig, gap_pct: float | None,
                  comparable_count: int, comparable_source: str, photo_quality: float,
                  risk_level: str, price_dropped: bool = False) -> ScoreResult:
    max_price = cfg.max_price_for(a.product_type, a.model_key)
    comps = {
        "price": price_component(price, gap_pct, max_price),
        "condition": CONDITION_SCORE.get(a.condition, 0.55),
        "demand": a.demand,
        "rarity": a.rarity,
        "photos": photo_quality,
        "reliability": _reliability(a, comparable_count, comparable_source),
        "color": _color(a, cfg),
    }
    w = cfg.weights.model_dump()
    total_w = sum(w.values()) or 1.0
    base = sum(comps[k] * w.get(k, 0) for k in comps) / total_w * 100

    adjustments: list[dict] = []

    def adj(v: float, reason: str):
        adjustments.append({"points": round(v), "reason": reason})

    if a.defects:
        adj(-min(20, 7 * len(a.defects)), "Défauts mentionnés : " + ", ".join(a.defects))
    # Bonus ensemble UNIQUEMENT si le prix reste intéressant
    if a.is_set and cfg.set_bonus and comps["price"] >= 0.6:
        adj(cfg.set_bonus, "Ensemble complet à prix intéressant")
    if a.has_box is True and a.category == "nike_running":
        adj(3, "Boîte d'origine")
    if price_dropped:
        adj(4, "Baisse de prix récente")
    if max_price and price > max_price:
        adj(-8, f"Au-dessus du budget configuré ({max_price:.0f} €)")
    if risk_level == "high":
        adj(-20, "Risque élevé : vérification indispensable")
    elif risk_level == "verify":
        adj(-6, "Vérification recommandée")
    if a.confidence < 0.7:
        adj(-5, "Reconnaissance du produit incertaine")

    raw = base + sum(x["points"] for x in adjustments)
    cap = price_cap(comps["price"])
    if raw > cap and cap < 100:
        adjustments.append({"points": round(cap - raw), "reason": f"Plafond lié au prix (max {cap})"})
        raw = cap
    score = int(round(max(0, min(100, raw))))
    return ScoreResult(score, label_for(score), {k: round(v, 3) for k, v in comps.items()}, adjustments)


def _reliability(a: Analysis, n: int, source: str) -> float:
    r = 0.35 * a.confidence
    r += 0.15 if a.size else 0
    r += 0.15 if a.condition else 0
    r += 0.1 if a.colors else 0
    if "affichés" in source:
        r += min(0.25, 0.05 * n)
    elif "référence" in source:
        r += 0.08
    return min(1.0, r)


def _color(a: Analysis, cfg: CategoryConfig) -> float:
    if not cfg.preferred_colors:
        return 0.5
    if not a.colors:
        return 0.4
    return 1.0 if any(c in cfg.preferred_colors for c in a.colors) else 0.2
