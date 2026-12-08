"""Конфигурация из переменных окружения и .env (pydantic-settings)."""

from datetime import time
from functools import lru_cache
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import NegativeInt, PositiveInt, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DbSettings(BaseSettings):
    """Минимум для работы с БД — без токена, чтобы Alembic запускался без него."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    db_path: str = "data/bot.db"

    @property
    def db_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.db_path}"


class Settings(DbSettings):
    bot_token: SecretStr
    mode: Literal["dev", "prod"] = "prod"
    proxy_url: str | None = None  # используется только при mode=dev

    timezone: str = "Europe/Moscow"  # не TZ: эта переменная системная
    deadline_check_time: time = time(9, 0)
    lesson_remind_minutes: int = 15
    urgency_high_days: int = 1
    urgency_medium_days: int = 7

    initial_admin_ids: list[PositiveInt] = []  # выставить is_admin при старте
    allowed_user_ids: list[PositiveInt] = []
    allowed_group_id: NegativeInt | None = None
    log_dir: str = "logs"

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, value: str) -> str:
        ZoneInfo(value)  # бросит ошибку на неизвестной зоне — лучше при старте, чем в 09:00
        return value

    @field_validator("proxy_url")
    @classmethod
    def _empty_proxy_is_none(cls, value: str | None) -> str | None:
        return value or None

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def effective_proxy(self) -> str | None:
        """Прокси только в dev: в prod он игнорируется, даже если задан."""
        return self.proxy_url if self.mode == "dev" else None


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
