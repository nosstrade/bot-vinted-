"""Modèles de données."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint, Index)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_listing_source_external"),
        Index("ix_listing_cat_score", "category", "score"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Clé anti-doublons : identifiant unique de l'annonce dans sa source.
    source: Mapped[str] = mapped_column(String(40), default="vinted")
    external_id: Mapped[str] = mapped_column(String(80), index=True)
    url: Mapped[str] = mapped_column(String(500), default="")

    title: Mapped[str] = mapped_column(String(300), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    brand: Mapped[str] = mapped_column(String(120), default="")
    price: Mapped[float] = mapped_column(Float, default=0.0)
    initial_price: Mapped[float] = mapped_column(Float, default=0.0)
    currency: Mapped[str] = mapped_column(String(8), default="EUR")
    photos: Mapped[list] = mapped_column(JSON, default=list)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    seller: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="available")  # available|reserved|sold|removed

    # Résultat de l'analyse
    category: Mapped[str] = mapped_column(String(30), index=True)  # nike_running|nike_tech|essentials
    model_key: Mapped[str] = mapped_column(String(60), default="", index=True)
    model_name: Mapped[str] = mapped_column(String(120), default="")
    generation: Mapped[str] = mapped_column(String(60), default="")
    product_type: Mapped[str] = mapped_column(String(30), default="")
    size: Mapped[str] = mapped_column(String(30), default="")
    size_top: Mapped[str] = mapped_column(String(10), default="")
    size_bottom: Mapped[str] = mapped_column(String(10), default="")
    color: Mapped[str] = mapped_column(String(60), default="")
    condition: Mapped[str] = mapped_column(String(30), default="")
    has_box: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_set: Mapped[bool] = mapped_column(Boolean, default=False)
    is_lot: Mapped[bool] = mapped_column(Boolean, default=False)
    piece_count: Mapped[int] = mapped_column(Integer, default=1)
    match_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    miscategorized: Mapped[bool] = mapped_column(Boolean, default=False)

    comparable_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    comparable_median: Mapped[float | None] = mapped_column(Float, nullable=True)
    comparable_count: Mapped[int] = mapped_column(Integer, default=0)
    comparable_source: Mapped[str] = mapped_column(String(60), default="")
    price_gap_eur: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_gap_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    score: Mapped[int] = mapped_column(Integer, default=0, index=True)
    initial_score: Mapped[int] = mapped_column(Integer, default=0)
    score_label: Mapped[str] = mapped_column(String(40), default="")
    score_details: Mapped[dict] = mapped_column(JSON, default=dict)
    risk_level: Mapped[str] = mapped_column(String(30), default="low")  # low|verify|high
    risk_signals: Mapped[list] = mapped_column(JSON, default=list)
    image_analysis: Mapped[dict] = mapped_column(JSON, default=dict)
    passes_filters: Mapped[bool] = mapped_column(Boolean, default=False)
    filter_reasons: Mapped[list] = mapped_column(JSON, default=list)

    first_seen: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    notified: Mapped[bool] = mapped_column(Boolean, default=False)
    content_hash: Mapped[str] = mapped_column(String(64), default="", index=True)

    price_history: Mapped[list["PriceHistory"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan", order_by="PriceHistory.recorded_at")
    events: Mapped[list["ListingEvent"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan", order_by="ListingEvent.created_at")


class PriceHistory(Base):
    __tablename__ = "price_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    price: Mapped[float] = mapped_column(Float)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    listing: Mapped[Listing] = relationship(back_populates="price_history")


class ListingEvent(Base):
    """Historique des changements : prix, disponibilité, modification de contenu."""
    __tablename__ = "listing_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))  # created|price_drop|price_up|status|content
    old_value: Mapped[str] = mapped_column(String(300), default="")
    new_value: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    listing: Mapped[Listing] = relationship(back_populates="events")


class Notification(Base):
    """Journal des notifications Discord (envoyées, en échec, ignorées)."""
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int | None] = mapped_column(ForeignKey("listings.id", ondelete="SET NULL"),
                                                    nullable=True, index=True)
    alert_type: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|sent|failed|skipped
    channel_id: Mapped[str] = mapped_column(String(30), default="")
    message_id: Mapped[str] = mapped_column(String(30), default="")
    title: Mapped[str] = mapped_column(String(300), default="")
    error: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AppSetting(Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class ReferencePrice(Base):
    """Prix de référence configurables (utilisés quand il n'y a pas assez d'annonces comparables)."""
    __tablename__ = "reference_prices"
    __table_args__ = (UniqueConstraint("category", "model_key", "product_type", name="uq_ref"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category: Mapped[str] = mapped_column(String(30))
    model_key: Mapped[str] = mapped_column(String(60), default="")
    product_type: Mapped[str] = mapped_column(String(30), default="")
    price: Mapped[float] = mapped_column(Float)
    note: Mapped[str] = mapped_column(String(200), default="")


class RunLog(Base):
    """Une exécution de collecte (par source)."""
    __tablename__ = "run_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    fetched: Mapped[int] = mapped_column(Integer, default=0)
    analyzed: Mapped[int] = mapped_column(Integer, default=0)
    matched: Mapped[int] = mapped_column(Integer, default=0)
    new: Mapped[int] = mapped_column(Integer, default=0)
    updated: Mapped[int] = mapped_column(Integer, default=0)
    opportunities: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(String(500), default="")
