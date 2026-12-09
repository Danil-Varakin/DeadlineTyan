"""Роутинг без сети: Dispatcher.feed_raw_update + фейковая HTTP-сессия бота."""

from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from sqlalchemy import func, select

from bot import texts
from bot.db.models import Discipline, User
from bot.keyboards.callbacks import Act, Item, Section
from tests.tg import ADMIN_ID, STUDENT_ID, callback_update, make_admin, message_update


async def test_start_registers_once_and_shows_main_menu(dp, bot, fake, session_factory):
    await dp.feed_raw_update(bot, message_update(STUDENT_ID, "/start", 1))
    await dp.feed_raw_update(bot, message_update(STUDENT_ID, "/start", 2))

    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(User)) == 1
    sent = fake.of(SendMessage)
    assert len(sent) == 2
    buttons = [row[0].text for row in sent[-1].reply_markup.inline_keyboard]
    assert buttons == [texts.BTN_DISCIPLINES, texts.BTN_SCHEDULE, texts.BTN_DEADLINES]


async def test_student_forged_admin_callback_is_denied(dp, bot, fake):
    await dp.feed_raw_update(bot, message_update(STUDENT_ID, "/start"))
    forged = Act(section=Section.disc, action="del", id=1).pack()
    await dp.feed_raw_update(bot, callback_update(STUDENT_ID, forged))

    answers = fake.of(AnswerCallbackQuery)
    assert answers[-1].text == texts.ADMIN_ONLY


async def test_admin_flag_change_applies_without_restart(dp, bot, fake, session_factory):
    await dp.feed_raw_update(bot, message_update(ADMIN_ID, "/start"))
    await make_admin(session_factory, ADMIN_ID)
    await dp.feed_raw_update(
        bot, callback_update(ADMIN_ID, Act(section=Section.disc, action="del", id=1).pack())
    )

    # Админское действие дошло до обработчика: записи с id=1 нет — так и отвечаем
    assert fake.of(AnswerCallbackQuery)[-1].text != texts.ADMIN_ONLY
    assert fake.last_screen(ADMIN_ID).text == texts.DISCIPLINE_NOT_FOUND


async def test_student_sees_no_admin_buttons(dp, bot, fake, session_factory, clock):
    async with session_factory() as session:
        session.add(Discipline(name="Матан", name_key="матан", created_at=clock.utcnow()))
        await session.commit()
    await dp.feed_raw_update(bot, message_update(STUDENT_ID, "/start"))
    for section in ("d", "s", "dm"):
        await dp.feed_raw_update(bot, callback_update(STUDENT_ID, f"nav:{section}:0:0"))
    await dp.feed_raw_update(
        bot, callback_update(STUDENT_ID, Item(section=Section.disc, id=1).pack())
    )

    edits = fake.of(EditMessageText)
    assert len(edits) == 4
    for edit in edits:
        for row in edit.reply_markup.inline_keyboard:
            for button in row:
                assert not button.callback_data.startswith("act:"), button.text
    assert "Матан" in edits[-1].text


async def test_admin_sees_admin_buttons(dp, bot, fake, session_factory):
    await dp.feed_raw_update(bot, message_update(ADMIN_ID, "/start"))
    await make_admin(session_factory, ADMIN_ID)
    await dp.feed_raw_update(bot, callback_update(ADMIN_ID, "nav:s:0:0"))

    datas = [
        b.callback_data
        for row in fake.of(EditMessageText)[-1].reply_markup.inline_keyboard
        for b in row
    ]
    assert any(d.startswith("act:") for d in datas)


async def test_random_text_gets_hint(dp, bot, fake):
    await dp.feed_raw_update(bot, message_update(STUDENT_ID, "когда сдавать лабу?"))
    assert fake.of(SendMessage)[-1].text == texts.USE_BUTTONS


async def test_html_in_name_is_escaped(dp, bot, fake, session_factory, clock):
    async with session_factory() as session:
        session.add(
            Discipline(name="<Лаба & Co>", name_key="<лаба & co>", created_at=clock.utcnow())
        )
        await session.commit()
    await dp.feed_raw_update(bot, message_update(STUDENT_ID, "/start"))
    await dp.feed_raw_update(
        bot, callback_update(STUDENT_ID, Item(section=Section.disc, id=1).pack())
    )

    assert "&lt;Лаба &amp; Co&gt;" in fake.of(EditMessageText)[-1].text
