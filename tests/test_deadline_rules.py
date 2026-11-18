from datetime import datetime, time
from types import SimpleNamespace

import pytest

from bot.services.deadlines import Urgency, find_duplicates, initial_flags, urgency

NOW = datetime(2026, 10, 21, 12, 0)
CHECK = time(9, 0)


@pytest.mark.parametrize(
    ("due", "expected"),
    [
        (datetime(2026, 10, 21, 12, 30), Urgency.high),  # сегодня
        (datetime(2026, 10, 22, 0, 1), Urgency.high),  # завтра, хоть и через 12 часов
        (datetime(2026, 10, 23, 23, 59), Urgency.medium),  # 2 дня
        (datetime(2026, 10, 28, 9, 0), Urgency.medium),  # 7 дней
        (datetime(2026, 10, 29, 0, 0), Urgency.low),  # 8 дней
        (datetime(2026, 10, 21, 11, 59), None),  # уже прошёл
    ],
)
def test_urgency_uses_calendar_days(due, expected):
    assert urgency(due, NOW, 1, 7) == expected


@pytest.mark.parametrize(
    ("due", "now", "expected"),
    [
        (datetime(2026, 10, 30), NOW, (False, False)),  # далеко
        (datetime(2026, 10, 24), datetime(2026, 10, 21, 8, 0), (False, False)),  # d=3 до 09:00
        (datetime(2026, 10, 24), datetime(2026, 10, 21, 9, 0), (True, False)),  # d=3 после
        (datetime(2026, 10, 23), NOW, (True, False)),  # d=2
        (datetime(2026, 10, 22), datetime(2026, 10, 21, 8, 0), (True, False)),  # d=1 до 09:00
        (datetime(2026, 10, 22), NOW, (True, True)),  # d=1 после
        (datetime(2026, 10, 21, 23, 59), NOW, (True, True)),  # сегодня
    ],
)
def test_initial_flags(due, now, expected):
    assert initial_flags(due, now, CHECK) == expected


def test_find_duplicates():
    lab = SimpleNamespace(title="Лаба  3")
    other = SimpleNamespace(title="Курсовая")
    existing = [(lab, datetime(2026, 10, 25, 18, 0)), (other, datetime(2026, 10, 25, 18, 0))]

    exact = find_duplicates(existing, "лаба 3", datetime(2026, 10, 25, 23, 59))
    assert exact.exact is lab

    similar = find_duplicates(existing, "ЛАБА 3", datetime(2026, 11, 1, 18, 0))
    assert (similar.exact, similar.same_title) == (None, [lab])

    assert find_duplicates(existing, "Лаба 4", datetime(2026, 10, 25, 18, 0)).same_title == []
