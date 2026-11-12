"""Раздел «Дедлайн»."""

from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot import texts
from bot.db.models import User
from bot.handlers.common import show
from bot.keyboards import builders
from bot.keyboards.callbacks import Nav, Section

router = Router(name="deadlines")


@router.callback_query(Nav.filter(F.section == Section.dl_menu))
async def deadlines_menu(call: CallbackQuery, user: User) -> None:
    await show(call, texts.DEADLINES_TITLE, builders.deadlines_menu(user.is_admin))


@router.callback_query(Nav.filter(F.section.in_({Section.deadline, Section.archive})))
async def not_ready(call: CallbackQuery) -> None:
    await call.answer(texts.COMING_SOON, show_alert=True)
