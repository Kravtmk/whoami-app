"""Служебная ручка для «Челленджей»: записать человеку время за сделанное.

Секрет даёт право только на это: ни читать дни, ни трогать чужие записи с ним нельзя.
Повтор безопасен: запись узнаём по client_id.
"""

import hmac
import re
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..config import get_settings
from ..deps import DB
from ..i18n import Problem
from ..metrics import MINUTES_LOGGED, SEGMENTS_CREATED
from ..models import Role, RoleCategory, RoleStatus, Segment, SegmentSource, User
from ..services import DAY_MINUTES, day_tracked_minutes
from .days import already_sent, lock_log


def require_app(x_app_token: Annotated[str | None, Header()] = None) -> None:
    expected = get_settings().challenges_token
    if not expected:
        raise Problem(status.HTTP_503_SERVICE_UNAVAILABLE, "app_token_missing")
    if not hmac.compare_digest((x_app_token or "").encode(), expected.encode()):
        raise Problem(status.HTTP_401_UNAUTHORIZED, "bad_app_token")


router = APIRouter(prefix="/apps", tags=["apps"], dependencies=[Depends(require_app)])


# По названию видно, что роль подходит для любой тренировки или любых дел по дому.
# «Танцы» или «Бег» сюда не входят: отжимания в них записывать нельзя.
FITS = {
    RoleCategory.body: re.compile(
        r"\b(спорт|трениров|фитнес|зарядк|физкульт|sport|train|workout|fitness|gym|exercis"
        r"|allenament|palestra|ginnastic)",
        re.IGNORECASE,
    ),
    RoleCategory.home: re.compile(
        r"\b(дом|быт|уборк|хозяйств|home|house|chore|clean|casa|domestic|faccend|pulizi)",
        re.IGNORECASE,
    ),
}


def role_for(db: DB, user_id: int, category: RoleCategory) -> int | None:
    """Своя включённая роль человека для этого времени. Нет или их несколько — не гадаем."""
    roles = db.scalars(
        select(Role).where(
            Role.user_id == user_id, Role.category == category, Role.status == RoleStatus.on
        )
    )
    fitting = [r.id for r in roles if FITS[category].search(r.name)]
    return fitting[0] if len(fitting) == 1 else None


class AppTimeIn(BaseModel):
    user_id: int
    category: Literal[RoleCategory.home, RoleCategory.body]
    minutes: int = Field(ge=0, le=180, description="0 — убрать запись: отметку сняли")
    note: str = Field(min_length=1, max_length=100)


class AppTimeOut(BaseModel):
    minutes: int = Field(description="сколько записано: в сутках могло не хватить места")


@router.put("/time/{day}/{client_id}", response_model=AppTimeOut)
def put_time(day: date, client_id: UUID, body: AppTimeIn, db: DB) -> AppTimeOut:
    """Привести запись к нужному виду: создать, поправить минуты или убрать.

    Время идёт в подходящую роль человека, а если её нет, остаётся на категории.
    """
    if db.get(User, body.user_id) is None:
        raise Problem(status.HTTP_404_NOT_FOUND, "user_not_found")
    log = lock_log(db, body.user_id, day)
    seg = already_sent(db, Segment, body.user_id, client_id)
    before = seg.minutes if seg else 0
    free = DAY_MINUTES - day_tracked_minutes(db, log.id) + before
    minutes = min(body.minutes, free)
    if minutes == before:
        pass
    elif minutes == 0:
        db.delete(seg)
    elif seg:
        seg.minutes = minutes
    else:
        role_id = role_for(db, body.user_id, body.category)
        db.add(
            Segment(
                day_log_id=log.id,
                role_id=role_id,
                category=None if role_id else body.category,
                minutes=minutes,
                note=body.note,
                source=SegmentSource.api,
                client_id=client_id,
            )
        )
        SEGMENTS_CREATED.labels(SegmentSource.api.value).inc()
        MINUTES_LOGGED.labels(body.category.value).inc(minutes)
    db.commit()
    return AppTimeOut(minutes=minutes)
