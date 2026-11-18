from datetime import datetime

from sqlalchemy import func, select

from bot.db.models import User
from bot.db.repositories import users

NOW = datetime(2026, 10, 21, 9, 0)


async def test_upsert_does_not_duplicate_and_updates_names(session):
    await users.upsert(session, 42, "old", "Аня", NOW)
    user = await users.upsert(session, 42, "new", "Анна", NOW)
    assert await session.scalar(select(func.count()).select_from(User)) == 1
    assert (user.username, user.first_name) == ("new", "Анна")


async def test_upsert_keeps_is_admin(session):
    user = await users.upsert(session, 42, None, None, NOW)
    user.is_admin = True
    await session.flush()
    assert (await users.upsert(session, 42, None, None, NOW)).is_admin


async def test_ensure_admins_creates_and_promotes_never_demotes(session):
    await users.upsert(session, 1, None, "Староста", NOW)
    demoted_later = await users.upsert(session, 3, None, None, NOW)
    demoted_later.is_admin = True
    await users.ensure_admins(session, [1, 2], NOW)

    admins = {u.telegram_id for u in await users.list_admins(session)}
    assert admins == {1, 2, 3}
