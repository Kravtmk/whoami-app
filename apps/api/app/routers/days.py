"""День: факты времени по ролям (или категориям, если роли нет) и хайлайты."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from ..deps import DB, CurrentUser, ViewedUser
from ..i18n import Problem
from ..metrics import MINUTES_LOGGED, SEGMENTS_CREATED
from ..models import DayLog, Highlight, RoleStatus, Segment, User
from ..schemas import DayOut, HighlightIn, HighlightOut, SegmentIn, SegmentOut, SegmentPatch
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
        raise Problem(status.HTTP_422_UNPROCESSABLE_CONTENT, "bad_date") from exc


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


def lock_log(db: DB, user_id: int, day: date) -> DayLog:
    """День под блокировкой строки: параллельные записи в один день идут по очереди."""
    log = get_or_create_log(db, user_id, day)
    db.refresh(log, with_for_update=True)
    return log


def already_sent[T: (Segment, Highlight)](
    db: DB, table: type[T], user_id: int, client_id: UUID | None
) -> T | None:
    """Запись, которую телефон уже присылал: ответ потерялся в пути, и он повторяет запрос."""
    if client_id is None:
        return None
    return db.scalar(
        select(table)
        .join(DayLog, table.day_log_id == DayLog.id)
        .where(DayLog.user_id == user_id, table.client_id == client_id)
    )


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
                role_name=s.role.name if s.role else None,
                category=s.category,
                minutes=s.minutes,
                start_min=s.start_min,
                note=s.note,
                source=s.source,
                client_id=s.client_id,
            )
            for s in segments
        ],
        highlights=[HighlightOut.model_validate(h) for h in highlights],
    )


@router.get("", response_model=list[DayOut])
def list_days(
    since: Annotated[date, Query(description="с какого дня, включительно")],
    user: CurrentUser,
    db: DB,
) -> list[DayOut]:
    """Свои дни с записями одним ответом: копия для телефона, чтобы он работал без сервера."""
    logs = db.scalars(
        select(DayLog)
        .where(DayLog.user_id == user.id, DayLog.day >= since)
        .order_by(DayLog.day)
        .options(
            selectinload(DayLog.segments).selectinload(Segment.role),
            selectinload(DayLog.highlights),
        )
    )
    return [day_out(user.id, x.day, x) for x in logs if x.segments or x.highlights]


@router.get("/{day}", response_model=DayOut)
def get_day(day: DayParam, user: ViewedUser, db: DB) -> DayOut:
    d = parse_day(day, user)
    return day_out(user.id, d, find_log(db, user.id, d))


@router.post("/{day}/segments", response_model=DayOut, status_code=201)
def add_segment(day: DayParam, body: SegmentIn, user: CurrentUser, db: DB) -> DayOut:
    d = parse_day(day, user)
    role = own_role(db, user.id, body.role_id) if body.role_id is not None else None
    # Блокируем строку дня, чтобы два параллельных запроса не перешли 1440 минут
    log = lock_log(db, user.id, d)
    # Повтор проверяем раньше правил: запись уже принята, даже если роль с тех пор выключили
    if already_sent(db, Segment, user.id, body.client_id):
        return day_out(user.id, d, log)
    if role and role.status == RoleStatus.off:
        db.rollback()
        raise Problem(status.HTTP_409_CONFLICT, "role_is_off")
    if day_tracked_minutes(db, log.id) + body.minutes > DAY_MINUTES:
        db.rollback()
        raise Problem(status.HTTP_409_CONFLICT, "day_is_full")
    db.add(Segment(day_log_id=log.id, **body.model_dump()))
    db.commit()
    SEGMENTS_CREATED.labels(body.source.value).inc()
    category = role.category if role else body.category
    MINUTES_LOGGED.labels(category.value).inc(body.minutes)
    db.refresh(log)
    return day_out(user.id, d, log)


def own_segment(db: DB, user_id: int, day: date, segment_id: int) -> Segment:
    seg = db.get(Segment, segment_id)
    if seg is None or seg.day_log.user_id != user_id or seg.day_log.day != day:
        raise Problem(status.HTTP_404_NOT_FOUND, "segment_not_found")
    return seg


@router.patch("/{day}/segments/{segment_id}", response_model=DayOut)
def patch_segment(
    day: DayParam, segment_id: int, body: SegmentPatch, user: CurrentUser, db: DB
) -> DayOut:
    """Подписать запись потом: что именно делал. Время и роль так не меняются."""
    d = parse_day(day, user)
    seg = own_segment(db, user.id, d, segment_id)
    seg.note = body.note
    db.commit()
    return day_out(user.id, d, find_log(db, user.id, d))


@router.delete("/{day}/segments/{segment_id}", status_code=204)
def delete_segment(day: DayParam, segment_id: int, user: CurrentUser, db: DB) -> Response:
    d = parse_day(day, user)
    db.delete(own_segment(db, user.id, d, segment_id))
    db.commit()
    return Response(status_code=204)


@router.post("/{day}/highlights", response_model=HighlightOut, status_code=201)
def add_highlight(day: DayParam, body: HighlightIn, user: CurrentUser, db: DB) -> Highlight:
    d = parse_day(day, user)
    if body.role_id is not None:
        own_role(db, user.id, body.role_id)
    log = lock_log(db, user.id, d)
    if sent := already_sent(db, Highlight, user.id, body.client_id):
        return sent
    h = Highlight(day_log_id=log.id, **body.model_dump())
    db.add(h)
    db.commit()
    return h


@router.delete("/{day}/highlights/{highlight_id}", status_code=204)
def delete_highlight(day: DayParam, highlight_id: int, user: CurrentUser, db: DB) -> Response:
    d = parse_day(day, user)
    h = db.get(Highlight, highlight_id)
    if h is None or h.day_log.user_id != user.id or h.day_log.day != d:
        raise Problem(status.HTTP_404_NOT_FOUND, "highlight_not_found")
    db.delete(h)
    db.commit()
    return Response(status_code=204)
