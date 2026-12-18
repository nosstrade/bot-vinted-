import pytest
from fastapi.testclient import TestClient

from backend.api.auth import reset_rate_limit


@pytest.fixture
def client():
    reset_rate_limit()
    from backend.main import create_app
    with TestClient(create_app(autostart_monitor=False)) as c:
        yield c


def _login(c):
    r = c.post("/api/auth/login", json={"password": "test-password-123"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_auth_required(client):
    for path in ("/api/status", "/api/listings", "/api/settings", "/api/stats", "/api/history", "/api/deals"):
        assert client.get(path).status_code == 401, path
    assert client.get("/api/status", headers={"Authorization": "Bearer faux"}).status_code == 401
    assert client.get("/api/health").status_code == 200


def test_login_wrong_and_rate_limit(client):
    for _ in range(5):
        assert client.post("/api/auth/login", json={"password": "mauvais"}).status_code == 401
    assert client.post("/api/auth/login", json={"password": "test-password-123"}).status_code == 429


def test_full_flow(client):
    h = _login(client)
    r = client.post("/api/control/demo", headers=h)
    assert r.status_code == 200 and r.json()["result"]["matched"] > 20
    st = client.get("/api/status", headers=h).json()
    assert st["total_listings"] > 20 and st["opportunities"] > 0
    assert st["discord"]["configured"] is False
    tech = client.get("/api/listings?category=nike_tech&is_set=true", headers=h).json()
    assert tech["total"] >= 1 and all(i["is_set"] for i in tech["items"])
    deals = client.get("/api/deals", headers=h).json()["items"]
    assert deals and deals[0]["score"] >= deals[-1]["score"]
    f = client.get("/api/listings?min_price=20&max_price=40&sort=price", headers=h).json()["items"]
    assert all(20 <= i["price"] <= 40 for i in f)
    assert [i["price"] for i in f] == sorted(i["price"] for i in f)
    d = client.get(f"/api/listings/{deals[0]['id']}", headers=h).json()
    assert d["price_history"] and d["events"]
    stats = client.get("/api/stats", headers=h).json()
    assert stats["listings"] > 20 and sum(stats["per_category"].values()) == stats["listings"]
    csv = client.get("/api/listings/export.csv", headers=h)
    assert csv.status_code == 200 and csv.text.startswith("id;external_id")
    assert client.get("/api/stats/export.csv", headers=h).status_code == 200
    hist = client.get("/api/history", headers=h).json()
    assert hist["events"] and hist["runs"]


def test_settings_update_and_validation(client):
    h = _login(client)
    cfg = client.get("/api/settings", headers=h).json()
    assert cfg["categories"]["nike_tech"]["max_prices"]["veste"] == 45
    cfg["categories"]["nike_tech"]["max_prices"]["veste"] = 50
    cfg["categories"]["essentials"]["enabled"] = False
    r = client.put("/api/settings", json=cfg, headers=h)
    assert r.status_code == 200 and r.json()["categories"]["nike_tech"]["max_prices"]["veste"] == 50
    assert client.get("/api/settings", headers=h).json()["categories"]["essentials"]["enabled"] is False
    cfg["monitoring"]["interval_seconds"] = 1  # < 30 : refusé
    assert client.put("/api/settings", json=cfg, headers=h).status_code == 422
    # catégorie désactivée : les annonces Essentials ne sont plus traitées
    r = client.post("/api/listings/manual", headers=h, json={
        "url": "https://www.vinted.fr/items/4242-hoodie", "title": "Hoodie Essentials Fear of God", "price": 30})
    assert r.json()["matched"] == 0


def test_manual_ingest_and_upload(client):
    h = _login(client)
    body = {"url": "https://www.vinted.fr/items/123456-nike-vomero", "title": "Nike Vomero 5 silver", "price": 35,
            "description": "Très bon état, pointure 42, avec boîte", "photos": ["https://example.com/a.jpg"]}
    r = client.post("/api/listings/manual", json=body, headers=h)
    assert r.status_code == 200 and r.json()["new"] == 1
    r = client.post("/api/listings/manual", json=body, headers=h)
    assert r.json()["new"] == 0  # anti-doublon via l'identifiant extrait de l'URL
    bad = client.post("/api/listings/manual", json={"title": "x", "price": -1}, headers=h)
    assert bad.status_code == 422
    csv = ("id,title,price,size,condition,description\n"
           "9001,Ensemble nike tech fleece gris,40,M,Très bon état,veste M pantalon M\n"
           "9002,Robe zara,10,S,Bon état,\n")
    r = client.post("/api/import/upload", files={"file": ("export.csv", csv, "text/csv")}, headers=h)
    assert r.status_code == 200 and r.json()["new"] == 1 and r.json()["analyzed"] == 2
    assert client.post("/api/import/upload", files={"file": ("x.exe", b"MZ", "application/octet-stream")},
                       headers=h).status_code == 400


def test_ingest_key(client):
    body = {"listings": [{"id": "abc1", "title": "Nike Vomero 5", "price": 40}]}
    assert client.post("/api/ingest", json=body).status_code == 401
    assert client.post("/api/ingest", json=body, headers={"X-Ingest-Key": "mauvaise"}).status_code == 401
    r = client.post("/api/ingest", json=body, headers={"X-Ingest-Key": "test-ingest-key-0123456789"})
    assert r.status_code == 200 and r.json()["new"] == 1


def test_search_links_and_reference_prices(client):
    h = _login(client)
    links = client.get("/api/search-links?category=nike_running", headers=h).json()["links"]
    assert links and all(l["url"].startswith("https://www.vinted.fr/catalog?search_text=") for l in links)
    refs = client.get("/api/reference-prices", headers=h).json()
    assert any(r["category"] == "essentials" for r in refs)
    r = client.put("/api/reference-prices", headers=h,
                   json={"category": "nike_tech", "model_key": "", "product_type": "veste", "price": 60})
    assert r.status_code == 200
    assert client.put("/api/control/pause", headers=h).status_code == 405
    assert client.post("/api/control/pause", headers=h).json()["status"]["running"] is False
