"""Filtres personnalisables par catégorie + filtre global."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

from ..analyzers.base import Analysis
from ..analyzers.text_utils import normalize
from ..app_settings import AppConfig
from ..models import utcnow
from ..scrapers.base_scraper import RawListing


@dataclass
class FilterResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)       # raisons d'exclusion
    over_budget: bool = False


def apply_filters(item: RawListing, a: Analysis, cfg: AppConfig) -> FilterResult:
    """Filtres « durs » (avant scoring). Le budget est traité à part : une annonce au-dessus
    du prix max n'est PAS exclue ici ; elle ne sera notifiée que si son score est exceptionnel."""
    cat = cfg.categories[a.category]
    reasons: list[str] = []
    if not cat.enabled:
        reasons.append("catégorie désactivée")
    if item.status in ("sold", "removed"):
        reasons.append(f"annonce {item.status}")
    text = normalize(f"{item.title} {item.description}")
    for kw in cfg.exclude_keywords:
        nkw = normalize(kw)
        if nkw and f" {nkw} " in f" {text} ":
            reasons.append(f"mot exclu « {kw} »")
    if item.price < cat.min_price:
        reasons.append(f"prix < minimum ({cat.min_price:.0f} €)")
    if cat.sizes and a.size:
        sizes = {s.upper() for s in cat.sizes}
        piece_sizes = {s for s in (a.size, a.size_top, a.size_bottom) if s}
        if not any(s.upper() in sizes for s in piece_sizes):
            reasons.append(f"taille {a.size} hors sélection")
    if cat.conditions and a.condition and a.condition not in cat.conditions:
        reasons.append(f"état {a.condition} hors sélection")
    if cat.models and a.model_key not in cat.models:
        reasons.append(f"modèle {a.model_key} non suivi")
    if cat.product_types and a.product_type not in cat.product_types:
        reasons.append(f"type {a.product_type} non suivi")
    if cat.generations and a.generation and a.generation not in cat.generations:
        reasons.append(f"génération {a.generation} non suivie")
    if cat.only_sets and not a.is_set:
        reasons.append("ensembles uniquement")
    if cat.strict_colors and cat.preferred_colors and a.colors and not any(
            c in cat.preferred_colors for c in a.colors):
        reasons.append(f"couleur {a.color} hors sélection")
    if item.published_at and item.published_at < utcnow() - timedelta(days=cfg.monitoring.max_age_days):
        reasons.append("annonce trop ancienne")
    max_price = cat.max_price_for(a.product_type, a.model_key)
    return FilterResult(passed=not reasons, reasons=reasons,
                        over_budget=bool(max_price and item.price > max_price))
