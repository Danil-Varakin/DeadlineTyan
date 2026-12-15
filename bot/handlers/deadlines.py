"""Дедлайны: актуальные и карточка (для всех), добавление (админ)."""

import logging
from datetime import datetime

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot import texts
from bot.config import Settings
from bot.db.models import Deadline, User
from bot.db.repositories import deadlines as deadlines_repo
from bot.db.repositories import disciplines as disciplines_repo
from bot.filters.admin import admin_router
from bot.handlers.common import show
from bot.handlers.dialogs import start_dialog
from bot.keyboards import builders
from bot.keyboards.callbacks import Act, Dlg, Item, Nav, Section
from bot.keyboards.pagination import paginate
from bot.services import validation
from bot.services.clock import Clock
from bot.services.deadlines import find_duplicates, initial_flags, urgency
from bot.services.validation import InvalidInput
from bot.states import AddDeadline

log = logging.getLogger(__name__)
router = Router(name="deadlines")
admin = admin_router("deadlines_admin")


@router.callback_query(Nav.filter(F.section == Section.dl_menu))
async def deadlines_menu(call: CallbackQuery, user: User) -> None:
    await show(call, texts.DEADLINES_TITLE, builders.deadlines_menu(user.is_admin))


@router.callback_query(Nav.filter(F.section == Section.deadline))
async def actual_list(
    call: CallbackQuery, callback_data: Nav, session: AsyncSession, clock: Clock, settings: Settings
) -> None:
    now = clock.now()
    items = []
    for deadline in await deadlines_repo.list_actual(session, clock.utcnow()):
        due = clock.to_local(deadline.due_at)
        level = urgency(due, now, settings.urgency_high_days, settings.urgency_medium_days)
        items.append((deadline.id, texts.deadline_button(deadline.title, due, level)))
    if not items:
        await show(call, texts.DEADLINES_ACTUAL_EMPTY, builders.back_to(Section.dl_menu))
        return
    page = paginate(items, callback_data.page)
    await show(call, texts.DEADLINES_ACTUAL_TITLE, builders.deadlines_list(page, Section.deadline))


@router.callback_query(Nav.filter(F.section == Section.archive))
async def archive_list(
    call: CallbackQuery, callback_data: Nav, session: AsyncSession, clock: Clock
) -> None:
    discipline = None
    if callback_data.disc:
        discipline = await disciplines_repo.get(session, callback_data.disc)
    archived = await deadlines_repo.list_archive(
        session, clock.utcnow(), discipline.id if discipline else None
    )
    items = [
        (d.id, texts.deadline_button(d.title, clock.to_local(d.due_at), None)) for d in archived
    ]
    title = texts.archive_title(discipline.name if discipline else None)
    page = paginate(items, callback_data.page)
    await show(
        call,
        title if items else texts.ARCHIVE_EMPTY,
        builders.archive_list(page, discipline.id if discipline else 0),
    )


@router.callback_query(Nav.filter(F.section == Section.archive_filter))
async def archive_filter(call: CallbackQuery, session: AsyncSession) -> None:
    disciplines = await disciplines_repo.list_all(session)
    await show(call, texts.ARCHIVE_FILTER_TITLE, builders.archive_filter(disciplines))


@router.callback_query(Item.filter(F.section.in_({Section.deadline, Section.archive})))
async def deadline_card(
    call: CallbackQuery,
    callback_data: Item,
    session: AsyncSession,
    user: User,
    clock: Clock,
    settings: Settings,
) -> None:
    deadline = await deadlines_repo.get(session, callback_data.id)
    back = callback_data.section  # вернуться туда, откуда открыли: актуальные или архив
    if deadline is None:
        await show(call, texts.DEADLINE_NOT_FOUND, builders.back_to(back))
        return
    due = clock.to_local(deadline.due_at)
    level = urgency(due, clock.now(), settings.urgency_high_days, settings.urgency_medium_days)
    await show(
        call,
        texts.deadline_card(deadline, due, level),
        builders.deadline_card(deadline.id, back, user.is_admin),
    )


# --- Добавление ---


@admin.callback_query(Act.filter((F.section == Section.deadline) & (F.action == "add")))
async def add_start(call: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    disciplines = await disciplines_repo.list_all(session)
    if not disciplines:
        await state.clear()
        await show(call, texts.NO_DISCIPLINES, builders.no_disciplines())
        return
    await start_dialog(
        call,
        state,
        AddDeadline.discipline,
        Section.deadline,
        texts.ASK_DEADLINE_DISCIPLINE,
        builders.discipline_choice(disciplines),
    )


@admin.callback_query(AddDeadline.discipline, Dlg.filter(F.action == "disc"))
async def add_discipline(
    call: CallbackQuery, callback_data: Dlg, state: FSMContext, session: AsyncSession
) -> None:
    discipline = await disciplines_repo.get(session, int(callback_data.value))
    if discipline is None:
        await call.answer(texts.DISCIPLINE_NOT_FOUND, show_alert=True)
        return
    await state.update_data(discipline_id=discipline.id, discipline_name=discipline.name)
    await state.set_state(AddDeadline.title)
    await show(call, texts.ASK_DEADLINE_TITLE, builders.cancel())


@admin.message(AddDeadline.title, F.text)
async def add_title(message: Message, state: FSMContext) -> None:
    try:
        title = validation.deadline_title(message.text)
    except InvalidInput as exc:
        await message.answer(exc.message, reply_markup=builders.cancel())
        return
    await state.update_data(title=title)
    await state.set_state(AddDeadline.due)
    await message.answer(texts.ASK_DUE, reply_markup=builders.cancel())


@admin.message(AddDeadline.due, F.text)
async def add_due(message: Message, state: FSMContext, session: AsyncSession, clock: Clock) -> None:
    try:
        due = validation.due_at(message.text, clock.now())
    except InvalidInput as exc:
        await message.answer(exc.message, reply_markup=builders.cancel())
        return
    data = await state.get_data()
    existing = [
        (d, clock.to_local(d.due_at).replace(tzinfo=None))
        for d in await deadlines_repo.list_by_discipline(session, data["discipline_id"])
    ]
    duplicates = find_duplicates(existing, data["title"], due)
    if duplicates.exact:
        exact_due = clock.to_local(duplicates.exact.due_at)
        await message.answer(
            texts.deadline_exact_duplicate(duplicates.exact.title, exact_due),
            reply_markup=builders.cancel(),
        )
        return
    await state.update_data(due=due.isoformat())
    if duplicates.same_title:
        await state.set_state(AddDeadline.similar)
        items = [(d.title, clock.to_local(d.due_at)) for d in duplicates.same_title]
        await message.answer(texts.deadline_same_title(items), reply_markup=builders.other_task())
        return
    await state.set_state(AddDeadline.description)
    await message.answer(texts.ASK_DESCRIPTION, reply_markup=builders.skip_cancel())


@admin.callback_query(AddDeadline.similar, Dlg.filter(F.action == "other"))
async def add_other_task(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddDeadline.description)
    await show(call, texts.ASK_DESCRIPTION, builders.skip_cancel())


@admin.message(AddDeadline.description, F.text)
async def add_description(message: Message, state: FSMContext) -> None:
    try:
        description = validation.description(message.text)
    except InvalidInput as exc:
        await message.answer(exc.message, reply_markup=builders.skip_cancel())
        return
    await _ask_confirm(message, state, description)


@admin.callback_query(AddDeadline.description, Dlg.filter(F.action == "skip"))
async def add_description_skip(call: CallbackQuery, state: FSMContext) -> None:
    await _ask_confirm(call, state, None)


async def _ask_confirm(
    event: Message | CallbackQuery, state: FSMContext, description: str | None
) -> None:
    await state.update_data(description=description)
    await state.set_state(AddDeadline.confirm)
    data = await state.get_data()
    summary = texts.deadline_summary(
        data["discipline_name"], data["title"], datetime.fromisoformat(data["due"]), description
    )
    await show(event, summary, builders.confirm())


@admin.callback_query(AddDeadline.confirm, Dlg.filter(F.action == "save"))
async def add_save(
    call: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    user: User,
    clock: Clock,
    settings: Settings,
) -> None:
    data = await state.get_data()
    due = datetime.fromisoformat(data["due"])
    now = clock.now()
    if due < now.replace(tzinfo=None, second=0, microsecond=0):
        # Пока админ думал над описанием, срок успел пройти
        await state.set_state(AddDeadline.due)
        await show(call, f"{texts.ERR_DATE_PAST}\n\n{texts.ASK_DUE}", builders.cancel())
        return
    await state.clear()
    reminded_3d, reminded_1d = initial_flags(
        due.replace(tzinfo=clock.tz), now, settings.deadline_check_time
    )
    deadline = Deadline(
        discipline_id=data["discipline_id"],
        title=data["title"],
        due_at=clock.to_utc(due),
        description=data["description"],
        reminded_3d=reminded_3d,
        reminded_1d=reminded_1d,
        created_by=user.id,
        created_at=clock.utcnow(),
    )
    try:
        await deadlines_repo.add(session, deadline)
    except IntegrityError:
        await session.rollback()  # дисциплину удалили, пока шёл диалог
        await show(call, texts.SAVE_FAILED, builders.after_dialog(Section.deadline))
        return
    log.info("Админ %s добавил дедлайн id=%s", user.telegram_id, deadline.id)
    await show(
        call,
        texts.deadline_saved(data["title"], data["discipline_name"], due),
        builders.after_dialog(Section.deadline),
    )
