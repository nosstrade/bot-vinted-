"""Logs sécurisés : masque tout token/secret qui apparaîtrait dans un message."""
from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler

from .config import get_settings

# Format de token de bot Discord : trois segments base64 séparés par des points.
_DISCORD_TOKEN_RE = re.compile(r"[MNO][A-Za-z\d_-]{20,}\.[A-Za-z\d_-]{4,}\.[A-Za-z\d_-]{20,}")


class RedactingFilter(logging.Filter):
    def __init__(self, secrets: list[str]):
        super().__init__()
        self.secrets = [s for s in secrets if s and len(s) >= 6]

    def redact(self, text: str) -> str:
        for s in self.secrets:
            text = text.replace(s, "***REDACTED***")
        return _DISCORD_TOKEN_RE.sub("***REDACTED***", text)

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        record.msg = self.redact(msg)
        record.args = ()
        return True


def setup_logging() -> None:
    s = get_settings()
    root = logging.getLogger()
    if getattr(root, "_vinted_configured", False):
        return
    root.setLevel(s.log_level.upper())
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    redact = RedactingFilter([s.discord_bot_token, s.dashboard_password, s.secret_key,
                              s.ingest_api_key, s.authorized_feed_token])
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    log_dir = s.data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    handlers.append(RotatingFileHandler(log_dir / "bot.log", maxBytes=2_000_000, backupCount=3,
                                        encoding="utf-8"))
    for h in handlers:
        h.setFormatter(fmt)
        h.addFilter(redact)
        root.addHandler(h)
    root._vinted_configured = True  # type: ignore[attr-defined]
