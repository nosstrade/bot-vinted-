from sqlalchemy import select

from backend.database import session_scope
from backend.models import Listing, ListingEvent, Notification, PriceHistory
from backend.services.notification_service import NotificationService, NullNotifier
from backend.services.search_service import SearchService
from tests.conftest import raw


async def test_same_listing_not_duplicated_or_renotified():
    svc = SearchService(image_analysis=False)
    it = raw("Ensemble Nike tek fleece gris chiné", price=40, desc="veste M pantalon M, très bon état", ext="555")
    r1 = await svc.process([it])
    assert r1.new == 1 and len(r1.alerts) == 1
    ns = NotificationService(NullNotifier())
    await ns.enqueue(r1.alerts)
    r2 = await svc.process([raw("Ensemble Nike tek fleece gris chiné", price=40,
                                desc="veste M pantalon M, très bon état", ext="555")])
    assert r2.new == 0 and r2.alerts == []
    with session_scope() as s:
        assert s.query(Listing).count() == 1


async def test_price_drop_alert_once():
    svc = SearchService(image_analysis=False)
    ns = NotificationService(NullNotifier())
    mk = lambda p: raw("Nike Vomero 5 gris", price=p, desc="très bon état, pointure 42", ext="777")
    r1 = await svc.process([mk(60)])
    await ns.enqueue(r1.alerts)
    r2 = await svc.process([mk(45)])
    drops = [a for a in r2.alerts if a.alert_type == "price_drop"]
    assert len(drops) == 1 and drops[0].old_price == 60 and drops[0].listing["price"] == 45
    await ns.enqueue(r2.alerts)
    r3 = await svc.process([mk(45)])   # même prix : rien
    assert r3.alerts == [] and r3.updated == 0
    with session_scope() as s:
        l = s.execute(select(Listing)).scalar_one()
        assert l.initial_price == 60 and l.price == 45
        assert [p.price for p in s.query(PriceHistory).order_by(PriceHistory.id)] == [60, 45]
        assert {e.kind for e in s.query(ListingEvent)} == {"created", "price_drop"}


async def test_status_change_tracked_and_excluded():
    svc = SearchService(image_analysis=False)
    await svc.process([raw("Nike Vomero 5 gris", price=40, ext="888")])
    await svc.process([raw("Nike Vomero 5 gris", price=40, ext="888", status="sold")])
    with session_scope() as s:
        l = s.execute(select(Listing)).scalar_one()
        assert l.status == "sold" and not l.passes_filters
        assert s.query(ListingEvent).filter_by(kind="status").count() == 1


async def test_repost_detected():
    svc = SearchService(image_analysis=False)
    seller = {"login": "same", "rating": 5, "reviews_count": 10}
    await svc.process([raw("Nike Vomero 5 gris", price=40, ext="1", seller=dict(seller))])
    await svc.process([raw("Nike Vomero 5 gris", price=38, ext="2", seller=dict(seller))])
    with session_scope() as s:
        l = s.execute(select(Listing).where(Listing.external_id == "2")).scalar_one()
        assert any(sig["code"] == "repost" for sig in l.risk_signals)


async def test_notification_logged_and_rate_limited():
    from backend.app_settings import load_config, save_config
    cfg = load_config()
    cfg.notifications.max_per_hour = 1
    cfg.notifications.min_interval_seconds = 0.5
    save_config(cfg)

    class FakeDiscord:
        def __init__(self):
            self.sent = []
        def is_ready(self):
            return True
        async def send_alert(self, alert):
            self.sent.append(alert)
            return "333", str(1000 + len(self.sent))

    svc = SearchService(image_analysis=False)
    res = await svc.process([raw("Ensemble Nike tek fleece gris", price=40, desc="veste M pantalon M très bon état"),
                             raw("Veste Nike Tech Fleece noir taille M", price=25, desc="très bon état")])
    for a in res.alerts:
        a.priority = False
    fake = FakeDiscord()
    ns = NotificationService(fake)
    await ns.enqueue(res.alerts)
    await ns.drain_once()
    assert len(fake.sent) == 1
    with session_scope() as s:
        st = sorted(n.status for n in s.query(Notification))
        assert st == ["sent", "skipped"]
        sent = s.query(Notification).filter_by(status="sent").one()
        assert sent.message_id == "1001" and sent.channel_id == "333"


async def test_failed_delivery_retried_then_failed():
    class Broken:
        def is_ready(self):
            return True
        async def send_alert(self, alert):
            raise ConnectionError("discord down")
    svc = SearchService(image_analysis=False)
    res = await svc.process([raw("Veste Nike Tech Fleece noir taille M", price=20, desc="très bon état")])
    ns = NotificationService(Broken(), retries=1)
    await ns.enqueue(res.alerts)
    await ns.drain_once()
    with session_scope() as s:
        n = s.query(Notification).one()
        assert n.status == "failed" and "discord down" in n.error
