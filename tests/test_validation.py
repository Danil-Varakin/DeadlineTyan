from datetime import datetime, time

import pytest

from bot.services import validation
from bot.services.normalize import clean, key
from bot.services.validation import InvalidInput

NOW = datetime(2026, 10, 21, 12, 0)


def test_key_normalization():
    assert key("  Мат  анализ ") == key("мат анализ")
    assert key("Расчёты") == key("расчеты")
    assert clean(" a \n b ") == "a b"


@pytest.mark.parametrize("value", ["9:00-10:30", "09:00–10:30", "09:00 — 10:30", " 9:00 -10:30 "])
def test_time_range_accepts_dashes(value):
    assert validation.time_range(value) == (time(9, 0), time(10, 30))


@pytest.mark.parametrize(
    "value", ["10:30–09:00", "10:00-10:00", "24:00-25:00", "9-10", "09:60-10:00"]
)
def test_time_range_rejects(value):
    with pytest.raises(InvalidInput):
        validation.time_range(value)


def test_due_at():
    assert validation.due_at("25.10.2026 18:00", NOW) == datetime(2026, 10, 25, 18, 0)
    assert validation.due_at("25.10.2026", NOW) == datetime(2026, 10, 25, 23, 59)
    assert validation.due_at("21.10.2026", NOW) == datetime(2026, 10, 21, 23, 59)


@pytest.mark.parametrize(
    "value", ["31.02.2026", "20.10.2026", "21.10.2026 11:59", "2026-10-25", "25.10"]
)
def test_due_at_rejects(value):
    with pytest.raises(InvalidInput):
        validation.due_at(value, NOW)


def test_titles():
    assert validation.discipline_name("  Мат   анализ ") == "Мат анализ"
    for bad in ("", "   ", "/start", "x" * 256):
        with pytest.raises(InvalidInput):
            validation.discipline_name(bad)
    assert validation.deadline_title("x" * 255) == "x" * 255


@pytest.mark.parametrize("value", ["Иванов И.И.", "Петрова-Водкина А. С.", "О'Коннор", "Smith J."])
def test_teacher_ok(value):
    assert validation.teacher(value) == value


@pytest.mark.parametrize("value", ["Иванов 2", "<b>", "Иванов_И", "@ivanov"])
def test_teacher_rejects(value):
    with pytest.raises(InvalidInput):
        validation.teacher(value)


def test_link_and_room():
    assert validation.link("https://meet.example.com/abc") == "https://meet.example.com/abc"
    for bad in ("meet.example.com", "https://a b", "https://", "ftp://x"):
        with pytest.raises(InvalidInput):
            validation.link(bad)
    assert validation.room(" 301 ") == "301"
    with pytest.raises(InvalidInput):
        validation.room("x" * 51)
