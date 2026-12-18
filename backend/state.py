"""Objets partagés de l'application (monitor, notifications, bot Discord)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class AppState:
    monitor: Any = None
    notifications: Any = None
    discord: Any = None


state = AppState()
