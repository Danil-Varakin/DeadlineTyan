from aiogram import Router

from bot.handlers import admin, deadlines, disciplines, errors, fallback, schedule, start

router = Router(name="root")
# Порядок важен: админские действия раньше отказа, fallback — последним
router.include_routers(
    errors.router,
    start.router,
    disciplines.router,
    schedule.router,
    deadlines.router,
    admin.router,
    fallback.router,
)
