"""Постраничный вывод списков-кнопок."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton

from bot import texts
from bot.keyboards.callbacks import Noop

PER_PAGE = 6


@dataclass(frozen=True, slots=True)
class Page[T]:
    items: Sequence[T]
    page: int
    pages: int


def paginate[T](items: Sequence[T], page: int, per_page: int = PER_PAGE) -> Page[T]:
    pages = max(1, -(-len(items) // per_page))
    page = min(max(page, 0), pages - 1)  # устаревшая кнопка после удаления записей
    start = page * per_page
    return Page(items[start : start + per_page], page, pages)


def pagination_row(page: Page, make: Callable[[int], CallbackData]) -> list[InlineKeyboardButton]:
    """Ряд « 2/5 » — пустой, если страница одна."""
    if page.pages <= 1:
        return []
    row = []
    if page.page > 0:
        row.append(
            InlineKeyboardButton(text=texts.BTN_PREV, callback_data=make(page.page - 1).pack())
        )
    row.append(
        InlineKeyboardButton(
            text=texts.page_counter(page.page, page.pages), callback_data=Noop().pack()
        )
    )
    if page.page < page.pages - 1:
        row.append(
            InlineKeyboardButton(text=texts.BTN_NEXT, callback_data=make(page.page + 1).pack())
        )
    return row
