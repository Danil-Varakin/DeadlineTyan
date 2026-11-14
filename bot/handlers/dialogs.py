"""Общее для пошаговых диалогов: старт, «Отмена», ввод не того типа."""

from aiogram import F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from bot import texts
from bot.filters.admin import admin_router
from bot.handlers.common import show
from bot.keyboards import builders
from bot.keyboards.callbacks import Dlg, Section
from bot.states import BUTTON_STATES

router = admin_router("dialogs")


async def start_dialog(
    call: CallbackQuery,
    state: FSMContext,
    first: State,
    section: Section,
    text: str,
    markup: InlineKeyboardMarkup,
) -> None:
    """Начать диалог с чистого листа; section — куда вернуться после него."""
    await state.clear()
    await state.set_state(first)
    await state.update_data(section=section.value)
    await show(call, text, markup)


@router.callback_query(Dlg.filter(F.action == "cancel"))
async def cancel(call: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    section = Section(data.get("section", Section.main.value))
    await show(call, texts.CANCELLED, builders.after_dialog(section))


@router.message(~StateFilter(None))
async def wrong_input(message: Message, state: FSMContext) -> None:
    """Сюда доходит всё, что не принял текущий шаг: стикер вместо текста или текст вместо кнопки."""
    current = await state.get_state()
    if current in BUTTON_STATES:
        await message.answer(texts.PRESS_BUTTON)
    else:
        await message.answer(texts.SEND_TEXT, reply_markup=builders.cancel())
