"""Лист А4 «с высоты птичьего полёта»: колесо, 12 недель, идеал рядом с фактом, навыки.

Только свой: здесь идеал и ответы тестов, их семья не видит. Доход сюда не попадает никогда,
навыки отбирает best_skills из profile.py.
"""

from datetime import date
from typing import Literal

from fastapi import APIRouter
from sqlalchemy import func, select

from ..deps import DB, CurrentUser
from ..models import DayLog, Highlight, Role, Segment
from ..schemas import RoleOut, SheetDay, SheetOut, SheetTime
from ..services import build_wheel, period_bounds, today_for
from .profile import best_skills
from .tests import answers_of

router = APIRouter(tags=["sheet"])


def _days(db: DB, user_id: int, start: date, end: date) -> list[SheetDay]:
    mine = (DayLog.user_id == user_id, DayLog.day >= start, DayLog.day <= end)
    days: dict[date, SheetDay] = {}

    def at(day: date) -> SheetDay:
        return days.setdefault(day, SheetDay(day=day, time=[], highlights=[]))

    time = (
        select(DayLog.day, Segment.role_id, Segment.category, func.sum(Segment.minutes))
        .join(Segment, Segment.day_log_id == DayLog.id)
        .outerjoin(Role, Segment.role_id == Role.id)
        .where(*mine)
        .group_by(DayLog.day, Segment.role_id, Segment.category, Role.sort)
        .order_by(DayLog.day, Role.sort.nulls_last(), Segment.role_id, Segment.category)
    )
    for day, role_id, category, minutes in db.execute(time):
        at(day).time.append(SheetTime(role_id=role_id, category=category, minutes=int(minutes)))
    texts = (
        select(DayLog.day, Highlight.text)
        .join(Highlight, Highlight.day_log_id == DayLog.id)
        .where(*mine)
        .order_by(DayLog.day, Highlight.id)
    )
    for day, text in db.execute(texts):
        at(day).highlights.append(text)
    return [days[d] for d in sorted(days)]


@router.get("/sheet", response_model=SheetOut)
def sheet(
    me: CurrentUser,
    db: DB,
    period: Literal["month", "12weeks", "year"] = "12weeks",
    date: date | None = None,
) -> SheetOut:
    """period меняет только колесо и факт рядом с идеалом. Сетка — всегда 12 недель."""
    anchor = date or today_for(me)
    start, end = period_bounds("12weeks", anchor)
    roles = db.scalars(select(Role).where(Role.user_id == me.id).order_by(Role.sort, Role.id))
    return SheetOut(
        name=me.name,
        wheel=build_wheel(db, me, period, anchor),
        roles=[RoleOut.model_validate(r) for r in roles],
        start=start,
        end=end,
        days=_days(db, me.id, start, end),
        skills=best_skills(me, answers_of(db, me.id)),
    )
