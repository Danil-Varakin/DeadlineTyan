"""Список и карточка дисциплины (просмотр — для всех)."""

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from bot import texts
from bot.db.models import User
from bot.db.repositories import deadlines as deadlines_repo
from bot.db.repositories import disciplines as disciplines_repo
from bot.db.repositories import lessons as lessons_repo
from bot.handlers.common import show
from bot.keyboards import builders
from bot.keyboards.callbacks import Item, Nav, Section
from bot.keyboards.pagination import paginate
from bot.services.clock import Clock

router = Router(name="disciplines")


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
