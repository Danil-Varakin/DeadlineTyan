"""Пользователь из БД на каждый апдейт — is_admin всегда свежий.

В личке пользователь создаётся/обновляется; в группах только читается,
чтобы бот-админ группы не регистрировал всех участников подряд.
"""

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import Chat, TelegramObject
from aiogram.types import User as TgUser

from bot.db.repositories import users
from bot.services.clock import Clock


class UserMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user: TgUser | None = data.get("event_from_user")
        chat: Chat | None = data.get("event_chat")
        session = data["session"]
        clock: Clock = data["clock"]

        user = None
        if tg_user is not None and not tg_user.is_bot:
            if chat is None or chat.type == ChatType.PRIVATE:
                user = await users.upsert(
                    session, tg_user.id, tg_user.username, tg_user.first_name, clock.utcnow()
                )
            else:
                user = await users.get_by_telegram_id(session, tg_user.id)
        data["user"] = user
        return await handler(event, data)
