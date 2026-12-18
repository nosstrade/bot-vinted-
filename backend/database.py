"""Moteur SQLAlchemy (SQLite par défaut, compatible PostgreSQL via DATABASE_URL)."""
from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

log = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


_engine = None
_SessionLocal = None


def _make_engine(url: str):
    kwargs = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if url.startswith("sqlite:///"):
            Path(url[len("sqlite:///"):]).parent.mkdir(parents=True, exist_ok=True)
    eng = create_engine(url, future=True, pool_pre_ping=True, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _pragma(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    return eng


def configure(url: str | None = None):
    """(Re)configure le moteur — utilisé par les tests avec une base temporaire."""
    global _engine, _SessionLocal
    _engine = _make_engine(url or get_settings().database_url)
    _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _engine


def get_engine():
    if _engine is None:
        configure()
    return _engine


def init_db():
    from . import models  # noqa: F401  (enregistre les tables)
    Base.metadata.create_all(get_engine())


@contextmanager
def session_scope():
    if _SessionLocal is None:
        configure()
    s = _SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def get_db():
    """Dépendance FastAPI."""
    if _SessionLocal is None:
        configure()
    s = _SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def backup_sqlite(keep: int | None = None) -> Path | None:
    """Sauvegarde à chaud de la base SQLite (API backup de sqlite3)."""
    s = get_settings()
    url = str(get_engine().url)
    if not url.startswith("sqlite:///"):
        log.info("Sauvegarde automatique disponible uniquement pour SQLite (utiliser pg_dump).")
        return None
    src_path = url[len("sqlite:///"):]
    dest_dir = s.data_dir / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"vinted_bot_{datetime.now():%Y%m%d_%H%M%S}.db"
    with sqlite3.connect(src_path) as src, sqlite3.connect(dest) as dst:
        src.backup(dst)
    backups = sorted(dest_dir.glob("vinted_bot_*.db"))
    for old in backups[: max(0, len(backups) - (keep or s.backup_keep))]:
        old.unlink(missing_ok=True)
    log.info("Sauvegarde créée : %s", dest.name)
    return dest
