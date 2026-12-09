from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from sqlalchemy import select

from bot import texts
from bot.db.models import User
from bot.db.repositories.settings import get_notify_target
from bot.keyboards.callbacks import Nav, Section
from tests.tg import ADMIN_ID, callback_update, group_update, message_update

OUTSIDER_ID = 999


async def test_outsider_cannot_register_or_use_menu(dp, bot, fake, session_factory):
    await dp.feed_raw_update(bot, message_update(OUTSIDER_ID, "/start"))
    await dp.feed_raw_update(bot, callback_update(OUTSIDER_ID, Nav(section=Section.sched).pack()))

    sent = fake.of(SendMessage)
    assert len(sent) == 1 and sent[0].text == texts.ACCESS_DENIED and sent[0].reply_markup is None
    assert fake.of(AnswerCallbackQuery)[0].text == texts.ACCESS_DENIED
    assert fake.of(EditMessageText) == []
    async with session_factory() as session:
        assert await session.scalar(select(User).where(User.telegram_id == OUTSIDER_ID)) is None


async def test_existing_admin_outside_allowlist_is_denied(dp, bot, fake, session_factory, clock):
    async with session_factory() as session:
        session.add(User(telegram_id=OUTSIDER_ID, is_admin=True, registered_at=clock.utcnow()))
        await session.commit()

    await dp.feed_raw_update(bot, message_update(OUTSIDER_ID, "/start"))
    assert fake.of(SendMessage)[0].text == texts.ACCESS_DENIED


async def test_configured_admin_can_start_but_cannot_bind_another_group(
    dp, bot, fake, session_factory, clock
):
    settings = dp.deps["settings"]
    settings.allowed_user_ids = []
    settings.initial_admin_ids = [ADMIN_ID]
    async with session_factory() as session:
        session.add(User(telegram_id=ADMIN_ID, is_admin=True, registered_at=clock.utcnow()))
        await session.commit()

    await dp.feed_raw_update(bot, message_update(ADMIN_ID, "/start"))
    assert fake.last_screen(ADMIN_ID).reply_markup is not None
    update = group_update(ADMIN_ID, "/set_topic")
    update["message"]["chat"]["id"] -= 1
    await dp.feed_raw_update(bot, update)

    assert len(fake.of(SendMessage)) == 1
    async with session_factory() as session:
        assert await get_notify_target(session) is None
