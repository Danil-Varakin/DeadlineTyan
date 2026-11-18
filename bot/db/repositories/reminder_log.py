from datetime import date, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import LessonReminderLog


async def exists(session: AsyncSession, lesson_id: int, lesson_date: date) -> bool:
    query = select(LessonReminderLog.id).where(
        LessonReminderLog.lesson_id == lesson_id, LessonReminderLog.lesson_date == lesson_date
    )
    return await session.scalar(query) is not None


async def try_claim(
    session: AsyncSession, lesson_id: int, lesson_date: date, sent_at: datetime
) -> bool:
    """«Захват» напоминания: UNIQUE не даст вставить запись дважды."""
    try:
        async with session.begin_nested():
            session.add(
                LessonReminderLog(lesson_id=lesson_id, lesson_date=lesson_date, sent_at=sent_at)
            )
    except IntegrityError:
        return False
    return True


async def release(session: AsyncSession, lesson_id: int, lesson_date: date) -> None:
    """Откат захвата после неудачной отправки — следующий тик попробует снова."""
    await session.execute(
        delete(LessonReminderLog).where(
            LessonReminderLog.lesson_id == lesson_id, LessonReminderLog.lesson_date == lesson_date
        )
    )
