"""День: факты времени по ролям и хайлайты."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..deps import DB, CurrentUser, ViewedUser
from ..metrics import MINUTES_LOGGED, SEGMENTS_CREATED
from ..models import DayLog, Highlight, RoleStatus, Segment, User
from ..schemas import DayOut, HighlightIn, HighlightOut, SegmentIn, SegmentOut
from ..services import DAY_MINUTES, day_tracked_minutes, today_for
from .roles import own_role

router = APIRouter(prefix="/days", tags=["days"])

DayParam = Annotated[str, Path(description="YYYY-MM-DD или today (по часовому поясу человека)")]


def parse_day(raw: str, user: User) -> date:
    if raw == "today":
        return today_for(user)
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Дата в формате YYYY-MM-DD или today"
        ) from exc


def find_log(db: DB, user_id: int, day: date) -> DayLog | None:
    return db.scalar(select(DayLog).where(DayLog.user_id == user_id, DayLog.day == day))


def get_or_create_log(db: DB, user_id: int, day: date) -> DayLog:
    log = find_log(db, user_id, day)
    if log is not None:
        return log
    try:
        # SAVEPOINT: если параллельный запрос уже создал этот день, просто берём его
        with db.begin_nested():
            log = DayLog(user_id=user_id, day=day)
            db.add(log)
    except IntegrityError:
        log = find_log(db, user_id, day)
        assert log is not None
    return log


def day_out(user_id: int, day: date, log: DayLog | None) -> DayOut:
    segments = log.segments if log else []
    highlights = log.highlights if log else []
    tracked = sum(s.minutes for s in segments)
    return DayOut(
        user_id=user_id,
        day=day,
        tracked_minutes=tracked,
        unaccounted_minutes=max(0, DAY_MINUTES - tracked),
        segments=[
            SegmentOut(
                id=s.id,
                role_id=s.role_id,
                role_name=s.role.name,
                minutes=s.minutes,
                note=s.note,
                source=s.source,
            )
            for s in segments
        ],
        highlights=[HighlightOut.model_validate(h) for h in highlights],
    )


@router.get("/{day}", response_model=DayOut)
def get_day(day: DayParam, user: ViewedUser, db: DB) -> DayOut:
    d = parse_day(day, user)
    return day_out(user.id, d, find_log(db, user.id, d))


@router.post("/{day}/segments", response_model=DayOut, status_code=201)
def add_segment(day: DayParam, body: SegmentIn, user: CurrentUser, db: DB) -> DayOut:
    d = parse_day(day, user)
    role = own_role(db, user.id, body.role_id)
    if role.status == RoleStatus.off:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Роль выключена: включи её, чтобы вносить время"
        )
    # Блокируем строку дня, чтобы два параллельных запроса не перешли 1440 минут
    log = get_or_create_log(db, user.id, d)
    db.refresh(log, with_for_update=True)
    if day_tracked_minutes(db, log.id) + body.minutes > DAY_MINUTES:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "В сутках только 1440 минут")
    db.add(Segment(day_log_id=log.id, **body.model_dump()))
    db.commit()
    SEGMENTS_CREATED.labels(body.source.value).inc()
    MINUTES_LOGGED.labels(role.category.value).inc(body.minutes)
    db.refresh(log)
    return day_out(user.id, d, log)


@router.delete("/{day}/segments/{segment_id}", status_code=204)
def delete_segment(day: DayParam, segment_id: int, user: CurrentUser, db: DB) -> Response:
    d = parse_day(day, user)
    seg = db.get(Segment, segment_id)
    if seg is None or seg.day_log.user_id != user.id or seg.day_log.day != d:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отрезок не найден")
    db.delete(seg)
    db.commit()
    return Response(status_code=204)


@router.post("/{day}/highlights", response_model=HighlightOut, status_code=201)
def add_highlight(day: DayParam, body: HighlightIn, user: CurrentUser, db: DB) -> Highlight:
    d = parse_day(day, user)
    if body.role_id is not None:
        own_role(db, user.id, body.role_id)
    log = get_or_create_log(db, user.id, d)
    h = Highlight(day_log_id=log.id, **body.model_dump())
    db.add(h)
    db.commit()
    return h


@router.delete("/{day}/highlights/{highlight_id}", status_code=204)
def delete_highlight(day: DayParam, highlight_id: int, user: CurrentUser, db: DB) -> Response:
    d = parse_day(day, user)
    h = db.get(Highlight, highlight_id)
    if h is None or h.day_log.user_id != user.id or h.day_log.day != d:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Хайлайт не найден")
    db.delete(h)
    db.commit()
    return Response(status_code=204)
