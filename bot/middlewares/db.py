"""Сессия БД на каждый апдейт; коммит после успешной обработки."""

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import async_sessionmaker


class DbSessionMiddleware(BaseMiddleware):
    """Фабрика сессий берётся из данных диспетчера (dp["session_factory"])."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        session_factory: async_sessionmaker = data["session_factory"]
        async with session_factory() as session:
            data["session"] = session
            result = await handler(event, data)
            await session.commit()  # при исключении сессия закроется с откатом
            return result
