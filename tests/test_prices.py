import pytest

from backend.analyzers.price_analyzer import (SOURCE_LISTED, SOURCE_LISTED_RELAXED, SOURCE_NONE,
                                              SOURCE_REFERENCE, compare)
from backend.analyzers.classifier import classify
from backend.app_settings import AppConfig
from backend.database import session_scope
from backend.models import ReferencePrice
from backend.services.deal_scoring import label_for, score_listing
from backend.services.search_service import SearchService
from tests.conftest import raw


async def _seed(svc, title, prices, desc="Très bon état, pointure 43"):
    await svc.process([raw(title, price=p, desc=desc) for p in prices])


async def test_listed_comparables_median():
    svc = SearchService(image_analysis=False)
    await _seed(svc, "Nike Vomero 5 gris", [60, 70, 80, 75, 65])
    with session_scope() as s:
        c = compare(s, price=35, category="nike_running", model_key="vomero_5", generation="5",
                    product_type="chaussures", condition="very_good")
    assert c.source == SOURCE_LISTED and c.count == 5
    assert c.median == 70 and c.mean == 70
    assert c.gap_eur == -35 and c.gap_pct == -50.0
    assert c.sold_prices_available is False  # jamais présenté comme prix de vente


async def test_generations_are_not_compared():
    svc = SearchService(image_analysis=False)
    await _seed(svc, "Nike Pegasus 40", [40, 42, 44, 46])
    with session_scope() as s:
        c = compare(s, price=50, category="nike_running", model_key="pegasus", generation="41",
                    product_type="chaussures", condition="very_good")
    assert c.source == SOURCE_REFERENCE  # aucune Pegasus 41 -> pas de comparaison avec les 40


async def test_relaxed_condition_adjusted():
    svc = SearchService(image_analysis=False)
    await _seed(svc, "Nike Vomero 5", [100, 100, 100], desc="Neuf avec étiquette, pointure 42")
    with session_scope() as s:
        c = compare(s, price=50, category="nike_running", model_key="vomero_5", generation="5",
                    product_type="chaussures", condition="good")
    assert c.source == SOURCE_LISTED_RELAXED
    assert c.median == pytest.approx(100 * 0.85 / 1.3, abs=0.1)


def test_reference_and_none():
    with session_scope() as s:
        c = compare(s, price=30, category="nike_tech", model_key="tech_veste", generation="",
                    product_type="veste", condition="very_good")
        assert c.source == SOURCE_REFERENCE and c.median == 55
        for r in s.query(ReferencePrice).all():
            s.delete(r)
        s.flush()
        c2 = compare(s, price=30, category="nike_tech", model_key="tech_veste", generation="",
                     product_type="veste", condition="very_good")
        assert c2.source == SOURCE_NONE and c2.gap_pct is None


def test_outliers_trimmed():
    from backend.analyzers.price_analyzer import _trim_outliers
    assert 900 not in _trim_outliers([60, 62, 65, 70, 68, 900])


def test_score_labels():
    assert label_for(95) == "Opportunité exceptionnelle"
    assert label_for(80) == "Très bonne opportunité"
    assert label_for(65) == "Opportunité intéressante"
    assert label_for(45) == "Annonce moyenne"
    assert label_for(10) == "Peu intéressante"


def _score(title, price, gap, risk="low", desc=""):
    cfg = AppConfig()
    a = classify(raw(title, price=price, desc=desc))
    return score_listing(price=price, a=a, cfg=cfg.categories[a.category], gap_pct=gap, comparable_count=6,
                         comparable_source=SOURCE_LISTED, photo_quality=0.8, risk_level=risk)


def test_score_monotonic_price():
    s_cheap = _score("Nike Vomero 5 gris", 35, -50, desc="très bon état pointure 42").score
    s_market = _score("Nike Vomero 5 gris", 70, 0, desc="très bon état pointure 42").score
    s_expensive = _score("Nike Vomero 5 gris", 90, 30, desc="très bon état pointure 42").score
    assert s_cheap >= 90 > s_market > s_expensive
    assert s_market < 60  # au prix du marché : pas une opportunité


def test_set_bonus_only_if_price_good():
    good = _score("Ensemble Nike Tech Fleece", 45, -50, desc="taille M très bon état")
    bad = _score("Ensemble Nike Tech Fleece", 110, 15, desc="taille M très bon état")
    assert any("Ensemble" in x["reason"] for x in good.adjustments)
    assert not any("Ensemble" in x["reason"] for x in bad.adjustments)


def test_risk_and_defects_penalty():
    base = _score("Nike Vomero 5", 40, -40, desc="très bon état pointure 42").score
    risky = _score("Nike Vomero 5", 40, -40, risk="high", desc="très bon état pointure 42").score
    defect = _score("Nike Vomero 5", 40, -40, desc="très bon état pointure 42, petite tache et un trou").score
    assert risky < base and defect < base
    no_defect = _score("Nike Vomero 5", 40, -40, desc="très bon état, aucune tache, pointure 42").score
    assert no_defect == base  # négation « aucune tache » comprise


async def test_risk_signals():
    from backend.analyzers.authenticity_analyzer import assess
    it = raw("Nike Alphafly", price=25, desc="photo internet, paiement whatsapp", photos=["x"],
             seller={"login": "new", "reviews_count": 0})
    r = assess(it, classify(it), -80)
    codes = {s["code"] for s in r.signals}
    assert r.level == "high"
    assert {"price_very_low", "generic_photos", "off_platform", "one_photo", "seller_new"} <= codes
    assert all(s["explanation"] for s in r.signals)
    ok = raw("Nike Vomero 5 gris", price=60, desc="très bon état pointure 42, avec boîte")
    assert assess(ok, classify(ok), -10).level == "low"
