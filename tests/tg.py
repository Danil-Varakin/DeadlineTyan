"""Фейковый Telegram для тестов: апдейты в виде dict и запись исходящих вызовов."""

from datetime import datetime
from itertools import count
from typing import Any

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramForbiddenError
from aiogram.methods import EditMessageText, GetMe, SendMessage, TelegramMethod
from aiogram.types import Chat, InlineKeyboardMarkup, Message
from aiogram.types import User as TgUser
from sqlalchemy import select

from bot.config import Settings
from bot.db.models import User

STUDENT_ID = 1001
ADMIN_ID = 2002
GROUP_ID = -1001234567890
BOT_USERNAME = "deadline_tyan_test_bot"
_update_ids = count(1)


class FakeSession(BaseSession):
    """Записывает вызовы Bot API вместо отправки в сеть."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod] = []
        self.forbidden_chats: set[int] = set()  # куда боту «нельзя писать»

    async def make_request(self, bot: Bot, method: TelegramMethod, timeout: int | None = None):  # noqa: ASYNC109 — сигнатура aiogram
        if isinstance(method, GetMe):
            return TgUser(id=42, is_bot=True, first_name="Bot", username=BOT_USERNAME)
        if isinstance(method, SendMessage) and method.chat_id in self.forbidden_chats:
            raise TelegramForbiddenError(method=method, message="Forbidden: not enough rights")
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

    def screens(self, chat_id: int) -> list[SendMessage | EditMessageText]:
        """Показанные в чате сообщения, от последнего к первому."""
        return [
            c
            for c in reversed(self.calls)
            if isinstance(c, SendMessage | EditMessageText) and c.chat_id == chat_id
        ]

    def last_screen(self, chat_id: int) -> SendMessage | EditMessageText:
        return self.screens(chat_id)[0]


class Feeder:
    """Подаёт апдейты с зависимостями текущего теста."""

    def __init__(self, dp, deps) -> None:
        self.dp = dp
        self.deps = deps

    async def feed_raw_update(self, bot, update):
        return await self.dp.feed_raw_update(bot, update, **self.deps)


def make_settings() -> Settings:
    return Settings(
        bot_token="42:TEST",
        allowed_user_ids=[STUDENT_ID, ADMIN_ID],
        allowed_group_id=GROUP_ID,
        _env_file=None,
    )


def tg_user(user_id: int) -> dict:
    return {"id": user_id, "is_bot": False, "first_name": f"U{user_id}", "username": f"u{user_id}"}


def message_update(
    user_id: int, text: str | None = None, update_id: int | None = None, **extra
) -> dict:
    message = {
        "message_id": 1,
        "date": 1_760_000_000,
        "chat": {"id": user_id, "type": "private"},
        "from": tg_user(user_id),
        **extra,
    }
    if text is not None:
        message["text"] = text
        if text.startswith("/"):
            length = len(text.split()[0])
            message["entities"] = [{"type": "bot_command", "offset": 0, "length": length}]
    return {"update_id": update_id or next(_update_ids), "message": message}


def group_update(user_id: int, text: str, thread_id: int | None = None) -> dict:
    """Сообщение в группе-форуме; thread_id — тема (None — основной чат)."""
    message = {
        "message_id": 5,
        "date": 1_760_000_000,
        "chat": {"id": GROUP_ID, "type": "supergroup", "title": "Группа", "is_forum": True},
        "from": tg_user(user_id),
        "text": text,
        "entities": [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}],
    }
    if thread_id is not None:
        message |= {"message_thread_id": thread_id, "is_topic_message": True}
    return {"update_id": next(_update_ids), "message": message}


def sticker_update(user_id: int) -> dict:
    sticker = {
        "file_id": "f",
        "file_unique_id": "u",
        "type": "regular",
        "width": 512,
        "height": 512,
        "is_animated": False,
        "is_video": False,
    }
    return message_update(user_id, sticker=sticker)


def callback_update(user_id: int, data: str, update_id: int | None = None) -> dict:
    return {
        "update_id": update_id or next(_update_ids),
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


def buttons(markup: InlineKeyboardMarkup | None) -> dict[str, str]:
    """Текст кнопки → callback_data."""
    if markup is None:
        return {}
    return {b.text: b.callback_data for row in markup.inline_keyboard for b in row}


class Person:
    """Пользователь в личке бота: пишет текст и жмёт кнопки последнего экрана."""

    def __init__(self, user_id: int, dp: Feeder, bot: Bot, fake: FakeSession) -> None:
        self.user_id, self.dp, self.bot, self.fake = user_id, dp, bot, fake

    async def say(self, text: str) -> str:
        await self.dp.feed_raw_update(self.bot, message_update(self.user_id, text))
        return self.screen

    async def press(self, label: str) -> str:
        """Нажать кнопку на последнем экране, а если её там нет — в сообщении выше."""
        for screen in self.fake.screens(self.user_id):
            if label in (data := buttons(screen.reply_markup)):
                return await self.press_data(data[label])
        raise AssertionError(f"нет кнопки {label!r}, на последнем экране: {self.buttons}")

    async def press_data(self, data: str) -> str:
        await self.dp.feed_raw_update(self.bot, callback_update(self.user_id, data))
        return self.screen

    async def send_sticker(self) -> str:
        await self.dp.feed_raw_update(self.bot, sticker_update(self.user_id))
        return self.screen

    @property
    def screen(self) -> str:
        return self.fake.last_screen(self.user_id).text

    @property
    def buttons(self) -> list[str]:
        return list(buttons(self.fake.last_screen(self.user_id).reply_markup))


async def make_admin(session_factory, telegram_id: int) -> None:
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
        user.is_admin = True
        await session.commit()
