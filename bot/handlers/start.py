"""/start и главное меню."""

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot import texts
from bot.db.models import User
from bot.handlers.common import show
from bot.keyboards import builders
from bot.keyboards.callbacks import Nav, Section

router = Router(name="start")
router.message.filter(F.chat.type == ChatType.PRIVATE)


@router.message(CommandStart())
async def cmd_start(message: Message, user: User, state: FSMContext) -> None:
    # Пользователь уже создан/обновлён в UserMiddleware
    await state.clear()
    await show(message, texts.main_menu(user.first_name), builders.main_menu())


@router.callback_query(Nav.filter(F.section == Section.main))
async def to_main_menu(call: CallbackQuery, user: User, state: FSMContext) -> None:
    await state.clear()
    await show(call, texts.main_menu(user.first_name), builders.main_menu())
