"""Module FEAR OF GOD ESSENTIALS : type de pièce, ensembles, collection, nombre de pièces."""
from __future__ import annotations

import re

from ..scrapers.base_scraper import RawListing
from . import text_utils as tu
from .apparel import classify_product
from .base import Analysis, CategoryAnalyzer

DEMAND = {"ensemble": 0.95, "hoodie": 0.9, "pantalon": 0.8, "sweat": 0.7, "short": 0.65,
          "tshirt": 0.6, "long_sleeve": 0.55, "knit": 0.6, "veste": 0.7, "lot": 0.7, "autre": 0.5}
NAMES = {"ensemble": "Ensemble Essentials (hoodie + jogging)", "hoodie": "Essentials Hoodie",
         "pantalon": "Essentials Sweatpants / Jogging", "sweat": "Essentials Crewneck / Sweatshirt",
         "short": "Essentials Shorts", "tshirt": "Essentials T-Shirt", "long_sleeve": "Essentials Long Sleeve",
         "knit": "Essentials Knitwear", "veste": "Essentials Full Zip", "lot": "Lot Essentials",
         "autre": "Fear of God Essentials"}
# Marques qui ont aussi une ligne « Essentials » -> éviter les faux positifs
OTHER_ESSENTIALS_BRANDS = ("nike", "adidas", "puma", "h et m", "hm", "zara", "calvin klein", "tommy",
                           "champion", "under armour", "uniqlo", "primark", "kiabi", "decathlon",
                           "jack et jones", "shein", "asos", "new balance", "levis", "gap", "reebok")


def essentials_collection(text: str) -> str:
    if re.search(r"\b1977\b", text):
        return "1977"
    m = re.search(r"\b(ss|fw|aw|sp|ho)\s?(\d{2})\b", text)
    if m:
        return f"{m.group(1).upper()}{m.group(2)}"
    if re.search(r"\bcore( collection)?\b", text):
        return "Core"
    if re.search(r"\bboxy\b", text):
        return "Boxy"
    years = [y for y in tu.parse_years(text) if 2018 <= y <= 2027]
    if years:
        return str(years[0])
    return ""


class EssentialsAnalyzer(CategoryAnalyzer):
    category = "essentials"
    expected_hints = ("vetements", "sweats", "pull", "survetement", "pantalon", "jogging", "hoodie",
                      "t-shirt", "homme", "femme", "short", "streetwear")

    def analyze(self, item: RawListing) -> Analysis | None:
        title = tu.normalize(item.title + " " + item.brand)
        text = self.text_of(item)
        brand = tu.normalize(item.brand)
        fog = "fear of god" in title or "fear of god" in brand
        ess = "essentials" in title or "essentials" in brand

        if ess and fog:
            conf = 0.95
        elif fog and re.search(r"\b(hoodie|jogging|pantalon|sweat|t-shirt|ensemble|short|tracksuit)\b", title):
            conf = 0.75  # « Fear of God hoodie » : souvent Essentials, à confirmer
        elif ess:
            if any(re.search(rf"\b{b}\b", title + " " + brand) for b in OTHER_ESSENTIALS_BRANDS):
                return None
            if "fear of god" in text:
                conf = 0.85
            elif re.search(r"\b(hoodie|jogging|pantalon|sweat|sweatshirt|t-shirt|ensemble|short|tracksuit|crewneck|1977)\b", title):
                conf = 0.65
            else:
                return None
        else:
            return None

        info = classify_product(title, text)
        a = Analysis(category=self.category, confidence=conf, **info)
        a.model_key = f"ess_{a.product_type}"
        a.model_name = NAMES.get(a.product_type, "Fear of God Essentials")
        a.generation = essentials_collection(text)
        if a.generation == "1977":
            a.model_name += " 1977"
        if re.search(r"\bfull zip\b", title) and a.product_type in ("veste", "hoodie"):
            a.model_name = "Essentials Full Zip Hoodie"
            a.product_type = "hoodie"
            a.model_key = "ess_hoodie"
        a.size = (tu.parse_clothing_size(item.size, text) or tu.trailing_size(tu.normalize(item.title)) or a.size_top
                  or a.size_bottom)
        if a.is_set and not a.size_top and not a.size_bottom and a.size:
            a.size_top = a.size_bottom = a.size
        a.demand = DEMAND.get(a.product_type, 0.5)
        a.rarity = 0.55 if a.generation in ("1977",) or a.generation.startswith(("FW1", "SS1", "FW20", "SS20")) else 0.3
        if conf < 0.8:
            a.notes.append("Marque déduite du titre (« Essentials » sans « Fear of God ») : à vérifier")
        return self.common(a, item, text)
