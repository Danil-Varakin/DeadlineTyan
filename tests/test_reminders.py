"""Напоминания: окно в 15 минут, «ровно один раз», повтор после ошибки отправки."""

from datetime import datetime, time

import pytest
from sqlalchemy import select

from bot.db.models import FORMAT_OFFLINE, Deadline, Discipline, Lesson, User
from bot.db.repositories import settings as settings_repo
from bot.db.repositories.settings import NotifyTarget
from bot.scheduler.setup import create_scheduler, needs_catch_up
from bot.services.reminders import Reminders, deadline_reminder_kind
from tests.conftest import MSK, FixedClock

TARGET = NotifyTarget(-100500, 7)


class FakeNotifier:
    def __init__(self) -> None:
        self.sent: list[tuple[NotifyTarget, str]] = []
        self.fail = False

    async def __call__(self, target: NotifyTarget, text: str) -> bool:
        if self.fail:
            return False
        self.sent.append((target, text))
        return True


@pytest.fixture
def notifier() -> FakeNotifier:
    return FakeNotifier()


@pytest.fixture
def reminders(session_factory, clock, notifier) -> Reminders:
    return Reminders(
        session_factory, clock, notifier, lesson_remind_minutes=15, allowed_group_id=TARGET.chat_id
    )


@pytest.fixture
async def setup_db(session_factory, clock):
    """Дисциплина, админ и настроенный топик. Возвращает id дисциплины и пользователя."""
    async with session_factory() as session:
        discipline = Discipline(
            name="Матан", name_key="матан", teacher="Иванов И.И.", created_at=clock.utcnow()
        )
        user = User(telegram_id=1, is_admin=True, registered_at=clock.utcnow())
        session.add_all([discipline, user])
        await settings_repo.set_notify_target(session, TARGET)
        await session.commit()
        return discipline.id, user.id


async def add_deadline(session_factory, clock, setup_db, due_local: datetime, **flags) -> int:
    discipline_id, user_id = setup_db
    async with session_factory() as session:
        deadline = Deadline(
            discipline_id=discipline_id,
            title="Лаба 3",
            due_at=clock.to_utc(due_local),
            created_by=user_id,
            created_at=clock.utcnow(),
            **flags,
        )
        session.add(deadline)
        await session.commit()
        return deadline.id


async def flags(session_factory, deadline_id: int) -> tuple[bool, bool]:
    async with session_factory() as session:
        d = await session.scalar(select(Deadline).where(Deadline.id == deadline_id))
        return d.reminded_3d, d.reminded_1d


def at(clock: FixedClock, *args) -> None:
    clock.current = datetime(*args, tzinfo=MSK)


# --- Дедлайны ---


@pytest.mark.parametrize(
    ("days", "r3", "r1", "expected"),
    [
        (4, False, False, None),
        (3, False, False, "3d"),
        (2, False, False, "3d"),  # бот лежал в «третий» день
        (3, True, False, None),
        (1, False, False, "1d"),  # «за 3 дня» уже не шлём
        (1, True, False, "1d"),
        (0, True, False, "1d"),
        (1, True, True, None),
    ],
)
def test_deadline_reminder_kind(days, r3, r1, expected):
    assert deadline_reminder_kind(days, r3, r1) == expected


async def test_deadline_3d_then_1d_exactly_once(
    reminders, notifier, session_factory, clock, setup_db
):
    deadline_id = await add_deadline(session_factory, clock, setup_db, datetime(2026, 10, 24, 18))

    at(clock, 2026, 10, 21, 9, 0)  # за 3 дня
    assert await reminders.deadlines() == 1
    assert "Через 3 дня" in notifier.sent[0][1] and notifier.sent[0][0] == TARGET
    assert await reminders.deadlines() == 0  # рестарт / повторный запуск
    assert await flags(session_factory, deadline_id) == (True, False)

    at(clock, 2026, 10, 22, 9, 0)  # за 2 дня — ничего
    assert await reminders.deadlines() == 0

    at(clock, 2026, 10, 23, 9, 0)  # за 1 день
    assert await reminders.deadlines() == 1
    assert "Завтра" in notifier.sent[-1][1]
    assert await reminders.deadlines() == 0
    assert await flags(session_factory, deadline_id) == (True, True)


async def test_deadline_after_outage_sends_only_1d(
    reminders, notifier, session_factory, clock, setup_db
):
    deadline_id = await add_deadline(session_factory, clock, setup_db, datetime(2026, 10, 22, 18))
    at(clock, 2026, 10, 21, 10, 0)  # d=1, ни одного напоминания ещё не было
    assert await reminders.deadlines() == 1
    assert await reminders.deadlines() == 0
    assert len(notifier.sent) == 1
    assert await flags(session_factory, deadline_id) == (True, True)


async def test_deadline_send_failure_keeps_flag(
    reminders, notifier, session_factory, clock, setup_db
):
    deadline_id = await add_deadline(session_factory, clock, setup_db, datetime(2026, 10, 24, 18))
    at(clock, 2026, 10, 21, 9, 0)
    notifier.fail = True
    assert await reminders.deadlines() == 0
    assert await flags(session_factory, deadline_id) == (False, False)
    notifier.fail = False
    assert await reminders.deadlines() == 1


async def test_past_deadline_not_reminded(reminders, notifier, session_factory, clock, setup_db):
    await add_deadline(session_factory, clock, setup_db, datetime(2026, 10, 21, 11, 0))
    at(clock, 2026, 10, 21, 12, 0)
    assert await reminders.deadlines() == 0


async def test_today_deadline_text(reminders, notifier, session_factory, clock, setup_db):
    await add_deadline(
        session_factory, clock, setup_db, datetime(2026, 10, 21, 18, 0), reminded_3d=True
    )
    at(clock, 2026, 10, 21, 9, 0)
    await reminders.deadlines()
    assert "Сегодня сдача" in notifier.sent[0][1] and "18:00" in notifier.sent[0][1]


async def test_no_target_no_messages(reminders, notifier, session_factory, clock, setup_db):
    await add_deadline(session_factory, clock, setup_db, datetime(2026, 10, 24, 18))
    async with session_factory() as session:
        await settings_repo.set_value(session, settings_repo.NOTIFY_CHAT_ID, None)
        await session.commit()
    at(clock, 2026, 10, 21, 9, 0)
    assert await reminders.deadlines() == 0
    assert notifier.sent == []


@pytest.mark.parametrize("allowed_group_id", [None, -100501])
async def test_stale_target_outside_allowed_group_is_ignored(
    reminders, notifier, session_factory, clock, setup_db, allowed_group_id
):
    reminders.allowed_group_id = allowed_group_id
    deadline_id = await add_deadline(session_factory, clock, setup_db, datetime(2026, 10, 24, 18))
    at(clock, 2026, 10, 21, 9)

    assert await reminders.deadlines() == 0
    assert notifier.sent == []
    assert await flags(session_factory, deadline_id) == (False, False)


# --- Пары ---


async def add_lesson(session_factory, setup_db, start: time, weekday: int = 3) -> int:
    discipline_id, _ = setup_db
    async with session_factory() as session:
        lesson = Lesson(
            discipline_id=discipline_id,
            weekday=weekday,
            start_time=start,
            end_time=time(start.hour + 1, start.minute),
            format=FORMAT_OFFLINE,
            room="301",
            created_at=datetime(2026, 10, 1),
        )
        session.add(lesson)
        await session.commit()
        return lesson.id


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        ((14, 44, 59), 0),
        ((14, 45, 0), 1),
        ((14, 59, 0), 1),
        ((15, 0, 0), 0),  # пара уже началась
        ((15, 10, 0), 0),
    ],
)
async def test_lesson_window(reminders, session_factory, clock, setup_db, now, expected):
    await add_lesson(session_factory, setup_db, time(15, 0))
    at(clock, 2026, 10, 21, *now)  # среда
    assert await reminders.lessons() == expected


async def test_lesson_reminded_once_per_day(reminders, notifier, session_factory, clock, setup_db):
    await add_lesson(session_factory, setup_db, time(15, 0))
    at(clock, 2026, 10, 21, 14, 45)
    assert await reminders.lessons() == 1
    at(clock, 2026, 10, 21, 14, 46)  # следующий тик / рестарт
    assert await reminders.lessons() == 0
    text = notifier.sent[0][1]
    assert "Через 15 мин" in text and "Матан" in text and "Иванов" in text and "301" in text

    at(clock, 2026, 10, 28, 14, 45)  # через неделю — снова
    assert await reminders.lessons() == 1


async def test_two_lessons_same_time_two_messages(
    reminders, notifier, session_factory, setup_db, clock
):
    async with session_factory() as session:
        other = Discipline(name="Физика", name_key="физика", created_at=clock.utcnow())
        session.add(other)
        await session.commit()
    await add_lesson(session_factory, setup_db, time(10, 0))
    await add_lesson(session_factory, (other.id, None), time(10, 0))
    at(clock, 2026, 10, 21, 9, 50)
    assert await reminders.lessons() == 2


async def test_lesson_send_failure_retried_next_tick(
    reminders, notifier, session_factory, clock, setup_db
):
    await add_lesson(session_factory, setup_db, time(15, 0))
    at(clock, 2026, 10, 21, 14, 45)
    notifier.fail = True
    assert await reminders.lessons() == 0
    notifier.fail = False
    at(clock, 2026, 10, 21, 14, 46)
    assert await reminders.lessons() == 1
    assert "Через 14 мин" in notifier.sent[0][1]


async def test_other_weekday_ignored(reminders, session_factory, clock, setup_db):
    await add_lesson(session_factory, setup_db, time(15, 0), weekday=4)
    at(clock, 2026, 10, 21, 14, 50)
    assert await reminders.lessons() == 0


# --- Планировщик ---


def test_catch_up():
    assert needs_catch_up(datetime(2026, 10, 21, 9, 0, tzinfo=MSK), time(9, 0))
    assert not needs_catch_up(datetime(2026, 10, 21, 8, 59, tzinfo=MSK), time(9, 0))


def test_scheduler_jobs(reminders):
    scheduler = create_scheduler(
        reminders, "Europe/Moscow", time(9, 0), datetime(2026, 10, 21, 10, 0, tzinfo=MSK)
    )
    assert {job.id for job in scheduler.get_jobs()} == {
        "deadlines",
        "lessons",
        "deadlines_catch_up",
    }
    early = create_scheduler(
        reminders, "Europe/Moscow", time(9, 0), datetime(2026, 10, 21, 8, 0, tzinfo=MSK)
    )
    assert {job.id for job in early.get_jobs()} == {"deadlines", "lessons"}
