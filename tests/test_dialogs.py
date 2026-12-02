"""Сквозные сценарии админских диалогов: от кнопки «Добавить» до записи в БД."""

from datetime import datetime, time

import pytest
from sqlalchemy import func, select

from bot import texts
from bot.db.models import FORMAT_OFFLINE, Deadline, Discipline, Lesson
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


async def count(session_factory, model) -> int:
    async with session_factory() as session:
        return await session.scalar(select(func.count()).select_from(model))


async def add_discipline(admin: Person, name: str, teacher: str | None = None) -> str:
    await admin.press(texts.BTN_MENU) if texts.BTN_MENU in admin.buttons else await admin.say(
        "/start"
    )
    await admin.press(texts.BTN_DISCIPLINES)
    await admin.press(texts.BTN_ADD)
    await admin.say(name)
    if teacher:
        await admin.say(teacher)
    else:
        await admin.press(texts.BTN_SKIP)
    return await admin.press(texts.BTN_SAVE)


async def test_add_discipline(admin, session_factory):
    await admin.press(texts.BTN_DISCIPLINES)
    assert await admin.press(texts.BTN_ADD) == texts.ASK_DISCIPLINE_NAME
    assert await admin.say("  Мат   анализ ") == texts.ASK_TEACHER
    summary = await admin.say("Иванов И.И.")
    assert "Мат анализ" in summary and "Иванов И.И." in summary
    assert "Записала" in await admin.press(texts.BTN_SAVE)

    async with session_factory() as session:
        discipline = await session.scalar(select(Discipline))
    assert (discipline.name, discipline.name_key, discipline.teacher) == (
        "Мат анализ",
        "мат анализ",
        "Иванов И.И.",
    )


async def test_duplicate_discipline_repeats_step(admin, session_factory):
    await add_discipline(admin, "Расчёты")
    await admin.press(texts.BTN_DISCIPLINES)
    await admin.press(texts.BTN_ADD)
    reply = await admin.say("  расчеты ")
    assert reply == texts.discipline_exists("Расчёты")
    assert await admin.say("Физика") == texts.ASK_TEACHER  # тот же шаг, можно ввести другое
    assert await count(session_factory, Discipline) == 1


async def test_cancel_saves_nothing(admin, session_factory):
    await admin.press(texts.BTN_DISCIPLINES)
    await admin.press(texts.BTN_ADD)
    await admin.say("Физика")
    assert await admin.press(texts.BTN_CANCEL) == texts.CANCELLED
    assert await count(session_factory, Discipline) == 0
    # После отмены текст — снова «нажми кнопку в меню», а не шаг диалога
    assert await admin.say("Химия") == texts.USE_BUTTONS


async def test_wrong_input_types(admin):
    await admin.press(texts.BTN_DISCIPLINES)
    await admin.press(texts.BTN_ADD)
    assert await admin.send_sticker() == texts.SEND_TEXT
    assert await admin.say("/help") == texts.ERR_SLASH
    await admin.say("Физика")
    await admin.press(texts.BTN_SKIP)
    assert await admin.say("сохрани") == texts.PRESS_BUTTON  # шаг с кнопками


async def test_student_cannot_start_dialog(student, session_factory):
    await student.press(texts.BTN_DISCIPLINES)
    assert texts.BTN_ADD not in student.buttons
    await student.press_data("act:d:add:0:")  # подменённая кнопка админа
    assert await count(session_factory, Discipline) == 0
    assert await student.say("Физика") == texts.USE_BUTTONS


async def test_add_lesson_and_today(admin, student, session_factory):
    await add_discipline(admin, "Матан", "Иванов И.И.")
    await admin.press(texts.BTN_MENU)
    await admin.press(texts.BTN_SCHEDULE)
    await admin.press(texts.BTN_ADD)
    assert await admin.press("Ср") == texts.ASK_TIME
    assert await admin.say("13:00-12:00") == texts.ERR_TIME_ORDER
    assert await admin.say("9:00-10:30") == texts.ASK_LESSON_DISCIPLINE
    assert await admin.press("Матан") == texts.ASK_FORMAT
    assert await admin.press(texts.BTN_OFFLINE) == texts.ASK_ROOM
    assert "ауд. 301" in await admin.say("301")
    assert "Записала" in await admin.press(texts.BTN_SAVE)

    async with session_factory() as session:
        lesson = await session.scalar(select(Lesson))
    assert (lesson.weekday, lesson.start_time, lesson.end_time) == (3, time(9), time(10, 30))
    assert (lesson.format, lesson.room, lesson.link) == (FORMAT_OFFLINE, "301", None)

    await student.press(texts.BTN_SCHEDULE)
    today = await student.press(texts.BTN_TODAY)
    assert "09:00–10:30" in today and "Матан" in today and "Иванов И.И." in today


async def test_today_empty(student):
    await student.press(texts.BTN_SCHEDULE)
    assert await student.press(texts.BTN_TODAY) == texts.NO_LESSONS_TODAY


async def _start_lesson(admin: Person, weekday: str, hours: str, discipline: str) -> str:
    await admin.press(texts.BTN_MENU)
    await admin.press(texts.BTN_SCHEDULE)
    await admin.press(texts.BTN_ADD)
    await admin.press(weekday)
    await admin.say(hours)
    return await admin.press(discipline)


async def _finish_online(admin: Person) -> None:
    await admin.press(texts.BTN_ONLINE)
    await admin.say("https://meet.example.com/x")
    await admin.press(texts.BTN_SAVE)


async def test_lesson_exact_duplicate_and_overlap(admin, session_factory):
    await add_discipline(admin, "Матан")
    await add_discipline(admin, "Физика")
    await _start_lesson(admin, "Пн", "09:00-10:30", "Матан")
    await _finish_online(admin)

    exact = await _start_lesson(admin, "Пн", "09:00-11:00", "Матан")
    assert "уже есть" in exact
    assert texts.BTN_SAVE_ANYWAY not in admin.buttons
    assert await admin.press(texts.BTN_CHANGE_TIME) == texts.ASK_TIME

    overlap = await _start_lesson(admin, "Пн", "10:00-11:30", "Физика")
    assert "Матан" in overlap
    assert await admin.press(texts.BTN_SAVE_ANYWAY) == texts.ASK_FORMAT
    await _finish_online(admin)
    assert await count(session_factory, Lesson) == 2


async def test_lesson_needs_discipline(admin):
    await admin.press(texts.BTN_SCHEDULE)
    await admin.press(texts.BTN_ADD)
    await admin.press("Пн")
    assert await admin.say("09:00-10:30") == texts.NO_DISCIPLINES
    assert texts.BTN_ADD_DISCIPLINE in admin.buttons


async def _add_deadline(admin: Person, discipline: str, title: str, due: str) -> str:
    await admin.press(texts.BTN_MENU)
    await admin.press(texts.BTN_DEADLINES)
    await admin.press(texts.BTN_ADD)
    await admin.press(discipline)
    await admin.say(title)
    return await admin.say(due)


async def test_add_deadline_flags_and_list(admin, student, session_factory):
    await add_discipline(admin, "Матан")
    assert await _add_deadline(admin, "Матан", "Лаба 3", "31.02.2026") == texts.ERR_DATE_INVALID
    assert await admin.say("20.10.2026") == texts.ERR_DATE_PAST
    assert await admin.say("23.10.2026 18:00") == texts.ASK_DESCRIPTION
    summary = await admin.say("https://lms.example.com/lab3")
    assert "23.10.2026 18:00" in summary
    saved = await admin.press(texts.BTN_SAVE)
    assert "Лаба 3" in saved and "Не подведи" in saved

    async with session_factory() as session:
        deadline = await session.scalar(select(Deadline))
    assert deadline.due_at == datetime(2026, 10, 23, 15, 0)  # хранится в UTC
    assert (deadline.reminded_3d, deadline.reminded_1d) == (True, False)  # d=2

    await student.press(texts.BTN_DEADLINES)
    await student.press(texts.BTN_ACTUAL)
    assert any(b.startswith("🟡 Лаба 3 — 23.10.2026 18:00") for b in student.buttons)
    card = await student.press(next(b for b in student.buttons if "Лаба 3" in b))
    assert "🟡 скоро" in card and "lms.example.com" in card
    assert texts.BTN_EDIT not in student.buttons


async def test_deadline_duplicates(admin, session_factory):
    await add_discipline(admin, "Матан")
    await _add_deadline(admin, "Матан", "Лаба 3", "25.10.2026")
    await admin.press(texts.BTN_SKIP)
    await admin.press(texts.BTN_SAVE)

    exact = await _add_deadline(admin, "Матан", "лаба  3", "25.10.2026 12:00")
    assert "уже есть" in exact and texts.BTN_CANCEL in admin.buttons
    same_title = await admin.say("01.11.2026")
    assert "Это другое задание?" in same_title
    assert await admin.press(texts.BTN_OTHER_TASK) == texts.ASK_DESCRIPTION
    await admin.press(texts.BTN_SKIP)
    await admin.press(texts.BTN_SAVE)
    assert await count(session_factory, Deadline) == 2


async def test_deadlines_empty(student):
    await student.press(texts.BTN_DEADLINES)
    assert await student.press(texts.BTN_ACTUAL) == texts.DEADLINES_ACTUAL_EMPTY
