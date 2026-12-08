"""Ограничение доступа к данным учебной группы."""

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.dispatcher.event.bases import UNHANDLED
from aiogram.enums import ChatType
from aiogram.types import Update

from bot import texts
from bot.config import Settings


class AccessMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Update, dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: dict[str, Any],
    ) -> Any:
        settings: Settings = data["settings"]
        user = data.get("event_from_user")
        chat = data.get("event_chat")
        if user is None or user.is_bot or chat is None:
            return UNHANDLED

        allowed_user = user.id in settings.allowed_user_ids or user.id in settings.initial_admin_ids
        if chat.type == ChatType.PRIVATE:
            if allowed_user:
                return await handler(event, data)
            if event.message is not None:
                await event.message.answer(texts.ACCESS_DENIED)
            elif event.callback_query is not None:
                await event.callback_query.answer(texts.ACCESS_DENIED, show_alert=True)
            return UNHANDLED

        if (
            chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}
            and chat.id == settings.allowed_group_id
            and allowed_user
            and event.message is not None
        ):
            return await handler(event, data)
        return UNHANDLED
