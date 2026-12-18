"""Paramètres métier modifiables depuis le dashboard (persistés en base, validés par Pydantic)."""
from __future__ import annotations

import threading

from pydantic import BaseModel, Field, field_validator

from .analyzers.text_utils import CLOTHING_SIZES, CONDITIONS
from .services.keywords import DEFAULT_KEYWORDS

DEFAULT_COLORS = ["noir", "gris chiné", "gris foncé", "gris clair", "anthracite", "bleu marine", "bleu",
                  "beige", "kaki", "vert", "bordeaux", "blanc"]


class Weights(BaseModel):
    """Pondération du score (normalisée automatiquement)."""
    price: float = Field(0.40, ge=0)
    condition: float = Field(0.15, ge=0)
    demand: float = Field(0.15, ge=0)
    rarity: float = Field(0.08, ge=0)
    photos: float = Field(0.07, ge=0)
    reliability: float = Field(0.10, ge=0)
    color: float = Field(0.05, ge=0)


class CategoryConfig(BaseModel):
    enabled: bool = True
    min_score: int = Field(60, ge=0, le=100)
    min_price: float = Field(0, ge=0)
    #: prix maximum par type de pièce (« default » pour les autres)
    max_prices: dict[str, float] = Field(default_factory=dict)
    sizes: list[str] = Field(default_factory=list)        # vide = toutes
    preferred_colors: list[str] = Field(default_factory=list)
    strict_colors: bool = False                           # True = exclure les autres couleurs
    conditions: list[str] = Field(default_factory=list)   # vide = tous
    models: list[str] = Field(default_factory=list)       # vide = tous (model_key)
    product_types: list[str] = Field(default_factory=list)
    generations: list[str] = Field(default_factory=list)
    only_sets: bool = False
    set_bonus: int = Field(8, ge=0, le=30)
    weights: Weights = Field(default_factory=Weights)
    keywords: list[str] = Field(default_factory=list)     # recherches (liens Vinted générés)
    priority: int = Field(1, ge=1, le=5)

    @field_validator("conditions")
    @classmethod
    def _cond(cls, v):
        bad = [c for c in v if c not in CONDITIONS]
        if bad:
            raise ValueError(f"États inconnus : {bad}. Valeurs possibles : {CONDITIONS}")
        return v

    def max_price_for(self, product_type: str, model_key: str = "") -> float | None:
        for k in (model_key, product_type, "default"):
            if k and k in self.max_prices:
                return self.max_prices[k]
        return None


class MonitoringConfig(BaseModel):
    running: bool = True
    interval_seconds: int = Field(300, ge=30, le=86400)
    max_concurrent_sources: int = Field(2, ge=1, le=10)
    max_items_per_run: int = Field(200, ge=1, le=5000)
    max_age_days: int = Field(30, ge=1, le=365)


class NotificationConfig(BaseModel):
    enabled: bool = True
    max_per_hour: int = Field(30, ge=1, le=500)
    priority_mention_score: int = Field(90, ge=0, le=101)  # mention @toi -> notification push
    notify_price_drops: bool = True
    min_price_drop_pct: float = Field(10, ge=0, le=100)
    notify_sets: bool = True
    notify_verify: bool = True
    min_interval_seconds: float = Field(1.5, ge=0.5, le=60)


class AppConfig(BaseModel):
    monitoring: MonitoringConfig = Field(default_factory=MonitoringConfig)
    notifications: NotificationConfig = Field(default_factory=NotificationConfig)
    exceptional_override_score: int = Field(90, ge=0, le=101)
    exclude_keywords: list[str] = Field(default_factory=lambda: ["replica", "réplique", "copie", "fake",
                                                                 "contrefaçon", "inspired", "style nike"])
    min_comparables: int = Field(3, ge=1, le=50)
    comparable_window_days: int = Field(90, ge=7, le=730)
    categories: dict[str, CategoryConfig] = Field(default_factory=lambda: default_categories())

    @field_validator("categories")
    @classmethod
    def _cats(cls, v):
        for k in ("nike_running", "nike_tech", "essentials"):
            v.setdefault(k, default_categories()[k])
        return v


def default_categories() -> dict[str, CategoryConfig]:
    return {
        "nike_running": CategoryConfig(
            max_prices={"default": 90, "vomero_5": 80, "pegasus": 50, "alphafly": 130, "vaporfly": 110},
            sizes=[], preferred_colors=["argent", "gris", "blanc", "noir"],
            weights=Weights(price=0.40, condition=0.17, demand=0.18, rarity=0.08, photos=0.07,
                            reliability=0.10, color=0.0),
            set_bonus=0, priority=1, keywords=list(DEFAULT_KEYWORDS["nike_running"])),
        "nike_tech": CategoryConfig(
            max_prices={"veste": 45, "pantalon": 35, "hoodie": 40, "ensemble": 75, "sweat": 40,
                        "short": 25, "lot": 90, "default": 45},
            sizes=["S", "M", "L"], preferred_colors=list(DEFAULT_COLORS),
            weights=Weights(price=0.40, condition=0.15, demand=0.13, rarity=0.07, photos=0.07,
                            reliability=0.10, color=0.08),
            set_bonus=10, priority=1, keywords=list(DEFAULT_KEYWORDS["nike_tech"])),
        "essentials": CategoryConfig(
            max_prices={"hoodie": 65, "pantalon": 55, "ensemble": 100, "sweat": 55, "tshirt": 30,
                        "short": 35, "long_sleeve": 35, "knit": 70, "veste": 70, "lot": 120, "default": 60},
            sizes=list(CLOTHING_SIZES[1:7]), preferred_colors=["noir", "beige", "gris", "gris chiné", "kaki",
                                                               "blanc", "marron"],
            weights=Weights(price=0.38, condition=0.20, demand=0.13, rarity=0.06, photos=0.07,
                            reliability=0.10, color=0.06),
            set_bonus=10, priority=1, keywords=list(DEFAULT_KEYWORDS["essentials"])),
    }


# --------------------------------------------------------------------- persistance
_lock = threading.Lock()
_cache: AppConfig | None = None
KEY = "app_config"


def load_config(force: bool = False) -> AppConfig:
    global _cache
    with _lock:
        if _cache is not None and not force:
            return _cache
        from .database import session_scope
        from .models import AppSetting
        with session_scope() as s:
            row = s.get(AppSetting, KEY)
            _cache = AppConfig.model_validate(row.value) if row else AppConfig()
        return _cache


def save_config(cfg: AppConfig) -> AppConfig:
    global _cache
    from .database import session_scope
    from .models import AppSetting
    cfg = AppConfig.model_validate(cfg.model_dump())
    with _lock:
        with session_scope() as s:
            row = s.get(AppSetting, KEY)
            if row:
                row.value = cfg.model_dump()
            else:
                s.add(AppSetting(key=KEY, value=cfg.model_dump()))
        _cache = cfg
    return cfg


def reset_cache():
    global _cache
    with _lock:
        _cache = None
