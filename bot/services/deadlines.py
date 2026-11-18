"""Правила дедлайнов: срочность, начальные флаги напоминаний, поиск дублей.

Все datetime здесь — локальные (TZ конфигурации); «разница в днях» — календарная.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, time
from enum import StrEnum

from bot.db.models import Deadline
from bot.services.normalize import key


class Urgency(StrEnum):
    high = "high"
    medium = "medium"
    low = "low"


def days_left(due_local: datetime, now_local: datetime) -> int:
    return (due_local.date() - now_local.date()).days


def urgency(due_local: datetime, now_local: datetime, high_days: int, medium_days: int):
    """None — дедлайн уже в архиве."""
    if due_local.replace(tzinfo=None) < now_local.replace(tzinfo=None):
        return None
    d = days_left(due_local, now_local)
    if d <= high_days:
        return Urgency.high
    if d <= medium_days:
        return Urgency.medium
    return Urgency.low


def initial_flags(due_local: datetime, now_local: datetime, check_time: time) -> tuple[bool, bool]:
    """(reminded_3d, reminded_1d) для нового дедлайна или нового срока.

    Флаг сразу ставится, если момент напоминания уже прошёл: тогда запоздалого
    «осталось 3 дня» для дедлайна, созданного за день до срока, не будет.
    """
    d = days_left(due_local, now_local)
    check_passed = now_local.time().replace(tzinfo=None) >= check_time

    def passed(interval: int) -> bool:
        return d < interval or (d == interval and check_passed)

    return passed(3), passed(1)


@dataclass(frozen=True, slots=True)
class Duplicates:
    exact: Deadline | None  # то же название и та же дата — не сохраняем
    same_title: list[Deadline]  # то же название, другая дата — спрашиваем


def find_duplicates(
    existing: Iterable[tuple[Deadline, datetime]], title: str, due_local: datetime
) -> Duplicates:
    """existing — дедлайны той же дисциплины с локальными сроками (кроме самого себя)."""
    title_key = key(title)
    same_title = [(d, due) for d, due in existing if key(d.title) == title_key]
    for deadline, due in same_title:
        if due.date() == due_local.date():
            return Duplicates(deadline, [])
    return Duplicates(None, [d for d, _ in same_title])
