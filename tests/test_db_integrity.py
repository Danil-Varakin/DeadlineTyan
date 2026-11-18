"""FK/UNIQUE/CHECK работают на уровне БД (PRAGMA foreign_keys включён)."""

from datetime import date, datetime, time

import pytest
from sqlalchemy.exc import IntegrityError

from bot.db.models import FORMAT_OFFLINE, FORMAT_ONLINE, Deadline, Discipline, Lesson, User
from bot.db.repositories import disciplines, lessons, reminder_log
from bot.db.repositories import settings as settings_repo
from bot.db.repositories.settings import NotifyTarget

NOW = datetime(2026, 10, 21, 9, 0)


def make_discipline(name_key: str = "матан") -> Discipline:
    return Discipline(name="Матан", name_key=name_key, created_at=NOW)


def make_lesson(discipline_id: int, **overrides) -> Lesson:
    fields = dict(
        discipline_id=discipline_id,
        weekday=1,
        start_time=time(9, 0),
        end_time=time(10, 30),
        format=FORMAT_OFFLINE,
        room="101",
        created_at=NOW,
    )
    fields.update(overrides)
    return Lesson(**fields)


async def test_foreign_keys_enabled(session):
    result = await session.execute(__import__("sqlalchemy").text("PRAGMA foreign_keys"))
    assert result.scalar() == 1


async def test_delete_discipline_with_lesson_is_restricted(session):
    discipline = await disciplines.add(session, make_discipline())
    await lessons.add(session, make_lesson(discipline.id))
    await session.commit()

    with pytest.raises(IntegrityError):
        await disciplines.delete(session, discipline)


async def test_delete_discipline_with_deadline_is_restricted(session):
    discipline = await disciplines.add(session, make_discipline())
    user = User(telegram_id=1, registered_at=NOW)
    session.add(user)
    await session.flush()
    session.add(
        Deadline(
            discipline_id=discipline.id,
            title="Лаба",
            due_at=NOW,
            created_by=user.id,
            created_at=NOW,
        )
    )
    await session.commit()

    assert await disciplines.count_links(session, discipline.id) == (0, 1)
    with pytest.raises(IntegrityError):
        await disciplines.delete(session, discipline)


async def test_delete_lesson_cascades_reminder_log(session):
    discipline = await disciplines.add(session, make_discipline())
    lesson = await lessons.add(session, make_lesson(discipline.id))
    assert await reminder_log.try_claim(session, lesson.id, date(2026, 10, 19), NOW)
    await session.commit()

    await lessons.delete(session, lesson)
    await session.commit()
    assert not await reminder_log.exists(session, lesson.id, date(2026, 10, 19))


async def test_duplicate_name_key_rejected(session):
    await disciplines.add(session, make_discipline())
    with pytest.raises(IntegrityError):
        await disciplines.add(session, make_discipline())


@pytest.mark.parametrize(
    "overrides",
    [
        {"weekday": 8},
        {"start_time": time(11, 0), "end_time": time(10, 0)},
        {"format": "hybrid"},
        {"format": FORMAT_OFFLINE, "room": None},
        {"format": FORMAT_ONLINE, "room": None, "link": None},
    ],
)
async def test_lesson_checks(session, overrides):
    discipline = await disciplines.add(session, make_discipline())
    with pytest.raises(IntegrityError):
        await lessons.add(session, make_lesson(discipline.id, **overrides))


async def test_reminder_claim_only_once(session):
    discipline = await disciplines.add(session, make_discipline())
    lesson = await lessons.add(session, make_lesson(discipline.id))
    day = date(2026, 10, 19)

    assert await reminder_log.try_claim(session, lesson.id, day, NOW)
    assert not await reminder_log.try_claim(session, lesson.id, day, NOW)
    await reminder_log.release(session, lesson.id, day)
    assert await reminder_log.try_claim(session, lesson.id, day, NOW)


async def test_overlap_query(session):
    discipline = await disciplines.add(session, make_discipline())
    other = await disciplines.add(session, make_discipline("физика"))
    existing = await lessons.add(session, make_lesson(discipline.id))

    assert await lessons.find_exact(session, 1, time(9, 0), discipline.id) is existing
    assert await lessons.find_exact(session, 1, time(9, 0), discipline.id, existing.id) is None
    assert await lessons.find_overlapping(session, 1, time(10, 0), time(11, 0)) == [existing]
    # Касание границ — не пересечение
    assert await lessons.find_overlapping(session, 1, time(10, 30), time(12, 0)) == []
    assert await lessons.find_overlapping(session, 2, time(9, 0), time(10, 30)) == []
    assert other.id != discipline.id


async def test_notify_target_roundtrip(session):
    assert await settings_repo.get_notify_target(session) is None
    await settings_repo.set_notify_target(session, NotifyTarget(-100123, 7))
    assert await settings_repo.get_notify_target(session) == NotifyTarget(-100123, 7)
    # Перенос в чат без топиков — thread_id сбрасывается
    await settings_repo.set_notify_target(session, NotifyTarget(-100456, None))
    assert await settings_repo.get_notify_target(session) == NotifyTarget(-100456, None)
