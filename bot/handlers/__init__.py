from aiogram import Router

from bot.handlers import (
    admin,
    deadlines,
    dialogs,
    disciplines,
    editing,
    errors,
    fallback,
    group,
    schedule,
    start,
)

router = Router(name="root")
# Порядок важен: просмотр → шаги диалогов → общие для диалогов → прочие
# админские действия и отказ → fallback последним
router.include_routers(
    errors.router,
    group.router,
    start.router,
    disciplines.router,
    schedule.router,
    deadlines.router,
    disciplines.admin,
    schedule.admin,
    deadlines.admin,
    editing.admin,
    dialogs.router,
    admin.router,
    fallback.router,
)
