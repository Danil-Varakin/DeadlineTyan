import logging

from aiogram import Router
from aiogram.types import ErrorEvent

from bot import texts

log = logging.getLogger(__name__)
router = Router(name="errors")


@router.errors()
async def on_error(event: ErrorEvent) -> None:
    log.exception(
        "Ошибка при обработке апдейта %s", event.update.update_id, exc_info=event.exception
    )
    update = event.update
    try:
        if update.callback_query:
            await update.callback_query.answer(texts.SOMETHING_WRONG, show_alert=True)
        elif update.message and update.message.chat.type == "private":
            await update.message.answer(texts.SOMETHING_WRONG)
    except Exception:
        log.exception("Не удалось сообщить пользователю об ошибке")
