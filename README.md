# Дедлайн-Тян 🌸

Telegram-бот учебной группы: расписание, дедлайны и напоминания.

## Локальный запуск

Нужен [uv](https://docs.astral.sh/uv/) (Python 3.12 он поставит сам).

```bash
uv sync
cp .env.example .env          # MODE=dev, тестовый токен, PROXY_URL при необходимости
uv run alembic upgrade head
uv run python -m bot
```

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
