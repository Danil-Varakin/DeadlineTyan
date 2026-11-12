"""Админские действия (Act). Фильтр IsAdmin стоит на всём роутере;
Act от не-админа проваливается в denied() и отклоняется, БД не меняется."""

from aiogram import Router
from aiogram.types import CallbackQuery

from bot import texts
from bot.filters.admin import IsAdmin
from bot.keyboards.callbacks import Act

# Хендлеры родителя срабатывают раньше вложенных роутеров, поэтому
# отказ — отдельный роутер-сосед, подключённый после админского
admin_only = Router(name="admin_only")
admin_only.callback_query.filter(IsAdmin())
admin_only.message.filter(IsAdmin())

denied_router = Router(name="admin_denied")

router = Router(name="admin")
router.include_routers(admin_only, denied_router)


@admin_only.callback_query(Act.filter())
async def not_ready(call: CallbackQuery) -> None:
    await call.answer(texts.COMING_SOON, show_alert=True)


@denied_router.callback_query(Act.filter())
async def denied(call: CallbackQuery) -> None:
    await call.answer(texts.ADMIN_ONLY, show_alert=True)
