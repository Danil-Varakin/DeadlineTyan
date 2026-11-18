"""Нормализация строк для сравнения на дубли."""

import re

_SPACES = re.compile(r"\s+")


def clean(text: str) -> str:
    """Обрезать края и схлопнуть повторяющиеся пробелы."""
    return _SPACES.sub(" ", text).strip()


def key(text: str) -> str:
    """Ключ сравнения: «  Мат  Анализ » и «мат анализ» дают одно и то же; ё = е."""
    return clean(text).lower().replace("ё", "е")
