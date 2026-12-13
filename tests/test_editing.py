"""Неделя, все пары, архив, изменение и удаление записей."""

from datetime import datetime, time

import pytest
from sqlalchemy import func, select

from bot import texts
from bot.db.models import FORMAT_OFFLINE, FORMAT_ONLINE, Deadline, Discipline, Lesson, User
from bot.handlers.common import split_blocks
from bot.keyboards.callbacks import Act, Item, Nav, Section
from tests.tg import ADMIN_ID, STUDENT_ID, Person, make_admin

# Часы в conftest: среда 21.10.2026 12:00 (МСК)


@pytest.fixture
async def admin(dp, bot, fake, session_factory) -> Person:
    person = Person(ADMIN_ID, dp, bot, fake)
    await person.say("/start")
    await make_admin(session_factory, ADMIN_ID)
    return person


@pytest.fixture
async def student(dp, bot, fake) -> Person:
    person = Person(STUDENT_ID, dp, bot, fake)
    await person.say("/start")
    return person


@pytest.fixture
async def db(session_factory, clock, admin):
    """Матан (пара в Пн 9:00, очно) и Физика; дедлайны: будущий и архивный."""
    async with session_factory() as session:
        author = await session.scalar(select(User).where(User.telegram_id == ADMIN_ID))
        matan = Discipline(
            name="Матан", name_key="матан", teacher="Иванов И.И.", created_at=clock.utcnow()
        )
        physics = Discipline(name="Физика", name_key="физика", created_at=clock.utcnow())
        session.add_all([matan, physics])
        await session.flush()
        session.add_all(
            [
                Lesson(
                    discipline_id=matan.id,
                    weekday=1,
                    start_time=time(9),
                    end_time=time(10, 30),
                    format=FORMAT_OFFLINE,
                    room="301",
                    created_at=clock.utcnow(),
                ),
                Deadline(
                    discipline_id=matan.id,
                    title="Лаба 3",
                    due_at=clock.to_utc(datetime(2026, 10, 30, 18)),
                    created_by=author.id,
                    created_at=clock.utcnow(),
                ),
                Deadline(
                    discipline_id=physics.id,
                    title="Реферат",
                    due_at=clock.to_utc(datetime(2026, 10, 1, 23, 59)),
                    created_by=author.id,
                    created_at=clock.utcnow(),
                ),
            ]
        )
        await session.commit()
        return {"matan": matan.id, "physics": physics.id}


async def get(session_factory, model, **where):
    async with session_factory() as session:
        query = select(model).filter_by(**where)
        return await session.scalar(query)


async def count(session_factory, model) -> int:
    async with session_factory() as session:
        return await session.scalar(select(func.count()).select_from(model))


# --- Просмотр ---


def test_split_blocks():
    assert split_blocks(["a", "b"], limit=10) == ["a\n\nb"]
    assert split_blocks(["aaaa", "bbbb", "cc"], limit=10) == ["aaaa\n\nbbbb", "cc"]
    assert all(len(c) <= 4096 for c in split_blocks(["x" * 3000] * 5))


async def test_week(student, db):
    await student.press(texts.BTN_SCHEDULE)
    week = await student.press(texts.BTN_WEEK)
    assert "Понедельник" in week and "Матан" in week and "ауд. 301" in week
    assert week.count(texts.NO_LESSONS_DAY) == 6


async def test_long_week_is_split(student, session_factory, clock, db, fake):
    async with session_factory() as session:
        for hour in range(8, 22):
            for minute in (0, 30):
                discipline = Discipline(
                    name=f"Дисциплина {hour}:{minute} " + "х" * 150,
                    name_key=f"д{hour}{minute}",
                    created_at=clock.utcnow(),
                )
                session.add(discipline)
                await session.flush()
                session.add(
                    Lesson(
                        discipline_id=discipline.id,
                        weekday=2,
                        start_time=time(hour, minute),
                        end_time=time(hour, minute + 20),
                        format=FORMAT_ONLINE,
                        link="https://meet.example.com/" + "y" * 100,
                        created_at=clock.utcnow(),
                    )
                )
        await session.commit()
    await student.press(texts.BTN_SCHEDULE)
    calls_before = len(fake.calls)
    await student.press(texts.BTN_WEEK)
    shown = [c.text for c in fake.screens(STUDENT_ID)[: len(fake.calls) - calls_before]]
    assert len(shown) >= 2 and all(len(t) <= 4096 for t in shown)


async def test_all_lessons_admin_only(admin, student, db):
    await admin.press(texts.BTN_SCHEDULE)
    await admin.press(texts.BTN_ALL_LESSONS)
    card = await admin.press("Пн 09:00 — Матан")
    assert "Понедельник" in card and texts.BTN_EDIT in admin.buttons

    before = student.screen
    await student.press_data(Nav(section=Section.lessons).pack())
    assert student.screen == before  # студенту список не показывается


async def test_archive_and_filter(student, db):
    await student.press(texts.BTN_DEADLINES)
    archive = await student.press(texts.BTN_ARCHIVE)
    assert archive == texts.ARCHIVE_TITLE
    assert any("Реферат" in b for b in student.buttons)
    assert not any("Лаба 3" in b for b in student.buttons)
    card = await student.press(next(b for b in student.buttons if "Реферат" in b))
    assert "в архиве" in card

    await student.press(texts.BTN_BACK)
    await student.press(texts.BTN_FILTER)
    assert await student.press("Матан") == texts.ARCHIVE_EMPTY
    await student.press(texts.BTN_FILTER)
    assert "Физика" in await student.press("Физика")


# --- Удаление ---


async def test_delete_discipline_with_links_refused(admin, session_factory, db):
    await admin.press_data(Act(section=Section.disc, action="del", id=db["matan"]).pack())
    assert "пар: 1" in admin.screen and "дедлайнов (включая архив): 1" in admin.screen
    assert await count(session_factory, Discipline) == 2


async def test_delete_flow(admin, session_factory, db):
    async with session_factory() as session:
        free = Discipline(name="Химия", name_key="химия", created_at=datetime(2026, 10, 1))
        session.add(free)
        await session.commit()
    await admin.press_data(Item(section=Section.disc, id=free.id).pack())
    await admin.press(texts.BTN_DELETE)
    assert await admin.press(texts.BTN_NO) != texts.DELETED  # «Нет» — назад к карточке
    await admin.press(texts.BTN_DELETE)
    assert await admin.press(texts.BTN_YES_DELETE) == texts.DELETED
    assert await get(session_factory, Discipline, id=free.id) is None

    lesson = await get(session_factory, Lesson, weekday=1)
    await admin.press_data(Act(section=Section.lessons, action="del", id=lesson.id).pack())
    assert await admin.press(texts.BTN_YES_DELETE) == texts.DELETED
    deadline = await get(session_factory, Deadline, title="Лаба 3")
    await admin.press_data(Act(section=Section.deadline, action="del", id=deadline.id).pack())
    assert "Лаба 3" in admin.screen
    await admin.press(texts.BTN_YES_DELETE)
    assert (await count(session_factory, Lesson), await count(session_factory, Deadline)) == (0, 1)


async def test_student_cannot_delete(student, session_factory, db):
    await student.press_data(Act(section=Section.lessons, action="del_yes", id=1).pack())
    assert await count(session_factory, Lesson) == 1


# --- Изменение ---


async def edit(admin: Person, section: Section, record_id: int, field: str) -> str:
    return await admin.press_data(
        Act(section=section, action="field", id=record_id, field=field).pack()
    )


async def test_edit_menu(admin, db):
    await admin.press_data(Item(section=Section.disc, id=db["matan"]).pack())
    await admin.press(texts.BTN_EDIT)
    assert set(admin.buttons) >= {"Название", "Преподаватель", texts.BTN_BACK}


async def test_edit_discipline_name(admin, session_factory, db):
    assert await edit(admin, Section.disc, db["matan"], "name") == texts.ASK_DISCIPLINE_NAME
    assert texts.discipline_exists("Физика") in await admin.say("физика")
    summary = await admin.say("МАТАН")  # регистр своего же названия — не дубль
    assert "Было: Матан" in summary and "Стало: МАТАН" in summary
    assert await admin.press(texts.BTN_SAVE) == texts.EDIT_SAVED
    assert (await get(session_factory, Discipline, id=db["matan"])).name == "МАТАН"


async def test_edit_teacher_clear_and_cancel(admin, session_factory, db):
    await edit(admin, Section.disc, db["matan"], "teacher")
    summary = await admin.press(texts.BTN_CLEAR)
    assert texts.TEACHER_UNKNOWN in summary
    assert await admin.press(texts.BTN_CANCEL) == texts.CANCELLED
    assert (await get(session_factory, Discipline, id=db["matan"])).teacher == "Иванов И.И."

    await edit(admin, Section.disc, db["matan"], "teacher")
    await admin.press(texts.BTN_CLEAR)
    await admin.press(texts.BTN_SAVE)
    assert (await get(session_factory, Discipline, id=db["matan"])).teacher is None


async def test_edit_lesson_time_conflicts(admin, session_factory, clock, db):
    async with session_factory() as session:
        other = Lesson(
            discipline_id=db["physics"],
            weekday=1,
            start_time=time(11),
            end_time=time(12, 30),
            format=FORMAT_OFFLINE,
            room="101",
            created_at=clock.utcnow(),
        )
        session.add(other)
        await session.commit()
    lesson = await get(session_factory, Lesson, discipline_id=db["matan"])

    await edit(admin, Section.lessons, lesson.id, "time")
    assert texts.ERR_TIME_ORDER in await admin.say("12:00-11:00")
    warning = await admin.say("10:00-11:30")  # пересекается с Физикой
    assert "Физика" in warning
    summary = await admin.press(texts.BTN_SAVE_ANYWAY)
    assert "09:00–10:30" in summary and "10:00–11:30" in summary
    await admin.press(texts.BTN_SAVE)
    assert (await get(session_factory, Lesson, id=lesson.id)).start_time == time(10)


async def test_edit_lesson_exact_duplicate_rejected(admin, session_factory, clock, db):
    async with session_factory() as session:
        twin = Lesson(
            discipline_id=db["matan"],
            weekday=2,
            start_time=time(9),
            end_time=time(10, 30),
            format=FORMAT_OFFLINE,
            room="1",
            created_at=clock.utcnow(),
        )
        session.add(twin)
        await session.commit()
    await edit(admin, Section.lessons, twin.id, "weekday")
    assert "уже есть" in await admin.press("Пн")
    assert "Было: Вторник" in await admin.press("Ср")  # тот же шаг — выбираем другой день


async def test_edit_lesson_format_clears_other_field(admin, session_factory, db):
    lesson = await get(session_factory, Lesson, discipline_id=db["matan"])
    await edit(admin, Section.lessons, lesson.id, "format")
    assert await admin.press(texts.BTN_ONLINE) == texts.ASK_LINK
    assert texts.ERR_LINK in await admin.say("meet")
    summary = await admin.say("https://meet.example.com/m")
    assert "ауд. 301" in summary and "дистанционно" in summary
    await admin.press(texts.BTN_SAVE)
    lesson = await get(session_factory, Lesson, id=lesson.id)
    assert (lesson.format, lesson.room, lesson.link) == (
        FORMAT_ONLINE,
        None,
        "https://meet.example.com/m",
    )


async def test_edit_deadline_due_recalculates_flags(admin, session_factory, db):
    deadline = await get(session_factory, Deadline, title="Лаба 3")
    await edit(admin, Section.deadline, deadline.id, "due")
    assert texts.ERR_DATE_PAST in await admin.say("01.10.2026")
    summary = await admin.say("23.10.2026 10:00")
    assert "30.10.2026 18:00" in summary and "23.10.2026 10:00" in summary
    await admin.press(texts.BTN_SAVE)
    deadline = await get(session_factory, Deadline, id=deadline.id)
    assert deadline.due_at == datetime(2026, 10, 23, 7, 0)
    assert (deadline.reminded_3d, deadline.reminded_1d) == (True, False)  # d=2


async def test_edit_deadline_title_duplicates(admin, session_factory, clock, db):
    deadline = await get(session_factory, Deadline, title="Лаба 3")
    async with session_factory() as session:
        session.add(
            Deadline(
                discipline_id=db["matan"],
                title="Лаба 4",
                due_at=clock.to_utc(datetime(2026, 11, 5, 18)),
                created_by=deadline.created_by,
                created_at=clock.utcnow(),
            )
        )
        await session.commit()
    await edit(admin, Section.deadline, deadline.id, "title")
    warning = await admin.say("лаба 4")
    assert "Это другое задание?" in warning
    await admin.press(texts.BTN_OTHER_TASK)
    await admin.press(texts.BTN_SAVE)
    assert (await get(session_factory, Deadline, id=deadline.id)).title == "лаба 4"


async def test_edit_deadline_discipline_and_description(admin, session_factory, db):
    deadline = await get(session_factory, Deadline, title="Лаба 3")
    await edit(admin, Section.deadline, deadline.id, "discipline")
    assert "Стало: Физика" in await admin.press("Физика")
    await admin.press(texts.BTN_SAVE)
    await edit(admin, Section.deadline, deadline.id, "description")
    await admin.say("<b>сдать в LMS</b>")
    await admin.press(texts.BTN_SAVE)
    deadline = await get(session_factory, Deadline, id=deadline.id)
    assert (deadline.discipline_id, deadline.description) == (db["physics"], "<b>сдать в LMS</b>")
    card = await admin.press(texts.BTN_BACK)
    assert "&lt;b&gt;сдать в LMS&lt;/b&gt;" in card
