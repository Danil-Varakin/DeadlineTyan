"""Раздел «Расписание»."""

from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot import texts
from bot.db.models import User
from bot.handlers.common import show
from bot.keyboards import builders
from bot.keyboards.callbacks import Nav, Section

router = Router(name="schedule")


@router.callback_query(Nav.filter(F.section == Section.sched))
async def schedule_menu(call: CallbackQuery, user: User) -> None:
    await show(call, texts.SCHEDULE_TITLE, builders.schedule_menu(user.is_admin))


@router.callback_query(Nav.filter(F.section.in_({Section.today, Section.week, Section.lessons})))
async def not_ready(call: CallbackQuery) -> None:
    await call.answer(texts.COMING_SOON, show_alert=True)
