"""Types d'alertes et instantané d'annonce transmis aux notificateurs."""
from __future__ import annotations

from dataclasses import dataclass, field

ALERT_TYPES = {
    "exceptional": ("🚨", "OPPORTUNITÉ EXCEPTIONNELLE"),
    "very_good": ("🔥", "TRÈS BONNE AFFAIRE"),
    "interesting": ("✨", "NOUVELLE ANNONCE INTÉRESSANTE"),
    "set": ("🧩", "ENSEMBLE COMPLET DÉTECTÉ"),
    "price_drop": ("📉", "BAISSE DE PRIX"),
    "verify": ("⚠️", "ANNONCE À VÉRIFIER"),
}


@dataclass
class Alert:
    alert_type: str
    listing: dict                     # instantané sérialisable de l'annonce
    priority: bool = False            # True => mention / notification push
    old_price: float | None = None
    key: str = ""                     # clé de déduplication complémentaire (ex : prix après baisse)
    tags: list[str] = field(default_factory=list)

    @property
    def emoji(self) -> str:
        return ALERT_TYPES.get(self.alert_type, ("🔔", ""))[0]

    @property
    def headline(self) -> str:
        return ALERT_TYPES.get(self.alert_type, ("", "ALERTE"))[1]
