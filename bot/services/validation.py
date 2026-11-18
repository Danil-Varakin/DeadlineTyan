"""Проверка пользовательского ввода. Каждая функция возвращает очищенное значение
или бросает InvalidInput с понятным пользователю объяснением."""

import re
from datetime import date, datetime, time

from bot import texts
from bot.services.normalize import clean

NAME_MAX = 255
TEACHER_MAX = 255
ROOM_MAX = 50
LINK_MAX = 512
DESCRIPTION_MAX = 1000

_TEACHER = re.compile(r"^[^\W\d_]+(?:[ .\-'’][^\W\d_]*)*\.?$")
_TIME_RANGE = re.compile(r"^(\d{1,2}):(\d{2})\s*[-–—]\s*(\d{1,2}):(\d{2})$")
_DATE = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+(\d{1,2}):(\d{2}))?$")
_LINK = re.compile(r"^https?://\S+$", re.IGNORECASE)
END_OF_DAY = time(23, 59)


class InvalidInput(ValueError):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _text(value: str, max_len: int) -> str:
    value = clean(value)
    if not value:
        raise InvalidInput(texts.ERR_EMPTY)
    if len(value) > max_len:
        raise InvalidInput(texts.err_too_long(max_len))
    return value


def _title(value: str, max_len: int) -> str:
    value = _text(value, max_len)
    if value.startswith("/"):
        raise InvalidInput(texts.ERR_SLASH)
    return value


def discipline_name(value: str) -> str:
    return _title(value, NAME_MAX)


def deadline_title(value: str) -> str:
    return _title(value, NAME_MAX)


def teacher(value: str) -> str:
    value = _text(value, TEACHER_MAX)
    if not _TEACHER.match(value):
        raise InvalidInput(texts.ERR_TEACHER)
    return value


def _time(hours: str, minutes: str) -> time:
    h, m = int(hours), int(minutes)
    if h > 23 or m > 59:
        raise InvalidInput(texts.ERR_TIME_FORMAT)
    return time(h, m)


def time_range(value: str) -> tuple[time, time]:
    """«09:00–10:30»; принимаем -, – и — и часы без ведущего нуля."""
    match = _TIME_RANGE.match(clean(value))
    if not match:
        raise InvalidInput(texts.ERR_TIME_FORMAT)
    start = _time(match[1], match[2])
    end = _time(match[3], match[4])
    if end <= start:
        raise InvalidInput(texts.ERR_TIME_ORDER)
    return start, end


def room(value: str) -> str:
    return _text(value, ROOM_MAX)


def link(value: str) -> str:
    value = value.strip()
    if not _LINK.match(value) or value.lower() in ("http://", "https://"):
        raise InvalidInput(texts.ERR_LINK)
    if len(value) > LINK_MAX:
        raise InvalidInput(texts.err_too_long(LINK_MAX))
    return value


def due_at(value: str, now_local: datetime) -> datetime:
    """«ДД.ММ.ГГГГ ЧЧ:ММ» или «ДД.ММ.ГГГГ» (→ 23:59). Возвращает naive локальное время."""
    match = _DATE.match(clean(value))
    if not match:
        raise InvalidInput(texts.ERR_DATE_FORMAT)
    try:
        day = date(int(match[3]), int(match[2]), int(match[1]))
    except ValueError:
        raise InvalidInput(texts.ERR_DATE_INVALID) from None
    moment = _time(match[4], match[5]) if match[4] else END_OF_DAY
    result = datetime.combine(day, moment)
    if result < now_local.replace(tzinfo=None, second=0, microsecond=0):
        raise InvalidInput(texts.ERR_DATE_PAST)
    return result


def description(value: str) -> str:
    return _text(value, DESCRIPTION_MAX)
