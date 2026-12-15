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
ACCESS_DENIED = "Доступ к боту есть только у участников группы 1378."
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


# --- Ошибки ввода ---
ERR_EMPTY = "Тут пусто 🙈 Напиши хоть что-нибудь."
ERR_SLASH = "Название не может начинаться с «/» — так выглядят команды. Попробуй иначе."
ERR_TEACHER = "В имени преподавателя могут быть только буквы, пробел, точка, дефис и апостроф."
ERR_TIME_FORMAT = "Не понимаю время 🤔 Напиши так: <code>09:00–10:30</code> (можно через дефис)."
ERR_TIME_ORDER = "Пара заканчивается раньше, чем начинается? Так не бывает 🙃 Проверь время."
ERR_LINK = "Ссылка должна начинаться с http:// или https:// и быть без пробелов."
ERR_DATE_FORMAT = (
    "Не понимаю дату 🤔 Напиши так: <code>25.10.2026 18:00</code> "
    "или просто <code>25.10.2026</code> (тогда до 23:59)."
)
ERR_DATE_INVALID = "Такой даты в календаре нет 📅 Проверь число и месяц."
ERR_DATE_PAST = "Этот срок уже прошёл ⌛ Укажи дату в будущем."
SEND_TEXT = "Пришли, пожалуйста, обычным текстом ✍️"
PRESS_BUTTON = "Нажми кнопку под сообщением выше 👆"


def err_too_long(limit: int) -> str:
    return f"Слишком длинно 😵 Максимум — {limit} символов."


# --- Кнопки диалогов ---
BTN_CANCEL = "✖️ Отмена"
BTN_SKIP = "⏭ Пропустить"
BTN_SAVE = "✅ Сохранить"
BTN_SAVE_ANYWAY = "✅ Сохранить всё равно"
BTN_CHANGE_TIME = "🕒 Изменить время"
BTN_OTHER_TASK = "✅ Это другое задание, сохранить"
BTN_OFFLINE = "🏫 Очно"
BTN_ONLINE = "💻 Дистанционно"
BTN_ADD_DISCIPLINE = "➕ Добавить дисциплину"

CANCELLED = "Отменила, ничего не сохранила 👌"
SAVE_FAILED = "Не получилось сохранить — похоже, такая запись только что появилась. Проверь список."

# --- Дисциплины: добавление ---
ASK_DISCIPLINE_NAME = "Как называется дисциплина? ✍️"
ASK_TEACHER = "Кто ведёт? Напиши ФИО преподавателя или нажми «Пропустить»."


def discipline_exists(name: str) -> str:
    return f"Такая дисциплина уже есть: <b>{q(name)}</b>. Давай придумаем другое название?"


def discipline_summary(name: str, teacher: str | None) -> str:
    return (
        "Проверь, всё верно?\n\n"
        f"📚 <b>{q(name)}</b>\n"
        f"👩‍🏫 Преподаватель: {q(teacher) if teacher else TEACHER_UNKNOWN}"
    )


def discipline_saved(name: str) -> str:
    return f"Записала! Дисциплина <b>{q(name)}</b> добавлена 🌸"


# --- Пары: добавление ---
ASK_WEEKDAY = "В какой день пара?"
ASK_TIME = "Во сколько? Напиши начало и конец: <code>09:00–10:30</code>"
ASK_LESSON_DISCIPLINE = "Какая дисциплина?"
NO_DISCIPLINES = "Сначала нужна хотя бы одна дисциплина — без неё пару не к чему привязать."
ASK_FORMAT = "Как проходит пара?"
ASK_ROOM = "В какой аудитории? 🏫"
ASK_LINK = "Пришли ссылку на занятие 🔗"


def lesson_exists(line: str) -> str:
    return f"Такая пара уже есть:\n• {line}\n\nМожно изменить время или отменить."


def lesson_overlaps(lines: list[str]) -> str:
    items = "\n".join(f"• {line}" for line in lines)
    return f"В это время уже стоит:\n{items}\n\nМожет, это подгруппы? Сохранить всё равно?"


def lesson_summary(weekday: int, hours: str, discipline: str, place: str) -> str:
    return (
        "Проверь, всё верно?\n\n"
        f"🗓 {WEEKDAYS_FULL[weekday]}, {hours}\n"
        f"📚 {q(discipline)}\n"
        f"📍 {place}"
    )


def lesson_saved(weekday: int, hours: str, discipline: str) -> str:
    return f"Записала! {WEEKDAYS_SHORT[weekday]} {hours} — <b>{q(discipline)}</b> 🌸"


def place_label(fmt: str, room: str | None, link: str | None) -> str:
    if fmt == FORMAT_ONLINE:
        return f"{FORMAT_ONLINE_LABEL}, {q(link)}"
    return f"{FORMAT_OFFLINE_LABEL}, ауд. {q(room)}"


# --- Расписание: на сегодня ---
NO_LESSONS_TODAY = "Сегодня пар нет. Отдыхай, ты заслужил(а)! 😴"


def lesson_block(lesson: Lesson) -> str:
    lines = [
        f"🕒 <b>{fmt_time(lesson.start_time)}–{fmt_time(lesson.end_time)}</b> "
        f"{q(lesson.discipline.name)}"
    ]
    if lesson.discipline.teacher:
        lines.append(f"👩‍🏫 {q(lesson.discipline.teacher)}")
    lines.append(f"📍 {lesson_place(lesson)}")
    return "\n".join(lines)


def today_schedule(weekday: int, lessons: list[Lesson]) -> str:
    header = f"📅 <b>Сегодня, {WEEKDAYS_FULL[weekday].lower()}</b>"
    return "\n\n".join([header, *(lesson_block(lesson) for lesson in lessons)])


# --- Дедлайны: добавление ---
ASK_DEADLINE_DISCIPLINE = "По какой дисциплине дедлайн?"
ASK_DEADLINE_TITLE = "Что сдаём? Напиши название задания ✍️"
ASK_DUE = (
    "Когда срок? Напиши <code>ДД.ММ.ГГГГ ЧЧ:ММ</code> "
    "или просто <code>ДД.ММ.ГГГГ</code> (тогда до 23:59)."
)
ASK_DESCRIPTION = "Добавь описание или ссылку на задание — или нажми «Пропустить»."


def deadline_exact_duplicate(title: str, due: datetime) -> str:
    return (
        f"Такой дедлайн уже есть: <b>{q(title)}</b> — до {fmt_datetime(due)}.\n"
        "Укажи другой срок или отмени."
    )


def deadline_same_title(items: list[tuple[str, datetime]]) -> str:
    lines = "\n".join(f"• {q(title)} — до {fmt_datetime(due)}" for title, due in items)
    return f"С таким названием уже есть:\n{lines}\n\nЭто другое задание?"


def deadline_summary(discipline: str, title: str, due: datetime, description: str | None) -> str:
    text = (
        "Проверь, всё верно?\n\n"
        f"📌 <b>{q(title)}</b>\n"
        f"📚 {q(discipline)}\n"
        f"⏰ до {fmt_datetime(due)}"
    )
    if description:
        text += f"\n📝 {q(description)}"
    return text


def deadline_saved(title: str, discipline: str, due: datetime) -> str:
    return (
        f"Записала! <b>{q(title)}</b> по {q(discipline)} — до {fmt_datetime(due)}. "
        "Не подведи, а то обижусь 😤"
    )


# --- Дедлайны: просмотр ---
DEADLINES_ACTUAL_TITLE = "🔥 <b>Актуальные дедлайны</b>\nОт ближайшего к дальнему."
DEADLINES_ACTUAL_EMPTY = "🎉 Дедлайнов нет! Можно выдохнуть… пока что."
DEADLINE_NOT_FOUND = "Ой, такого дедлайна уже нет. Наверное, его только что удалили."
URGENCY_EMOJI = {"high": "🔴", "medium": "🟡", "low": "🟢"}
URGENCY_LABEL = {"high": "🔴 срочно", "medium": "🟡 скоро", "low": "🟢 не горит"}


def deadline_button(title: str, due: datetime, urgency: str | None) -> str:
    mark = f"{URGENCY_EMOJI[urgency]} " if urgency else ""
    return f"{mark}{title} — {fmt_datetime(due)}"


def deadline_card(deadline: Deadline, due: datetime, urgency: str | None) -> str:
    lines = [
        f"📌 <b>{q(deadline.title)}</b>",
        f"📚 {q(deadline.discipline.name)}",
        f"⏰ до {fmt_datetime(due)}",
    ]
    if urgency:
        lines.append(URGENCY_LABEL[urgency])
    else:
        lines.append("🗄 в архиве")
    if deadline.description:
        lines += ["", f"📝 {q(deadline.description)}"]
    return "\n".join(lines)


# --- Напоминания в группу ---


def plural_days(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} день"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return f"{n} дня"
    return f"{n} дней"


def deadline_reminder(title: str, discipline: str, due: datetime, days: int) -> str:
    what = f"<b>{q(title)}</b> по {q(discipline)}"
    if days <= 0:
        return f"🔴 Сегодня сдача: {what} — до {fmt_time(due.time())}.\nГори-гори, но не сгори! 🔥"
    if days == 1:
        return f"🔴 Завтра сдача: {what} — до {fmt_datetime(due)}.\nНе откладывай на ночь! 🌙"
    return f"🟡 Через {plural_days(days)}: {what} — до {fmt_datetime(due)}.\nСамое время начать 💪"


def lesson_reminder(lesson: Lesson, minutes: int) -> str:
    lines = [
        f"⏰ Через {minutes} мин пара!",
        f"🕒 <b>{fmt_time(lesson.start_time)}–{fmt_time(lesson.end_time)}</b> "
        f"{q(lesson.discipline.name)}",
    ]
    if lesson.discipline.teacher:
        lines.append(f"👩‍🏫 {q(lesson.discipline.teacher)}")
    lines.append(f"📍 {lesson_place(lesson)}")
    return "\n".join(lines)


# --- Привязка к теме группы ---
TOPIC_SET = "📌 Готово! Теперь напоминания о парах и дедлайнах буду присылать сюда."
CHAT_SET = "📌 Готово! Теперь напоминания буду присылать в этот чат."


def topic_failed(chat_title: str | None) -> str:
    where = f"в «{q(chat_title)}»" if chat_title else "в группу"
    return (
        f"😢 Не могу писать {where} — похоже, у меня нет права отправлять сообщения "
        "в эту тему. Выдай мне права и повтори /set_topic. Старую настройку я не трогала."
    )


def set_topic_help(bot_username: str) -> str:
    return (
        "Чтобы я присылала напоминания в группу:\n"
        "1. Добавь меня в группу (лучше админом — так я точно увижу команду).\n"
        f"2. В нужной теме отправь <code>/set_topic@{q(bot_username)}</code>."
    )


# --- Расписание: неделя, все пары, карточка пары ---
WEEK_TITLE = "🗓 <b>Расписание на неделю</b>"
NO_LESSONS_DAY = "пар нет"
ALL_LESSONS_TITLE = "📋 <b>Все пары</b>\nВыбери пару, чтобы изменить или удалить."
ALL_LESSONS_EMPTY = "📋 Пар пока нет. Добавь первую!"
LESSON_NOT_FOUND = "Ой, такой пары уже нет. Наверное, её только что удалили."


def week_day(weekday: int, lessons: list[Lesson]) -> str:
    header = f"<b>{WEEKDAYS_FULL[weekday]}</b>"
    if not lessons:
        return f"{header}\n{NO_LESSONS_DAY}"
    return "\n\n".join([header, *(lesson_block(lesson) for lesson in lessons)])


def lesson_with_discipline(lesson: Lesson) -> str:
    return f"{lesson_line(lesson, with_weekday=True)} — {q(lesson.discipline.name)}"


def lesson_button(lesson: Lesson) -> str:
    return (
        f"{WEEKDAYS_SHORT[lesson.weekday]} {fmt_time(lesson.start_time)} — {lesson.discipline.name}"
    )


def lesson_card(lesson: Lesson) -> str:
    return f"🗓 <b>{WEEKDAYS_FULL[lesson.weekday]}</b>\n{lesson_block(lesson)}"


# --- Архив ---
ARCHIVE_TITLE = "🗄 <b>Архив дедлайнов</b>\nОт новых к старым."
ARCHIVE_EMPTY = "🗄 В архиве пусто."
ARCHIVE_FILTER_TITLE = "По какой дисциплине показать архив?"
BTN_FILTER = "🔎 По дисциплине"
BTN_ALL = "📚 Все дисциплины"


def archive_title(discipline: str | None) -> str:
    if discipline is None:
        return ARCHIVE_TITLE
    return f"🗄 <b>Архив: {q(discipline)}</b>\nОт новых к старым."


# --- Удаление ---
BTN_YES_DELETE = "🗑 Да, удалить"
BTN_NO = "↩️ Нет"
DELETED = "Удалено! Этой записи больше нет, как и моих нервов после сессии 🫠"


def confirm_delete_discipline(name: str) -> str:
    return f"Удалить дисциплину <b>{q(name)}</b>?"


def confirm_delete_lesson(line: str) -> str:
    return f"Удалить пару?\n{line}"


def confirm_delete_deadline(title: str, due: datetime) -> str:
    return f"Удалить дедлайн <b>{q(title)}</b> (до {fmt_datetime(due)})?"


def discipline_has_links(name: str, lessons: int, deadlines: int) -> str:
    parts = []
    if lessons:
        parts.append(f"пар: {lessons}")
    if deadlines:
        parts.append(f"дедлайнов (включая архив): {deadlines}")
    return (
        f"Не могу удалить <b>{q(name)}</b> — к ней привязаны {', '.join(parts)}.\n"
        "Сначала удали или перенеси их на другую дисциплину."
    )


# --- Изменение ---
BTN_CLEAR = "🧹 Убрать"
EDIT_SAVED = "Сохранила! ✨"
NOTHING = "—"

FIELD_LABELS = {
    "name": "Название",
    "teacher": "Преподаватель",
    "weekday": "День",
    "time": "Время",
    "discipline": "Дисциплина",
    "format": "Формат",
    "place": "Аудитория или ссылка",
    "title": "Название",
    "due": "Срок",
    "description": "Описание",
}
ASK_TEACHER_EDIT = "Напиши ФИО преподавателя или нажми «Убрать»."
ASK_DESCRIPTION_EDIT = "Напиши новое описание или нажми «Убрать»."


def edit_choose_field(title: str) -> str:
    return f"✏️ Что меняем в «{title}»?"


def edit_summary(field: str, old: str, new: str) -> str:
    return f"Проверь, всё верно?\n\n<b>{FIELD_LABELS[field]}</b>\nБыло: {old}\nСтало: {new}"
