"""Модели БД.

Все DATETIME — naive UTC. TIME у пар и DATE в журнале — «настенные»,
в часовом поясе конфигурации.
"""

from datetime import date, datetime, time

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bot.db.base import Base

FORMAT_OFFLINE = "offline"
FORMAT_ONLINE = "online"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    username: Mapped[str | None] = mapped_column(String(32))
    first_name: Mapped[str | None] = mapped_column(String(64))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    registered_at: Mapped[datetime] = mapped_column(DateTime)


class Discipline(Base):
    __tablename__ = "disciplines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    name_key: Mapped[str] = mapped_column(String(255), unique=True)  # для поиска дублей
    teacher: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Lesson(Base):
    __tablename__ = "lessons"
    __table_args__ = (
        UniqueConstraint("weekday", "start_time", "discipline_id"),
        CheckConstraint("weekday BETWEEN 1 AND 7", name="weekday_range"),
        CheckConstraint("end_time > start_time", name="time_order"),
        CheckConstraint(f"format IN ('{FORMAT_OFFLINE}', '{FORMAT_ONLINE}')", name="format_enum"),
        CheckConstraint(
            f"(format = '{FORMAT_OFFLINE}' AND room IS NOT NULL)"
            f" OR (format = '{FORMAT_ONLINE}' AND link IS NOT NULL)",
            name="room_or_link",
        ),
        Index("ix_lessons_weekday_start", "weekday", "start_time"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    discipline_id: Mapped[int] = mapped_column(
        ForeignKey("disciplines.id", ondelete="RESTRICT"), index=True
    )
    weekday: Mapped[int] = mapped_column(SmallInteger)  # 1 = понедельник, как isoweekday()
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    format: Mapped[str] = mapped_column(String(10))
    room: Mapped[str | None] = mapped_column(String(50))
    link: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime)

    discipline: Mapped[Discipline] = relationship(lazy="joined")


class Deadline(Base):
    __tablename__ = "deadlines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    discipline_id: Mapped[int] = mapped_column(
        ForeignKey("disciplines.id", ondelete="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(String(255))
    due_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    description: Mapped[str | None] = mapped_column(String(1000))
    reminded_3d: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    reminded_1d: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime)

    discipline: Mapped[Discipline] = relationship(lazy="joined")


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class LessonReminderLog(Base):
    __tablename__ = "lesson_reminder_log"
    __table_args__ = (UniqueConstraint("lesson_id", "lesson_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"))
    lesson_date: Mapped[date] = mapped_column(Date)
    sent_at: Mapped[datetime] = mapped_column(DateTime)
