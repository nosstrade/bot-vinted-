"""Moteur central : classe, extrait, compare, score, filtre, enregistre et décide des alertes."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from ..analyzers import authenticity_analyzer, price_analyzer
from ..analyzers.base import CATEGORY_LABELS, PRODUCT_TYPE_LABELS, Analysis
from ..analyzers.classifier import classify
from ..analyzers.image_analyzer import analyze_photos, photo_quality_without_download
from ..analyzers.text_utils import CONDITION_LABELS
from ..app_settings import AppConfig, load_config
from ..config import get_settings
from ..database import session_scope
from ..models import Listing, ListingEvent, PriceHistory, RunLog, utcnow
from ..scrapers.base_scraper import RawListing
from . import duplicate_detector as dup
from .alerts import Alert
from .deal_scoring import score_listing
from .filters import apply_filters

log = logging.getLogger(__name__)


@dataclass
class BatchResult:
    fetched: int = 0
    analyzed: int = 0
    matched: int = 0
    new: int = 0
    updated: int = 0
    opportunities: int = 0
    errors: list[str] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)
    listing_ids: list[int] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if k not in ("alerts",)}
        d["alerts"] = len(self.alerts)
        return d


def snapshot(l: Listing) -> dict:
    """Données transmises aux notifications / API."""
    return {
        "id": l.id, "external_id": l.external_id, "source": l.source, "url": l.url, "title": l.title,
        "category": l.category, "category_label": CATEGORY_LABELS.get(l.category, l.category),
        "model_key": l.model_key, "model_name": l.model_name, "generation": l.generation,
        "product_type": l.product_type, "product_type_label": PRODUCT_TYPE_LABELS.get(l.product_type, l.product_type),
        "size": l.size, "size_top": l.size_top, "size_bottom": l.size_bottom, "color": l.color,
        "condition": l.condition, "condition_label": CONDITION_LABELS.get(l.condition, l.condition),
        "has_box": l.has_box, "is_set": l.is_set, "is_lot": l.is_lot, "piece_count": l.piece_count,
        "price": l.price, "initial_price": l.initial_price, "currency": l.currency,
        "comparable_mean": l.comparable_mean, "comparable_median": l.comparable_median,
        "comparable_count": l.comparable_count, "comparable_source": l.comparable_source,
        "price_gap_eur": l.price_gap_eur, "price_gap_pct": l.price_gap_pct,
        "score": l.score, "initial_score": l.initial_score, "score_label": l.score_label,
        "score_details": l.score_details, "risk_level": l.risk_level, "risk_signals": l.risk_signals,
        "image_analysis": l.image_analysis, "photos": l.photos, "photo": (l.photos or [None])[0],
        "published_at": l.published_at.isoformat() if l.published_at else None,
        "first_seen": l.first_seen.isoformat() if l.first_seen else None,
        "last_seen": l.last_seen.isoformat() if l.last_seen else None,
        "seller": l.seller, "status": l.status, "passes_filters": l.passes_filters,
        "filter_reasons": l.filter_reasons, "match_confidence": l.match_confidence,
        "miscategorized": l.miscategorized, "notified": l.notified, "brand": l.brand,
        "description": l.description,
    }


class SearchService:
    def __init__(self, config: AppConfig | None = None, image_analysis: bool | None = None):
        self._config = config
        self.image_analysis = get_settings().image_analysis_enabled if image_analysis is None else image_analysis

    @property
    def config(self) -> AppConfig:
        return self._config or load_config()

    def enabled_categories(self) -> set[str]:
        return {k for k, c in self.config.categories.items() if c.enabled}

    async def process(self, items: list[RawListing], source: str = "manual") -> BatchResult:
        res = BatchResult(fetched=len(items))
        run = RunLog(source=source, started_at=utcnow())
        enabled = self.enabled_categories()
        with session_scope() as s:
            for item in items[: self.config.monitoring.max_items_per_run]:
                res.analyzed += 1
                try:
                    await self._process_one(s, item, enabled, res)
                    s.flush()
                except Exception as exc:  # une annonce invalide ne bloque pas le lot
                    log.exception("Erreur sur l'annonce %s", item.external_id)
                    res.errors.append(f"{item.external_id}: {exc}")
            run.finished_at = utcnow()
            run.fetched, run.analyzed, run.matched = res.fetched, res.analyzed, res.matched
            run.new, run.updated, run.opportunities = res.new, res.updated, res.opportunities
            run.error = "; ".join(res.errors)[:500]
            s.add(run)
        return res

    async def _process_one(self, s: Session, item: RawListing, enabled: set[str], res: BatchResult):
        cfg = self.config
        existing = dup.find_existing(s, item.source, item.external_id)
        changes: list[dup.Change] = []
        if existing:
            changes = dup.detect_changes(existing, item)
            if not changes:
                existing.last_seen = utcnow()
                return  # doublon strict : rien à faire, aucune notification
            dup.record_changes(s, existing, item, changes)
            res.updated += 1

        a = classify(item, enabled)
        if a is None:
            if existing:  # n'est plus reconnu (titre modifié) : on met juste à jour le prix/statut
                existing.price, existing.status = item.price, item.status
            return
        res.matched += 1

        # ---- photos
        if self.image_analysis and item.photos and not existing:
            img = (await analyze_photos(item.photos, a.colors)).to_dict()
        elif existing and existing.image_analysis:
            img = existing.image_analysis
        else:
            img = photo_quality_without_download(len(item.photos)).to_dict()

        # ---- prix
        comp = price_analyzer.compare(
            s, price=item.price, category=a.category, model_key=a.model_key, generation=a.generation,
            product_type=a.product_type, condition=a.condition, size=a.size,
            exclude_id=existing.id if existing else None, min_comparables=cfg.min_comparables,
            window_days=cfg.comparable_window_days)
        risk = authenticity_analyzer.assess(item, a, comp.gap_pct, img if img.get("analyzed") else None)
        price_change = next((c for c in changes if c.kind == "price_drop"), None)
        score = score_listing(price=item.price, a=a, cfg=cfg.categories[a.category], gap_pct=comp.gap_pct,
                              comparable_count=comp.count, comparable_source=comp.source,
                              photo_quality=float(img.get("quality", 0.5)), risk_level=risk.level,
                              price_dropped=price_change is not None)
        filt = apply_filters(item, a, cfg)

        listing = existing or Listing(source=item.source, external_id=item.external_id,
                                      initial_price=item.price, first_seen=utcnow())
        old_price = listing.price if existing else None
        self._fill(listing, item, a, comp, risk, score, filt, img)
        # Le budget est un filtre « souple » : dépassé, l'annonce n'est retenue que si son score
        # atteint le seuil des opportunités exceptionnelles.
        listing.passes_filters = filt.passed and (not filt.over_budget
                                                  or score.score >= cfg.exceptional_override_score)
        if not existing:
            listing.initial_score = score.score
            s.add(listing)
            s.flush()
            s.add(PriceHistory(listing_id=listing.id, price=item.price))
            s.add(ListingEvent(listing_id=listing.id, kind="created", new_value=f"{item.price:.2f}"))
            repost = dup.find_repost(s, item)
            if repost:
                listing.risk_signals = listing.risk_signals + [{
                    "code": "repost", "weight": 0.0,
                    "explanation": f"Possible republication de l'annonce {repost.external_id} (même vendeur, même titre)"}]
            res.new += 1
        res.listing_ids.append(listing.id)

        cat_cfg = cfg.categories[a.category]
        is_opportunity = filt.passed and score.score >= cat_cfg.min_score and (
            not filt.over_budget or score.score >= cfg.exceptional_override_score)
        if is_opportunity:
            res.opportunities += 1
        res.alerts.extend(self._decide_alerts(s, listing, existing is not None, is_opportunity,
                                              price_change, old_price, filt.passed))

    @staticmethod
    def _fill(l: Listing, item: RawListing, a: Analysis, comp, risk, score, filt, img):
        l.url, l.title, l.description, l.brand = item.url, item.title, item.description, item.brand
        l.price, l.currency, l.photos, l.status = item.price, item.currency, item.photos, item.status
        l.published_at, l.seller = item.published_at or l.published_at, item.seller
        l.category, l.model_key, l.model_name, l.generation = a.category, a.model_key, a.model_name, a.generation
        l.product_type, l.size, l.size_top, l.size_bottom = a.product_type, a.size, a.size_top, a.size_bottom
        l.color, l.condition, l.has_box = a.color, a.condition, a.has_box
        l.is_set, l.is_lot, l.piece_count = a.is_set, a.is_lot, a.piece_count
        l.match_confidence, l.miscategorized = a.confidence, a.miscategorized
        l.comparable_mean, l.comparable_median, l.comparable_count = comp.mean, comp.median, comp.count
        l.comparable_source, l.price_gap_eur, l.price_gap_pct = comp.source, comp.gap_eur, comp.gap_pct
        l.score, l.score_label = score.score, score.label
        l.score_details = {**score.to_dict(), "notes": a.notes, "defects": a.defects,
                           "sold_prices_available": False}
        l.risk_level, l.risk_signals = risk.level, risk.signals
        l.image_analysis = img
        l.passes_filters, l.filter_reasons = filt.passed, filt.reasons + (
            ["au-dessus du budget"] if filt.over_budget else [])
        l.content_hash = dup.content_hash(item)
        l.last_seen = utcnow()

    def _decide_alerts(self, s: Session, l: Listing, existed: bool, is_opportunity: bool,
                       price_change, old_price: float | None, passes: bool) -> list[Alert]:
        cfg = self.config
        ncfg = cfg.notifications
        alerts: list[Alert] = []
        snap = snapshot(l)
        priority = l.score >= ncfg.priority_mention_score

        if price_change and ncfg.notify_price_drops and passes and old_price:
            pct = dup.drop_pct(old_price, l.price)
            key = f"@{l.price:.2f}"
            if pct >= ncfg.min_price_drop_pct and l.score >= cfg.categories[l.category].min_score - 10 \
                    and not dup.already_notified(s, l.id, "price_drop", key):
                alerts.append(Alert("price_drop", snap, priority=priority, old_price=old_price, key=key))

        if is_opportunity and not dup.was_notified_as_new(s, l.id):
            if l.risk_level == "high":
                atype = "verify" if ncfg.notify_verify else None
            elif l.score >= 90:
                atype = "exceptional"
            elif l.is_set and ncfg.notify_sets:
                atype = "set"
            elif l.score >= 75:
                atype = "very_good"
            else:
                atype = "interesting"
            if atype:
                tags = []
                if l.is_set:
                    tags.append("ensemble")
                if l.risk_level == "verify":
                    tags.append("à vérifier")
                alerts.append(Alert(atype, snap, priority=priority and atype != "verify", tags=tags))
        return alerts
