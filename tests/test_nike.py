import pytest

from backend.analyzers.classifier import classify
from tests.conftest import raw


@pytest.mark.parametrize("title,desc,model,gen,size", [
    ("Nike Vomero 5 silver", "pointure 42", "vomero_5", "5", "42"),
    ("Nike Vomeor5 taille 42,5", "", "vomero_5", "5", "42.5"),          # faute + collé + virgule
    ("vomero 5 argent", "taille 44", "vomero_5", "5", "44"),             # sans « nike »
    ("Nike Vomero 18 neuves", "EU 43", "vomero_18", "18", "43"),
    ("Nike Vomero Plus", "pointure 41", "vomero_plus", "", "41"),
    ("Nike Pegasus 40 noir", "pointure 43", "pegasus", "40", "43"),     # 40 = génération, pas pointure
    ("Nike Pegasus Turbo 2", "44", "pegasus_turbo", "2", "44"),
    ("Nike ZoomX Vaporfly Next% 2", "45", "vaporfly", "2", "45"),
    ("Alpha fly 3", "pointure 42", "alphafly", "3", "42"),
    ("Nike Streakfly", "pointure 40", "streakfly", "", "40"),
    ("Nike Zoom Fly 5", "43", "zoom_fly", "5", "43"),
    ("Nike Invincible Run 3", "44", "invincible", "3", "44"),
    ("Nike P6000 blanc", "taille 42", "p6000", "", "42"),
    ("Nike Initiator", "pointure 39", "initiator", "", "39"),
    ("Nike Free Run 5.0", "pointure 42", "free_run", "5.0", "42"),
    ("Baskets Nike running vintage", "pointure 42", "running_vintage", "", "42"),
    ("Nike V2K Run", "pointure 38", "v2k_run", "", "38"),
])
def test_models(title, desc, model, gen, size):
    a = classify(raw(title, desc=desc))
    assert a and a.category == "nike_running"
    assert a.model_key == model
    assert a.generation == gen
    assert a.size == size


def test_generations_not_mixed():
    a17 = classify(raw("Nike Vomero 17"))
    a18 = classify(raw("Nike Vomero 18"))
    assert a17.model_key != a18.model_key


def test_box_condition_color():
    a = classify(raw("Nike Vomero 5 gris", desc="Très bon état, avec boîte d'origine, pointure 43"))
    assert a.has_box is True and a.condition == "very_good" and "gris" in a.colors
    b = classify(raw("Nike Pegasus 41", desc="sans boite, comme neuf"))
    assert b.has_box is False and b.condition == "very_good"


def test_rejects_apparel_and_other_brands():
    assert classify(raw("Short Nike running dri-fit")) is None
    assert classify(raw("Asics Gel Kayano running")) is None
    assert classify(raw("Robe Zara")) is None


def test_model_in_description_only():
    a = classify(raw("Baskets Nike", desc="Ce sont des vomero 5 portées deux fois, pointure 42"))
    assert a and a.model_key == "vomero_5" and a.confidence < 0.95
