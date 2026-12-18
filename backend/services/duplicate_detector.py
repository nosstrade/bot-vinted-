"""Anti-doublons : (source, identifiant unique) = clé principale.

- une annonce déjà connue n'est jamais re-notifiée comme « nouvelle » ;
- les changements de prix / disponibilité / contenu sont historisés ;
- une baisse de prix produit un événement dédié ;
- les « republications » (même vendeur, même titre, nouvel identifiant) sont repérées.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..analyzers.text_utils import normalize
from ..models import Listing, ListingEvent, Notification, PriceHistory, utcnow
from ..scrapers.base_scraper import RawListing


@dataclass
class Change:
    kind: str        # price_drop | price_up | status | content
    old: str
    new: str


def content_hash(item: RawListing) -> str:
    seller = str((item.seller or {}).get("login") or (item.seller or {}).get("id") or "")
    key = f"{seller}|{normalize(item.title)}"
    return hashlib.sha256(key.encode()).hexdigest()


def find_existing(session: Session, source: str, external_id: str) -> Listing | None:
    return session.execute(select(Listing).where(Listing.source == source,
                                                 Listing.external_id == str(external_id))).scalar_one_or_none()


def find_repost(session: Session, item: RawListing) -> Listing | None:
    if not (item.seller or {}).get("login") and not (item.seller or {}).get("id"):
        return None
    h = content_hash(item)
    return session.execute(select(Listing).where(Listing.content_hash == h,
                                                 Listing.external_id != str(item.external_id))
                           .limit(1)).scalar_one_or_none()


def detect_changes(listing: Listing, item: RawListing) -> list[Change]:
    changes: list[Change] = []
    if abs(item.price - listing.price) >= 0.01:
        kind = "price_drop" if item.price < listing.price else "price_up"
        changes.append(Change(kind, f"{listing.price:.2f}", f"{item.price:.2f}"))
    if item.status and item.status != listing.status:
        changes.append(Change("status", listing.status, item.status))
    if normalize(item.title) != normalize(listing.title) or (
            item.description and normalize(item.description) != normalize(listing.description)):
        changes.append(Change("content", listing.title[:300], item.title[:300]))
    return changes


def record_changes(session: Session, listing: Listing, item: RawListing, changes: list[Change]) -> None:
    now = utcnow()
    for c in changes:
        session.add(ListingEvent(listing_id=listing.id, kind=c.kind, old_value=c.old, new_value=c.new,
                                 created_at=now))
        if c.kind in ("price_drop", "price_up"):
            session.add(PriceHistory(listing_id=listing.id, price=item.price, recorded_at=now))
    listing.last_seen = now


def drop_pct(old: float, new: float) -> float:
    return round((old - new) / old * 100, 1) if old else 0.0


def already_notified(session: Session, listing_id: int, alert_type: str, key: str = "") -> bool:
    """Vérification avant notification (aucun envoi en double)."""
    q = select(Notification.id).where(Notification.listing_id == listing_id,
                                      Notification.alert_type == alert_type,
                                      Notification.status.in_(("sent", "pending")))
    if key:
        q = q.where(Notification.title.contains(key))
    return session.execute(q.limit(1)).first() is not None


def was_notified_as_new(session: Session, listing_id: int) -> bool:
    q = select(Notification.id).where(Notification.listing_id == listing_id,
                                      Notification.alert_type.notin_(("price_drop",)),
                                      Notification.status.in_(("sent", "pending")))
    return session.execute(q.limit(1)).first() is not None
