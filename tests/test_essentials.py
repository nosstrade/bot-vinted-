import pytest

from backend.analyzers.classifier import classify
from tests.conftest import raw


@pytest.mark.parametrize("title,desc,ptype,is_set", [
    ("Hoodie Essentials Fear of God noir", "taille L", "hoodie", False),
    ("Essentials FOG jogging", "taille M", "pantalon", False),
    ("Fear of god essentials t-shirt 1977", "S", "tshirt", False),
    ("Esentials FOG hoodie + jogging taupe", "taille M", "ensemble", True),
    ("Ensemble Essentials fear of god", "", "ensemble", True),
    ("Sweat Essentials crewneck fear of god", "", "sweat", False),
    ("Essentials fear of god shorts", "", "short", False),
    ("Lot 3 pièces fear of god essentials", "", "lot", False),
])
def test_types(title, desc, ptype, is_set):
    a = classify(raw(title, desc=desc))
    assert a and a.category == "essentials", title
    assert a.product_type == ptype and a.is_set == is_set


def test_other_brand_essentials_rejected():
    assert classify(raw("Nike sportswear essentials hoodie")) is None
    assert classify(raw("Adidas essentials jogging")) is None


def test_collection_and_size():
    a = classify(raw("Essentials 1977 hoodie fear of god", desc="taille XL"))
    assert a.generation == "1977" and a.size == "XL"
    b = classify(raw("Fear of god essentials hoodie FW22", desc="taille S"))
    assert b.generation == "FW22"


def test_set_pieces():
    a = classify(raw("Esentials FOG hoodie + jogging", desc="taille M"))
    assert a.piece_count == 2 and a.size_top == "M" and a.size_bottom == "M"


def test_miscategorized():
    a = classify(raw("Essentials fear of god sweatpants", category_hint="Chaussures"))
    assert a.miscategorized
