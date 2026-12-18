"""Interface commune des sources de données.

Toute source (fichier, flux HTTP autorisé, saisie manuelle…) produit des `RawListing`.
Le reste du projet ne dépend que de cette interface : changer de source ne modifie pas
l'analyse, le scoring ni les notifications.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class RawListing:
    external_id: str
    title: str
    price: float
    url: str = ""
    source: str = "vinted"
    description: str = ""
    currency: str = "EUR"
    brand: str = ""
    size: str = ""
    condition: str = ""
    color: str = ""
    photos: list[str] = field(default_factory=list)
    published_at: datetime | None = None
    seller: dict[str, Any] = field(default_factory=dict)
    status: str = "available"
    category_hint: str = ""   # catégorie indiquée par la source (pour détecter les erreurs de catégorie)

    def __post_init__(self):
        self.external_id = str(self.external_id).strip()
        self.title = (self.title or "").strip()[:300]
        self.description = (self.description or "").strip()[:5000]
        try:
            self.price = round(float(str(self.price).replace(",", ".").replace("€", "").strip()), 2)
        except (TypeError, ValueError):
            raise ValueError(f"Prix invalide pour l'annonce {self.external_id!r}: {self.price!r}")
        if self.price < 0 or self.price > 100_000:
            raise ValueError(f"Prix hors limites pour l'annonce {self.external_id!r}")
        if not self.external_id:
            raise ValueError("Identifiant d'annonce manquant")
        if self.published_at and self.published_at.tzinfo:
            self.published_at = self.published_at.astimezone(timezone.utc).replace(tzinfo=None)
        self.photos = [p for p in (self.photos or []) if isinstance(p, str) and p][:20]
        self.status = (self.status or "available").lower()


class BaseSource(abc.ABC):
    """Une source de données autorisée."""

    name: str = "base"
    description: str = ""

    @abc.abstractmethod
    def is_configured(self) -> bool:
        """La source est-elle utilisable (configuration présente) ?"""

    @abc.abstractmethod
    async def fetch(self, limit: int = 200) -> list[RawListing]:
        """Retourne les nouvelles annonces disponibles (au plus `limit`)."""

    def info(self) -> dict:
        return {"name": self.name, "description": self.description, "configured": self.is_configured()}
