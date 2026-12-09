"""/set_topic: куда слать напоминания. В группе бот только слушает эту команду."""

import logging

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import texts
from bot.db.models import User
from bot.db.repositories import settings as settings_repo
from bot.db.repositories.settings import NotifyTarget

log = logging.getLogger(__name__)
router = Router(name="group")

GROUP_CHATS = {ChatType.GROUP, ChatType.SUPERGROUP}


@router.message(Command("set_topic"), F.chat.type.in_(GROUP_CHATS))
async def set_topic(message: Message, bot: Bot, session: AsyncSession, user: User | None) -> None:
    if user is None or not user.is_admin:
        await message.reply(texts.ADMIN_ONLY)
        return

    # Основная тема форума и обычная группа — без thread_id, уведомления идут в чат
    thread_id = message.message_thread_id if message.is_topic_message else None
    target = NotifyTarget(message.chat.id, thread_id)
    confirmation = texts.TOPIC_SET if thread_id else texts.CHAT_SET

    # Сначала пробное сообщение: настройку, по которой писать нельзя, не сохраняем
    try:
        await bot.send_message(target.chat_id, confirmation, message_thread_id=target.thread_id)
    except TelegramAPIError as exc:
        log.error("Админ %s: /set_topic в %s не сработал: %s", user.telegram_id, target, exc)
        try:
            await bot.send_message(user.telegram_id, texts.topic_failed(message.chat.title))
        except TelegramAPIError:
            log.exception("Не удалось сообщить админу %s об ошибке /set_topic", user.telegram_id)
        return

    await settings_repo.set_notify_target(session, target)
    log.info("Админ %s привязал уведомления к %s", user.telegram_id, target)


@router.message(Command("set_topic"), F.chat.type == ChatType.PRIVATE)
async def set_topic_help(message: Message, bot: Bot) -> None:
    me = await bot.me()
    await message.answer(texts.set_topic_help(me.username or "bot"))
