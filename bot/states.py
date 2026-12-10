from aiogram.fsm.state import State, StatesGroup


class AddDiscipline(StatesGroup):
    name = State()
    teacher = State()
    confirm = State()


class AddLesson(StatesGroup):
    weekday = State()
    time = State()
    discipline = State()
    conflict = State()
    format = State()
    place = State()
    confirm = State()


class AddDeadline(StatesGroup):
    discipline = State()
    title = State()
    due = State()
    similar = State()
    description = State()
    confirm = State()


class EditField(StatesGroup):
    """Один сценарий изменения для всех сущностей: поле → ввод → «было → стало»."""

    value = State()  # ввод текстом
    choice = State()  # выбор кнопкой (день, дисциплина, формат)
    conflict = State()  # предупреждение с «Сохранить всё равно»
    confirm = State()


# Шаги, где ответ — только кнопкой: текст на них отклоняется с подсказкой
BUTTON_STATES = {
    AddDiscipline.confirm.state,
    AddLesson.weekday.state,
    AddLesson.discipline.state,
    AddLesson.conflict.state,
    AddLesson.format.state,
    AddLesson.confirm.state,
    AddDeadline.discipline.state,
    AddDeadline.similar.state,
    AddDeadline.confirm.state,
    EditField.choice.state,
    EditField.conflict.state,
    EditField.confirm.state,
}
