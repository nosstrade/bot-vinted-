import json

import httpx

from backend.scrapers.authorized_sources import FileImportSource, HttpJsonSource, parse_payload
from backend.scrapers.vinted_client import extract_item_id, from_record, search_url


def test_vinted_helpers():
    assert extract_item_id("https://www.vinted.fr/items/4567890123-nike-vomero-5?ref=x") == "4567890123"
    assert extract_item_id("https://example.com") is None
    u = search_url("nike vomero 5", price_to=80)
    assert u.startswith("https://www.vinted.fr/catalog?search_text=nike+vomero+5") and "price_to=80" in u


def test_vinted_json_shape():
    rec = {"id": 123, "title": "Nike Tech", "price": {"amount": "35.0", "currency_code": "EUR"},
           "brand_title": "Nike", "size_title": "M", "status": "Très bon état", "photo": {"url": "https://x/p.jpg"},
           "user": {"login": "bob"}, "url": "https://www.vinted.fr/items/123-nike"}
    r = from_record(rec)
    assert (r.external_id, r.price, r.brand, r.size, r.condition, r.photos, r.seller["login"]) == \
        ("123", 35.0, "Nike", "M", "Très bon état", ["https://x/p.jpg"], "bob")


def test_parse_errors_reported():
    items, errors = parse_payload(json.dumps([{"id": "1", "title": "ok", "price": 10},
                                              {"id": "2", "title": "bad", "price": "abc"}]))
    assert len(items) == 1 and len(errors) == 1


async def test_file_import(tmp_path):
    inbox, done = tmp_path / "in", tmp_path / "done"
    inbox.mkdir()
    (inbox / "a.json").write_text(json.dumps({"items": [{"id": "1", "title": "Nike Vomero 5", "price": 50}]}))
    src = FileImportSource(inbox, done)
    items = await src.fetch()
    assert len(items) == 1 and not list(inbox.iterdir()) and len(list(done.iterdir())) == 1
    assert await src.fetch() == []


async def test_http_source_with_mock_transport():
    def handler(request: httpx.Request):
        assert request.headers["Authorization"] == "Bearer tok"
        return httpx.Response(200, json={"items": [{"id": "9", "title": "Nike Pegasus 41", "price": 30}]})
    src = HttpJsonSource("https://feed.example/items", "tok", transport=httpx.MockTransport(handler))
    items = await src.fetch()
    assert items[0].external_id == "9"
    rate = HttpJsonSource("https://feed.example", "", transport=httpx.MockTransport(lambda r: httpx.Response(429)))
    assert await rate.fetch() == []
    assert HttpJsonSource("", "").is_configured() is False


async def test_image_analysis_local(tmp_path):
    from PIL import Image, ImageFilter, ImageDraw
    from backend.analyzers.image_analyzer import analyze_photos
    sharp = Image.new("RGB", (400, 400), (20, 20, 20))
    d = ImageDraw.Draw(sharp)
    for x in range(0, 400, 8):
        d.line([(x, 0), (x, 400)], fill=(230, 230, 230), width=2)
    sharp.save(tmp_path / "sharp.png")
    sharp.filter(ImageFilter.GaussianBlur(12)).save(tmp_path / "blur.png")
    Image.new("RGB", (400, 400), (25, 35, 70)).save(tmp_path / "navy.png")
    rep = await analyze_photos([str(tmp_path / "sharp.png"), str(tmp_path / "blur.png")], ["noir"])
    assert rep.analyzed == 2 and rep.blurry == 1 and rep.confidence == "moyenne"
    rep2 = await analyze_photos([str(tmp_path / "navy.png")], ["rouge"])
    assert rep2.color_mismatch and "bleu marine" in rep2.dominant_colors
