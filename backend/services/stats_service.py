"""Statistiques et exports CSV."""
from __future__ import annotations

import csv
import io
import statistics
from collections import Counter, defaultdict
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..analyzers.base import CATEGORY_LABELS
from ..models import Listing, ListingEvent, Notification, RunLog, utcnow


def compute_stats(s: Session, days: int = 30, min_score: int = 60) -> dict:
    since = utcnow() - timedelta(days=days)
    rows = s.execute(select(Listing.category, Listing.model_name, Listing.price, Listing.score,
                            Listing.is_set, Listing.first_seen, Listing.passes_filters)
                     .where(Listing.first_seen >= since)).all()
    per_cat = Counter(r.category for r in rows)
    opp = [r for r in rows if r.score >= min_score and r.passes_filters]
    prices_by_cat: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        prices_by_cat[r.category].append(r.price)
    per_day: dict[str, dict] = defaultdict(lambda: {"listings": 0, "opportunities": 0, "analyzed": 0})
    for r in rows:
        d = r.first_seen.date().isoformat()
        per_day[d]["listings"] += 1
        if r.score >= min_score and r.passes_filters:
            per_day[d]["opportunities"] += 1
    for started, analyzed in s.execute(select(RunLog.started_at, RunLog.analyzed).where(RunLog.started_at >= since)):
        per_day[started.date().isoformat()]["analyzed"] += analyzed
    analyzed_total = s.execute(select(func.coalesce(func.sum(RunLog.analyzed), 0))
                               .where(RunLog.started_at >= since)).scalar_one()
    drops = s.execute(select(func.count(ListingEvent.id)).where(ListingEvent.kind == "price_drop",
                                                                ListingEvent.created_at >= since)).scalar_one()
    notif = dict(s.execute(select(Notification.status, func.count(Notification.id))
                           .where(Notification.created_at >= since).group_by(Notification.status)).all())
    models = Counter(r.model_name for r in rows if r.model_name).most_common(10)
    return {
        "period_days": days,
        "analyzed": int(analyzed_total),
        "listings": len(rows),
        "per_category": {k: per_cat.get(k, 0) for k in CATEGORY_LABELS},
        "opportunities": len(opp),
        "opportunity_rate": round(len(opp) / len(rows) * 100, 1) if rows else 0.0,
        "sets_detected": sum(1 for r in rows if r.is_set),
        "price_drops": drops,
        "alerts": {"sent": notif.get("sent", 0), "failed": notif.get("failed", 0),
                   "skipped": notif.get("skipped", 0), "pending": notif.get("pending", 0)},
        "top_models": [{"model": m, "count": c} for m, c in models],
        "prices": {k: {"mean": round(statistics.fmean(v), 2), "median": round(statistics.median(v), 2),
                       "count": len(v)} for k, v in prices_by_cat.items() if v},
        "per_day": [{"date": d, **v} for d, v in sorted(per_day.items())],
        "note": "Prix calculés sur les prix AFFICHÉS des annonces collectées (pas des ventes réalisées).",
    }


LISTING_CSV_FIELDS = ["id", "external_id", "category", "model_name", "generation", "product_type", "size",
                      "size_top", "size_bottom", "color", "condition", "is_set", "price", "initial_price",
                      "comparable_median", "price_gap_pct", "comparable_source", "score", "score_label",
                      "risk_level", "status", "first_seen", "url"]


def listings_csv(s: Session, category: str | None = None) -> str:
    q = select(Listing).order_by(Listing.first_seen.desc())
    if category:
        q = q.where(Listing.category == category)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(LISTING_CSV_FIELDS)
    for l in s.execute(q).scalars():
        w.writerow([getattr(l, f) for f in LISTING_CSV_FIELDS])
    return buf.getvalue()


def stats_csv(stats: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["date", "annonces", "opportunites", "analysees"])
    for d in stats["per_day"]:
        w.writerow([d["date"], d["listings"], d["opportunities"], d["analyzed"]])
    w.writerow([])
    w.writerow(["categorie", "annonces", "prix_moyen", "prix_median"])
    for k, n in stats["per_category"].items():
        p = stats["prices"].get(k, {})
        w.writerow([k, n, p.get("mean", ""), p.get("median", "")])
    return buf.getvalue()
