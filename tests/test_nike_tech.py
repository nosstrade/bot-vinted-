import pytest

from backend.analyzers.classifier import classify
from backend.app_settings import AppConfig
from backend.services.filters import apply_filters
from tests.conftest import raw


@pytest.mark.parametrize("title,desc,ptype,is_set", [
    ("Veste Nike Tech Fleece noir taille L", "vendue seule", "veste", False),
    ("Jogging nike tech fleece bleu marine M", "", "pantalon", False),
    ("Nike Tech Fleece hoodie gris", "", "hoodie", False),
    ("Ensemble Nike Tech Fleece complet", "", "ensemble", True),
    ("Nike tech veste + pantalon noir", "", "ensemble", True),
    ("Survêtement nike tek flece", "", "ensemble", True),
    ("Lot 4 pièces Nike tech", "", "lot", False),
    ("Nike Tech Fleece 1/2 zip", "", "sweat", False),
    ("Nike tech windrunner beige", "", "veste", False),
])
def test_product_types(title, desc, ptype, is_set):
    a = classify(raw(title, desc=desc))
    assert a and a.category == "nike_tech", title
    assert a.product_type == ptype
    assert a.is_set == is_set


def test_set_sizes_and_color():
    a = classify(raw("Ensemble Nike tek fleece gris chiné", desc="veste M pantalon L"))
    assert a.is_set and a.size_top == "M" and a.size_bottom == "L"
    assert a.colors[0] == "gris chiné"


def test_trailing_size():
    assert classify(raw("Jogging nike tech fleece noir M")).size == "M"


def test_generation():
    assert classify(raw("Nike tech fleece hoodie 2016 old season")).generation == "ancienne"
    assert classify(raw("Nike tech fleece veste nouvelle collection")).generation == "nouvelle"


def test_not_tech_shoes():
    assert classify(raw("chaussures nike tech challenge")) is None


def test_budget_not_excluding():
    cfg = AppConfig()
    it = raw("Veste Nike Tech Fleece noir taille M", price=60)
    a = classify(it)
    f = apply_filters(it, a, cfg)
    assert f.passed and f.over_budget  # au-dessus de 45 € : pas exclue, seulement signalée


def test_size_filter():
    cfg = AppConfig()
    it = raw("Veste Nike Tech Fleece noir taille XXL", price=30)
    f = apply_filters(it, classify(it), cfg)
    assert not f.passed and any("taille" in r for r in f.reasons)


def test_category_disable():
    cfg = AppConfig()
    cfg.categories["nike_tech"].enabled = False
    it = raw("Veste Nike Tech Fleece noir taille M", price=30)
    assert not apply_filters(it, classify(it), cfg).passed
    assert classify(it, enabled={"nike_running", "essentials"}) is None
