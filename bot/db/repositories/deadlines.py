from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Deadline

# Все datetime-аргументы — naive UTC, как в БД


async def list_actual(session: AsyncSession, now_utc: datetime) -> list[Deadline]:
    """Актуальные: due_at >= now, от ближайшего."""
    query = (
        select(Deadline).where(Deadline.due_at >= now_utc).order_by(Deadline.due_at, Deadline.id)
    )
    return list(await session.scalars(query))


async def list_archive(
    session: AsyncSession, now_utc: datetime, discipline_id: int | None = None
) -> list[Deadline]:
    """Архив: due_at < now, от новых к старым, с необязательным фильтром."""
    query = select(Deadline).where(Deadline.due_at < now_utc)
    if discipline_id is not None:
        query = query.where(Deadline.discipline_id == discipline_id)
    return list(await session.scalars(query.order_by(Deadline.due_at.desc(), Deadline.id.desc())))


async def list_by_discipline(
    session: AsyncSession, discipline_id: int, exclude_id: int | None = None
) -> list[Deadline]:
    """Все дедлайны дисциплины, включая архив (для проверки дублей)."""
    query = select(Deadline).where(Deadline.discipline_id == discipline_id)
    if exclude_id is not None:
        query = query.where(Deadline.id != exclude_id)
    return list(await session.scalars(query.order_by(Deadline.due_at)))


async def list_actual_by_discipline(
    session: AsyncSession, discipline_id: int, now_utc: datetime
) -> list[Deadline]:
    query = (
        select(Deadline)
        .where(Deadline.discipline_id == discipline_id, Deadline.due_at >= now_utc)
        .order_by(Deadline.due_at)
    )
    return list(await session.scalars(query))


async def list_pending_reminders(session: AsyncSession, now_utc: datetime) -> list[Deadline]:
    """Для напоминаний: будущие дедлайны, у которых снят хотя бы один флаг."""
    query = (
        select(Deadline)
        .where(
            Deadline.due_at > now_utc,
            (Deadline.reminded_3d.is_(False)) | (Deadline.reminded_1d.is_(False)),
        )
        .order_by(Deadline.due_at)
    )
    return list(await session.scalars(query))


async def get(session: AsyncSession, deadline_id: int) -> Deadline | None:
    return await session.get(Deadline, deadline_id)


async def add(session: AsyncSession, deadline: Deadline) -> Deadline:
    session.add(deadline)
    await session.flush()
    return deadline


async def delete(session: AsyncSession, deadline: Deadline) -> None:
    await session.delete(deadline)
    await session.flush()
