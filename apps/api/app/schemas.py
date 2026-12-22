"""Схемы запросов и ответов API."""

from datetime import date, datetime
from typing import Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from .catalog import TestKind
from .i18n import DEFAULT_LANGUAGE, Language
from .models import Figure, RoleCategory, RoleStatus, SegmentSource, SkillStatus

Login = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
Password = Field(min_length=8, max_length=128)
Name = Field(min_length=1, max_length=100)
Color = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")


class _TZ(BaseModel):
    timezone: str = "Europe/Berlin"

    @field_validator("timezone")
    @classmethod
    def _known_tz(cls, v: str) -> str:
        if v not in available_timezones():
            raise PydanticCustomError("unknown_timezone", "unknown time zone")
        return v


# --- auth / семья ---


class RegisterIn(_TZ):
    household_name: str = Name
    name: str = Name
    login: str = Login
    password: str = Password
    language: Language = DEFAULT_LANGUAGE


class MemberIn(_TZ):
    name: str = Name
    login: str = Login
    password: str = Password
    is_admin: bool = False
    language: Language | None = Field(default=None, description="по умолчанию как у админа")


class MePatch(BaseModel):
    language: Language


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    login: str
    timezone: str
    language: Language
    is_admin: bool
    household_id: int
    telegram_linked: bool = False


class HouseholdOut(BaseModel):
    id: int
    name: str
    members: list[UserOut]


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 — тип токена, не секрет


class LinkCodeOut(BaseModel):
    code: str
    expires_at: datetime


class BotLinkIn(BaseModel):
    telegram_id: int
    code: str = Field(min_length=4, max_length=8)


class BotUserIn(BaseModel):
    telegram_id: int


class BotLinkOut(BaseModel):
    user_id: int
    name: str
    language: Language


class ReminderOut(BaseModel):
    telegram_id: int
    name: str
    language: Language


# --- роли ---


class RoleIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    category: RoleCategory = RoleCategory.other
    status: RoleStatus = RoleStatus.on
    color: str | None = Color
    sort: int = 0


class RolePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    category: RoleCategory | None = None
    status: RoleStatus | None = None
    color: str | None = Color
    sort: int | None = None


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: RoleCategory
    status: RoleStatus
    color: str | None
    sort: int


# --- день ---


class SegmentIn(BaseModel):
    role_id: int
    minutes: int = Field(gt=0, le=1440)
    note: str | None = Field(default=None, max_length=2000)
    source: SegmentSource = SegmentSource.api


class SegmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role_id: int
    role_name: str
    minutes: int
    note: str | None
    source: SegmentSource


class HighlightIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    role_id: int | None = None


class HighlightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    role_id: int | None


class DayOut(BaseModel):
    user_id: int
    day: date
    tracked_minutes: int
    unaccounted_minutes: int
    segments: list[SegmentOut]
    highlights: list[HighlightOut]


# --- колесо ---

Period = Literal["day", "week", "month", "year"]


class WheelRole(BaseModel):
    role_id: int
    name: str
    category: RoleCategory
    color: str | None
    minutes: int
    share: float = Field(description="доля в колесе: от 24 часов каждого учтённого дня, 0..1")
    share_of_tracked: float = Field(description="доля от всего внесённого времени, 0..1")
    share_of_period: float = Field(description="доля от всех минут периода, 0..1")
    sleeping: bool = Field(description="роль включена, но времени за период нет")


class WheelOut(BaseModel):
    user_id: int
    period: Period
    start: date
    end: date
    days: int
    period_minutes: int
    tracked_minutes: int
    unaccounted_minutes: int
    counted_days: int = Field(description="дни с записями; для period=day всегда 1")
    rest_minutes: int = Field(description="«Остальное»: 24 ч учтённых дней минус внесённое время")
    rest_share: float = Field(description="доля «Остального» в колесе, 0..1")
    outside_wheel_minutes: int = Field(description="время на выключенных и paused ролях")
    roles: list[WheelRole]


# --- тесты ---


class AnswerIn(BaseModel):
    status: SkillStatus | None = Field(description="null — убрать ответ, снова «неизвестно»")


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    label: str
    url: str


class SkillItemOut(BaseModel):
    id: str
    title: str
    share: float | None = Field(
        description="% людей, которые это могут или делают; null — доля неизвестна"
    )
    source: SourceOut | None = Field(description="null — оценка, а не данные")
    note: str
    group: str = Field(description="подгруппа на экране; пусто — без подгруппы")
    status: SkillStatus | None
    updated_at: datetime | None


class SkillTestOut(BaseModel):
    id: str
    title: str
    category: RoleCategory
    kind: TestKind
    about: str
    items: list[SkillItemOut]
    best_proven: str | None = Field(description="id самого редкого проверенного навыка")
    best_claimed: str | None = Field(
        description="id навыка на словах, если он реже самого редкого проверенного"
    )


# --- профиль ---


class ProfilePatch(BaseModel):
    figure: Figure | None = None
    skills_shared: bool | None = None


class ProfileSkill(BaseModel):
    test_id: str
    test_title: str
    category: RoleCategory
    title: str
    share: float | None
    source: SourceOut | None = Field(description="null — оценка, а не данные")
    status: SkillStatus


class ProfileOut(BaseModel):
    user_id: int
    name: str
    figure: Figure
    clarity: float = Field(
        description="насколько редкая дымка: 0 — почти ничего не известно, 1 — ясно"
    )
    skills_shared: bool
    skills: list[ProfileSkill] | None = Field(description="null — человек не открыл навыки семье")
