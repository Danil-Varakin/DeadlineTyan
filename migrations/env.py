import asyncio
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from bot.config import DbSettings
from bot.db import models  # noqa: F401 — регистрирует таблицы в metadata
from bot.db.base import Base

config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def get_url() -> str:
    # Тесты передают URL через attributes; иначе — DB_PATH из .env
    return config.attributes.get("db_url") or DbSettings().db_url


def run_migrations_offline() -> None:
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    # SQLite не умеет большинство ALTER TABLE — batch пересоздаёт таблицу.
    # PRAGMA foreign_keys здесь намеренно не включаем: при пересоздании таблицы
    # с включёнными FK сработали бы каскады.
    context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    url = get_url()
    if ":memory:" not in url:
        # SQLite создаёт файл, но не папку (data/ в .gitignore и может отсутствовать)
        Path(url.split("///", 1)[1]).parent.mkdir(parents=True, exist_ok=True)
    connectable = create_async_engine(url, poolclass=pool.NullPool)
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_async_migrations())
