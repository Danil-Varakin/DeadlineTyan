"""Отправка уведомлений в группу через Bot API."""

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from bot.db.repositories.settings import NotifyTarget

log = logging.getLogger(__name__)


class TelegramNotifier:
    def __init__(self, bot: Bot) -> None:
        self.bot = bot

    async def __call__(self, target: NotifyTarget, text: str) -> bool:
        try:
            await self.bot.send_message(target.chat_id, text, message_thread_id=target.thread_id)
        except TelegramAPIError as exc:
            log.error("Не удалось отправить уведомление в %s: %s", target, exc)
            return False
        return True
