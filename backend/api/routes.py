"""Routes principales du dashboard."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..analyzers.base import CATEGORY_LABELS
from ..analyzers.text_utils import normalize
from ..app_settings import load_config
from ..config import get_settings
from ..database import get_db
from ..models import Listing, ListingEvent, Notification, PriceHistory, RunLog, utcnow
from ..scrapers.authorized_sources import parse_payload
from ..scrapers.vinted_client import search_url
from ..services.keywords import all_queries
from ..services.search_service import snapshot
from ..services.stats_service import compute_stats, listings_csv, stats_csv
from ..state import state
from .auth import check_rate_limit, create_token, require_auth, require_ingest_key, verify_password
from .schemas import IngestIn, ListingIn, LoginIn

public = APIRouter(prefix="/api")
router = APIRouter(prefix="/api", dependencies=[Depends(require_auth)])
CATEGORIES = tuple(CATEGORY_LABELS)


# ------------------------------------------------------------------ public
@public.get("/health")
def health():
    return {"ok": True}


@public.post("/auth/login")
def login(body: LoginIn, request: Request, response: Response):
    ip = request.client.host if request.client else "?"
    check_rate_limit(ip)
    if not verify_password(body.password):
        raise HTTPException(401, "Mot de passe incorrect")
    token, exp = create_token()
    response.set_cookie("vsb_token", token, httponly=True, samesite="strict",
                        max_age=get_settings().token_ttl_hours * 3600)
    return {"token": token, "expires_at": exp}


@public.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie("vsb_token")
    return {"ok": True}


@public.post("/ingest", dependencies=[Depends(require_ingest_key)])
async def ingest(body: IngestIn):
    """Ingestion par script/source autorisée (en-tête X-Ingest-Key)."""
    return await _ingest(body.listings, "vinted")


async def _ingest(listings: list[ListingIn], source: str) -> dict:
    raws, errors = [], []
    for i, l in enumerate(listings):
        try:
            raws.append(l.to_raw(source))
        except ValueError as exc:
            errors.append(f"#{i + 1}: {exc}")
    if not raws:
        raise HTTPException(422, {"errors": errors})
    res = await state.monitor.ingest(raws, source=source)
    out = res.to_dict()
    out["errors"] = errors + res.errors
    return out


# ------------------------------------------------------------------ privé
@router.get("/me")
def me():
    return {"user": "owner"}


@router.get("/status")
def status(db: Session = Depends(get_db)):
    st = state.monitor.status() if state.monitor else {}
    since = utcnow() - timedelta(hours=24)
    total = db.execute(select(func.count(Listing.id))).scalar_one()
    new24 = db.execute(select(func.count(Listing.id)).where(Listing.first_seen >= since)).scalar_one()
    analyzed = db.execute(select(func.coalesce(func.sum(RunLog.analyzed), 0))).scalar_one()
    cfg = load_config()
    min_scores = {k: c.min_score for k, c in cfg.categories.items()}
    per_cat = dict(db.execute(select(Listing.category, func.count(Listing.id)).group_by(Listing.category)).all())
    opp = 0
    for cat, ms in min_scores.items():
        opp += db.execute(select(func.count(Listing.id)).where(
            Listing.category == cat, Listing.score >= ms, Listing.passes_filters.is_(True),
            Listing.status == "available")).scalar_one()
    bot = state.discord
    s = get_settings()
    return {**st, "total_listings": total, "new_24h": new24, "analyzed_total": int(analyzed),
            "opportunities": opp, "per_category": {k: per_cat.get(k, 0) for k in CATEGORIES},
            "discord": {"configured": s.discord_configured,
                        "connected": bool(bot and bot.is_ready()),
                        "channel_ok": bool(bot and getattr(bot, "channel_ok", False))},
            "image_analysis": s.image_analysis_enabled}


def _listing_query(category, min_score, max_score, min_price, max_price, size, condition, model, q,
                   since_days, is_set, risk, only_passing, status_):
    stmt = select(Listing)
    if category:
        stmt = stmt.where(Listing.category == category)
    if min_score is not None:
        stmt = stmt.where(Listing.score >= min_score)
    if max_score is not None:
        stmt = stmt.where(Listing.score <= max_score)
    if min_price is not None:
        stmt = stmt.where(Listing.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Listing.price <= max_price)
    if size:
        sizes = [x.strip().upper() for x in size.split(",") if x.strip()]
        stmt = stmt.where(or_(Listing.size.in_(sizes), Listing.size_top.in_(sizes), Listing.size_bottom.in_(sizes)))
    if condition:
        stmt = stmt.where(Listing.condition.in_(condition.split(",")))
    if model:
        like = f"%{model}%"
        stmt = stmt.where(or_(Listing.model_key.ilike(like), Listing.model_name.ilike(like)))
    if q:
        for t in normalize(q).split()[:6]:
            like = f"%{t}%"
            stmt = stmt.where(or_(Listing.title.ilike(like), Listing.model_name.ilike(like),
                                  Listing.description.ilike(like), Listing.color.ilike(like)))
    if since_days:
        stmt = stmt.where(Listing.first_seen >= utcnow() - timedelta(days=since_days))
    if is_set is not None:
        stmt = stmt.where(Listing.is_set.is_(is_set))
    if risk:
        stmt = stmt.where(Listing.risk_level.in_(risk.split(",")))
    if only_passing:
        stmt = stmt.where(Listing.passes_filters.is_(True))
    if status_:
        stmt = stmt.where(Listing.status == status_)
    return stmt


SORTS = {"date": Listing.first_seen.desc(), "score": Listing.score.desc(), "price": Listing.price.asc(),
         "price_desc": Listing.price.desc(), "gap": Listing.price_gap_pct.asc()}


@router.get("/listings")
def listings(db: Session = Depends(get_db),
             category: str | None = Query(None, pattern="^(nike_running|nike_tech|essentials)$"),
             min_score: int | None = Query(None, ge=0, le=100), max_score: int | None = Query(None, ge=0, le=100),
             min_price: float | None = Query(None, ge=0), max_price: float | None = Query(None, ge=0),
             size: str | None = Query(None, max_length=60), condition: str | None = Query(None, max_length=120),
             model: str | None = Query(None, max_length=60), q: str | None = Query(None, max_length=100),
             since_days: int | None = Query(None, ge=1, le=3650), is_set: bool | None = None,
             risk: str | None = Query(None, max_length=30), only_passing: bool = False,
             status: str | None = Query(None, pattern="^(available|reserved|sold|removed)$"),
             sort: str = Query("date", pattern="^(date|score|price|price_desc|gap)$"),
             limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    stmt = _listing_query(category, min_score, max_score, min_price, max_price, size, condition, model, q,
                          since_days, is_set, risk, only_passing, status)
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.order_by(SORTS[sort], Listing.id.desc()).limit(limit).offset(offset)).scalars()
    return {"total": total, "items": [snapshot(l) for l in rows]}


@router.get("/deals")
def deals(db: Session = Depends(get_db), category: str | None = Query(None, pattern="^(nike_running|nike_tech|essentials)$"),
          min_score: int | None = Query(None, ge=0, le=100), since_days: int = Query(14, ge=1, le=365),
          limit: int = Query(50, ge=1, le=200)):
    cfg = load_config()
    ms = min_score if min_score is not None else min(c.min_score for c in cfg.categories.values())
    stmt = _listing_query(category, ms, None, None, None, None, None, None, None, since_days, None, None, True,
                          "available")
    rows = db.execute(stmt.order_by(Listing.score.desc()).limit(limit)).scalars()
    return {"items": [snapshot(l) for l in rows]}


@router.get("/listings/export.csv")
def export_listings(db: Session = Depends(get_db), category: str | None = None):
    return Response(listings_csv(db, category), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=annonces.csv"})


@router.get("/listings/{listing_id}")
def listing_detail(listing_id: int, db: Session = Depends(get_db)):
    l = db.get(Listing, listing_id)
    if not l:
        raise HTTPException(404, "Annonce introuvable")
    d = snapshot(l)
    d["price_history"] = [{"price": p.price, "at": p.recorded_at.isoformat()} for p in l.price_history]
    d["events"] = [{"kind": e.kind, "old": e.old_value, "new": e.new_value, "at": e.created_at.isoformat()}
                   for e in l.events]
    d["notifications"] = [{"type": n.alert_type, "status": n.status, "at": n.created_at.isoformat(), "error": n.error}
                          for n in db.execute(select(Notification).where(Notification.listing_id == l.id)).scalars()]
    return d


@router.get("/history")
def history(db: Session = Depends(get_db), limit: int = Query(100, ge=1, le=1000),
            kind: str | None = Query(None, max_length=20)):
    q = select(ListingEvent, Listing).join(Listing, Listing.id == ListingEvent.listing_id)
    if kind:
        q = q.where(ListingEvent.kind == kind)
    events = [{"kind": e.kind, "old": e.old_value, "new": e.new_value, "at": e.created_at.isoformat(),
               "listing_id": l.id, "title": l.title, "model_name": l.model_name, "category": l.category,
               "url": l.url, "score": l.score, "initial_score": l.initial_score, "price": l.price,
               "initial_price": l.initial_price, "status": l.status}
              for e, l in db.execute(q.order_by(ListingEvent.created_at.desc()).limit(limit)).all()]
    notifs = [{"id": n.id, "listing_id": n.listing_id, "type": n.alert_type, "status": n.status, "title": n.title,
               "error": n.error, "at": n.created_at.isoformat(), "sent_at": n.sent_at.isoformat() if n.sent_at else None}
              for n in db.execute(select(Notification).order_by(Notification.created_at.desc()).limit(limit)).scalars()]
    runs = [{"source": r.source, "at": r.started_at.isoformat(), "fetched": r.fetched, "matched": r.matched,
             "new": r.new, "updated": r.updated, "opportunities": r.opportunities, "error": r.error}
            for r in db.execute(select(RunLog).order_by(RunLog.started_at.desc()).limit(50)).scalars()]
    return {"events": events, "notifications": notifs, "runs": runs}


@router.get("/stats")
def stats(db: Session = Depends(get_db), days: int = Query(30, ge=1, le=3650)):
    return compute_stats(db, days=days)


@router.get("/stats/export.csv")
def stats_export(db: Session = Depends(get_db), days: int = Query(30, ge=1, le=3650)):
    return Response(stats_csv(compute_stats(db, days=days)), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=statistiques.csv"})


@router.post("/control/{action}")
async def control(action: str):
    m = state.monitor
    if action == "pause":
        m.set_running(False)
    elif action in ("resume", "start"):
        m.set_running(True)
    elif action == "run":
        res = await m.run_cycle()
        return {"ok": True, "result": res.to_dict()}
    elif action == "demo":
        res = await m.run_cycle(include_demo=True)
        m.demo._done = False
        return {"ok": True, "result": res.to_dict()}
    else:
        raise HTTPException(404, "Action inconnue")
    return {"ok": True, "status": m.status()}


@router.post("/listings/manual")
async def add_manual(listing: ListingIn):
    """Ajout manuel (formulaire ou capture d'une annonce ouverte dans ton navigateur)."""
    return await _ingest([listing], "vinted")


@router.post("/import/upload")
async def upload(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith((".json", ".csv")):
        raise HTTPException(400, "Format accepté : .json ou .csv")
    content = await file.read()
    if len(content) > 5_000_000:
        raise HTTPException(413, "Fichier trop volumineux (5 Mo max)")
    try:
        items, errors = parse_payload(content, file.filename)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(400, f"Fichier illisible : {exc}")
    if not items:
        raise HTTPException(422, {"errors": errors or ["aucune annonce"]})
    res = await state.monitor.ingest(items, source="vinted")
    out = res.to_dict()
    out["errors"] = errors + res.errors
    return out


@router.get("/search-links")
def search_links(category: str = Query(..., pattern="^(nike_running|nike_tech|essentials)$"),
                 with_colors: bool = False):
    cfg = load_config().categories[category]
    default_max = cfg.max_price_for("default")
    return {"category": category,
            "note": "Liens à ouvrir toi-même ou à enregistrer comme recherches sauvegardées dans l'app Vinted "
                    "(alertes natives). Le bot n'interroge jamais Vinted automatiquement.",
            "links": [{"query": q, "url": search_url(q, price_to=default_max)}
                      for q in all_queries(category, cfg.keywords or None, with_colors)]}
