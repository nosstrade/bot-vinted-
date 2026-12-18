"""Module NIKE RUNNING : reconnaissance des modèles, générations, pointure, boîte."""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..scrapers.base_scraper import RawListing
from . import text_utils as tu
from .base import Analysis, CategoryAnalyzer


@dataclass(frozen=True)
class ShoeModel:
    key: str
    name: str
    pattern: str            # regex sur le texte normalisé
    demand: float           # demande estimée 0..1
    rarity: float           # rareté 0..1
    gen_pattern: str = ""   # regex capturant la génération (groupe 1)
    nike_specific: bool = True  # nom propre à Nike (pas besoin du mot « nike »)


# Ordre important : du plus spécifique au plus générique.
MODELS: list[ShoeModel] = [
    ShoeModel("vomero_plus", "Nike Vomero Plus", r"\bvomero plus\b", 0.85, 0.55),
    ShoeModel("vomero_roam", "Nike Vomero Roam", r"\bvomero roam\b", 0.75, 0.5),
    ShoeModel("vomero_5", "Nike Vomero 5", r"\bvomero 5\b(?!\.\d| ?\d)", 0.97, 0.6),
    ShoeModel("vomero_18", "Nike Vomero 18", r"\bvomero 18\b", 0.8, 0.45),
    ShoeModel("vomero_17", "Nike Vomero 17", r"\bvomero 17\b", 0.75, 0.4),
    ShoeModel("vomero", "Nike Vomero (autre version)", r"\bvomero\b", 0.75, 0.45, r"\bvomero (\d{1,2})\b"),
    ShoeModel("alphafly", "Nike Alphafly", r"\balphafly\b", 0.85, 0.7, r"\balphafly (?:next )?(\d)\b"),
    ShoeModel("vaporfly", "Nike ZoomX Vaporfly", r"\bvaporfly\b", 0.85, 0.65, r"\bvaporfly (?:next )?(\d)\b"),
    ShoeModel("streakfly", "Nike Streakfly", r"\bstreakfly\b", 0.7, 0.55, r"\bstreakfly (\d)\b"),
    ShoeModel("pegasus_turbo", "Nike Pegasus Turbo", r"\bpegasus turbo\b", 0.8, 0.55, r"\bpegasus turbo (\d)\b"),
    ShoeModel("pegasus_trail", "Nike Pegasus Trail", r"\bpegasus trail\b", 0.6, 0.35, r"\bpegasus trail (\d)\b"),
    ShoeModel("pegasus_plus", "Nike Pegasus Plus", r"\bpegasus plus\b", 0.7, 0.45),
    ShoeModel("pegasus_premium", "Nike Pegasus Premium", r"\bpegasus premium\b", 0.75, 0.5),
    ShoeModel("pegasus_2005", "Nike Air Pegasus 2005", r"\bpegasus 2005\b|\bpegasus 2k5\b", 0.8, 0.6),
    ShoeModel("pegasus", "Nike Pegasus", r"\bpegasus\b", 0.7, 0.3, r"\bpegasus (\d{2})\b"),
    ShoeModel("zoom_fly", "Nike Zoom Fly", r"\bzoom fly\b", 0.65, 0.4, r"\bzoom fly (\d)\b", False),
    ShoeModel("invincible", "Nike Invincible Run", r"\binvincible\b", 0.75, 0.4, r"\binvincible (?:run )?(\d)\b"),
    ShoeModel("infinity", "Nike React Infinity Run", r"\binfinity\b", 0.55, 0.3, r"\binfinity (?:run )?(?:flyknit )?(\d)\b"),
    ShoeModel("structure", "Nike Structure", r"\bstructure\b", 0.55, 0.3, r"\bstructure (\d{2})\b", False),
    ShoeModel("free_run", "Nike Free Run", r"\bfree (?:run|rn)\b|\bnike free\b", 0.55, 0.35, r"\bfree (?:run|rn) (\d(?:\.\d)?)\b", False),
    ShoeModel("p6000", "Nike P-6000", r"\bp-6000\b", 0.8, 0.4),
    ShoeModel("initiator", "Nike Initiator", r"\binitiator\b", 0.7, 0.45, "", False),
    ShoeModel("v2k_run", "Nike V2K Run", r"\bv ?2 ?k\b", 0.75, 0.4),
    ShoeModel("zoom_2k", "Nike Zoom 2K", r"\bzoom 2 ?k\b", 0.55, 0.35),
    ShoeModel("spiridon", "Nike Air Zoom Spiridon", r"\bspiridon\b", 0.7, 0.6),
    ShoeModel("ghost_racer", "Nike Air Ghost Racer", r"\bghost racer\b", 0.6, 0.6),
    ShoeModel("tempo", "Nike Air Zoom Tempo", r"\bzoom tempo\b|\btempo next\b", 0.6, 0.5),
    ShoeModel("winflo", "Nike Winflo", r"\bwinflo\b", 0.4, 0.2, r"\bwinflo (\d{1,2})\b"),
    ShoeModel("react", "Nike React (running)", r"\breact\b", 0.5, 0.3, "", False),
    ShoeModel("revolution", "Nike Revolution", r"\brevolution\b", 0.25, 0.1, r"\brevolution (\d)\b", False),
    ShoeModel("downshifter", "Nike Downshifter", r"\bdownshifter\b", 0.25, 0.1, r"\bdownshifter (\d{1,2})\b"),
    ShoeModel("air_zoom", "Nike Air Zoom (running)", r"\bair zoom\b|\bzoom\b", 0.55, 0.35, "", False),
    ShoeModel("running_vintage", "Nike Running vintage / rétro",
              r"\b(running|run|runner)\b.*\b(vintage|retro|old school|y2k|90s|2000s|og)\b|"
              r"\b(vintage|retro|old school|y2k)\b.*\b(running|run|runner)\b", 0.6, 0.55, "", False),
    ShoeModel("running_other", "Nike Running (modèle non identifié)",
              r"\b(running|run|runner|course a pied|trail|marathon)\b", 0.45, 0.25, "", False),
]
MODELS_BY_KEY = {m.key: m for m in MODELS}

SHOE_HINTS = ("chaussures", "chaussure", "baskets", "basket", "sneakers", "sneaker", "pointure", "shoes",
              "trainers", "running shoes", "semelle")
APPAREL_WORDS = ("tech fleece", "hoodie", "jogging", "pantalon", "veste", "short", "shorts", "t-shirt",
                 "legging", "brassiere", "sweatshirt", "sweat", "survetement", "debardeur", "casquette",
                 "chaussettes", "ensemble", "windrunner", "jacket", "tracksuit", "maillot", "crewneck")
OTHER_BRANDS = ("adidas", "asics", "new balance", "puma", "hoka", "saucony", "brooks", "mizuno",
                "salomon", "on cloud", "reebok", "under armour", "jordan")


class NikeRunningAnalyzer(CategoryAnalyzer):
    category = "nike_running"
    expected_hints = ("chaussures", "baskets", "sneakers", "running", "sport", "shoes")

    def analyze(self, item: RawListing) -> Analysis | None:
        title = tu.normalize(item.title + " " + item.brand)
        text = self.text_of(item)
        brand = tu.normalize(item.brand)
        nike = "nike" in title or "nike" in brand or (" nike " in f" {text} " and len(text) < 400)

        model = next((m for m in MODELS if re.search(m.pattern, title)), None)
        from_desc = False
        if model is None:
            # Le modèle peut être cité seulement dans la description (titre imprécis)
            model = next((m for m in MODELS if m.nike_specific and re.search(m.pattern, text)), None)
            from_desc = model is not None
        if model is None:
            return None

        has_shoe_hint = tu.contains_any(text, SHOE_HINTS)
        apparel_in_title = tu.contains_any(title, APPAREL_WORDS)
        if apparel_in_title and not has_shoe_hint:
            return None  # vêtement Nike Running, pas une chaussure
        if any(b in title for b in OTHER_BRANDS) and "nike" not in title:
            return None

        if model.nike_specific:
            conf = 0.95 if nike else 0.8
        elif nike:
            conf = 0.85 if model.key not in ("running_other", "air_zoom", "react") else 0.65
        else:
            return None  # modèle générique sans mention de Nike -> trop ambigu
        if model.key == "running_other" and not has_shoe_hint:
            conf -= 0.15
        if from_desc:
            conf -= 0.15

        a = Analysis(category=self.category, confidence=round(min(conf, 0.99), 2), model_key=model.key,
                     model_name=model.name, product_type="chaussures", demand=model.demand,
                     rarity=model.rarity)
        if from_desc:
            a.notes.append("Modèle identifié uniquement dans la description (titre imprécis)")
        a.generation = self._generation(model, title, text)
        model_numbers = set(re.findall(r"\b(\d{1,4})\b", re.search(model.pattern, text).group(0)
                                       if re.search(model.pattern, text) else ""))
        if a.generation:
            model_numbers.add(a.generation.split()[-1])
        a.size = tu.parse_shoe_size(item.size, text, model_numbers)
        a.has_box = tu.parse_has_box(text)
        if "silver" in title or "argent" in title:
            a.notes.append("Coloris argent (très recherché sur Vomero 5)")
        return self.common(a, item, text)

    @staticmethod
    def _generation(model: ShoeModel, title: str, text: str) -> str:
        if model.key in ("vomero_5", "vomero_17", "vomero_18"):
            return model.key.split("_")[1]
        if not model.gen_pattern:
            return ""
        for src in (title, text):
            m = re.search(model.gen_pattern, src)
            if m:
                return m.group(1)
        return ""
