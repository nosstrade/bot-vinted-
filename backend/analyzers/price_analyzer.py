"""Comparaison des prix avec des annonces réellement comparables.

IMPORTANT : les prix comparés sont des PRIX AFFICHÉS d'annonces (collectées par le bot),
pas des prix de ventes réalisées — Vinted ne fournit pas les prix de vente.
Si trop peu d'annonces comparables existent, on se rabat sur un prix de référence
configurable (estimation), ce qui est indiqué dans `source`.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Listing, ReferencePrice, utcnow
from .text_utils import CONDITIONS

# Ajustement du prix de référence selon l'état (référence = « très bon état »)
CONDITION_FACTOR = {"new_with_tags": 1.3, "new_without_tags": 1.2, "very_good": 1.0, "good": 0.85,
                    "satisfactory": 0.6, "": 0.95}

SOURCE_LISTED = "annonces similaires (prix affichés)"
SOURCE_LISTED_RELAXED = "annonces similaires élargies (prix affichés)"
SOURCE_REFERENCE = "prix de référence configuré (estimation)"
SOURCE_NONE = "aucune donnée comparable"


@dataclass
class PriceComparison:
    mean: float | None
    median: float | None
    count: int
    source: str
    gap_eur: float | None
    gap_pct: float | None   # négatif = moins cher que les comparables
    sold_prices_available: bool = False

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def _condition_neighbors(cond: str) -> list[str]:
    if cond not in CONDITIONS:
        return list(CONDITIONS) + [""]
    i = CONDITIONS.index(cond)
    return CONDITIONS[max(0, i - 1): i + 2]


def _trim_outliers(prices: list[float]) -> list[float]:
    if len(prices) < 5:
        return prices
    q = statistics.quantiles(prices, n=4)
    iqr = q[2] - q[0]
    lo, hi = q[0] - 1.5 * iqr, q[2] + 1.5 * iqr
    return [p for p in prices if lo <= p <= hi] or prices


def _stats(price: float, prices: list[float], source: str) -> PriceComparison:
    prices = _trim_outliers(prices)
    mean = round(statistics.fmean(prices), 2)
    median = round(statistics.median(prices), 2)
    gap = round(price - median, 2)
    pct = round((price - median) / median * 100, 1) if median else None
    return PriceComparison(mean, median, len(prices), source, gap, pct)


def compare(session: Session, *, price: float, category: str, model_key: str, generation: str,
            product_type: str, condition: str, size: str = "", exclude_id: int | None = None,
            min_comparables: int = 3, window_days: int = 90) -> PriceComparison:
    since = utcnow() - timedelta(days=window_days)
    base = select(Listing.price).where(
        Listing.category == category, Listing.model_key == model_key,
        Listing.product_type == product_type, Listing.first_seen >= since, Listing.price > 0)
    if exclude_id:
        base = base.where(Listing.id != exclude_id)
    # Les générations différentes ne sont jamais mélangées quand elles sont connues.
    if generation:
        base = base.where(Listing.generation == generation)

    strict = base.where(Listing.condition.in_(_condition_neighbors(condition)))
    prices = [p for (p,) in session.execute(strict.limit(500))]
    if len(prices) >= min_comparables:
        return _stats(price, prices, SOURCE_LISTED)

    # Élargi : même modèle/génération/type, tout état -> prix ajustés à l'état de l'annonce
    rows = session.execute(base.add_columns(Listing.condition).limit(500)).all()
    if len(rows) >= min_comparables:
        f_target = CONDITION_FACTOR.get(condition, 0.95)
        adj = [p * f_target / CONDITION_FACTOR.get(c, 0.95) for p, c in rows]
        return _stats(price, adj, SOURCE_LISTED_RELAXED)

    ref = reference_price(session, category, model_key, product_type)
    if ref:
        median = round(ref * CONDITION_FACTOR.get(condition, 0.95), 2)
        gap = round(price - median, 2)
        return PriceComparison(median, median, 0, SOURCE_REFERENCE, gap,
                               round(gap / median * 100, 1) if median else None)
    return PriceComparison(None, None, 0, SOURCE_NONE, None, None)


def reference_price(session: Session, category: str, model_key: str, product_type: str) -> float | None:
    rows = session.execute(select(ReferencePrice).where(ReferencePrice.category == category)).scalars().all()
    by = {(r.model_key, r.product_type): r.price for r in rows}
    for k in ((model_key, product_type), (model_key, ""), ("", product_type), ("", "")):
        if k in by:
            return by[k]
    return None


# Valeurs de DÉPART indicatives (prix affichés typiques en « très bon état » d'occasion).
# Ce sont des estimations à ajuster depuis le dashboard ; elles ne sont utilisées que tant que
# la base ne contient pas assez d'annonces comparables.
DEFAULT_REFERENCES: list[tuple[str, str, str, float]] = [
    ("nike_running", "vomero_5", "chaussures", 75), ("nike_running", "vomero_17", "chaussures", 60),
    ("nike_running", "vomero_18", "chaussures", 75), ("nike_running", "vomero_plus", "chaussures", 85),
    ("nike_running", "vomero", "chaussures", 50), ("nike_running", "alphafly", "chaussures", 120),
    ("nike_running", "vaporfly", "chaussures", 100), ("nike_running", "streakfly", "chaussures", 70),
    ("nike_running", "pegasus_turbo", "chaussures", 70), ("nike_running", "pegasus", "chaussures", 45),
    ("nike_running", "pegasus_premium", "chaussures", 90), ("nike_running", "pegasus_2005", "chaussures", 70),
    ("nike_running", "zoom_fly", "chaussures", 55), ("nike_running", "invincible", "chaussures", 65),
    ("nike_running", "infinity", "chaussures", 40), ("nike_running", "structure", "chaussures", 45),
    ("nike_running", "free_run", "chaussures", 35), ("nike_running", "p6000", "chaussures", 60),
    ("nike_running", "initiator", "chaussures", 55), ("nike_running", "v2k_run", "chaussures", 60),
    ("nike_running", "", "chaussures", 40),
    ("nike_tech", "", "veste", 55), ("nike_tech", "", "pantalon", 42), ("nike_tech", "", "hoodie", 50),
    ("nike_tech", "", "sweat", 40), ("nike_tech", "", "short", 28), ("nike_tech", "", "ensemble", 95),
    ("nike_tech", "", "lot", 110), ("nike_tech", "", "", 45),
    ("essentials", "", "hoodie", 65), ("essentials", "", "pantalon", 55), ("essentials", "", "sweat", 55),
    ("essentials", "", "ensemble", 110), ("essentials", "", "tshirt", 30), ("essentials", "", "short", 38),
    ("essentials", "", "long_sleeve", 35), ("essentials", "", "knit", 75), ("essentials", "", "veste", 75),
    ("essentials", "", "", 50),
]


def seed_reference_prices(session: Session) -> int:
    existing = {(r.category, r.model_key, r.product_type)
                for r in session.execute(select(ReferencePrice)).scalars()}
    n = 0
    for cat, mk, pt, price in DEFAULT_REFERENCES:
        if (cat, mk, pt) not in existing:
            session.add(ReferencePrice(category=cat, model_key=mk, product_type=pt, price=price,
                                       note="valeur de départ indicative"))
            n += 1
    return n
