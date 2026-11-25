"""Расписание: «На сегодня» (для всех), добавление пары (админ)."""

import logging
from datetime import time

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot import texts
from bot.db.models import FORMAT_OFFLINE, FORMAT_ONLINE, Lesson, User
from bot.db.repositories import disciplines as disciplines_repo
from bot.db.repositories import lessons as lessons_repo
from bot.filters.admin import admin_router
from bot.handlers.common import show, show_long, split_blocks
from bot.handlers.dialogs import start_dialog
from bot.keyboards import builders
from bot.keyboards.callbacks import Act, Dlg, Item, Nav, Section
from bot.keyboards.pagination import paginate
from bot.services import validation
from bot.services.clock import Clock
from bot.services.validation import InvalidInput
from bot.states import AddLesson

log = logging.getLogger(__name__)
router = Router(name="schedule")
admin = admin_router("schedule_admin")


@router.callback_query(Nav.filter(F.section == Section.sched))
async def schedule_menu(call: CallbackQuery, user: User) -> None:
    await show(call, texts.SCHEDULE_TITLE, builders.schedule_menu(user.is_admin))


@router.callback_query(Nav.filter(F.section == Section.today))
async def today(call: CallbackQuery, session: AsyncSession, clock: Clock) -> None:
    weekday = clock.now().isoweekday()
    lessons = await lessons_repo.list_by_weekday(session, weekday)
    text = texts.today_schedule(weekday, lessons) if lessons else texts.NO_LESSONS_TODAY
    await show(call, text, builders.after_dialog(Section.sched))


@router.callback_query(Nav.filter(F.section == Section.week))
async def week(call: CallbackQuery, session: AsyncSession) -> None:
    lessons = await lessons_repo.list_all(session)
    blocks = [texts.WEEK_TITLE] + [
        texts.week_day(day, [lesson for lesson in lessons if lesson.weekday == day])
        for day in texts.WEEKDAYS_FULL
    ]
    # > 4096 символов — несколько сообщений, день не разрывается
    await show_long(call, split_blocks(blocks), builders.after_dialog(Section.sched))


# --- Все пары и карточка пары (только админ: студенту хватает «сегодня» и «недели») ---


@admin.callback_query(Nav.filter(F.section == Section.lessons))
async def all_lessons(call: CallbackQuery, callback_data: Nav, session: AsyncSession) -> None:
    lessons = await lessons_repo.list_all(session)
    if not lessons:
        await show(call, texts.ALL_LESSONS_EMPTY, builders.lessons_list(paginate([], 0)))
        return
    items = [(lesson.id, texts.lesson_button(lesson)) for lesson in lessons]
    await show(
        call, texts.ALL_LESSONS_TITLE, builders.lessons_list(paginate(items, callback_data.page))
    )


@admin.callback_query(Item.filter(F.section == Section.lessons))
async def lesson_card(call: CallbackQuery, callback_data: Item, session: AsyncSession) -> None:
    lesson = await lessons_repo.get(session, callback_data.id)
    if lesson is None:
        await show(call, texts.LESSON_NOT_FOUND, builders.back_to(Section.lessons))
        return
    await show(call, texts.lesson_card(lesson), builders.lesson_card(lesson.id))


# --- Добавление пары ---


def _hours(data: dict) -> str:
    return f"{data['start']}–{data['end']}"


def _times(data: dict) -> tuple[time, time]:
    return time.fromisoformat(data["start"]), time.fromisoformat(data["end"])


@admin.callback_query(Act.filter((F.section == Section.lessons) & (F.action == "add")))
async def add_start(call: CallbackQuery, state: FSMContext) -> None:
    await start_dialog(
        call, state, AddLesson.weekday, Section.sched, texts.ASK_WEEKDAY, builders.weekdays()
    )


@admin.callback_query(AddLesson.weekday, Dlg.filter(F.action == "wd"))
async def add_weekday(call: CallbackQuery, callback_data: Dlg, state: FSMContext) -> None:
    weekday = int(callback_data.value)
    if weekday not in texts.WEEKDAYS_SHORT:
        await call.answer()
        return
    await state.update_data(weekday=weekday)
    await state.set_state(AddLesson.time)
    await show(call, texts.ASK_TIME, builders.cancel())


@admin.message(AddLesson.time, F.text)
async def add_time(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        start, end = validation.time_range(message.text)
    except InvalidInput as exc:
        await message.answer(exc.message, reply_markup=builders.cancel())
        return
    await state.update_data(start=texts.fmt_time(start), end=texts.fmt_time(end))
    disciplines = await disciplines_repo.list_all(session)
    if not disciplines:
        await state.clear()
        await message.answer(texts.NO_DISCIPLINES, reply_markup=builders.no_disciplines())
        return
    await state.set_state(AddLesson.discipline)
    await message.answer(
        texts.ASK_LESSON_DISCIPLINE, reply_markup=builders.discipline_choice(disciplines)
    )


@admin.callback_query(AddLesson.discipline, Dlg.filter(F.action == "disc"))
async def add_discipline(
    call: CallbackQuery, callback_data: Dlg, state: FSMContext, session: AsyncSession
) -> None:
    discipline = await disciplines_repo.get(session, int(callback_data.value))
    if discipline is None:
        await call.answer(texts.DISCIPLINE_NOT_FOUND, show_alert=True)
        return
    await state.update_data(discipline_id=discipline.id, discipline_name=discipline.name)
    data = await state.get_data()
    start, end = _times(data)

    # Точный дубль не сохраняем; пересечение — только предупреждаем (бывают подгруппы)
    if exact := await lessons_repo.find_exact(session, data["weekday"], start, discipline.id):
        await state.set_state(AddLesson.conflict)
        await show(
            call, texts.lesson_exists(texts.lesson_with_discipline(exact)), builders.lesson_exists()
        )
        return
    if overlaps := await lessons_repo.find_overlapping(session, data["weekday"], start, end):
        await state.set_state(AddLesson.conflict)
        await show(
            call,
            texts.lesson_overlaps([texts.lesson_with_discipline(lesson) for lesson in overlaps]),
            builders.lesson_overlaps(),
        )
        return
    await _ask_format(call, state)


@admin.callback_query(AddLesson.conflict, Dlg.filter(F.action == "retime"))
async def add_retime(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddLesson.time)
    await show(call, texts.ASK_TIME, builders.cancel())


@admin.callback_query(AddLesson.conflict, Dlg.filter(F.action == "anyway"))
async def add_anyway(call: CallbackQuery, state: FSMContext) -> None:
    await _ask_format(call, state)


async def _ask_format(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddLesson.format)
    await show(call, texts.ASK_FORMAT, builders.lesson_format())


@admin.callback_query(AddLesson.format, Dlg.filter(F.action == "fmt"))
async def add_format(call: CallbackQuery, callback_data: Dlg, state: FSMContext) -> None:
    if callback_data.value not in (FORMAT_OFFLINE, FORMAT_ONLINE):
        await call.answer()
        return
    await state.update_data(format=callback_data.value)
    await state.set_state(AddLesson.place)
    prompt = texts.ASK_ROOM if callback_data.value == FORMAT_OFFLINE else texts.ASK_LINK
    await show(call, prompt, builders.cancel())


@admin.message(AddLesson.place, F.text)
async def add_place(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    try:
        if data["format"] == FORMAT_OFFLINE:
            room, link = validation.room(message.text), None
        else:
            room, link = None, validation.link(message.text)
    except InvalidInput as exc:
        await message.answer(exc.message, reply_markup=builders.cancel())
        return
    await state.update_data(room=room, link=link)
    await state.set_state(AddLesson.confirm)
    place = texts.place_label(data["format"], room, link)
    await message.answer(
        texts.lesson_summary(data["weekday"], _hours(data), data["discipline_name"], place),
        reply_markup=builders.confirm(),
    )


@admin.callback_query(AddLesson.confirm, Dlg.filter(F.action == "save"))
async def add_save(
    call: CallbackQuery, state: FSMContext, session: AsyncSession, user: User, clock: Clock
) -> None:
    data = await state.get_data()
    await state.clear()
    start, end = _times(data)
    lesson = Lesson(
        discipline_id=data["discipline_id"],
        weekday=data["weekday"],
        start_time=start,
        end_time=end,
        format=data["format"],
        room=data["room"],
        link=data["link"],
        created_at=clock.utcnow(),
    )
    try:
        await lessons_repo.add(session, lesson)
    except IntegrityError:
        # Дубль, появившийся за время диалога, или удалённая дисциплина
        await session.rollback()
        await show(call, texts.SAVE_FAILED, builders.after_dialog(Section.sched))
        return
    log.info("Админ %s добавил пару id=%s", user.telegram_id, lesson.id)
    await show(
        call,
        texts.lesson_saved(data["weekday"], _hours(data), data["discipline_name"]),
        builders.after_dialog(Section.sched),
    )
