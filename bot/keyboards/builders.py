"""Клавиатуры экранов. Админские кнопки — только UX: защита в фильтре IsAdmin."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot import texts
from bot.db.models import Discipline
from bot.keyboards.callbacks import Act, Item, Nav, Section
from bot.keyboards.pagination import Page, pagination_row


def _button(text: str, data) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data.pack())


def menu_button() -> InlineKeyboardButton:
    return _button(texts.BTN_MENU, Nav(section=Section.main))


def main_menu() -> InlineKeyboardMarkup:
    """Главное меню одинаковое для всех ролей."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_button(texts.BTN_DISCIPLINES, Nav(section=Section.disc))],
            [_button(texts.BTN_SCHEDULE, Nav(section=Section.sched))],
            [_button(texts.BTN_DEADLINES, Nav(section=Section.dl_menu))],
        ]
    )


def disciplines_list(page: Page[Discipline], is_admin: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for discipline in page.items:
        builder.row(_button(discipline.name, Item(section=Section.disc, id=discipline.id)))
    if row := pagination_row(page, lambda p: Nav(section=Section.disc, page=p)):
        builder.row(*row)
    if is_admin:
        builder.row(_button(texts.BTN_ADD, Act(section=Section.disc, action="add")))
    builder.row(menu_button())
    return builder.as_markup()


def discipline_card(discipline_id: int, is_admin: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if is_admin:
        builder.row(
            _button(texts.BTN_EDIT, Act(section=Section.disc, action="edit", id=discipline_id)),
            _button(texts.BTN_DELETE, Act(section=Section.disc, action="del", id=discipline_id)),
        )
    builder.row(_button(texts.BTN_BACK, Nav(section=Section.disc)))
    return builder.as_markup()


def schedule_menu(is_admin: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        _button(texts.BTN_TODAY, Nav(section=Section.today)),
        _button(texts.BTN_WEEK, Nav(section=Section.week)),
    )
    if is_admin:
        builder.row(
            _button(texts.BTN_ALL_LESSONS, Nav(section=Section.lessons)),
            _button(texts.BTN_ADD, Act(section=Section.lessons, action="add")),
        )
    builder.row(menu_button())
    return builder.as_markup()


def deadlines_menu(is_admin: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        _button(texts.BTN_ACTUAL, Nav(section=Section.deadline)),
        _button(texts.BTN_ARCHIVE, Nav(section=Section.archive)),
    )
    if is_admin:
        builder.row(_button(texts.BTN_ADD, Act(section=Section.deadline, action="add")))
    builder.row(menu_button())
    return builder.as_markup()


def back_to(section: Section) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_button(texts.BTN_BACK, Nav(section=section))]])
