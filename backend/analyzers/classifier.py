"""Choisit la catégorie la plus probable parmi les trois modules."""
from __future__ import annotations

from ..scrapers.base_scraper import RawListing
from .base import Analysis
from .essentials_analyzer import EssentialsAnalyzer
from .nike_analyzer import NikeRunningAnalyzer
from .nike_tech_analyzer import NikeTechAnalyzer

ANALYZERS = {"nike_running": NikeRunningAnalyzer(), "nike_tech": NikeTechAnalyzer(),
             "essentials": EssentialsAnalyzer()}
MIN_CONFIDENCE = 0.5


def classify(item: RawListing, enabled: set[str] | None = None) -> Analysis | None:
    results: list[Analysis] = []
    for key, analyzer in ANALYZERS.items():
        if enabled is not None and key not in enabled:
            continue
        a = analyzer.analyze(item)
        if a and a.confidence >= MIN_CONFIDENCE:
            results.append(a)
    if not results:
        return None
    return max(results, key=lambda a: a.confidence)
