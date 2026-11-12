from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from alembic import command
from alembic.config import Config

from bot.db.base import create_engine, create_session_factory
from bot.services.clock import Clock

ROOT = Path(__file__).resolve().parent.parent
MSK = ZoneInfo("Europe/Moscow")


class FixedClock(Clock):
    """Часы с ручным управлением временем."""

    def __init__(self, now: datetime, tz: ZoneInfo = MSK) -> None:
        super().__init__(tz)
        self.current = now if now.tzinfo else now.replace(tzinfo=tz)

    def now(self) -> datetime:
        return self.current


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(datetime(2026, 10, 21, 12, 0))  # среда


@pytest.fixture
def db_url(tmp_path: Path) -> str:
    """Чистая БД, созданная настоящей миграцией — проверяем и схему, и Alembic."""
    url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["db_url"] = url
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")
    return url


@pytest.fixture
async def session_factory(db_url: str):
    engine = create_engine(db_url)
    yield create_session_factory(engine)
    await engine.dispose()


@pytest.fixture
async def session(session_factory):
    async with session_factory() as session:
        yield session
