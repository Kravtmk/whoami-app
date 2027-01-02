"""Бизнес-логика, которую используют несколько роутеров."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .i18n import SLEEP_ROLE, Language
from .models import (
    Achievement,
    AchievementPhoto,
    Calendar,
    CalendarEvent,
    DayLog,
    Highlight,
    Role,
    RoleCategory,
    RoleStatus,
    Segment,
    SkillAnswer,
    User,
)
from .schemas import ClearedOut, Period, WheelCategory, WheelOut, WheelRole
from .security import hash_password

DAY_MINUTES = 24 * 60


def create_user(
    db: Session,
    *,
    household_id: int,
    login: str,
    password: str,
    name: str,
    timezone: str,
    language: Language,
    is_admin: bool,
) -> User:
    user = User(
        household_id=household_id,
        login=login.lower(),
        password_hash=hash_password(password),
        name=name,
        timezone=timezone,
        language=language,
        is_admin=is_admin,
    )
    db.add(user)
    db.flush()
    # Сон — отдельная роль; она есть у каждого с первого дня
    db.add(Role(user_id=user.id, name=SLEEP_ROLE[language], category=RoleCategory.sleep, sort=0))
    return user


def change_language(db: Session, user: User, language: Language) -> None:
    """Сменить язык и вместе с ним название роли «Сон», если человек её не переименовал."""
    names = {r.name: r for r in db.scalars(select(Role).where(Role.user_id == user.id))}
    sleep = names.get(SLEEP_ROLE[user.language])
    if sleep and SLEEP_ROLE[language] not in names:
        sleep.name = SLEEP_ROLE[language]
    user.language = language


def clear_statistics(db: Session, user: User, *, achievements: bool) -> ClearedOut:
    """Стереть дни (отрезки и хайлайты) и ответы в тестах одного человека. Вернуть их нельзя."""
    days = select(DayLog.id).where(DayLog.user_id == user.id)
    # вместе с днями уходит и план, а ближайшие события календарь отдаст заново
    db.execute(delete(CalendarEvent).where(CalendarEvent.user_id == user.id))
    db.execute(
        update(Calendar)
        .where(Calendar.user_id == user.id)
        .values(since=today_for(user), checked_at=None)
    )
    db.execute(delete(Segment).where(Segment.day_log_id.in_(days)))
    db.execute(delete(Highlight).where(Highlight.day_log_id.in_(days)))

    def drop(table: type[DayLog] | type[SkillAnswer] | type[Achievement]) -> int:
        return db.execute(delete(table).where(table.user_id == user.id)).rowcount

    cleared = ClearedOut(days=drop(DayLog), answers=drop(SkillAnswer), achievements=0)
    if achievements:
        mine = select(Achievement.id).where(Achievement.user_id == user.id)
        db.execute(delete(AchievementPhoto).where(AchievementPhoto.achievement_id.in_(mine)))
        cleared.achievements = drop(Achievement)
    return cleared


def today_for(user: User) -> date:
    return datetime.now(ZoneInfo(user.timezone)).date()


def period_bounds(period: Period, anchor: date) -> tuple[date, date]:
    """Границы периода включительно. Неделя — с понедельника по воскресенье."""
    if period == "day":
        return anchor, anchor
    if period == "week":
        start = anchor - timedelta(days=anchor.weekday())
        return start, start + timedelta(days=6)
    if period == "12weeks":  # эта неделя и 11 перед ней
        start = anchor - timedelta(days=anchor.weekday(), weeks=11)
        return start, start + timedelta(days=83)
    if period == "month":
        start = anchor.replace(day=1)
        next_month = (start + timedelta(days=32)).replace(day=1)
        return start, next_month - timedelta(days=1)
    return anchor.replace(month=1, day=1), anchor.replace(month=12, day=31)


def day_tracked_minutes(db: Session, day_log_id: int) -> int:
    total = db.scalar(
        select(func.coalesce(func.sum(Segment.minutes), 0)).where(Segment.day_log_id == day_log_id)
    )
    return int(total or 0)


def build_wheel(db: Session, user: User, period: Period, anchor: date) -> WheelOut:
    start, end = period_bounds(period, anchor)
    days = (end - start).days + 1
    period_minutes = days * DAY_MINUTES

    rows = db.execute(
        select(Segment.role_id, Segment.category, func.sum(Segment.minutes))
        .join(DayLog, Segment.day_log_id == DayLog.id)
        .where(DayLog.user_id == user.id, DayLog.day >= start, DayLog.day <= end)
        .group_by(Segment.role_id, Segment.category)
    ).all()
    by_role = {role_id: int(minutes) for role_id, _, minutes in rows if role_id is not None}
    by_category = {cat: int(minutes) for role_id, cat, minutes in rows if role_id is None}
    tracked = sum(by_role.values()) + sum(by_category.values())

    # Колесо — это сутки. Дни без единой записи в него не входят: про них ничего не известно,
    # и за месяц или год «Остальное» вытеснило бы все роли.
    counted_days = 1
    if period != "day":
        counted_days = (
            db.scalar(
                select(func.count(func.distinct(DayLog.day)))
                .join(Segment, Segment.day_log_id == DayLog.id)
                .where(DayLog.user_id == user.id, DayLog.day >= start, DayLog.day <= end)
            )
            or 0
        )
    wheel_minutes = counted_days * DAY_MINUTES
    rest = max(0, wheel_minutes - tracked)

    roles = db.scalars(select(Role).where(Role.user_id == user.id).order_by(Role.sort, Role.id))
    wheel_roles: list[WheelRole] = []
    inside = 0
    for role in roles:
        if role.status != RoleStatus.on:
            continue
        minutes = by_role.get(role.id, 0)
        inside += minutes
        wheel_roles.append(
            WheelRole(
                role_id=role.id,
                name=role.name,
                category=role.category,
                color=role.color,
                emoji=role.emoji,
                minutes=minutes,
                share=round(minutes / wheel_minutes, 4) if wheel_minutes else 0.0,
                share_of_tracked=round(minutes / tracked, 4) if tracked else 0.0,
                share_of_period=round(minutes / period_minutes, 4),
                sleeping=minutes == 0,
            )
        )

    no_role = [
        WheelCategory(
            category=category,
            minutes=by_category[category],
            share=round(by_category[category] / wheel_minutes, 4),
        )
        for category in RoleCategory
        if category in by_category
    ]

    return WheelOut(
        user_id=user.id,
        period=period,
        start=start,
        end=end,
        days=days,
        period_minutes=period_minutes,
        tracked_minutes=tracked,
        unaccounted_minutes=max(0, period_minutes - tracked),
        counted_days=counted_days,
        rest_minutes=rest,
        rest_share=round(rest / wheel_minutes, 4) if wheel_minutes else 0.0,
        outside_wheel_minutes=tracked - inside - sum(by_category.values()),
        roles=wheel_roles,
        no_role=no_role,
    )
