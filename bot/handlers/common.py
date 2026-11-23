"""Показ экрана: навигация редактирует одно «живое» сообщение-меню."""

import logging

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

log = logging.getLogger(__name__)


async def show(
    event: Message | CallbackQuery, text: str, markup: InlineKeyboardMarkup | None = None
) -> None:
    if isinstance(event, Message):
        await event.answer(text, reply_markup=markup)
        return

    message = event.message
    if isinstance(message, Message):
        try:
            await message.edit_text(text, reply_markup=markup)
        except TelegramBadRequest as exc:
            if "message is not modified" not in exc.message:
                # Сообщение слишком старое или не редактируется — шлём новое
                log.debug("edit_text failed: %s", exc.message)
                await message.answer(text, reply_markup=markup)
    elif event.bot is not None:
        await event.bot.send_message(event.from_user.id, text, reply_markup=markup)
    await event.answer()


TELEGRAM_LIMIT = 4096


def split_blocks(blocks: list[str], limit: int = TELEGRAM_LIMIT, sep: str = "\n\n") -> list[str]:
    """Склеить блоки в сообщения не длиннее limit, не разрывая блок."""
    chunks: list[str] = []
    for block in blocks:
        if chunks and len(chunks[-1]) + len(sep) + len(block) <= limit:
            chunks[-1] += sep + block
        else:
            chunks.append(block[:limit])
    return chunks


async def show_long(
    call: CallbackQuery, chunks: list[str], markup: InlineKeyboardMarkup | None = None
) -> None:
    """Первая часть — в сообщение-меню, остальные — новыми сообщениями; кнопки под последней."""
    if len(chunks) == 1:
        await show(call, chunks[0], markup)
        return
    await show(call, chunks[0])
    if isinstance(call.message, Message):
        for i, chunk in enumerate(chunks[1:], start=2):
            await call.message.answer(chunk, reply_markup=markup if i == len(chunks) else None)
