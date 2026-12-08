# Дедлайн-Тян 🌸

Telegram-бот учебной группы: расписание, дедлайны и напоминания.

## Локальный запуск

Нужен [uv](https://docs.astral.sh/uv/) (Python 3.12 он поставит сам).

```bash
uv sync
cp .env.example .env
# В .env укажите токен и доступ. Для локального прокси задайте MODE=dev и PROXY_URL.
uv run alembic upgrade head
uv run python -m bot
```

## Доступ группы 1378

- В `ALLOWED_USER_IDS` укажите числовые Telegram ID студентов в виде JSON-массива.
- В `INITIAL_ADMIN_IDS` укажите Telegram ID старосты. Указанные здесь пользователи также получают доступ к боту.
- В `ALLOWED_GROUP_ID` укажите отрицательный ID учебного чата. После перезапуска староста выполняет `/set_topic` в нужной теме этого чата.

При пустых списках личный доступ закрыт. Без `ALLOWED_GROUP_ID` бот не принимает команды в группах и не отправляет групповые напоминания. После правок `.env` перезапустите бота.

Для демонстрации отправьте `/start` с разрешённого аккаунта и с аккаунта вне списков. Первый получит меню, второй увидит сообщение об ограничении доступа.

## Разработка

```bash
uv run pytest                 # тесты без сети
uv run ruff check . && uv run ruff format .
uv run alembic revision --autogenerate -m "что изменилось"   # после правки bot/db/models.py
```

Правила (Definition of Done): `ruff` и тесты зелёные; пользовательские строки — только в `bot/texts.py`; схема меняется только миграцией.

## Структура

- `bot/handlers` — роутеры aiogram (разбор апдейта, ответ)
- `bot/services` — бизнес-логика без Telegram (дубли, срочность, напоминания, `clock`)
- `bot/db` — модели и репозитории (единственное место с SQL)
- `bot/keyboards`, `bot/middlewares`, `bot/filters` — UI и доступ
- `migrations/` — Alembic, `deploy/` — systemd
