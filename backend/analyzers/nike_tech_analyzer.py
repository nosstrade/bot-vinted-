"""Module NIKE TECH FLEECE : type de pièce, ensembles, tailles haut/bas, génération."""
from __future__ import annotations

import re

from ..scrapers.base_scraper import RawListing
from . import text_utils as tu
from .apparel import classify_product
from .base import Analysis, CategoryAnalyzer

# Demande / rareté estimées par type de pièce (modifiable dans le code ; le scoring les pondère)
DEMAND = {"ensemble": 0.95, "veste": 0.85, "pantalon": 0.8, "hoodie": 0.75, "sweat": 0.55,
          "short": 0.55, "lot": 0.7, "autre": 0.5}
TECH_MODEL_NAMES = {"veste": "Nike Tech Fleece Veste / Full Zip", "pantalon": "Nike Tech Fleece Jogger",
                    "hoodie": "Nike Tech Fleece Hoodie", "sweat": "Nike Tech Fleece Crewneck / 1/2 Zip",
                    "short": "Nike Tech Fleece Short", "ensemble": "Ensemble Nike Tech Fleece complet",
                    "lot": "Lot Nike Tech Fleece", "autre": "Nike Tech Fleece"}
OTHER_BRANDS = ("adidas", "puma", "jordan", "under armour", "the north face", "lacoste")


def tech_generation(text: str) -> str:
    years = tu.parse_years(text)
    if re.search(r"\b(old season|ancienne collection|ancienne generation|ancien modele|vintage|"
                 r"first gen|1st gen|og|old gen|ancienne version)\b", text) or any(y <= 2019 for y in years):
        return "ancienne"
    if re.search(r"\b(nouvelle collection|nouvelle generation|new season|nouveau modele|derniere collection|"
                 r"new gen|nouvelle version|2023|2024|2025|2026)\b", text) or any(y >= 2023 for y in years):
        return "nouvelle"
    if any(2020 <= y <= 2022 for y in years):
        return "2020-2022"
    return ""


class NikeTechAnalyzer(CategoryAnalyzer):
    category = "nike_tech"
    expected_hints = ("vetements", "sweats", "pull", "survetement", "pantalon", "jogging", "veste",
                      "hoodie", "sport", "homme", "femme", "manteaux", "vestes")

    def analyze(self, item: RawListing) -> Analysis | None:
        title = tu.normalize(item.title + " " + item.brand)
        text = self.text_of(item)
        brand = tu.normalize(item.brand)
        nike = "nike" in title or "nike" in brand
        if any(b in title for b in OTHER_BRANDS) and not nike:
            return None

        if re.search(r"\btech fleece\b", title):
            conf = 0.95 if nike else 0.85
        elif re.search(r"\bnike tech\b", title) or (nike and re.search(r"\btech\b", title)):
            conf = 0.88
        elif re.search(r"\btech fleece\b", text) and nike:
            conf = 0.7  # mentionné seulement dans la description
        else:
            return None
        # « tech » dans un contexte chaussures/accessoires -> pas Nike Tech Fleece
        if re.search(r"\b(chaussures|baskets|sneakers|pointure|sac|casquette|bonnet|gants)\b", title):
            return None

        info = classify_product(title, text)
        a = Analysis(category=self.category, confidence=conf, **info)
        a.model_key = f"tech_{a.product_type}"
        a.model_name = TECH_MODEL_NAMES.get(a.product_type, "Nike Tech Fleece")
        if re.search(r"\bwindrunner\b", title):
            a.model_name = "Nike Tech Fleece Windrunner" if a.product_type == "veste" else a.model_name
        a.generation = tech_generation(text)
        a.size = (tu.parse_clothing_size(item.size, text) or tu.trailing_size(tu.normalize(item.title)) or a.size_top
                  or a.size_bottom)
        if a.is_set and not a.size_top and not a.size_bottom and a.size:
            a.size_top = a.size_bottom = a.size
        a.demand = DEMAND.get(a.product_type, 0.5)
        a.rarity = 0.6 if a.generation == "ancienne" else 0.35
        if a.product_type == "autre":
            a.confidence = round(a.confidence - 0.15, 2)
            a.notes.append("Type de pièce non identifié")
        return self.common(a, item, text)
