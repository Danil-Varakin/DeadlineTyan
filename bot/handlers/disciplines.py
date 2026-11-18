"""Дисциплины: список и карточка (для всех), добавление (админ)."""

import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot import texts
from bot.db.models import Discipline, User
from bot.db.repositories import deadlines as deadlines_repo
from bot.db.repositories import disciplines as disciplines_repo
from bot.db.repositories import lessons as lessons_repo
from bot.filters.admin import admin_router
from bot.handlers.common import show
from bot.handlers.dialogs import start_dialog
from bot.keyboards import builders
from bot.keyboards.callbacks import Act, Dlg, Item, Nav, Section
from bot.keyboards.pagination import paginate
from bot.services import validation
from bot.services.clock import Clock
from bot.services.normalize import key
from bot.services.validation import InvalidInput
from bot.states import AddDiscipline

log = logging.getLogger(__name__)
router = Router(name="disciplines")
admin = admin_router("disciplines_admin")


@router.callback_query(Nav.filter(F.section == Section.disc))
async def disciplines_list(
    call: CallbackQuery, callback_data: Nav, session: AsyncSession, user: User
) -> None:
    items = await disciplines_repo.list_all(session)
    page = paginate(items, callback_data.page)
    text = texts.DISCIPLINES_TITLE if items else texts.DISCIPLINES_EMPTY
    await show(call, text, builders.disciplines_list(page, user.is_admin))


@router.callback_query(Item.filter(F.section == Section.disc))
async def discipline_card(
    call: CallbackQuery, callback_data: Item, session: AsyncSession, user: User, clock: Clock
) -> None:
    discipline = await disciplines_repo.get(session, callback_data.id)
    if discipline is None:
        await show(call, texts.DISCIPLINE_NOT_FOUND, builders.back_to(Section.disc))
        return
    lessons = await lessons_repo.list_by_discipline(session, discipline.id)
    actual = await deadlines_repo.list_actual_by_discipline(session, discipline.id, clock.utcnow())
    deadlines = [(d, clock.to_local(d.due_at)) for d in actual]
    await show(
        call,
        texts.discipline_card(discipline, lessons, deadlines),
        builders.discipline_card(discipline.id, user.is_admin),
    )


# --- Добавление ---


@admin.callback_query(Act.filter((F.section == Section.disc) & (F.action == "add")))
async def add_start(call: CallbackQuery, state: FSMContext) -> None:
    await start_dialog(
        call, state, AddDiscipline.name, Section.disc, texts.ASK_DISCIPLINE_NAME, builders.cancel()
    )


@admin.message(AddDiscipline.name, F.text)
async def add_name(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        name = validation.discipline_name(message.text)
    except InvalidInput as exc:
        await message.answer(exc.message, reply_markup=builders.cancel())
        return
    if existing := await disciplines_repo.find_by_key(session, key(name)):
        await message.answer(texts.discipline_exists(existing.name), reply_markup=builders.cancel())
        return
    await state.update_data(name=name)
    await state.set_state(AddDiscipline.teacher)
    await message.answer(texts.ASK_TEACHER, reply_markup=builders.skip_cancel())


@admin.message(AddDiscipline.teacher, F.text)
async def add_teacher(message: Message, state: FSMContext) -> None:
    try:
        teacher = validation.teacher(message.text)
    except InvalidInput as exc:
        await message.answer(exc.message, reply_markup=builders.skip_cancel())
        return
    await _ask_confirm(message, state, teacher)


@admin.callback_query(AddDiscipline.teacher, Dlg.filter(F.action == "skip"))
async def add_teacher_skip(call: CallbackQuery, state: FSMContext) -> None:
    await _ask_confirm(call, state, None)


async def _ask_confirm(
    event: Message | CallbackQuery, state: FSMContext, teacher: str | None
) -> None:
    await state.update_data(teacher=teacher)
    await state.set_state(AddDiscipline.confirm)
    data = await state.get_data()
    await show(event, texts.discipline_summary(data["name"], teacher), builders.confirm())


@admin.callback_query(AddDiscipline.confirm, Dlg.filter(F.action == "save"))
async def add_save(
    call: CallbackQuery, state: FSMContext, session: AsyncSession, user: User, clock: Clock
) -> None:
    data = await state.get_data()
    name_key = key(data["name"])
    if existing := await disciplines_repo.find_by_key(session, name_key):
        await state.clear()
        await show(
            call, texts.discipline_exists(existing.name), builders.after_dialog(Section.disc)
        )
        return
    discipline = Discipline(
        name=data["name"], name_key=name_key, teacher=data["teacher"], created_at=clock.utcnow()
    )
    try:
        await disciplines_repo.add(session, discipline)
    except IntegrityError:
        await session.rollback()
        await state.clear()
        await show(call, texts.SAVE_FAILED, builders.after_dialog(Section.disc))
        return
    await state.clear()
    log.info("Админ %s добавил дисциплину id=%s", user.telegram_id, discipline.id)
    await show(call, texts.discipline_saved(discipline.name), builders.after_dialog(Section.disc))
