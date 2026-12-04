from aiogram.methods import SendMessage

from bot import texts
from bot.db.repositories import settings as settings_repo
from bot.db.repositories.settings import NotifyTarget
from tests.tg import (
    ADMIN_ID,
    BOT_USERNAME,
    GROUP_ID,
    STUDENT_ID,
    group_update,
    make_admin,
    message_update,
)

COMMAND = f"/set_topic@{BOT_USERNAME}"


async def target(session_factory) -> NotifyTarget | None:
    async with session_factory() as session:
        return await settings_repo.get_notify_target(session)


async def register_admin(dp, bot, session_factory) -> None:
    await dp.feed_raw_update(bot, message_update(ADMIN_ID, "/start"))
    await make_admin(session_factory, ADMIN_ID)


async def test_admin_sets_topic(dp, bot, fake, session_factory):
    await register_admin(dp, bot, session_factory)
    await dp.feed_raw_update(bot, group_update(ADMIN_ID, COMMAND, thread_id=7))

    assert await target(session_factory) == NotifyTarget(GROUP_ID, 7)
    probe = fake.of(SendMessage)[-1]
    assert (probe.chat_id, probe.message_thread_id, probe.text) == (GROUP_ID, 7, texts.TOPIC_SET)


async def test_main_chat_without_thread(dp, bot, fake, session_factory):
    await register_admin(dp, bot, session_factory)
    await dp.feed_raw_update(bot, group_update(ADMIN_ID, COMMAND, thread_id=7))
    await dp.feed_raw_update(bot, group_update(ADMIN_ID, "/set_topic"))  # смена применяется сразу

    assert await target(session_factory) == NotifyTarget(GROUP_ID, None)
    assert fake.of(SendMessage)[-1].text == texts.CHAT_SET


async def test_student_refused(dp, bot, fake, session_factory):
    await dp.feed_raw_update(bot, message_update(STUDENT_ID, "/start"))
    await dp.feed_raw_update(bot, group_update(STUDENT_ID, COMMAND, thread_id=7))

    assert await target(session_factory) is None
    assert fake.of(SendMessage)[-1].text == texts.ADMIN_ONLY


async def test_unknown_user_refused_and_not_registered(dp, bot, fake, session_factory):
    await dp.feed_raw_update(bot, group_update(999, COMMAND))
    assert await target(session_factory) is None
    assert fake.of(SendMessage)[-1].text == texts.ADMIN_ONLY


async def test_no_rights_keeps_old_target_and_dms_admin(dp, bot, fake, session_factory):
    await register_admin(dp, bot, session_factory)
    await dp.feed_raw_update(bot, group_update(ADMIN_ID, COMMAND, thread_id=7))
    fake.forbidden_chats.add(GROUP_ID)
    await dp.feed_raw_update(bot, group_update(ADMIN_ID, COMMAND, thread_id=9))

    assert await target(session_factory) == NotifyTarget(GROUP_ID, 7)
    dm = fake.of(SendMessage)[-1]
    assert dm.chat_id == ADMIN_ID and "Не могу писать" in dm.text


async def test_other_group_messages_ignored(dp, bot, fake):
    before = len(fake.calls)
    await dp.feed_raw_update(bot, group_update(STUDENT_ID, "/start"))
    assert len(fake.calls) == before


async def test_private_set_topic_explains(dp, bot, fake):
    await dp.feed_raw_update(bot, message_update(STUDENT_ID, "/set_topic"))
    assert f"/set_topic@{BOT_USERNAME}" in fake.of(SendMessage)[-1].text
