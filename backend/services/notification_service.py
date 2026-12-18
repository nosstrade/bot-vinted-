"""Distribution des alertes : limite horaire, journalisation, file d'attente, réessais.

Le transport (Discord) est injecté via l'interface `Notifier`, ce qui permet de tester
toute la logique sans connexion réelle.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Protocol

from sqlalchemy import func, select

from ..app_settings import load_config
from ..database import session_scope
from ..models import Listing, Notification, utcnow
from .alerts import Alert

log = logging.getLogger(__name__)


class Notifier(Protocol):
    async def send_alert(self, alert: Alert) -> tuple[str, str]:
        """Envoie l'alerte ; retourne (channel_id, message_id). Lève une exception en cas d'échec."""

    def is_ready(self) -> bool: ...


class NullNotifier:
    """Utilisé quand Discord n'est pas configuré : les alertes sont journalisées seulement."""
    def __init__(self):
        self.sent: list[Alert] = []

    def is_ready(self) -> bool:
        return False

    async def send_alert(self, alert: Alert) -> tuple[str, str]:
        self.sent.append(alert)
        return "", ""


def _title(alert: Alert) -> str:
    t = f"[{alert.alert_type}] {alert.listing.get('title', '')[:200]}"
    return f"{t} {alert.key}".strip()


class NotificationService:
    def __init__(self, notifier: Notifier | None = None, retries: int = 3):
        self.notifier: Notifier = notifier or NullNotifier()
        self.queue: asyncio.Queue[tuple[Alert, int]] = asyncio.Queue()
        self.retries = retries
        self._worker: asyncio.Task | None = None

    def set_notifier(self, notifier: Notifier):
        self.notifier = notifier

    def sent_last_hour(self) -> int:
        with session_scope() as s:
            return s.execute(select(func.count(Notification.id)).where(
                Notification.status == "sent", Notification.sent_at >= utcnow() - timedelta(hours=1))).scalar_one()

    async def enqueue(self, alerts: list[Alert]) -> None:
        cfg = load_config().notifications
        # Les alertes prioritaires passent en premier
        for alert in sorted(alerts, key=lambda a: (not a.priority, -a.listing.get("score", 0))):
            with session_scope() as s:
                status = "pending" if cfg.enabled else "skipped"
                n = Notification(listing_id=alert.listing.get("id"), alert_type=alert.alert_type,
                                 status=status, title=_title(alert),
                                 error="" if cfg.enabled else "notifications désactivées")
                s.add(n)
                s.flush()
                nid = n.id
            if cfg.enabled:
                await self.queue.put((alert, nid))

    async def drain_once(self) -> int:
        """Traite la file jusqu'à épuisement (utilisé par le worker et les tests)."""
        done = 0
        while not self.queue.empty():
            alert, nid = await self.queue.get()
            await self._deliver(alert, nid)
            done += 1
            self.queue.task_done()
        return done

    async def _deliver(self, alert: Alert, nid: int):
        cfg = load_config().notifications
        if not alert.priority and self.sent_last_hour() >= cfg.max_per_hour:
            self._mark(nid, "skipped", error=f"limite de {cfg.max_per_hour} notifications/heure atteinte")
            return
        last_err = ""
        for attempt in range(1, self.retries + 1):
            try:
                channel_id, message_id = await self.notifier.send_alert(alert)
                if not self.notifier.is_ready() and not message_id:
                    self._mark(nid, "skipped", error="Discord non connecté : alerte journalisée uniquement")
                    return
                self._mark(nid, "sent", channel_id=channel_id, message_id=message_id)
                with session_scope() as s:
                    l = s.get(Listing, alert.listing.get("id"))
                    if l:
                        l.notified = True
                await asyncio.sleep(cfg.min_interval_seconds)  # espacement : respect des limites Discord
                return
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"[:400]
                log.warning("Échec d'envoi (tentative %s/%s) : %s", attempt, self.retries, last_err)
                await asyncio.sleep(min(30, 2 ** attempt))
        self._mark(nid, "failed", error=last_err)

    @staticmethod
    def _mark(nid: int, status: str, channel_id: str = "", message_id: str = "", error: str = ""):
        with session_scope() as s:
            n = s.get(Notification, nid)
            if n:
                n.status, n.channel_id, n.message_id, n.error = status, channel_id, message_id, error
                if status == "sent":
                    n.sent_at = utcnow()

    async def run_forever(self):
        while True:
            alert, nid = await self.queue.get()
            try:
                await self._deliver(alert, nid)
            except Exception:
                log.exception("Erreur inattendue du worker de notifications")
            finally:
                self.queue.task_done()

    def start(self):
        if self._worker is None or self._worker.done():
            self._worker = asyncio.create_task(self.run_forever(), name="notification-worker")

    async def requeue_pending(self):
        """Au démarrage : renvoie les alertes restées « pending » (interruption précédente)."""
        from .search_service import snapshot
        with session_scope() as s:
            rows = s.execute(select(Notification).where(Notification.status == "pending",
                                                        Notification.created_at >= utcnow() - timedelta(hours=6))).scalars().all()
            items = []
            for n in rows:
                l = s.get(Listing, n.listing_id) if n.listing_id else None
                if l:
                    items.append((Alert(n.alert_type, snapshot(l)), n.id))
                else:
                    n.status, n.error = "failed", "annonce introuvable"
        for item in items:
            await self.queue.put(item)
