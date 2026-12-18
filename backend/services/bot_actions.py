"""Actions déclenchées par le bot Discord. Chaque action re-vérifie l'autorisation côté backend."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import or_, select

from ..analyzers.text_utils import normalize
from ..app_settings import load_config
from ..config import Settings, get_settings
from ..database import session_scope
from ..models import Listing, utcnow
from ..notifications.security import assert_owner
from ..scrapers.vinted_client import search_url
from .search_service import snapshot
from .stats_service import compute_stats


class BotActions:
    def __init__(self, monitor, settings: Settings | None = None):
        self.monitor = monitor
        self.settings = settings or get_settings()

    def _check(self, user_id, guild_id):
        assert_owner(user_id, guild_id, self.settings)

    def start(self, user_id, guild_id) -> dict:
        self._check(user_id, guild_id)
        self.monitor.set_running(True)
        self.monitor.trigger_now()
        return self.monitor.status()

    def pause(self, user_id, guild_id) -> dict:
        self._check(user_id, guild_id)
        self.monitor.set_running(False)
        return self.monitor.status()

    def resume(self, user_id, guild_id) -> dict:
        return self.start(user_id, guild_id)

    def status(self, user_id, guild_id) -> dict:
        self._check(user_id, guild_id)
        st = self.monitor.status()
        with session_scope() as s:
            st["total_listings"] = s.query(Listing).count()
        return st

    def latest(self, user_id, guild_id, category: str | None = None, limit: int = 10,
               min_score: int = 0, days: int = 7, order: str = "date") -> list[dict]:
        self._check(user_id, guild_id)
        with session_scope() as s:
            q = select(Listing).where(Listing.first_seen >= utcnow() - timedelta(days=days),
                                      Listing.status == "available")
            if category:
                q = q.where(Listing.category == category)
            if min_score:
                q = q.where(Listing.score >= min_score, Listing.passes_filters.is_(True))
            q = q.order_by(Listing.score.desc() if order == "score" else Listing.first_seen.desc())
            return [snapshot(l) for l in s.execute(q.limit(max(1, min(limit, 25)))).scalars()]

    def deals(self, user_id, guild_id, category: str | None = None, limit: int = 10) -> list[dict]:
        cfg = load_config()
        min_score = min(c.min_score for c in cfg.categories.values())
        return self.latest(user_id, guild_id, category, limit, min_score=min_score, days=7, order="score")

    def stats(self, user_id, guild_id, days: int = 7) -> dict:
        self._check(user_id, guild_id)
        with session_scope() as s:
            return compute_stats(s, days=days)

    def settings_summary(self, user_id, guild_id) -> dict:
        self._check(user_id, guild_id)
        return load_config().model_dump()

    def search(self, user_id, guild_id, query: str, category: str | None = None, limit: int = 10) -> dict:
        """Recherche dans les annonces déjà collectées + liens Vinted à ouvrir manuellement.
        Déclenche aussi un cycle immédiat des sources autorisées configurées."""
        self._check(user_id, guild_id)
        terms = [t for t in normalize(query).split() if len(t) >= 2][:6]
        with session_scope() as s:
            q = select(Listing).where(Listing.status == "available")
            if category:
                q = q.where(Listing.category == category)
            for t in terms:
                like = f"%{t}%"
                q = q.where(or_(Listing.title.ilike(like), Listing.model_name.ilike(like),
                                Listing.model_key.ilike(like), Listing.color.ilike(like)))
            results = [snapshot(l) for l in s.execute(q.order_by(Listing.score.desc()).limit(limit)).scalars()]
        self.monitor.trigger_now()
        return {"results": results, "vinted_link": search_url(query),
                "note": "Résultats issus des annonces déjà collectées par les sources autorisées."}
