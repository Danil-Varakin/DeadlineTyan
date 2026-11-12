"""Роутинг без сети: Dispatcher.feed_raw_update + фейковая HTTP-сессия бота."""

from datetime import datetime
from typing import Any

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage, TelegramMethod
from aiogram.types import Chat, Message
from sqlalchemy import func, select

from bot import texts
from bot.db.models import Discipline, User
from bot.dispatcher import create_dispatcher
from bot.keyboards.callbacks import Act, Item, Section

STUDENT_ID = 1001
ADMIN_ID = 2002


class FakeSession(BaseSession):
    """Записывает вызовы Bot API вместо отправки в сеть."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod] = []

    async def make_request(self, bot: Bot, method: TelegramMethod, timeout: int | None = None):  # noqa: ASYNC109 — сигнатура aiogram
        self.calls.append(method)
        if isinstance(method, SendMessage | EditMessageText):
            return Message(
                message_id=len(self.calls),
                date=datetime.now(),
                chat=Chat(id=int(method.chat_id or 0), type="private"),
                text=method.text,
            )
        return True

    async def stream_content(self, *args: Any, **kwargs: Any):  # pragma: no cover
        raise NotImplementedError

    async def close(self) -> None:
        pass

    def of(self, kind: type) -> list:
        return [c for c in self.calls if isinstance(c, kind)]


@pytest.fixture
def fake() -> FakeSession:
    return FakeSession()


@pytest.fixture
def bot(fake: FakeSession) -> Bot:
    return Bot("42:TEST", session=fake)


@pytest.fixture(scope="session")
def _dispatcher():
    # Роутеры модульные — диспетчер один на весь прогон
    return create_dispatcher()


class Feeder:
    """Подаёт апдейты с зависимостями текущего теста."""

    def __init__(self, dp, deps) -> None:
        self.dp = dp
        self.deps = deps

    async def feed_raw_update(self, bot, update):
        return await self.dp.feed_raw_update(bot, update, **self.deps)


@pytest.fixture
def dp(_dispatcher, session_factory, clock):
    _dispatcher.fsm.storage = MemoryStorage()  # FSM не протекает между тестами
    return Feeder(_dispatcher, {"session_factory": session_factory, "clock": clock})


def tg_user(user_id: int) -> dict:
    return {"id": user_id, "is_bot": False, "first_name": f"U{user_id}", "username": f"u{user_id}"}


def message_update(user_id: int, text: str, update_id: int = 1) -> dict:
    return {
        "update_id": update_id,
        "message": {
            "message_id": 1,
            "date": 1_760_000_000,
            "chat": {"id": user_id, "type": "private"},
            "from": tg_user(user_id),
            "text": text,
            **(
                {"entities": [{"type": "bot_command", "offset": 0, "length": 6}]}
                if text.startswith("/start")
                else {}
            ),
        },
    }


def callback_update(user_id: int, data: str, update_id: int = 2) -> dict:
    return {
        "update_id": update_id,
        "callback_query": {
            "id": "cb1",
            "from": tg_user(user_id),
            "chat_instance": "ci",
            "data": data,
            "message": {
                "message_id": 10,
                "date": 1_760_000_000,
                "chat": {"id": user_id, "type": "private"},
                "from": {"id": 42, "is_bot": True, "first_name": "Bot"},
                "text": "menu",
            },
        },
    }


async def make_admin(session_factory, telegram_id: int) -> None:
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
        user.is_admin = True
        await session.commit()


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
        bot, callback_update(ADMIN_ID, Act(section=Section.disc, action="add").pack())
    )

    assert fake.of(AnswerCallbackQuery)[-1].text == texts.COMING_SOON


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
