"""Всё, что не поймали другие роутеры."""

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Message

from bot import texts

router = Router(name="fallback")


@router.message(F.chat.type == ChatType.PRIVATE)
async def unexpected_message(message: Message) -> None:
    await message.answer(texts.USE_BUTTONS)


@router.callback_query()
async def unexpected_callback(call: CallbackQuery) -> None:
    # Счётчик страниц (Noop) и кнопки устаревших версий меню — просто гасим «часики»
    await call.answer()
