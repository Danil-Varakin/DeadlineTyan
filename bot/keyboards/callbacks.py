"""Фабрики callback_data. В callback — только короткие id;
pack() сам проверяет лимит 64 байта."""

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData


class Section(StrEnum):
    main = "m"
    disc = "d"
    sched = "s"
    today = "t"
    week = "w"
    lessons = "l"
    dl_menu = "dm"
    deadline = "dl"  # актуальные дедлайны
    archive = "ar"
    archive_filter = "af"


class Nav(CallbackData, prefix="nav"):
    """Экраны и пагинация."""

    section: Section
    page: int = 0
    disc: int = 0  # фильтр по дисциплине (архив)


class Item(CallbackData, prefix="it"):
    """Открыть карточку записи."""

    section: Section
    id: int


class Act(CallbackData, prefix="act"):
    """Админские действия. Любой Act от не-админа отклоняется."""

    section: Section
    action: str  # add / edit / field / del / del_yes
    id: int = 0
    field: str = ""


class Noop(CallbackData, prefix="noop"):
    """Кнопка без действия (счётчик страниц)."""


class Dlg(CallbackData, prefix="g"):
    """Кнопки шагов диалога: выбор, «Пропустить», «Сохранить», «Отмена»."""

    action: str  # cancel / skip / save / wd / disc / fmt / anyway / retime / other
    value: str = ""
