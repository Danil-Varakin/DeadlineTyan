"""Планировщик — только «тикалка»: задачи в памяти, гарантии «ровно один раз» в БД."""

from datetime import datetime, time

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from bot.services.reminders import Reminders


def needs_catch_up(now_local: datetime, check_time: time) -> bool:
    """Бот стартовал после сегодняшней проверки — значит, она могла не пройти."""
    return now_local.time().replace(tzinfo=None) >= check_time


def create_scheduler(
    reminders: Reminders, timezone: str, check_time: time, now_local: datetime
) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(
        timezone=timezone,
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 60},
    )
    scheduler.add_job(
        reminders.deadlines,
        "cron",
        hour=check_time.hour,
        minute=check_time.minute,
        id="deadlines",
        replace_existing=True,
    )
    # Каждую минуту в :00 — точность ±1 минута для «за 15 минут до пары»
    scheduler.add_job(reminders.lessons, "cron", second=0, id="lessons", replace_existing=True)
    if needs_catch_up(now_local, check_time):
        scheduler.add_job(reminders.deadlines, id="deadlines_catch_up")  # сразу после старта
    return scheduler
