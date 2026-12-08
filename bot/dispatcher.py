from typing import Any

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage, SimpleEventIsolation

from bot.handlers import router
from bot.middlewares.access import AccessMiddleware
from bot.middlewares.db import DbSessionMiddleware
from bot.middlewares.user import UserMiddleware


def create_dispatcher(**deps: Any) -> Dispatcher:
    """deps попадают в данные хендлеров: session_factory, clock, settings, …

    Роутеры — модульные, поэтому диспетчер создаётся один раз на процесс.
    """
    # MemoryStorage: рестарт сбрасывает начатый диалог — данные пишутся только
    # после подтверждения, так что это безопасно
    dp = Dispatcher(storage=MemoryStorage(), events_isolation=SimpleEventIsolation(), **deps)
    # Проверяем доступ до открытия сессии и регистрации пользователя.
    dp.update.outer_middleware(AccessMiddleware())
    # Порядок: сессия → пользователь (UserMiddleware нужна сессия)
    dp.update.outer_middleware(DbSessionMiddleware())
    dp.update.outer_middleware(UserMiddleware())
    dp.include_router(router)
    return dp
