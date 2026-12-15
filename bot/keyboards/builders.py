"""Клавиатуры экранов. Админские кнопки — только UX: защита в фильтре IsAdmin."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot import texts
from bot.db.models import FORMAT_OFFLINE, FORMAT_ONLINE, Discipline
from bot.keyboards.callbacks import Act, Dlg, Item, Nav, Section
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


# --- Диалоги ---


def _dlg(text: str, action: str, value: str = "") -> InlineKeyboardButton:
    return _button(text, Dlg(action=action, value=value))


def cancel() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_dlg(texts.BTN_CANCEL, "cancel")]])


def skip_cancel() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_dlg(texts.BTN_SKIP, "skip"), _dlg(texts.BTN_CANCEL, "cancel")]]
    )


def confirm() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_dlg(texts.BTN_SAVE, "save"), _dlg(texts.BTN_CANCEL, "cancel")]]
    )


def weekdays() -> InlineKeyboardMarkup:
    days = [_dlg(name, "wd", str(num)) for num, name in texts.WEEKDAYS_SHORT.items()]
    return InlineKeyboardMarkup(
        inline_keyboard=[days[:4], days[4:], [_dlg(texts.BTN_CANCEL, "cancel")]]
    )


def discipline_choice(disciplines: list[Discipline]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for discipline in disciplines:
        builder.button(
            text=discipline.name, callback_data=Dlg(action="disc", value=str(discipline.id))
        )
    builder.adjust(2)
    builder.row(_dlg(texts.BTN_CANCEL, "cancel"))
    return builder.as_markup()


def no_disciplines() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_button(texts.BTN_ADD_DISCIPLINE, Act(section=Section.disc, action="add"))],
            [_dlg(texts.BTN_CANCEL, "cancel")],
        ]
    )


def lesson_format() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _dlg(texts.BTN_OFFLINE, "fmt", FORMAT_OFFLINE),
                _dlg(texts.BTN_ONLINE, "fmt", FORMAT_ONLINE),
            ],
            [_dlg(texts.BTN_CANCEL, "cancel")],
        ]
    )


def lesson_exists() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_dlg(texts.BTN_CHANGE_TIME, "retime"), _dlg(texts.BTN_CANCEL, "cancel")]]
    )


def lesson_overlaps() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_dlg(texts.BTN_SAVE_ANYWAY, "anyway")],
            [_dlg(texts.BTN_CHANGE_TIME, "retime"), _dlg(texts.BTN_CANCEL, "cancel")],
        ]
    )


def other_task() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_dlg(texts.BTN_OTHER_TASK, "other")], [_dlg(texts.BTN_CANCEL, "cancel")]]
    )


def after_dialog(section: Section) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_button(texts.BTN_BACK, Nav(section=section)), menu_button()]]
    )


# --- Дедлайны ---


def deadlines_list(page: Page[tuple[int, str]], section: Section) -> InlineKeyboardMarkup:
    """page.items — (id, текст кнопки)."""
    builder = InlineKeyboardBuilder()
    for deadline_id, label in page.items:
        builder.row(_button(label, Item(section=section, id=deadline_id)))
    if row := pagination_row(page, lambda p: Nav(section=section, page=p)):
        builder.row(*row)
    builder.row(_button(texts.BTN_BACK, Nav(section=Section.dl_menu)))
    return builder.as_markup()


def deadline_card(deadline_id: int, back: Section, is_admin: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if is_admin:
        builder.row(
            _button(texts.BTN_EDIT, Act(section=Section.deadline, action="edit", id=deadline_id)),
            _button(texts.BTN_DELETE, Act(section=Section.deadline, action="del", id=deadline_id)),
        )
    builder.row(_button(texts.BTN_BACK, Nav(section=back)))
    return builder.as_markup()


# --- Расписание ---


def lessons_list(page: Page[tuple[int, str]]) -> InlineKeyboardMarkup:
    """page.items — (id, текст кнопки)."""
    builder = InlineKeyboardBuilder()
    for lesson_id, label in page.items:
        builder.row(_button(label, Item(section=Section.lessons, id=lesson_id)))
    if row := pagination_row(page, lambda p: Nav(section=Section.lessons, page=p)):
        builder.row(*row)
    builder.row(_button(texts.BTN_ADD, Act(section=Section.lessons, action="add")))
    builder.row(_button(texts.BTN_BACK, Nav(section=Section.sched)))
    return builder.as_markup()


def lesson_card(lesson_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _button(texts.BTN_EDIT, Act(section=Section.lessons, action="edit", id=lesson_id)),
                _button(texts.BTN_DELETE, Act(section=Section.lessons, action="del", id=lesson_id)),
            ],
            [_button(texts.BTN_BACK, Nav(section=Section.lessons))],
        ]
    )


# --- Архив ---


def archive_list(page: Page[tuple[int, str]], disc: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for deadline_id, label in page.items:
        builder.row(_button(label, Item(section=Section.archive, id=deadline_id)))
    if row := pagination_row(page, lambda p: Nav(section=Section.archive, page=p, disc=disc)):
        builder.row(*row)
    builder.row(_button(texts.BTN_FILTER, Nav(section=Section.archive_filter)))
    builder.row(_button(texts.BTN_BACK, Nav(section=Section.dl_menu)))
    return builder.as_markup()


def archive_filter(disciplines: list[Discipline]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for discipline in disciplines:
        builder.button(
            text=discipline.name, callback_data=Nav(section=Section.archive, disc=discipline.id)
        )
    builder.adjust(2)
    builder.row(_button(texts.BTN_ALL, Nav(section=Section.archive)))
    return builder.as_markup()


# --- Удаление и изменение ---


def card_button(section: Section, record_id: int) -> InlineKeyboardButton:
    return _button(texts.BTN_BACK, Item(section=section, id=record_id))


def back_to_card(section: Section, record_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[card_button(section, record_id), menu_button()]])


def confirm_delete(section: Section, record_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _button(texts.BTN_YES_DELETE, Act(section=section, action="del_yes", id=record_id)),
                _button(texts.BTN_NO, Item(section=section, id=record_id)),
            ]
        ]
    )


def edit_fields(section: Section, record_id: int, fields: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for field in fields:
        builder.button(
            text=texts.FIELD_LABELS[field],
            callback_data=Act(section=section, action="field", id=record_id, field=field),
        )
    builder.adjust(2)
    builder.row(card_button(section, record_id))
    return builder.as_markup()


def clear_cancel() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_dlg(texts.BTN_CLEAR, "skip"), _dlg(texts.BTN_CANCEL, "cancel")]]
    )


def save_anyway() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_dlg(texts.BTN_SAVE_ANYWAY, "anyway")],
            [_dlg(texts.BTN_CANCEL, "cancel")],
        ]
    )
