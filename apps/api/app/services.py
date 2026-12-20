"""Бизнес-логика, которую используют несколько роутеров."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import DayLog, Role, RoleCategory, RoleStatus, Segment, User
from .schemas import Period, WheelOut, WheelRole
from .security import hash_password

DAY_MINUTES = 24 * 60

# Сон — отдельная роль; она есть у каждого с первого дня
DEFAULT_ROLES = [("Сон", RoleCategory.body)]


def create_user(
    db: Session,
    *,
    household_id: int,
    login: str,
    password: str,
    name: str,
    timezone: str,
    is_admin: bool,
) -> User:
    user = User(
        household_id=household_id,
        login=login.lower(),
        password_hash=hash_password(password),
        name=name,
        timezone=timezone,
        is_admin=is_admin,
    )
    db.add(user)
    db.flush()
    for i, (role_name, category) in enumerate(DEFAULT_ROLES):
        db.add(Role(user_id=user.id, name=role_name, category=category, sort=i))
    return user


def today_for(user: User) -> date:
    return datetime.now(ZoneInfo(user.timezone)).date()


def period_bounds(period: Period, anchor: date) -> tuple[date, date]:
    """Границы периода включительно. Неделя — с понедельника по воскресенье."""
    if period == "day":
        return anchor, anchor
    if period == "week":
        start = anchor - timedelta(days=anchor.weekday())
        return start, start + timedelta(days=6)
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
        select(Segment.role_id, func.sum(Segment.minutes))
        .join(DayLog, Segment.day_log_id == DayLog.id)
        .where(DayLog.user_id == user.id, DayLog.day >= start, DayLog.day <= end)
        .group_by(Segment.role_id)
    ).all()
    by_role = {role_id: int(minutes) for role_id, minutes in rows}
    tracked = sum(by_role.values())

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
                minutes=minutes,
                share_of_tracked=round(minutes / tracked, 4) if tracked else 0.0,
                share_of_period=round(minutes / period_minutes, 4),
                sleeping=minutes == 0,
            )
        )

    return WheelOut(
        user_id=user.id,
        period=period,
        start=start,
        end=end,
        days=days,
        period_minutes=period_minutes,
        tracked_minutes=tracked,
        unaccounted_minutes=max(0, period_minutes - tracked),
        outside_wheel_minutes=tracked - inside,
        roles=wheel_roles,
    )
