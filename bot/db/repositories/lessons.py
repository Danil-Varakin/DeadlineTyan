from datetime import time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Lesson

_ORDER = (Lesson.weekday, Lesson.start_time, Lesson.id)


async def list_all(session: AsyncSession) -> list[Lesson]:
    return list(await session.scalars(select(Lesson).order_by(*_ORDER)))


async def list_by_weekday(session: AsyncSession, weekday: int) -> list[Lesson]:
    query = select(Lesson).where(Lesson.weekday == weekday).order_by(*_ORDER)
    return list(await session.scalars(query))


async def list_by_discipline(session: AsyncSession, discipline_id: int) -> list[Lesson]:
    query = select(Lesson).where(Lesson.discipline_id == discipline_id).order_by(*_ORDER)
    return list(await session.scalars(query))


async def get(session: AsyncSession, lesson_id: int) -> Lesson | None:
    return await session.get(Lesson, lesson_id)


async def find_exact(
    session: AsyncSession,
    weekday: int,
    start_time: time,
    discipline_id: int,
    exclude_id: int | None = None,
) -> Lesson | None:
    """Точный дубль: тот же день, начало и дисциплина."""
    query = select(Lesson).where(
        Lesson.weekday == weekday,
        Lesson.start_time == start_time,
        Lesson.discipline_id == discipline_id,
    )
    if exclude_id is not None:
        query = query.where(Lesson.id != exclude_id)
    return await session.scalar(query)


async def find_overlapping(
    session: AsyncSession,
    weekday: int,
    start_time: time,
    end_time: time,
    exclude_id: int | None = None,
) -> list[Lesson]:
    """Пересечение: new.start < old.end AND new.end > old.start."""
    query = select(Lesson).where(
        Lesson.weekday == weekday,
        Lesson.start_time < end_time,
        Lesson.end_time > start_time,
    )
    if exclude_id is not None:
        query = query.where(Lesson.id != exclude_id)
    return list(await session.scalars(query.order_by(*_ORDER)))


async def add(session: AsyncSession, lesson: Lesson) -> Lesson:
    session.add(lesson)
    await session.flush()
    return lesson


async def delete(session: AsyncSession, lesson: Lesson) -> None:
    await session.delete(lesson)
    await session.flush()
