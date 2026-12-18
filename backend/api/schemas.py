"""Schémas de validation des entrées API."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl, field_validator

from ..scrapers.base_scraper import RawListing
from ..scrapers.vinted_client import extract_item_id


class SellerIn(BaseModel):
    login: str | None = Field(None, max_length=100)
    rating: float | None = Field(None, ge=0, le=5)
    reviews_count: int | None = Field(None, ge=0)
    account_age_days: int | None = Field(None, ge=0)


class ListingIn(BaseModel):
    id: str | None = Field(None, max_length=80)
    url: HttpUrl | None = None
    title: str = Field(..., min_length=2, max_length=300)
    price: float = Field(..., ge=0, le=100000)
    description: str = Field("", max_length=5000)
    brand: str = Field("", max_length=120)
    size: str = Field("", max_length=40)
    condition: str = Field("", max_length=60)
    color: str = Field("", max_length=60)
    photos: list[HttpUrl] = Field(default_factory=list, max_length=20)
    published_at: datetime | None = None
    seller: SellerIn | None = None
    status: str = Field("available", pattern="^(available|reserved|sold|removed)$")
    category_hint: str = Field("", max_length=120)

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        if v is not None and not v.replace("-", "").replace("_", "").isalnum():
            raise ValueError("identifiant invalide")
        return v

    def to_raw(self, source: str = "vinted") -> RawListing:
        url = str(self.url) if self.url else ""
        ext = self.id or extract_item_id(url)
        if not ext:
            raise ValueError("Identifiant introuvable : fournis « id » ou une URL d'annonce Vinted (/items/123…)")
        return RawListing(external_id=ext, title=self.title, price=self.price, url=url, source=source,
                          description=self.description, brand=self.brand, size=self.size,
                          condition=self.condition, color=self.color, photos=[str(p) for p in self.photos],
                          published_at=self.published_at,
                          seller=self.seller.model_dump(exclude_none=True) if self.seller else {},
                          status=self.status, category_hint=self.category_hint)


class IngestIn(BaseModel):
    listings: list[ListingIn] = Field(..., min_length=1, max_length=500)


class LoginIn(BaseModel):
    password: str = Field(..., min_length=1, max_length=200)


class ReferencePriceIn(BaseModel):
    category: str = Field(..., pattern="^(nike_running|nike_tech|essentials)$")
    model_key: str = Field("", max_length=60)
    product_type: str = Field("", max_length=30)
    price: float = Field(..., gt=0, le=10000)
    note: str = Field("", max_length=200)
