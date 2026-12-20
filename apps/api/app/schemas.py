"""Схемы запросов и ответов API."""

from datetime import date, datetime
from typing import Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import RoleCategory, RoleStatus, SegmentSource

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
            raise ValueError("неизвестный часовой пояс")
        return v


# --- auth / семья ---


class RegisterIn(_TZ):
    household_name: str = Name
    name: str = Name
    login: str = Login
    password: str = Password


class MemberIn(_TZ):
    name: str = Name
    login: str = Login
    password: str = Password
    is_admin: bool = False


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    login: str
    timezone: str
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


class ReminderOut(BaseModel):
    telegram_id: int
    name: str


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
    outside_wheel_minutes: int = Field(description="время на выключенных и paused ролях")
    roles: list[WheelRole]
