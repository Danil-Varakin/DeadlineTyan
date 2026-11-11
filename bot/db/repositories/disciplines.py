from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Deadline, Discipline, Lesson


async def list_all(session: AsyncSession) -> list[Discipline]:
    # name_key уже в нижнем регистре — SQLite не умеет lower() для кириллицы
    return list(await session.scalars(select(Discipline).order_by(Discipline.name_key)))


async def get(session: AsyncSession, discipline_id: int) -> Discipline | None:
    return await session.get(Discipline, discipline_id)


async def find_by_key(
    session: AsyncSession, name_key: str, exclude_id: int | None = None
) -> Discipline | None:
    query = select(Discipline).where(Discipline.name_key == name_key)
    if exclude_id is not None:
        query = query.where(Discipline.id != exclude_id)
    return await session.scalar(query)


async def add(session: AsyncSession, discipline: Discipline) -> Discipline:
    session.add(discipline)
    await session.flush()
    return discipline


async def delete(session: AsyncSession, discipline: Discipline) -> None:
    await session.delete(discipline)
    await session.flush()


async def count_links(session: AsyncSession, discipline_id: int) -> tuple[int, int]:
    """Сколько пар и дедлайнов (включая архив) ссылаются на дисциплину."""
    lessons = await session.scalar(
        select(func.count()).select_from(Lesson).where(Lesson.discipline_id == discipline_id)
    )
    deadlines = await session.scalar(
        select(func.count()).select_from(Deadline).where(Deadline.discipline_id == discipline_id)
    )
    return lessons or 0, deadlines or 0
