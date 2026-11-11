from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import User


async def get_by_telegram_id(session: AsyncSession, telegram_id: int) -> User | None:
    return await session.scalar(select(User).where(User.telegram_id == telegram_id))


async def upsert(
    session: AsyncSession,
    telegram_id: int,
    username: str | None,
    first_name: str | None,
    now: datetime,
) -> User:
    """Найти или создать; обновить username/first_name. is_admin не трогает."""
    user = await get_by_telegram_id(session, telegram_id)
    if user is None:
        user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            is_admin=False,
            registered_at=now,
        )
        session.add(user)
        await session.flush()
        return user
    if user.username != username:
        user.username = username
    if user.first_name != first_name:
        user.first_name = first_name
    return user


async def ensure_admins(session: AsyncSession, telegram_ids: Iterable[int], now: datetime) -> None:
    """Сид из INITIAL_ADMIN_IDS: создать или повысить, но никогда не понижать."""
    for telegram_id in telegram_ids:
        user = await get_by_telegram_id(session, telegram_id)
        if user is None:
            session.add(User(telegram_id=telegram_id, is_admin=True, registered_at=now))
        elif not user.is_admin:
            user.is_admin = True
    await session.flush()


async def list_admins(session: AsyncSession) -> list[User]:
    return list(await session.scalars(select(User).where(User.is_admin.is_(True))))
