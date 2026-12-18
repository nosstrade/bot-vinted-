"""Outils Vinted CONFORMES — aucune requête automatisée vers Vinted.

Constat (vérifié en décembre 2026) :
- les Conditions d'utilisation de Vinted interdisent l'usage de « bots, programmes de scraping,
  crawlers, spiders » ;
- le fichier robots.txt de Vinted interdit l'accès aux agents automatisés ;
- Vinted ne propose pas d'API publique de recherche d'annonces.

Ce module ne contacte donc JAMAIS Vinted. Il fournit :
- la génération de liens de recherche (que TU ouvres dans ton navigateur ou enregistres comme
  « recherche sauvegardée » dans l'app Vinted pour recevoir les alertes natives) ;
- l'extraction de l'identifiant d'une annonce à partir de son URL (clé anti-doublons) ;
- la normalisation d'un objet annonce au format JSON Vinted (export, copie manuelle, capture).

Si Vinted ouvre un jour une API officielle accessible, il suffira d'implémenter une nouvelle
`BaseSource` : le reste du projet n'a pas à changer.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

from .base_scraper import RawListing

VINTED_DOMAINS = ("vinted.fr", "vinted.be", "vinted.es", "vinted.it", "vinted.de", "vinted.nl",
                  "vinted.co.uk", "vinted.com", "vinted.pl", "vinted.pt", "vinted.lu", "vinted.at")
_ITEM_RE = re.compile(r"vinted\.[a-z.]+/items/(\d+)", re.I)


def extract_item_id(url: str) -> str | None:
    m = _ITEM_RE.search(url or "")
    return m.group(1) if m else None


def is_vinted_url(url: str) -> bool:
    return bool(re.match(r"^https://(www\.)?(" + "|".join(re.escape(d) for d in VINTED_DOMAINS) + r")/", url or ""))


def search_url(query: str, *, domain: str = "www.vinted.fr", price_to: float | None = None,
               price_from: float | None = None, newest_first: bool = True) -> str:
    params: dict[str, Any] = {"search_text": query}
    if newest_first:
        params["order"] = "newest_first"
    if price_from:
        params["price_from"] = int(price_from)
    if price_to:
        params["price_to"] = int(price_to)
        params["currency"] = "EUR"
    return f"https://{domain}/catalog?{urlencode(params)}"


def _price(v: Any) -> Any:
    if isinstance(v, dict):
        return v.get("amount", v.get("value", 0))
    return v


def _ts(v: Any) -> datetime | None:
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v, tz=timezone.utc)
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None


def from_record(rec: dict, source: str = "vinted") -> RawListing:
    """Accepte le format « plat » documenté dans le README ET les clés usuelles du JSON Vinted
    (price.amount, brand_title, size_title, status, photo.url, user.login…)."""
    url = rec.get("url") or rec.get("link") or ""
    ext_id = rec.get("id") or rec.get("external_id") or extract_item_id(url)
    photos = rec.get("photos") or []
    if isinstance(photos, str):
        photos = [p.strip() for p in re.split(r"[|\n]", photos) if p.strip()]
    photos = [p.get("url") or p.get("full_size_url") if isinstance(p, dict) else p for p in photos]
    if not photos and isinstance(rec.get("photo"), dict):
        photos = [rec["photo"].get("url")]
    user = rec.get("seller") or rec.get("user") or {}
    if isinstance(user, str):
        user = {"login": user}
    seller = {k: user.get(k) for k in ("id", "login", "rating", "reviews_count", "account_age_days")
              if user.get(k) is not None}
    for flat, key in (("seller_login", "login"), ("seller_rating", "rating"), ("seller_reviews", "reviews_count")):
        if rec.get(flat) not in (None, ""):
            seller[key] = rec[flat]
    if not url and ext_id:
        url = f"https://www.vinted.fr/items/{ext_id}"
    return RawListing(
        external_id=str(ext_id or ""), title=rec.get("title", ""), price=_price(rec.get("price", 0)),
        url=url, source=rec.get("source") or source, description=rec.get("description", "") or "",
        currency=((rec["price"].get("currency_code") if isinstance(rec.get("price"), dict) else None)
                  or rec.get("currency") or "EUR"),
        brand=rec.get("brand") or rec.get("brand_title") or "",
        size=str(rec.get("size") or rec.get("size_title") or ""),
        condition=rec.get("condition") or rec.get("status_title") or (rec.get("status") if rec.get("status") not in ("available", "sold", "reserved", "removed") else "") or "",
        color=rec.get("color") or rec.get("color1") or "",
        photos=[p for p in photos if p], published_at=_ts(rec.get("published_at") or rec.get("created_at_ts") or rec.get("created_at")),
        seller=seller,
        status=rec.get("availability") or (rec.get("status") if rec.get("status") in ("available", "sold", "reserved", "removed") else "available"),
        category_hint=rec.get("category") or rec.get("catalog_title") or "",
    )
