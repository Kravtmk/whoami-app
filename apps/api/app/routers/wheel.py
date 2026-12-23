"""Колесо жизни: распределение времени по включённым ролям за период."""

from datetime import date

from fastapi import APIRouter

from ..deps import DB, ViewedUser
from ..schemas import Period, WheelOut
from ..services import build_wheel, today_for

router = APIRouter(tags=["wheel"])


@router.get("/wheel", response_model=WheelOut)
def wheel(
    user: ViewedUser,
    db: DB,
    period: Period = "week",
    date: date | None = None,
) -> WheelOut:
    """Только факты: сколько минут ушло на каждую включённую роль. Без оценок и целей."""
    return build_wheel(db, user, period, date or today_for(user))
