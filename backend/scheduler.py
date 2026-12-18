"""Surveillance périodique des sources autorisées (asynchrone, configurable)."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

from .app_settings import load_config, save_config
from .config import get_settings
from .database import backup_sqlite
from .models import utcnow
from .scrapers.authorized_sources import (DemoSource, FileImportSource, HttpJsonSource,
                                          ManualQueueSource)
from .scrapers.base_scraper import BaseSource, RawListing
from .services.notification_service import NotificationService
from .services.search_service import BatchResult, SearchService

log = logging.getLogger(__name__)


class Monitor:
    def __init__(self, notifications: NotificationService, sources: list[BaseSource] | None = None,
                 search: SearchService | None = None):
        self.manual = ManualQueueSource()
        self.sources: list[BaseSource] = sources if sources is not None else [
            FileImportSource(), HttpJsonSource(), self.manual]
        if self.manual not in self.sources:
            self.sources.append(self.manual)
        self.demo = DemoSource()
        self.search = search or SearchService()
        self.notifications = notifications
        self.last_run: datetime | None = None
        self.last_result: dict = {}
        self.last_error: str = ""
        self.cycles = 0
        self._task: asyncio.Task | None = None
        self._wake = asyncio.Event()
        self._lock = asyncio.Lock()
        self._last_backup: datetime | None = None
        self.started_at = utcnow()

    # --------------------------------------------------------------- contrôle
    @property
    def running(self) -> bool:
        return load_config().monitoring.running

    def set_running(self, value: bool):
        cfg = load_config()
        cfg.monitoring.running = value
        save_config(cfg)
        if value:
            self._wake.set()

    def trigger_now(self):
        self._wake.set()

    # --------------------------------------------------------------- cycle
    async def run_cycle(self, include_demo: bool = False) -> BatchResult:
        async with self._lock:
            cfg = load_config()
            sem = asyncio.Semaphore(cfg.monitoring.max_concurrent_sources)
            sources = [s for s in self.sources if s.is_configured()]
            if include_demo:
                sources.append(self.demo)

            async def fetch(src: BaseSource) -> tuple[str, list[RawListing]]:
                async with sem:
                    try:
                        return src.name, await src.fetch(cfg.monitoring.max_items_per_run)
                    except Exception as exc:
                        log.error("Source %s en erreur : %s", src.name, exc)
                        self.last_error = f"{src.name}: {exc}"
                        return src.name, []

            total = BatchResult()
            for name, items in await asyncio.gather(*(fetch(s) for s in sources)):
                if not items:
                    continue
                res = await self.search.process(items, source=name)
                await self.notifications.enqueue(res.alerts)
                for k in ("fetched", "analyzed", "matched", "new", "updated", "opportunities"):
                    setattr(total, k, getattr(total, k) + getattr(res, k))
                total.errors += res.errors
                total.alerts += res.alerts
            self.last_run = utcnow()
            self.last_result = total.to_dict()
            self.cycles += 1
            self._maybe_backup()
            return total

    async def ingest(self, items: list[RawListing], source: str = "manual") -> BatchResult:
        """Traitement immédiat d'annonces envoyées par le dashboard / l'API."""
        async with self._lock:
            res = await self.search.process(items, source=source)
        await self.notifications.enqueue(res.alerts)
        return res

    def _maybe_backup(self):
        if self._last_backup and utcnow() - self._last_backup < timedelta(hours=24):
            return
        try:
            backup_sqlite(get_settings().backup_keep)
            self._last_backup = utcnow()
        except Exception as exc:
            log.error("Sauvegarde impossible : %s", exc)

    async def loop(self):
        log.info("Surveillance démarrée")
        while True:
            try:
                if self.running:
                    res = await self.run_cycle()
                    if res.fetched:
                        log.info("Cycle : %s", res.to_dict())
            except Exception as exc:
                self.last_error = str(exc)
                log.exception("Erreur de cycle")
            interval = load_config().monitoring.interval_seconds
            self._wake.clear()
            try:
                await asyncio.wait_for(self._wake.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass

    def start(self):
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self.loop(), name="monitor-loop")

    async def stop(self):
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass

    def status(self) -> dict:
        cfg = load_config()
        return {
            "running": cfg.monitoring.running,
            "interval_seconds": cfg.monitoring.interval_seconds,
            "last_run": self.last_run.isoformat() if self.last_run else None,
            "last_result": self.last_result, "last_error": self.last_error, "cycles": self.cycles,
            "started_at": self.started_at.isoformat(),
            "sources": [s.info() for s in self.sources],
            "categories": {k: c.enabled for k, c in cfg.categories.items()},
            "queue_size": self.notifications.queue.qsize(),
        }
