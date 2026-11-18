"""Изменение и удаление записей. Один сценарий для дисциплин, пар и дедлайнов:
выбор поля → ввод (текстом или кнопкой) → «было → стало» → «Сохранить»."""

import logging
from dataclasses import dataclass, field
from datetime import datetime, time

from aiogram import F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot import texts
from bot.config import Settings
from bot.db.models import FORMAT_OFFLINE, FORMAT_ONLINE, Deadline, Discipline, Lesson, User
from bot.db.repositories import deadlines as deadlines_repo
from bot.db.repositories import disciplines as disciplines_repo
from bot.db.repositories import lessons as lessons_repo
from bot.filters.admin import admin_router
from bot.handlers.common import show
from bot.keyboards import builders
from bot.keyboards.callbacks import Act, Dlg, Section
from bot.services import validation
from bot.services.clock import Clock
from bot.services.deadlines import find_duplicates, initial_flags
from bot.services.normalize import key
from bot.services.validation import InvalidInput

log = logging.getLogger(__name__)
admin = admin_router("editing")

FIELDS = {
    Section.disc: ["name", "teacher"],
    Section.lessons: ["weekday", "time", "discipline", "format", "place"],
    Section.deadline: ["discipline", "title", "due", "description"],
}
REPOS = {
    Section.disc: disciplines_repo,
    Section.lessons: lessons_repo,
    Section.deadline: deadlines_repo,
}
NOT_FOUND = {
    Section.disc: texts.DISCIPLINE_NOT_FOUND,
    Section.lessons: texts.LESSON_NOT_FOUND,
    Section.deadline: texts.DEADLINE_NOT_FOUND,
}
EDITABLE = F.section.in_(set(FIELDS))

Record = Discipline | Lesson | Deadline


async def _load(session: AsyncSession, section: Section, record_id: int) -> Record | None:
    return await REPOS[section].get(session, record_id)


# --- Удаление ---


@admin.callback_query(Act.filter((F.action == "del") & EDITABLE))
async def delete_ask(
    call: CallbackQuery, callback_data: Act, state: FSMContext, session: AsyncSession, clock: Clock
) -> None:
    await state.clear()
    section = callback_data.section
    record = await _load(session, section, callback_data.id)
    if record is None:
        await show(call, NOT_FOUND[section], builders.back_to(section))
        return
    if isinstance(record, Discipline):
        lessons, deadlines = await disciplines_repo.count_links(session, record.id)
        if lessons or deadlines:
            await show(
                call,
                texts.discipline_has_links(record.name, lessons, deadlines),
                builders.back_to_card(section, record.id),
            )
            return
        text = texts.confirm_delete_discipline(record.name)
    elif isinstance(record, Lesson):
        text = texts.confirm_delete_lesson(texts.lesson_with_discipline(record))
    else:
        text = texts.confirm_delete_deadline(record.title, clock.to_local(record.due_at))
    await show(call, text, builders.confirm_delete(section, record.id))


@admin.callback_query(Act.filter((F.action == "del_yes") & EDITABLE))
async def delete_do(
    call: CallbackQuery, callback_data: Act, session: AsyncSession, user: User
) -> None:
    section = callback_data.section
    record = await _load(session, section, callback_data.id)
    if record is None:
        await show(call, NOT_FOUND[section], builders.back_to(section))
        return
    name = record.name if isinstance(record, Discipline) else ""  # после rollback не прочитать
    try:
        await REPOS[section].delete(session, record)
    except IntegrityError:
        # Пока админ подтверждал, к дисциплине успели привязать пару или дедлайн
        await session.rollback()
        lessons, deadlines = await disciplines_repo.count_links(session, callback_data.id)
        await show(
            call,
            texts.discipline_has_links(name, lessons, deadlines),
            builders.back_to(section),
        )
        return
    log.info("Админ %s удалил %s id=%s", user.telegram_id, section.name, callback_data.id)
    await show(call, texts.DELETED, builders.after_dialog(section))
