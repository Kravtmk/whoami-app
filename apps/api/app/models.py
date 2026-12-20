"""Модель данных MVP: семья, люди, роли, дни и факты времени.

Колесо жизни здесь не хранится: это агрегат, он считается из отрезков (см. services/wheel.py).
"""

import enum
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class RoleCategory(enum.StrEnum):
    work = "work"
    life = "life"
    body = "body"
    home = "home"
    growth = "growth"  # развитие: учёба, книги, курсы
    other = "other"


class RoleStatus(enum.StrEnum):
    on = "on"  # роль участвует в идентичности и в колесе
    paused = "paused"  # временно не участвует в колесе
    off = "off"  # не часть идентичности, время на неё не вносится


class SegmentSource(enum.StrEnum):
    web = "web"
    bot = "bot"
    api = "api"


def _enum(cls: type[enum.Enum], name: str) -> Enum:
    # Храним значения как строки: проще миграции и читать базу руками
    return Enum(cls, name=name, native_enum=False, length=16, validate_strings=True)


class Household(Base):
    __tablename__ = "households"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    members: Mapped[list["User"]] = relationship(back_populates="household")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(
        ForeignKey("households.id", ondelete="CASCADE"), index=True
    )
    login: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(100))
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Berlin")
    is_admin: Mapped[bool] = mapped_column(default=False)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    household: Mapped[Household] = relationship(back_populates="members")
    roles: Mapped[list["Role"]] = relationship(back_populates="user", order_by="Role.sort")


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_roles_user_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    category: Mapped[RoleCategory] = mapped_column(
        _enum(RoleCategory, "role_category"), default=RoleCategory.other
    )
    status: Mapped[RoleStatus] = mapped_column(
        _enum(RoleStatus, "role_status"), default=RoleStatus.on
    )
    color: Mapped[str | None] = mapped_column(String(7))
    sort: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="roles")


class DayLog(Base):
    __tablename__ = "day_logs"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_day_logs_user_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    segments: Mapped[list["Segment"]] = relationship(
        back_populates="day_log", cascade="all, delete-orphan", order_by="Segment.id"
    )
    highlights: Mapped[list["Highlight"]] = relationship(
        back_populates="day_log", cascade="all, delete-orphan", order_by="Highlight.id"
    )


class Segment(Base):
    """Факт времени: сколько минут человек провёл в роли. Не оценка."""

    __tablename__ = "segments"
    __table_args__ = (CheckConstraint("minutes > 0 AND minutes <= 1440", name="minutes"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    day_log_id: Mapped[int] = mapped_column(
        ForeignKey("day_logs.id", ondelete="CASCADE"), index=True
    )
    # RESTRICT: роль с фактами нельзя удалить, только выключить
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="RESTRICT"), index=True)
    minutes: Mapped[int] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(Text)
    source: Mapped[SegmentSource] = mapped_column(
        _enum(SegmentSource, "segment_source"), default=SegmentSource.api
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    day_log: Mapped[DayLog] = relationship(back_populates="segments")
    role: Mapped[Role] = relationship()


class Highlight(Base):
    """Что сегодня можно показать: «50 отжиманий», «бэкап сервера за 60 минут»."""

    __tablename__ = "highlights"

    id: Mapped[int] = mapped_column(primary_key=True)
    day_log_id: Mapped[int] = mapped_column(
        ForeignKey("day_logs.id", ondelete="CASCADE"), index=True
    )
    role_id: Mapped[int | None] = mapped_column(ForeignKey("roles.id", ondelete="SET NULL"))
    text: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    day_log: Mapped[DayLog] = relationship(back_populates="highlights")


class TelegramLinkCode(Base):
    """Одноразовый код: человек получает его в вебе и отправляет боту командой /link."""

    __tablename__ = "telegram_link_codes"

    code: Mapped[str] = mapped_column(String(8), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
