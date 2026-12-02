"""Логирование: файл с ротацией + stdout (попадает в journald)."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


def setup_logging(log_dir: str, level: int = logging.INFO) -> None:
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        Path(log_dir) / "bot.log", maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    stream_handler = logging.StreamHandler(sys.stdout)
    logging.basicConfig(level=level, format=FORMAT, handlers=[file_handler, stream_handler])
    # aiogram пишет каждый апдейт на INFO — для журнала это шум
    logging.getLogger("aiogram.event").setLevel(logging.WARNING)
    # Минутный тик иначе пишет две строки в минуту
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
