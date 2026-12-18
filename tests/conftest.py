import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Environnement de test isolé (jamais le vrai .env)
os.environ.update({
    "DISCORD_BOT_TOKEN": "", "DISCORD_GUILD_ID": "111111111111111111",
    "DISCORD_USER_ID": "222222222222222222", "DISCORD_CHANNEL_ID": "333333333333333333",
    "DASHBOARD_PASSWORD": "test-password-123", "SECRET_KEY": "test-secret-key-0123456789abcdef",
    "INGEST_API_KEY": "test-ingest-key-0123456789", "IMAGE_ANALYSIS_ENABLED": "false",
    "AUTHORIZED_FEED_URL": "",
})


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    from backend import app_settings, config, database
    config.get_settings.cache_clear()
    database.configure(f"sqlite:///{tmp_path / 'test.db'}")
    database.init_db()
    app_settings.reset_cache()
    from backend.analyzers.price_analyzer import seed_reference_prices
    with database.session_scope() as s:
        seed_reference_prices(s)
    yield
    app_settings.reset_cache()
    config.get_settings.cache_clear()


def raw(title, price=30, desc="", ext=None, **kw):
    from backend.scrapers.base_scraper import RawListing
    raw.counter = getattr(raw, "counter", 0) + 1
    return RawListing(external_id=ext or f"t{raw.counter}", title=title, price=price, description=desc,
                      url=f"https://www.vinted.fr/items/{ext or raw.counter}", photos=kw.pop("photos", ["a", "b", "c"]),
                      seller=kw.pop("seller", {"login": f"s{raw.counter}", "rating": 4.9, "reviews_count": 30}), **kw)
