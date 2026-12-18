"""Configuration chargée depuis les variables d'environnement (.env).

Les secrets ne sont jamais loggés : `safe_dict()` les masque.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent

SECRET_FIELDS = {"discord_bot_token", "dashboard_password", "secret_key", "ingest_api_key",
                 "authorized_feed_token"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT_DIR / ".env"), env_file_encoding="utf-8",
                                      extra="ignore")

    discord_bot_token: str = ""
    discord_guild_id: int | None = None
    discord_user_id: int | None = None
    discord_channel_id: int | None = None

    dashboard_password: str = ""
    secret_key: str = ""
    ingest_api_key: str = ""
    dashboard_host: str = "127.0.0.1"
    dashboard_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    token_ttl_hours: int = 12

    database_url: str = f"sqlite:///{ROOT_DIR / 'data' / 'vinted_bot.db'}"
    data_dir: Path = ROOT_DIR / "data"
    log_level: str = "INFO"

    authorized_feed_url: str = ""
    authorized_feed_token: str = ""

    image_analysis_enabled: bool = False

    backup_keep: int = Field(default=7, ge=1)

    @field_validator("discord_guild_id", "discord_user_id", "discord_channel_id", mode="before")
    @classmethod
    def _empty_to_none(cls, v):
        if v in ("", None):
            return None
        return int(v)

    @field_validator("data_dir", mode="before")
    @classmethod
    def _resolve_dir(cls, v):
        p = Path(v)
        return p if p.is_absolute() else (ROOT_DIR / p).resolve()

    @field_validator("database_url", mode="before")
    @classmethod
    def _resolve_sqlite(cls, v: str):
        # Rend les chemins SQLite relatifs indépendants du répertoire courant.
        if isinstance(v, str) and v.startswith("sqlite:///./"):
            return "sqlite:///" + str((ROOT_DIR / v[len("sqlite:///./"):]).resolve())
        return v

    @property
    def discord_configured(self) -> bool:
        return bool(self.discord_bot_token and self.discord_user_id and self.discord_guild_id
                    and self.discord_channel_id)

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def safe_dict(self) -> dict:
        out = {}
        for k, v in self.model_dump().items():
            out[k] = ("***" if v else "") if k in SECRET_FIELDS else str(v)
        return out


@lru_cache
def get_settings() -> Settings:
    return Settings()
