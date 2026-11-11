from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Setting

NOTIFY_CHAT_ID = "notify_chat_id"
NOTIFY_THREAD_ID = "notify_thread_id"


@dataclass(frozen=True, slots=True)
class NotifyTarget:
    chat_id: int
    thread_id: int | None


async def get_value(session: AsyncSession, key: str) -> str | None:
    setting = await session.get(Setting, key)
    return setting.value if setting else None


async def set_value(session: AsyncSession, key: str, value: str | None) -> None:
    setting = await session.get(Setting, key)
    if value is None:
        if setting is not None:
            await session.delete(setting)
    elif setting is None:
        session.add(Setting(key=key, value=value))
    else:
        setting.value = value
    await session.flush()


async def get_notify_target(session: AsyncSession) -> NotifyTarget | None:
    chat_id = await get_value(session, NOTIFY_CHAT_ID)
    if chat_id is None:
        return None
    thread_id = await get_value(session, NOTIFY_THREAD_ID)
    return NotifyTarget(int(chat_id), int(thread_id) if thread_id else None)


async def set_notify_target(session: AsyncSession, target: NotifyTarget) -> None:
    """Без топика thread_id стирается — уведомления пойдут в основной чат."""
    await set_value(session, NOTIFY_CHAT_ID, str(target.chat_id))
    await set_value(session, NOTIFY_THREAD_ID, str(target.thread_id) if target.thread_id else None)
