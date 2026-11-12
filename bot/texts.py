"""ВСЕ пользовательские строки бота — тон «Тян», обращение на «ты».

Правило: любое значение, пришедшее от пользователя (названия, имена, ссылки),
подставляется только через q() — иначе «<Лаба 1>» сломает HTML.
"""

from datetime import datetime, time

from aiogram import html

from bot.db.models import FORMAT_ONLINE, Deadline, Discipline, Lesson


def q(value: object) -> str:
    return html.quote(str(value))


WEEKDAYS_SHORT = {1: "Пн", 2: "Вт", 3: "Ср", 4: "Чт", 5: "Пт", 6: "Сб", 7: "Вс"}
WEEKDAYS_FULL = {
    1: "Понедельник",
    2: "Вторник",
    3: "Среда",
    4: "Четверг",
    5: "Пятница",
    6: "Суббота",
    7: "Воскресенье",
}

# --- Кнопки ---
BTN_DISCIPLINES = "📚 Дисциплина"
BTN_SCHEDULE = "🗓 Расписание"
BTN_DEADLINES = "⏰ Дедлайн"
BTN_MENU = "🏠 В меню"
BTN_BACK = "⬅️ Назад"
BTN_ADD = "➕ Добавить"
BTN_EDIT = "✏️ Изменить"
BTN_DELETE = "🗑 Удалить"
BTN_TODAY = "📅 На сегодня"
BTN_WEEK = "🗓 На неделю"
BTN_ALL_LESSONS = "📋 Все пары"
BTN_ACTUAL = "🔥 Актуальные"
BTN_ARCHIVE = "🗄 Архив"
BTN_PREV = "«"
BTN_NEXT = "»"

# --- Экраны ---


def main_menu(first_name: str | None) -> str:
    name = q(first_name) if first_name else "солнышко"
    return (
        f"Привет, {name}! Я Дедлайн-Тян 🌸\n"
        "Слежу за парами и сроками, чтобы ты ничего не проспал(а).\n\n"
        "Что посмотрим?"
    )


DISCIPLINES_TITLE = "📚 <b>Дисциплины</b>\nВыбирай, расскажу всё, что знаю."
DISCIPLINES_EMPTY = "📚 Дисциплин пока нет. Староста ещё не добралась до меня 🙈"
DISCIPLINE_NOT_FOUND = "Ой, такой записи уже нет. Наверное, её только что удалили."
SCHEDULE_TITLE = "🗓 <b>Расписание</b>\nНа сегодня или на всю неделю?"
DEADLINES_TITLE = "⏰ <b>Дедлайны</b>\nПосмотрим, что горит?"

TEACHER_UNKNOWN = "не указан"
FORMAT_OFFLINE_LABEL = "очно"
FORMAT_ONLINE_LABEL = "дистанционно"

# --- Служебные ---
ADMIN_ONLY = "Это только для старосты. Не трогай мои кнопочки!"
COMING_SOON = "Этому я ещё учусь — совсем скоро научусь! 🛠"
USE_BUTTONS = "Я понимаю только кнопочки 🙈 Нажми /start, чтобы открыть меню."
SOMETHING_WRONG = "Что-то пошло не так 😵 Попробуй ещё раз."

# --- Форматирование ---


def fmt_time(value: time) -> str:
    return value.strftime("%H:%M")


def fmt_datetime(value: datetime) -> str:
    return value.strftime("%d.%m.%Y %H:%M")


def page_counter(page: int, pages: int) -> str:
    return f"{page + 1}/{pages}"


def lesson_place(lesson: Lesson) -> str:
    if lesson.format == FORMAT_ONLINE:
        return f"{FORMAT_ONLINE_LABEL}, {q(lesson.link)}"
    return f"{FORMAT_OFFLINE_LABEL}, ауд. {q(lesson.room)}"


def lesson_line(lesson: Lesson, with_weekday: bool = False) -> str:
    prefix = f"{WEEKDAYS_SHORT[lesson.weekday]} " if with_weekday else ""
    hours = f"{fmt_time(lesson.start_time)}–{fmt_time(lesson.end_time)}"
    return f"{prefix}{hours} — {lesson_place(lesson)}"


def discipline_card(
    discipline: Discipline, lessons: list[Lesson], deadlines: list[tuple[Deadline, datetime]]
) -> str:
    """deadlines — пары (дедлайн, срок в локальном времени)."""
    lines = [
        f"📚 <b>{q(discipline.name)}</b>",
        f"👩‍🏫 Преподаватель: {q(discipline.teacher) if discipline.teacher else TEACHER_UNKNOWN}",
        "",
        "<b>Пары:</b>",
    ]
    lines += [f"• {lesson_line(lesson, with_weekday=True)}" for lesson in lessons] or ["• пар нет"]
    lines += ["", "<b>Актуальные дедлайны:</b>"]
    lines += [f"• {q(d.title)} — до {fmt_datetime(due)}" for d, due in deadlines] or [
        "• ничего не горит 🎉"
    ]
    return "\n".join(lines)
