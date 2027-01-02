"""Модель данных MVP: семья, люди, роли, дни и факты времени.

Колесо жизни здесь не хранится: это агрегат, он считается из отрезков (см. services/wheel.py).
"""

import enum
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base
from .i18n import DEFAULT_LANGUAGE, Language


class RoleCategory(enum.StrEnum):
    work = "work"
    life = "life"
    body = "body"
    sleep = "sleep"  # сон отдельно от тела, чтобы не смешивался со спортом
    home = "home"
    growth = "growth"  # развитие: школа, учёба, книги, курсы
    leisure = "leisure"  # досуг: игры, кино, хобби
    other = "other"


class RoleStatus(enum.StrEnum):
    on = "on"  # роль участвует в идентичности и в колесе
    paused = "paused"  # временно не участвует в колесе
    off = "off"  # не часть идентичности, время на неё не вносится


class SegmentSource(enum.StrEnum):
    web = "web"
    bot = "bot"
    api = "api"


class Figure(enum.StrEnum):
    """Фигура в профиле. Каждый выбирает сам, к полу и возрасту она не привязана."""

    shadow = "shadow"  # чёрно-белый силуэт в дымке
    samurai = "samurai"  # подросток-самурай


def _enum(cls: type[enum.Enum], name: str) -> Enum:
    # Храним значения как строки: проще миграции и читать базу руками
    return Enum(cls, name=name, native_enum=False, length=16, validate_strings=True)


def _client_id() -> Mapped[UUID | None]:
    """Номер записи, который придумал телефон. По нему повтор запроса не создаёт вторую запись."""
    return mapped_column(Uuid, unique=True)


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
    language: Mapped[Language] = mapped_column(
        _enum(Language, "language"), default=DEFAULT_LANGUAGE, server_default=DEFAULT_LANGUAGE
    )
    is_admin: Mapped[bool] = mapped_column(default=False)
    figure: Mapped[Figure] = mapped_column(
        _enum(Figure, "figure"), default=Figure.shadow, server_default=Figure.shadow
    )
    # Видит ли семья лучшие навыки в профиле. Пока человек сам не открыл — нет
    skills_shared: Mapped[bool] = mapped_column(default=False, server_default=false())
    # Детский вид сайта: большие картинки и три вкладки. Включает админ семьи
    kids_view: Mapped[bool] = mapped_column(default=False, server_default=false())
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    # Админ позвал играть в «Челленджи» через бота. Детей не зовут: их снимки не для Telegram
    bot_player: Mapped[bool] = mapped_column(default=False, server_default=false())
    # Писать ли вечером, что за день ничего не внесено. Кого позвали только играть, тому нет
    time_reminders: Mapped[bool] = mapped_column(default=True, server_default=true())
    # Растёт при смене пароля: токены с прежним числом перестают работать
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Когда поставлена аватарка; пусто — её нет. Само фото в UserAvatar
    avatar_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    household: Mapped[Household] = relationship(back_populates="members")
    roles: Mapped[list["Role"]] = relationship(back_populates="user", order_by="Role.sort")


class UserAvatar(Base):
    """Аватарка в JPEG. Отдельная таблица, чтобы вместе с человеком не читать картинку."""

    __tablename__ = "user_avatars"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    data: Mapped[bytes] = mapped_column(LargeBinary)


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_roles_user_name"),
        CheckConstraint("ideal >= 0 AND ideal <= 100", name="ideal"),
    )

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
    # пусто — веб берёт эмодзи по категории
    emoji: Mapped[str | None] = mapped_column(String(16))
    sort: Mapped[int] = mapped_column(default=0)
    # Сколько % суток человек хотел бы отдавать роли. Видит только он сам, рядом с фактом
    ideal: Mapped[int | None] = mapped_column(Integer)
    client_id: Mapped[UUID | None] = _client_id()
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
    """Факт времени: сколько минут человек провёл в роли. Не оценка.

    Если роли для этого нет (гости, поликлиника), вместо неё стоит только категория.
    """

    __tablename__ = "segments"
    __table_args__ = (
        CheckConstraint("minutes > 0 AND minutes <= 1440", name="minutes"),
        CheckConstraint("(role_id IS NULL) <> (category IS NULL)", name="role_or_category"),
        CheckConstraint("start_min >= 0 AND start_min + minutes <= 1440", name="start_min"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    day_log_id: Mapped[int] = mapped_column(
        ForeignKey("day_logs.id", ondelete="CASCADE"), index=True
    )
    # RESTRICT: роль с фактами нельзя удалить, только выключить
    role_id: Mapped[int | None] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), index=True
    )
    # Только у записей без роли. У остальных категория берётся из роли: её могут поменять
    category: Mapped[RoleCategory | None] = mapped_column(_enum(RoleCategory, "role_category"))
    minutes: Mapped[int] = mapped_column(Integer)
    # Во сколько начал, в минутах от полуночи по часам человека. Пусто — известно только, сколько
    start_min: Mapped[int | None] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(Text)
    source: Mapped[SegmentSource] = mapped_column(
        _enum(SegmentSource, "segment_source"), default=SegmentSource.api
    )
    client_id: Mapped[UUID | None] = _client_id()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    day_log: Mapped[DayLog] = relationship(back_populates="segments")
    role: Mapped[Role | None] = relationship()


class Calendar(Base):
    """Подключённый Гугл Календарь. Только чтение, по закрытой ссылке в формате iCal.

    У человека их может быть несколько: в Google у «Работы» и «Семьи» разные ссылки.
    """

    __tablename__ = "calendars"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # Как календарь называется в Google
    name: Mapped[str | None] = mapped_column(String(100))
    # Куда отнести событие, если по названию непонятно: роль, категория или ничего
    role_id: Mapped[int | None] = mapped_column(ForeignKey("roles.id", ondelete="SET NULL"))
    category: Mapped[RoleCategory | None] = mapped_column(_enum(RoleCategory, "role_category"))
    # Ссылка открывает весь календарь, поэтому лежит зашифрованной (см. gcal.py)
    secret_url: Mapped[str] = mapped_column(Text)
    # План раньше этого дня не берём: про те события никто не спрашивал
    since: Mapped[date] = mapped_column(Date)
    # Когда спрашивали Google в последний раз и когда он в последний раз ответил
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Код из i18n, если в последний раз прочитать не вышло
    problem: Mapped[str | None] = mapped_column(String(32))


class CalendarEvent(Base):
    """План: событие календаря в одном дне. Факт из него делает только ответ человека.

    Подтверждённое событие ссылается на отрезок. Отрезок удалили — событие снова ждёт ответа.
    """

    __tablename__ = "calendar_events"
    __table_args__ = (
        UniqueConstraint("user_id", "key", name="uq_calendar_events_user_key"),
        CheckConstraint("start_min >= 0 AND start_min < end_min AND end_min <= 1440", name="time"),
        Index("ix_calendar_events_user_day", "user_id", "day"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # Пусто, если календарь отключили, а ответ на событие остался
    calendar_id: Mapped[int | None] = mapped_column(
        ForeignKey("calendars.id", ondelete="SET NULL"), index=True
    )
    key: Mapped[str] = mapped_column(String(64))
    day: Mapped[date] = mapped_column(Date)
    title: Mapped[str] = mapped_column(String(200))
    start_min: Mapped[int] = mapped_column(Integer)
    end_min: Mapped[int] = mapped_column(Integer)
    skipped: Mapped[bool] = mapped_column(default=False, server_default=false())
    segment_id: Mapped[int | None] = mapped_column(
        ForeignKey("segments.id", ondelete="SET NULL"), unique=True
    )


class Highlight(Base):
    """Что сегодня можно показать: «50 отжиманий», «бэкап сервера за 60 минут»."""

    __tablename__ = "highlights"

    id: Mapped[int] = mapped_column(primary_key=True)
    day_log_id: Mapped[int] = mapped_column(
        ForeignKey("day_logs.id", ondelete="CASCADE"), index=True
    )
    role_id: Mapped[int | None] = mapped_column(ForeignKey("roles.id", ondelete="SET NULL"))
    text: Mapped[str] = mapped_column(String(500))
    client_id: Mapped[UUID | None] = _client_id()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    day_log: Mapped[DayLog] = relationship(back_populates="highlights")


class SkillStatus(enum.StrEnum):
    no = "no"  # не могу / не делаю
    claimed = "claimed"  # могу, на словах
    proven = "proven"  # проверил делом


class SkillAnswer(Base):
    """Ответ на пункт теста из catalog.py. Нет строки — «неизвестно», это нормально."""

    __tablename__ = "skill_answers"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    item_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    status: Mapped[SkillStatus] = mapped_column(_enum(SkillStatus, "skill_status"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Achievement(Base):
    """Свой настоящий результат, в том числе давний: «жим штанги 150 кг, 10 лет назад».

    Записывает сам человек. Приложение за активность ничего не выдаёт.
    """

    __tablename__ = "achievements"
    __table_args__ = (
        CheckConstraint(
            "month IS NULL OR (month >= 1 AND month <= 12 AND year IS NOT NULL)", name="month"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    note: Mapped[str] = mapped_column(Text, default="")
    # Точную дату давнего результата редко помнят: хватит года, а можно и без него
    year: Mapped[int | None] = mapped_column(Integer)
    month: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AchievementPhoto(Base):
    """Фото в JPEG. Отдельная таблица, чтобы список достижений не читал картинки."""

    __tablename__ = "achievement_photos"

    achievement_id: Mapped[int] = mapped_column(
        ForeignKey("achievements.id", ondelete="CASCADE"), primary_key=True
    )
    data: Mapped[bytes] = mapped_column(LargeBinary)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class FamilyTest(Base):
    """Не используется. Здесь остались тексты тестов, которые загружали, пока был импорт .md.

    Таблицу можно удалить новой миграцией, когда эти тексты точно не нужны.
    """

    __tablename__ = "family_tests"

    household_id: Mapped[int] = mapped_column(
        ForeignKey("households.id", ondelete="CASCADE"), primary_key=True
    )
    test_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    body: Mapped[str] = mapped_column(Text)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class TelegramLinkCode(Base):
    """Одноразовый код: человек получает его в вебе и отправляет боту командой /link."""

    __tablename__ = "telegram_link_codes"

    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # личная ссылка от админа, а не код, который человек взял сам
    invited: Mapped[bool] = mapped_column(default=False, server_default=false())


class PasswordCode(Base):
    """Код для забытого пароля, один на человека. Сам код не храним, только хеш с секретом."""

    __tablename__ = "password_codes"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # сколько кодов отправлено с начала часа
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sent: Mapped[int] = mapped_column(Integer, default=0)
