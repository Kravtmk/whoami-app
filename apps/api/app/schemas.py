"""Схемы запросов и ответов API."""

from datetime import date, datetime
from typing import Literal, Self
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from .catalog import TestKind
from .i18n import DEFAULT_LANGUAGE, Language
from .models import Figure, RoleCategory, RoleStatus, SegmentSource, SkillStatus

Login = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
Password = Field(min_length=8, max_length=128)
Name = Field(min_length=1, max_length=100)
ClientId = Field(
    default=None,
    description="номер записи от клиента; повтор с тем же номером вернёт прежнюю запись",
)
Color = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
Emoji = Field(
    default=None,
    max_length=16,
    pattern=r"^[\p{Extended_Pictographic}\p{Emoji_Modifier}\p{Regional_Indicator}\x{200D}\x{FE0F}]+$",
    description="эмодзи роли; пусто — по категории",
)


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


class RegistrationOut(BaseModel):
    open: bool


class MemberIn(_TZ):
    name: str = Name
    login: str = Login
    password: str = Password
    is_admin: bool = False
    language: Language | None = Field(default=None, description="по умолчанию как у админа")


class MemberPatch(BaseModel):
    kids_view: bool = Field(description="детский вид сайта")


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
    kids_view: bool = False
    telegram_linked: bool = False
    bot_player: bool = False
    avatar_at: datetime | None = Field(default=None, description="null — аватарки нет")


class HouseholdOut(BaseModel):
    id: int
    name: str
    members: list[UserOut]


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 — тип токена, не секрет


class TelegramLoginIn(BaseModel):
    init_data: str = Field(
        min_length=1, max_length=4096, description="Telegram.WebApp.initData как есть"
    )


class PasswordIn(BaseModel):
    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Password


class MemberPasswordIn(BaseModel):
    admin_password: str = Field(min_length=1, max_length=128)
    new_password: str = Password


class PasswordCodeIn(BaseModel):
    login: str = Field(min_length=1, max_length=50)


class PasswordResetIn(BaseModel):
    login: str = Field(min_length=1, max_length=50)
    code: str = Field(min_length=1, max_length=20)
    new_password: str = Password


class LinkCodeIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class LinkCodeOut(BaseModel):
    code: str
    expires_at: datetime


class InviteOut(BaseModel):
    code: str | None = Field(description="для ссылки; null — человек уже в боте, ссылка не нужна")


class BotLinkIn(BaseModel):
    telegram_id: int
    code: str = Field(min_length=4, max_length=64)


class BotUserIn(BaseModel):
    telegram_id: int


class BotLinkOut(BaseModel):
    user_id: int
    name: str
    language: Language
    invited: bool = Field(description="вошёл по личной ссылке от админа")


class BotPersonOut(BaseModel):
    user_id: int
    telegram_id: int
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
    emoji: str | None = Emoji
    sort: int = 0
    ideal: int | None = Field(
        default=None, ge=0, le=100, description="желаемая доля суток в %, видна только себе"
    )
    client_id: UUID | None = ClientId


class RolePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    category: RoleCategory | None = None
    status: RoleStatus | None = None
    color: str | None = Color
    emoji: str | None = Emoji
    sort: int | None = None
    ideal: int | None = Field(
        default=None, ge=0, le=100, description="желаемая доля суток в %, видна только себе"
    )


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: RoleCategory
    status: RoleStatus
    color: str | None
    emoji: str | None
    sort: int
    ideal: int | None


# --- день ---


class SegmentIn(BaseModel):
    """Время в роли или, если подходящей роли нет, просто в категории."""

    role_id: int | None = None
    category: RoleCategory | None = Field(default=None, description="вместо role_id")
    minutes: int = Field(gt=0, le=1440)
    note: str | None = Field(default=None, max_length=2000)
    source: SegmentSource = SegmentSource.api
    client_id: UUID | None = ClientId

    @model_validator(mode="after")
    def _role_or_category(self) -> Self:
        if (self.role_id is None) == (self.category is None):
            raise PydanticCustomError("role_or_category", "pick either a role or a category")
        return self


class SegmentPatch(BaseModel):
    note: str | None = Field(max_length=2000, description="что именно делал; пусто — убрать")

    @field_validator("note")
    @classmethod
    def _blank_is_none(cls, v: str | None) -> str | None:
        return (v or "").strip() or None


class SegmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role_id: int | None
    role_name: str | None
    category: RoleCategory | None = Field(description="только у записей без роли")
    minutes: int
    start_min: int | None = Field(
        default=None, description="во сколько начал, в минутах от полуночи; null — неизвестно"
    )
    note: str | None
    source: SegmentSource
    client_id: UUID | None = None


class HighlightIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    role_id: int | None = None
    client_id: UUID | None = ClientId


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


# --- план из календаря ---


class CalendarIn(BaseModel):
    url: str = Field(max_length=1000, description="закрытый адрес календаря в формате iCal")


class PlanEvent(BaseModel):
    """Событие календаря. Время в минутах от полуночи, end_min — до 1440 включительно."""

    id: int
    day: date
    title: str
    start_min: int
    end_min: int
    role_id: int | None = Field(description="роль отрезка, а если его ещё нет, то догадка")
    category: RoleCategory | None
    skipped: bool = Field(description="человек ответил «не было»")
    segment_id: int | None = Field(description="отрезок, если было; null — не было или нет ответа")


class PlanTopic(BaseModel):
    """По какому слову в названии события подставляется роль."""

    word: str
    role_id: int | None
    category: RoleCategory | None


class CalendarHintIn(BaseModel):
    """Куда относить события календаря, если по названию непонятно. Оба пустые — не подсказывать."""

    role_id: int | None = None
    category: RoleCategory | None = None

    @model_validator(mode="after")
    def _one(self) -> Self:
        if self.role_id is not None and self.category is not None:
            raise PydanticCustomError("role_or_category", "pick either a role or a category")
        return self


class OneCalendar(BaseModel):
    id: int
    name: str | None = Field(description="название в Google")
    role_id: int | None = Field(description="подсказка для событий, которые не узнали по названию")
    category: RoleCategory | None
    fetched_at: datetime | None
    problem: str | None = Field(description="почему не прочитали в последний раз")


class CalendarOut(BaseModel):
    connected: bool
    stale: bool = Field(default=False, description="пора спросить Google: POST /calendar/refresh")
    calendars: list[OneCalendar] = []
    fetched_at: datetime | None = Field(default=None, description="самое давнее из всех календарей")
    problem: str | None = Field(default=None, description="первая из причин в calendars")
    events: list[PlanEvent] = []
    topics: list[PlanTopic] = []


class AnswerEventIn(BaseModel):
    """Как прошло событие: «не было» или во сколько на самом деле и в какой роли."""

    skipped: bool = False
    start_min: int | None = Field(default=None, ge=0, lt=1440)
    minutes: int | None = Field(default=None, gt=0, le=1440)
    role_id: int | None = None
    category: RoleCategory | None = None
    client_id: UUID | None = ClientId

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if self.skipped:
            return self
        if (self.role_id is None) == (self.category is None):
            raise PydanticCustomError("role_or_category", "pick either a role or a category")
        if self.start_min is None or self.minutes is None or self.start_min + self.minutes > 1440:
            raise PydanticCustomError("bad_event_time", "the end must be later than the start")
        return self


class AnswerEventOut(BaseModel):
    event: PlanEvent
    day: DayOut


# --- колесо ---

Period = Literal["day", "week", "month", "12weeks", "year"]


class WheelRole(BaseModel):
    role_id: int
    name: str
    category: RoleCategory
    color: str | None
    emoji: str | None
    minutes: int
    share: float = Field(description="доля в колесе: от 24 часов каждого учтённого дня, 0..1")
    share_of_tracked: float = Field(description="доля от всего внесённого времени, 0..1")
    share_of_period: float = Field(description="доля от всех минут периода, 0..1")
    sleeping: bool = Field(description="роль включена, но времени за период нет")


class WheelCategory(BaseModel):
    category: RoleCategory
    minutes: int
    share: float = Field(description="доля в колесе: от 24 часов каждого учтённого дня, 0..1")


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
    no_role: list[WheelCategory] = Field(description="время без роли, по категориям")


# --- тесты ---


class AnswerIn(BaseModel):
    status: SkillStatus | None = Field(
        description="null — убрать ответ, снова «неизвестно». Выбор группы (pick) — это claimed"
    )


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
    pick: bool = Field(description="в этой подгруппе выбирают одну группу, новая заменяет прежнюю")
    reach: float | None = Field(
        description="для pick в лестнице: % людей, которые могут столько или больше"
    )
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
    item_id: str
    test_id: str
    test_title: str
    category: RoleCategory
    title: str
    group: str = Field(
        description="подгруппа, например «Другие языки»; пусто, если она уже в title"
    )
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


# --- лист «с высоты птичьего полёта» ---


class SheetTime(BaseModel):
    role_id: int | None
    category: RoleCategory | None = Field(description="только у времени без роли")
    minutes: int


class SheetDay(BaseModel):
    day: date
    time: list[SheetTime]
    highlights: list[str]


class SheetOut(BaseModel):
    name: str
    wheel: WheelOut = Field(description="факт за выбранный период")
    roles: list[RoleOut] = Field(description="все роли с идеалом, в порядке списка ролей")
    start: date = Field(description="первый день сетки из 12 недель, понедельник")
    end: date
    days: list[SheetDay] = Field(description="только дни, где что-то записано")
    skills: list[ProfileSkill] = Field(description="лучшие ступени из тестов, без дохода")


# --- достижения ---


class AchievementIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    note: str = Field(default="", max_length=2000)
    year: int | None = Field(default=None, ge=1900, description="null — год не помню")
    month: int | None = Field(default=None, ge=1, le=12, description="только вместе с годом")


class AchievementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    note: str
    year: int | None
    month: int | None
    photo_at: datetime | None = Field(default=None, description="null — фото нет")


# --- очистка ---


class ClearedOut(BaseModel):
    days: int
    answers: int
    achievements: int
