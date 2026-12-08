"""Точка входа: python -m bot"""

import asyncio
import logging

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.types import LinkPreviewOptions
from sqlalchemy import inspect

from bot.config import get_settings
from bot.db.base import create_engine, create_session_factory
from bot.db.repositories import users
from bot.dispatcher import create_dispatcher
from bot.logging_setup import setup_logging
from bot.notifier import TelegramNotifier
from bot.scheduler.setup import create_scheduler
from bot.services.clock import Clock
from bot.services.reminders import Reminders

log = logging.getLogger("bot")


async def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_dir)
    log.info("Старт в режиме %s, TZ %s", settings.mode, settings.timezone)
    if settings.mode == "prod" and settings.proxy_url:
        log.warning("PROXY_URL задан, но в prod прокси не используется")

    engine = create_engine(settings.db_url)
    async with engine.connect() as conn:
        tables = await conn.run_sync(lambda c: inspect(c).get_table_names())
    if "alembic_version" not in tables:
        raise SystemExit("База не создана: выполните `alembic upgrade head`")

    session_factory = create_session_factory(engine)
    clock = Clock(settings.tz)
    async with session_factory() as session:
        await users.ensure_admins(session, settings.initial_admin_ids, clock.utcnow())
        await session.commit()

    proxy = settings.effective_proxy
    bot = Bot(
        token=settings.bot_token.get_secret_value(),
        session=AiohttpSession(proxy=proxy) if proxy else None,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
            link_preview=LinkPreviewOptions(is_disabled=True),
        ),
    )
    dp = create_dispatcher(session_factory=session_factory, clock=clock, settings=settings)

    reminders = Reminders(
        session_factory,
        clock,
        TelegramNotifier(bot),
        settings.lesson_remind_minutes,
        allowed_group_id=settings.allowed_group_id,
    )
    scheduler = create_scheduler(
        reminders, settings.timezone, settings.deadline_check_time, clock.now()
    )
    scheduler.start()
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()
        await engine.dispose()
        log.info("Остановлена")


if __name__ == "__main__":
    asyncio.run(main())
