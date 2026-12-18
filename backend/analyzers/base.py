"""Structure commune du résultat d'analyse d'une annonce."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from ..scrapers.base_scraper import RawListing
from . import text_utils as tu

CATEGORY_LABELS = {"nike_running": "Nike Running", "nike_tech": "Nike Tech Fleece",
                   "essentials": "Fear of God Essentials"}

PRODUCT_TYPE_LABELS = {
    "chaussures": "Chaussures", "veste": "Veste", "pantalon": "Pantalon", "hoodie": "Hoodie",
    "sweat": "Sweat", "short": "Short", "tshirt": "T-shirt", "long_sleeve": "Manches longues",
    "knit": "Maille", "ensemble": "Ensemble complet", "lot": "Lot", "autre": "Autre",
}


@dataclass
class Analysis:
    category: str
    confidence: float
    model_key: str = ""
    model_name: str = ""
    generation: str = ""
    product_type: str = "autre"
    size: str = ""
    size_top: str = ""
    size_bottom: str = ""
    colors: list[str] = field(default_factory=list)
    condition: str = ""
    has_box: bool | None = None
    is_set: bool = False
    is_lot: bool = False
    piece_count: int = 1
    defects: list[str] = field(default_factory=list)
    demand: float = 0.5
    rarity: float = 0.3
    miscategorized: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def color(self) -> str:
        return ", ".join(self.colors[:2])

    def to_dict(self) -> dict:
        d = asdict(self)
        d["color"] = self.color
        return d


class CategoryAnalyzer:
    category: str = ""
    #: Mots-clés dont la présence dans la catégorie de la source confirme la bonne catégorie
    expected_hints: tuple[str, ...] = ()

    def text_of(self, item: RawListing) -> str:
        return tu.normalize(f"{item.title} {item.brand} {item.description}")

    def analyze(self, item: RawListing) -> Analysis | None:  # pragma: no cover - interface
        raise NotImplementedError

    def common(self, a: Analysis, item: RawListing, text: str) -> Analysis:
        a.condition = tu.parse_condition(item.condition, text)
        a.colors = tu.parse_colors(item.color, tu.normalize(item.title + " " + item.description))
        a.defects = tu.find_defects(tu.normalize(item.description + " " + item.title))
        hint = tu.normalize(item.category_hint)
        if hint and self.expected_hints and not tu.contains_any(hint, self.expected_hints):
            a.miscategorized = True
            a.notes.append(f"Catégorie de la source « {item.category_hint} » incohérente")
        return a
