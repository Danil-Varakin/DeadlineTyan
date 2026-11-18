"""Единственный источник «сейчас». В тестах подменяется (FixedClock).

Хранение — naive UTC, показ и расчёты — в часовом поясе конфигурации.
"""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo


class Clock:
    def __init__(self, tz: ZoneInfo) -> None:
        self.tz = tz

    def now(self) -> datetime:
        """Текущее время в TZ конфигурации (aware)."""
        return datetime.now(self.tz)

    def today(self) -> date:
        return self.now().date()

    def utcnow(self) -> datetime:
        """Текущее время для записи в БД (naive UTC)."""
        return self.to_utc(self.now())

    def to_utc(self, local: datetime) -> datetime:
        """Локальное время (aware или naive в TZ конфигурации) → naive UTC для БД."""
        if local.tzinfo is None:
            local = local.replace(tzinfo=self.tz)
        return local.astimezone(UTC).replace(tzinfo=None)

    def to_local(self, utc_naive: datetime) -> datetime:
        """Naive UTC из БД → aware время в TZ конфигурации."""
        return utc_naive.replace(tzinfo=UTC).astimezone(self.tz)
