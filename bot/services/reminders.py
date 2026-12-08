"""Что и когда напоминать в группу. Планировщик только «тикает» —
что уже отправлено, знают флаги дедлайнов и журнал пар в БД, поэтому
рестарты, повторные и пропущенные тики безопасны."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy.ext.asyncio import async_sessionmaker

from bot import texts
from bot.db.repositories import deadlines as deadlines_repo
from bot.db.repositories import lessons as lessons_repo
from bot.db.repositories import reminder_log
from bot.db.repositories import settings as settings_repo
from bot.db.repositories.settings import NotifyTarget
from bot.services.clock import Clock
from bot.services.deadlines import days_left

log = logging.getLogger(__name__)


class Notifier(Protocol):
    async def __call__(self, target: NotifyTarget, text: str) -> bool:
        """Отправить сообщение; False — не получилось (причина уже в логе)."""


def deadline_reminder_kind(days: int, reminded_3d: bool, reminded_1d: bool) -> str | None:
    """Какое напоминание пора отправить.

    Условие «≤», а не «=»: если бот лежал весь день, когда до срока было ровно
    3 дня, напоминание придёт позже с фактическим остатком, а не потеряется.
    """
    if days <= 1 and not reminded_1d:
        return "1d"
    if days <= 3 and not reminded_3d:
        return "3d"
    return None


class Reminders:
    def __init__(
        self,
        session_factory: async_sessionmaker,
        clock: Clock,
        notify: Notifier,
        lesson_remind_minutes: int,
        *,
        allowed_group_id: int | None,
    ) -> None:
        self.session_factory = session_factory
        self.clock = clock
        self.notify = notify
        self.allowed_group_id = allowed_group_id
        self.window = timedelta(minutes=lesson_remind_minutes)
        self._deadlines_lock = asyncio.Lock()  # догоняющий запуск и cron не пересекутся
        self._lessons_lock = asyncio.Lock()

    async def _target(self) -> NotifyTarget | None:
        if self.allowed_group_id is None:
            log.warning("Разрешённая группа не настроена (ALLOWED_GROUP_ID)")
            return None
        async with self.session_factory() as session:
            target = await settings_repo.get_notify_target(session)
        if target is None:
            log.warning("Чат для уведомлений не настроен (/set_topic) — напоминания не отправлены")
        elif target.chat_id != self.allowed_group_id:
            log.warning("Чат для уведомлений не совпадает с ALLOWED_GROUP_ID. Повторите /set_topic")
            return None
        return target

    async def deadlines(self) -> int:
        """Ежедневная проверка дедлайнов. Возвращает число отправленных напоминаний."""
        async with self._deadlines_lock:
            target = await self._target()
            if target is None:
                return 0
            now = self.clock.now()
            async with self.session_factory() as session:
                pending = await deadlines_repo.list_pending_reminders(session, self.clock.utcnow())

            sent = 0
            for deadline in pending:
                due = self.clock.to_local(deadline.due_at)
                days = days_left(due, now)
                kind = deadline_reminder_kind(days, deadline.reminded_3d, deadline.reminded_1d)
                if kind is None:
                    continue
                async with self.session_factory() as session:
                    if not await deadlines_repo.claim_reminder(session, deadline.id, kind):
                        continue
                    await session.commit()

                text = texts.deadline_reminder(deadline.title, deadline.discipline.name, due, days)
                if await self.notify(target, text):
                    sent += 1
                    log.info("Напоминание %s о дедлайне id=%s отправлено", kind, deadline.id)
                    continue
                async with self.session_factory() as session:
                    await deadlines_repo.restore_flags(
                        session, deadline.id, deadline.reminded_3d, deadline.reminded_1d
                    )
                    await session.commit()
            return sent

    async def lessons(self) -> int:
        """Минутный тик: напомнить о парах, до начала которых ≤ N минут."""
        async with self._lessons_lock:
            now = self.clock.now()
            today = now.date()
            async with self.session_factory() as session:
                lessons = await lessons_repo.list_by_weekday(session, now.isoweekday())
            due = []
            for lesson in lessons:
                start = datetime.combine(today, lesson.start_time, tzinfo=self.clock.tz)
                if timedelta(0) < start - now <= self.window:
                    due.append((lesson, start))
            if not due:
                return 0
            target = await self._target()
            if target is None:
                return 0

            sent = 0
            for lesson, start in due:
                async with self.session_factory() as session:
                    claimed = await reminder_log.try_claim(
                        session, lesson.id, today, self.clock.utcnow()
                    )
                    await session.commit()
                if not claimed:
                    continue  # уже напомнили сегодня
                minutes = max(1, round((start - now).total_seconds() / 60))
                if await self.notify(target, texts.lesson_reminder(lesson, minutes)):
                    sent += 1
                    log.info("Напоминание о паре id=%s отправлено", lesson.id)
                    continue
                async with self.session_factory() as session:
                    await reminder_log.release(session, lesson.id, today)
                    await session.commit()
            return sent
