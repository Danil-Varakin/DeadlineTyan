from aiogram.filters import Filter
from aiogram.types import TelegramObject

from bot.db.models import User


class IsAdmin(Filter):
    """Проверка прав на стороне бота при каждом нажатии и сообщении."""

    async def __call__(self, event: TelegramObject, user: User | None = None) -> bool:
        return user is not None and user.is_admin
