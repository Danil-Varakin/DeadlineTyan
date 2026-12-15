"""Изменение и удаление записей. Один сценарий для дисциплин, пар и дедлайнов:
выбор поля → ввод (текстом или кнопкой) → «было → стало» → «Сохранить»."""

import logging
from dataclasses import dataclass, field
from datetime import datetime, time

from aiogram import F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot import texts
from bot.config import Settings
from bot.db.models import FORMAT_OFFLINE, FORMAT_ONLINE, Deadline, Discipline, Lesson, User
from bot.db.repositories import deadlines as deadlines_repo
from bot.db.repositories import disciplines as disciplines_repo
from bot.db.repositories import lessons as lessons_repo
from bot.filters.admin import admin_router
from bot.handlers.common import show
from bot.keyboards import builders
from bot.keyboards.callbacks import Act, Dlg, Section
from bot.services import validation
from bot.services.clock import Clock
from bot.services.deadlines import find_duplicates, initial_flags
from bot.services.normalize import key
from bot.services.validation import InvalidInput
from bot.states import EditField

log = logging.getLogger(__name__)
admin = admin_router("editing")

FIELDS = {
    Section.disc: ["name", "teacher"],
    Section.lessons: ["weekday", "time", "discipline", "format", "place"],
    Section.deadline: ["discipline", "title", "due", "description"],
}
REPOS = {
    Section.disc: disciplines_repo,
    Section.lessons: lessons_repo,
    Section.deadline: deadlines_repo,
}
NOT_FOUND = {
    Section.disc: texts.DISCIPLINE_NOT_FOUND,
    Section.lessons: texts.LESSON_NOT_FOUND,
    Section.deadline: texts.DEADLINE_NOT_FOUND,
}
CLEARABLE = {(Section.disc, "teacher"), (Section.deadline, "description")}
EDITABLE = F.section.in_(set(FIELDS))

Record = Discipline | Lesson | Deadline


@dataclass
class Change:
    values: dict  # колонка → новое значение (JSON-совместимое, для FSM)
    old: str  # для «было → стало», уже экранировано
    new: str
    warning: str | None = None  # пересечение/похожее название — нужно «Сохранить всё равно»
    warning_markup: InlineKeyboardMarkup = field(default_factory=builders.save_anyway)


class NeedPlace(Exception):
    """Сменили формат пары — дальше нужна аудитория или ссылка для нового формата."""

    def __init__(self, fmt: str) -> None:
        self.fmt = fmt


async def _load(session: AsyncSession, section: Section, record_id: int) -> Record | None:
    return await REPOS[section].get(session, record_id)


def _title(record: Record) -> str:
    if isinstance(record, Lesson):
        return texts.q(texts.lesson_button(record))
    return texts.q(record.name if isinstance(record, Discipline) else record.title)


# --- Меню полей и вопрос ---


@admin.callback_query(Act.filter((F.action == "edit") & EDITABLE))
async def edit_menu(
    call: CallbackQuery, callback_data: Act, state: FSMContext, session: AsyncSession
) -> None:
    await state.clear()
    section = callback_data.section
    record = await _load(session, section, callback_data.id)
    if record is None:
        await show(call, NOT_FOUND[section], builders.back_to(section))
        return
    await show(
        call,
        texts.edit_choose_field(_title(record)),
        builders.edit_fields(section, record.id, FIELDS[section]),
    )


@admin.callback_query(Act.filter((F.action == "field") & EDITABLE))
async def edit_field(
    call: CallbackQuery, callback_data: Act, state: FSMContext, session: AsyncSession
) -> None:
    section, name = callback_data.section, callback_data.field
    record = await _load(session, section, callback_data.id)
    if record is None or name not in FIELDS[section]:
        await show(call, NOT_FOUND[section], builders.back_to(section))
        return
    await state.clear()
    # section — ещё и «куда вернуться» для общей «Отмены»
    await state.update_data(section=section.value, id=record.id, field=name)
    await _ask(call, state, session, section, name, record)


async def _ask(
    event: Message | CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    section: Section,
    name: str,
    record: Record,
    error: str | None = None,
) -> None:
    """Задать вопрос шага; error — объяснение, почему предыдущий ответ не принят."""
    data = await state.get_data()
    markup: InlineKeyboardMarkup = builders.cancel()
    next_state = EditField.value
    if name == "weekday":
        prompt, markup, next_state = texts.ASK_WEEKDAY, builders.weekdays(), EditField.choice
    elif name == "discipline":
        prompt = (
            texts.ASK_LESSON_DISCIPLINE
            if section == Section.lessons
            else texts.ASK_DEADLINE_DISCIPLINE
        )
        markup = builders.discipline_choice(await disciplines_repo.list_all(session))
        next_state = EditField.choice
    elif name == "format" and "new_format" not in data:
        prompt, markup, next_state = texts.ASK_FORMAT, builders.lesson_format(), EditField.choice
    elif name in ("format", "place"):
        fmt = data.get("new_format", getattr(record, "format", FORMAT_OFFLINE))
        prompt = texts.ASK_ROOM if fmt == FORMAT_OFFLINE else texts.ASK_LINK
    elif name == "teacher":
        prompt, markup = texts.ASK_TEACHER_EDIT, builders.clear_cancel()
    elif name == "description":
        prompt, markup = texts.ASK_DESCRIPTION_EDIT, builders.clear_cancel()
    else:
        prompt = {
            "name": texts.ASK_DISCIPLINE_NAME,
            "time": texts.ASK_TIME,
            "title": texts.ASK_DEADLINE_TITLE,
            "due": texts.ASK_DUE,
        }[name]
    await state.set_state(next_state)
    await show(event, f"{error}\n\n{prompt}" if error else prompt, markup)


# --- Ответы на вопрос ---


@admin.message(EditField.value, F.text)
async def on_text(message: Message, state: FSMContext, session: AsyncSession, clock: Clock) -> None:
    await _process(message, state, session, clock, message.text)


@admin.callback_query(EditField.value, Dlg.filter(F.action == "skip"))
async def on_clear(
    call: CallbackQuery, state: FSMContext, session: AsyncSession, clock: Clock
) -> None:
    await _process(call, state, session, clock, None)


@admin.callback_query(EditField.choice, Dlg.filter(F.action.in_({"wd", "disc", "fmt"})))
async def on_choice(
    call: CallbackQuery, callback_data: Dlg, state: FSMContext, session: AsyncSession, clock: Clock
) -> None:
    await _process(call, state, session, clock, callback_data.value)


async def _process(
    event: Message | CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    clock: Clock,
    raw: str | None,
) -> None:
    data = await state.get_data()
    section, name = Section(data["section"]), data["field"]
    record = await _load(session, section, data["id"])
    if record is None:
        await state.clear()
        await show(event, NOT_FOUND[section], builders.back_to(section))
        return
    if raw is None and (section, name) not in CLEARABLE:
        if isinstance(event, CallbackQuery):
            await event.answer()  # «Убрать» со старого сообщения для другого поля
        return
    try:
        change = await COMPUTE[section](session, clock, record, name, raw, data)
    except NeedPlace as need:
        await state.update_data(new_format=need.fmt)
        await _ask(event, state, session, section, name, record)
        return
    except InvalidInput as exc:
        await _ask(event, state, session, section, name, record, error=exc.message)
        return

    await state.update_data(values=change.values, old=change.old, new=change.new)
    if change.warning:
        await state.set_state(EditField.conflict)
        await show(event, change.warning, change.warning_markup)
        return
    await _ask_confirm(event, state)


@admin.callback_query(EditField.conflict, Dlg.filter(F.action.in_({"anyway", "other"})))
async def on_anyway(call: CallbackQuery, state: FSMContext) -> None:
    await _ask_confirm(call, state)


async def _ask_confirm(event: Message | CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(EditField.confirm)
    await show(
        event, texts.edit_summary(data["field"], data["old"], data["new"]), builders.confirm()
    )


@admin.callback_query(EditField.confirm, Dlg.filter(F.action == "save"))
async def on_save(
    call: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    user: User,
    clock: Clock,
    settings: Settings,
) -> None:
    data = await state.get_data()
    await state.clear()
    section = Section(data["section"])
    record = await _load(session, section, data["id"])
    if record is None:
        await show(call, NOT_FOUND[section], builders.back_to(section))
        return

    for column, value in data["values"].items():
        if column in ("start_time", "end_time"):
            value = time.fromisoformat(value)
        elif column == "due_at":
            due_local = datetime.fromisoformat(value)
            value = clock.to_utc(due_local)
            # Новый срок — напоминания заново по правилу «момент уже прошёл?»
            record.reminded_3d, record.reminded_1d = initial_flags(
                due_local.replace(tzinfo=clock.tz), clock.now(), settings.deadline_check_time
            )
        setattr(record, column, value)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        await show(call, texts.SAVE_FAILED, builders.back_to(section))
        return
    log.info(
        "Админ %s изменил %s id=%s: %s", user.telegram_id, section.name, record.id, data["field"]
    )
    await show(call, texts.EDIT_SAVED, builders.back_to_card(section, record.id))


# --- Правила по сущностям: проверка ввода → Change ---


async def _discipline_change(session, clock, record: Discipline, name, raw, data) -> Change:
    if name == "name":
        value = validation.discipline_name(raw)
        if existing := await disciplines_repo.find_by_key(
            session, key(value), exclude_id=record.id
        ):
            raise InvalidInput(texts.discipline_exists(existing.name))
        return Change({"name": value, "name_key": key(value)}, texts.q(record.name), texts.q(value))
    teacher = validation.teacher(raw) if raw is not None else None

    def show_teacher(value: str | None) -> str:
        return texts.q(value) if value else texts.TEACHER_UNKNOWN

    return Change({"teacher": teacher}, show_teacher(record.teacher), show_teacher(teacher))


async def _lesson_change(session, clock, record: Lesson, name, raw, data) -> Change:
    weekday, start, end = record.weekday, record.start_time, record.end_time
    discipline = record.discipline
    if name in ("format", "place"):
        fmt = data.get("new_format", record.format)
        if name == "format" and "new_format" not in data:
            if raw not in (FORMAT_OFFLINE, FORMAT_ONLINE):
                raise InvalidInput(texts.PRESS_BUTTON)
            raise NeedPlace(raw)
        room, link = (
            (validation.room(raw), None) if fmt == FORMAT_OFFLINE else (None, validation.link(raw))
        )
        # Смена формата очищает ненужное поле: у очной пары нет ссылки, у онлайн — аудитории
        return Change(
            {"format": fmt, "room": room, "link": link},
            texts.place_label(record.format, record.room, record.link),
            texts.place_label(fmt, room, link),
        )

    if name == "weekday":
        weekday = int(raw)
        if weekday not in texts.WEEKDAYS_FULL:
            raise InvalidInput(texts.PRESS_BUTTON)
        values, old, new = (
            {"weekday": weekday},
            texts.WEEKDAYS_FULL[record.weekday],
            texts.WEEKDAYS_FULL[weekday],
        )
    elif name == "time":
        start, end = validation.time_range(raw)
        values = {"start_time": texts.fmt_time(start), "end_time": texts.fmt_time(end)}
        old = f"{texts.fmt_time(record.start_time)}–{texts.fmt_time(record.end_time)}"
        new = f"{values['start_time']}–{values['end_time']}"
    else:  # discipline
        discipline = await disciplines_repo.get(session, int(raw))
        if discipline is None:
            raise InvalidInput(texts.DISCIPLINE_NOT_FOUND)
        values = {"discipline_id": discipline.id}
        old, new = texts.q(record.discipline.name), texts.q(discipline.name)

    # Те же проверки, что при добавлении, но без самой редактируемой пары
    if exact := await lessons_repo.find_exact(session, weekday, start, discipline.id, record.id):
        raise InvalidInput(texts.lesson_exists(texts.lesson_with_discipline(exact)))
    change = Change(values, old, new)
    if overlaps := await lessons_repo.find_overlapping(session, weekday, start, end, record.id):
        change.warning = texts.lesson_overlaps(
            [texts.lesson_with_discipline(lesson) for lesson in overlaps]
        )
    return change


async def _deadline_change(session, clock: Clock, record: Deadline, name, raw, data) -> Change:
    discipline_id, title = record.discipline_id, record.title
    due = clock.to_local(record.due_at).replace(tzinfo=None)
    if name == "description":
        description = validation.description(raw) if raw is not None else None
        return Change(
            {"description": description},
            texts.q(record.description) if record.description else texts.NOTHING,
            texts.q(description) if description else texts.NOTHING,
        )
    if name == "discipline":
        discipline = await disciplines_repo.get(session, int(raw))
        if discipline is None:
            raise InvalidInput(texts.DISCIPLINE_NOT_FOUND)
        discipline_id = discipline.id
        change = Change(
            {"discipline_id": discipline.id},
            texts.q(record.discipline.name),
            texts.q(discipline.name),
        )
    elif name == "title":
        title = validation.deadline_title(raw)
        change = Change({"title": title}, texts.q(record.title), texts.q(title))
    else:  # due
        due = validation.due_at(raw, clock.now())
        change = Change(
            {"due_at": due.isoformat()},
            texts.fmt_datetime(clock.to_local(record.due_at)),
            texts.fmt_datetime(due),
        )

    existing = [
        (d, clock.to_local(d.due_at).replace(tzinfo=None))
        for d in await deadlines_repo.list_by_discipline(session, discipline_id, record.id)
    ]
    duplicates = find_duplicates(existing, title, due)
    if duplicates.exact:
        raise InvalidInput(
            texts.deadline_exact_duplicate(
                duplicates.exact.title, clock.to_local(duplicates.exact.due_at)
            )
        )
    if duplicates.same_title:
        change.warning = texts.deadline_same_title(
            [(d.title, clock.to_local(d.due_at)) for d in duplicates.same_title]
        )
        change.warning_markup = builders.other_task()
    return change


COMPUTE = {
    Section.disc: _discipline_change,
    Section.lessons: _lesson_change,
    Section.deadline: _deadline_change,
}


# --- Удаление ---


@admin.callback_query(Act.filter((F.action == "del") & EDITABLE))
async def delete_ask(
    call: CallbackQuery, callback_data: Act, state: FSMContext, session: AsyncSession, clock: Clock
) -> None:
    await state.clear()
    section = callback_data.section
    record = await _load(session, section, callback_data.id)
    if record is None:
        await show(call, NOT_FOUND[section], builders.back_to(section))
        return
    if isinstance(record, Discipline):
        lessons, deadlines = await disciplines_repo.count_links(session, record.id)
        if lessons or deadlines:
            await show(
                call,
                texts.discipline_has_links(record.name, lessons, deadlines),
                builders.back_to_card(section, record.id),
            )
            return
        text = texts.confirm_delete_discipline(record.name)
    elif isinstance(record, Lesson):
        text = texts.confirm_delete_lesson(texts.lesson_with_discipline(record))
    else:
        text = texts.confirm_delete_deadline(record.title, clock.to_local(record.due_at))
    await show(call, text, builders.confirm_delete(section, record.id))


@admin.callback_query(Act.filter((F.action == "del_yes") & EDITABLE))
async def delete_do(
    call: CallbackQuery, callback_data: Act, session: AsyncSession, user: User
) -> None:
    section = callback_data.section
    record = await _load(session, section, callback_data.id)
    if record is None:
        await show(call, NOT_FOUND[section], builders.back_to(section))
        return
    name = record.name if isinstance(record, Discipline) else ""  # после rollback не прочитать
    try:
        await REPOS[section].delete(session, record)
    except IntegrityError:
        # Пока админ подтверждал, к дисциплине успели привязать пару или дедлайн
        await session.rollback()
        lessons, deadlines = await disciplines_repo.count_links(session, callback_data.id)
        await show(
            call,
            texts.discipline_has_links(name, lessons, deadlines),
            builders.back_to(section),
        )
        return
    log.info("Админ %s удалил %s id=%s", user.telegram_id, section.name, callback_data.id)
    await show(call, texts.DELETED, builders.after_dialog(section))
