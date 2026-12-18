"""Détection des annonces suspectes.

Produit des SIGNAUX de risque expliqués. Ne certifie jamais l'authenticité ni la contrefaçon :
le niveau de risque indique seulement s'il faut vérifier l'annonce avant d'acheter.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..scrapers.base_scraper import RawListing
from . import text_utils as tu
from .base import Analysis

RISK_LABELS = {"low": "Risque faible", "verify": "Vérification recommandée", "high": "Risque élevé"}

FAKE_WORDS = (r"\b(replica|replique|copie|fake|contrefacon|1:1|aaa|unauthorized|inspired|inspire|"
              r"style nike|type nike|facon nike|sans marque|pas original|non original|reproduction|"
              r"high quality copy|mirror|reps?)\b")
GENERIC_PHOTO_WORDS = r"\b(photo internet|photos internet|photo du site|photo non contractuelle|photos non contractuelles|image google|stock photo)\b"
OFF_PLATFORM = r"\b(whatsapp|paypal ami|paypal amis|virement|lydia|hors vinted|en dehors de vinted|telegram|snapchat|mon numero|06\d{8}|07\d{8})\b"


@dataclass
class RiskReport:
    level: str = "low"
    score: float = 0.0
    signals: list[dict] = field(default_factory=list)

    def add(self, code: str, weight: float, explanation: str):
        self.signals.append({"code": code, "weight": weight, "explanation": explanation})
        self.score += weight

    def finalize(self) -> "RiskReport":
        self.score = round(min(self.score, 1.0), 2)
        self.level = "high" if self.score >= 0.6 else "verify" if self.score >= 0.3 else "low"
        return self

    @property
    def label(self) -> str:
        return RISK_LABELS[self.level]


def assess(item: RawListing, a: Analysis, gap_pct: float | None, image_report: dict | None = None) -> RiskReport:
    r = RiskReport()
    text = tu.normalize(f"{item.title} {item.description}")

    if gap_pct is not None:
        if gap_pct <= -70:
            r.add("price_very_low", 0.45, f"Prix inférieur de {abs(gap_pct):.0f} % aux comparables : "
                                         "anormalement bas, risque d'arnaque ou de contrefaçon")
        elif gap_pct <= -55:
            r.add("price_low", 0.2, f"Prix inférieur de {abs(gap_pct):.0f} % aux comparables : à vérifier")
    if item.price < 8:
        r.add("price_tiny", 0.25, f"Prix très faible ({item.price:.0f} €) pour cette catégorie")

    if re.search(FAKE_WORDS, text):
        r.add("fake_words", 0.7, "Le titre ou la description contient un terme associé aux contrefaçons "
                                 "(réplique, copie, 1:1, inspired…)")
    if re.search(GENERIC_PHOTO_WORDS, text):
        r.add("generic_photos", 0.35, "La description indique des photos non réelles (internet / non contractuelles)")
    if re.search(OFF_PLATFORM, text):
        r.add("off_platform", 0.5, "Demande de paiement ou de contact hors plateforme : risque d'arnaque")

    if len(item.photos) == 0:
        r.add("no_photo", 0.3, "Aucune photo fournie")
    elif len(item.photos) == 1:
        r.add("one_photo", 0.12, "Une seule photo : impossible de vérifier les détails (étiquettes, semelle…)")

    missing = []
    if not a.size:
        missing.append("taille/pointure")
    if not a.condition:
        missing.append("état")
    if len(item.description) < 15:
        missing.append("description")
    if missing:
        r.add("missing_info", 0.06 * len(missing), "Informations manquantes : " + ", ".join(missing))

    if a.miscategorized:
        r.add("miscategorized", 0.08, "Catégorie de l'annonce incohérente avec le produit (peut aussi être "
                                      "une opportunité mal référencée)")

    brand = tu.normalize(item.brand)
    expected = "fear of god" if a.category == "essentials" else "nike"
    if brand and expected not in brand and not (a.category == "essentials" and "essentials" in brand):
        r.add("brand_mismatch", 0.25, f"Marque indiquée « {item.brand} » différente du produit détecté")

    seller = item.seller or {}
    rating = seller.get("rating")
    reviews = seller.get("reviews_count")
    if reviews is not None and int(reviews) == 0:
        r.add("seller_new", 0.12, "Vendeur sans aucune évaluation")
    if rating is not None and reviews and int(reviews) >= 3 and float(rating) < 3.5:
        r.add("seller_low_rating", 0.25, f"Note vendeur faible ({float(rating):.1f}/5)")
    if seller.get("account_age_days") is not None and int(seller["account_age_days"]) < 14:
        r.add("seller_recent", 0.12, "Compte vendeur créé très récemment")

    if image_report:
        if image_report.get("generic_photo_suspected"):
            r.add("img_generic", 0.2, "Photo unique au style catalogue : possible photo non réelle")
        if image_report.get("color_mismatch"):
            r.add("img_color_mismatch", 0.2, "Les couleurs des photos ne correspondent pas à la couleur annoncée")
        if image_report.get("blurry", 0) and image_report.get("blurry") == image_report.get("analyzed"):
            r.add("img_blurry", 0.12, "Toutes les photos analysées sont floues")

    return r.finalize()
