"""План дня из Гугл Календаря. Видит его только сам человек, время даёт только его ответ."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import delete, select, update

from .. import gcal
from ..deps import DB, CurrentUser
from ..gcal import CalendarProblem, Guesser, Planned
from ..i18n import MESSAGES, Problem
from ..metrics import MINUTES_LOGGED, SEGMENTS_CREATED
from ..models import (
    Calendar,
    CalendarEvent,
    DayLog,
    Role,
    RoleCategory,
    RoleStatus,
    Segment,
    SegmentSource,
    User,
)
from ..schemas import AnswerEventIn, AnswerEventOut, CalendarIn, CalendarOut, PlanEvent, PlanTopic
from ..services import DAY_MINUTES, day_tracked_minutes, today_for
from .days import day_out, lock_log
from .roles import own_role

router = APIRouter(prefix="/calendar", tags=["calendar"])

# чаще Google не спрашиваем
FRESH = timedelta(minutes=5)
# сколько дней вокруг сегодня перечитываем; что раньше, остаётся каким было
BACK, AHEAD = timedelta(days=14), timedelta(days=28)
# за сколько дней отдаём план: хватает на «Неделю» за последние 12 недель
SHOWN = timedelta(weeks=12)

Target = tuple[int | None, RoleCategory | None]


def _guesser(db: DB, user: User) -> Guesser[Target]:
    notes = db.execute(
        select(Segment.note, Segment.role_id, Segment.category)
        .join(DayLog, Segment.day_log_id == DayLog.id)
        .outerjoin(Role, Segment.role_id == Role.id)
        .where(
            DayLog.user_id == user.id,
            Segment.note.is_not(None),
            Role.id.is_(None) | (Role.status != RoleStatus.off),
        )
        .order_by(Segment.id.desc())
        .limit(1000)
    )
    roles = db.scalars(select(Role).where(Role.user_id == user.id, Role.status != RoleStatus.off))
    return Guesser(
        [(note, (role_id, category)) for note, role_id, category in notes],
        [(r.name, (r.id, None)) for r in roles],
    )


def _event_out(event: CalendarEvent, segment: Segment | None, guess: Target | None) -> PlanEvent:
    role_id, category = (segment.role_id, segment.category) if segment else guess or (None, None)
    return PlanEvent(
        id=event.id,
        day=event.day,
        title=event.title,
        start_min=event.start_min,
        end_min=event.end_min,
        role_id=role_id,
        category=category,
        skipped=event.skipped,
        segment_id=segment.id if segment else None,
    )


def _out(db: DB, user: User) -> CalendarOut:
    calendar = db.get(Calendar, user.id)
    if calendar is None:
        return CalendarOut(connected=False)
    rows = db.execute(
        select(CalendarEvent, Segment)
        .outerjoin(Segment, CalendarEvent.segment_id == Segment.id)
        .where(CalendarEvent.user_id == user.id, CalendarEvent.day >= today_for(user) - SHOWN)
        .order_by(CalendarEvent.day, CalendarEvent.start_min, CalendarEvent.id)
    ).all()
    guesser = _guesser(db, user)
    topics: dict[str, PlanTopic] = {}
    for event, segment in reversed(rows):
        if segment and (word := gcal.topic(event.title)):
            topics.setdefault(
                word.lower(),
                PlanTopic(word=word, role_id=segment.role_id, category=segment.category),
            )
    checked = calendar.checked_at
    if checked and checked.tzinfo is None:  # SQLite в тестах отдаёт время без пояса
        checked = checked.replace(tzinfo=UTC)
    return CalendarOut(
        connected=True,
        stale=checked is None or datetime.now(UTC) - checked > FRESH,
        fetched_at=calendar.fetched_at,
        problem=MESSAGES[user.language][calendar.problem] if calendar.problem else None,
        events=[_event_out(e, s, guesser.guess(e.title)) for e, s in rows],
        topics=list(topics.values())[:20],
    )


def _window(user: User, since: date) -> tuple[date, date]:
    today = today_for(user)
    return max(since, today - BACK), today + AHEAD


def _save_plan(db: DB, user_id: int, first: date, plan: list[Planned]) -> None:
    """Привести план к тому, что в календаре. Событие с ответом не меняется: план был таким."""
    known = {
        e.key: e for e in db.scalars(select(CalendarEvent).where(CalendarEvent.user_id == user_id))
    }
    # ответ мог прийти, пока мы ждали Google, поэтому условие проверяет сама база
    waiting = (CalendarEvent.segment_id.is_(None), CalendarEvent.skipped.is_(False))
    for p in plan:
        values = {"day": p.day, "title": p.title, "start_min": p.start_min, "end_min": p.end_min}
        old = known.get(p.key)
        if old is None:
            db.add(CalendarEvent(user_id=user_id, key=p.key, **values))
        elif any(getattr(old, k) != v for k, v in values.items()):
            db.execute(
                update(CalendarEvent).where(CalendarEvent.id == old.id, *waiting).values(values)
            )
    now = {p.key for p in plan}
    gone = [e.id for e in known.values() if e.key not in now and e.day >= first]
    db.execute(delete(CalendarEvent).where(CalendarEvent.id.in_(gone), *waiting))


@router.get("", response_model=CalendarOut)
def get_calendar(user: CurrentUser, db: DB) -> CalendarOut:
    return _out(db, user)


@router.put("", response_model=CalendarOut)
def connect(body: CalendarIn, user: CurrentUser, db: DB) -> CalendarOut:
    """Подключить или сменить ссылку. Сохраняем, только если календарь по ней прочитался."""
    since = today_for(user)
    first, last = _window(user, since)
    db.commit()  # не держим соединение с базой, пока отвечает Google
    try:
        url = gcal.clean_url(body.url)
        plan = gcal.read_plan(url, ZoneInfo(user.timezone), first, last)
    except CalendarProblem as exc:
        raise Problem(status.HTTP_422_UNPROCESSABLE_CONTENT, exc.code) from exc
    now = datetime.now(UTC)
    fields = {"secret_url": gcal.seal(url), "checked_at": now, "fetched_at": now, "problem": None}
    calendar = db.get(Calendar, user.id, with_for_update=True)
    if calendar is None:
        db.add(Calendar(user_id=user.id, since=since, **fields))
        db.flush()
    else:
        for name, value in fields.items():
            setattr(calendar, name, value)
    _save_plan(db, user.id, first, plan)
    db.commit()
    return _out(db, user)


@router.delete("", status_code=204)
def disconnect(user: CurrentUser, db: DB) -> Response:
    """Забыть ссылку и план без ответа. Внесённое время и то, что уже отмечено, остаётся."""
    db.execute(
        delete(CalendarEvent).where(
            CalendarEvent.user_id == user.id,
            CalendarEvent.segment_id.is_(None),
            CalendarEvent.skipped.is_(False),
        )
    )
    db.execute(delete(Calendar).where(Calendar.user_id == user.id))
    db.commit()
    return Response(status_code=204)


@router.post("/refresh", response_model=CalendarOut)
def refresh(user: CurrentUser, db: DB, force: bool = Query(default=False)) -> CalendarOut:
    """Перечитать календарь. Если Google молчит, остаётся прежний план, а причина — в problem."""
    before = _out(db, user)
    if not before.connected or not (before.stale or force):
        return before
    calendar = db.get(Calendar, user.id)
    sealed, (first, last) = calendar.secret_url, _window(user, calendar.since)
    db.commit()  # не держим соединение с базой, пока отвечает Google
    plan, problem = None, None
    try:
        plan = gcal.read_plan(gcal.unseal(sealed), ZoneInfo(user.timezone), first, last)
    except CalendarProblem as exc:
        problem = exc.code
    # под блокировкой: два обновления сразу не вставят одно событие дважды
    calendar = db.get(Calendar, user.id, with_for_update=True, populate_existing=True)
    if calendar is None or calendar.secret_url != sealed:  # отключили или сменили, пока ждали
        db.rollback()
        return _out(db, user)
    calendar.checked_at = datetime.now(UTC)
    calendar.problem = problem
    if plan is not None:
        calendar.fetched_at = calendar.checked_at
        _save_plan(db, user.id, first, plan)
    db.commit()
    return _out(db, user)


def _own_event(db: DB, user: User, event_id: int) -> CalendarEvent:
    event = db.get(CalendarEvent, event_id)
    if event is None or event.user_id != user.id:
        raise Problem(status.HTTP_404_NOT_FOUND, "event_not_found")
    return event


def _answered(db: DB, user: User, event: CalendarEvent, log: DayLog) -> AnswerEventOut:
    db.refresh(log)
    segment = db.get(Segment, event.segment_id) if event.segment_id else None
    guess = None if segment else _guesser(db, user).guess(event.title)
    return AnswerEventOut(
        event=_event_out(event, segment, guess), day=day_out(user.id, event.day, log)
    )


@router.put("/events/{event_id}/answer", response_model=AnswerEventOut)
def answer(event_id: int, body: AnswerEventIn, user: CurrentUser, db: DB) -> AnswerEventOut:
    """Как прошло: «не было» убирает отрезок события, «было» создаёт его или поправляет.

    Повтор безопасен: у события один отрезок.
    """
    event = _own_event(db, user, event_id)
    role = own_role(db, user.id, body.role_id) if body.role_id is not None else None
    log = lock_log(db, user.id, event.day)
    db.refresh(event, with_for_update=True)
    segment = db.get(Segment, event.segment_id) if event.segment_id else None
    if body.skipped:
        event.segment_id = None
        db.flush()
        if segment:
            db.delete(segment)
        event.skipped = True
        db.commit()
        return _answered(db, user, event, log)
    if role and role.status == RoleStatus.off and not (segment and segment.role_id == role.id):
        db.rollback()
        raise Problem(status.HTTP_409_CONFLICT, "role_is_off")
    others = day_tracked_minutes(db, log.id) - (segment.minutes if segment else 0)
    if others + body.minutes > DAY_MINUTES:
        db.rollback()
        raise Problem(status.HTTP_409_CONFLICT, "day_is_full")
    if segment is None:
        segment = Segment(
            day_log_id=log.id,
            note=event.title or None,
            source=SegmentSource.web,
            client_id=body.client_id,
        )
        db.add(segment)
        SEGMENTS_CREATED.labels(SegmentSource.web.value).inc()
        category = role.category if role else body.category
        MINUTES_LOGGED.labels(category.value).inc(body.minutes)
    segment.role_id, segment.category = body.role_id, body.category
    # одним UPDATE: начало и длина проверяются вместе
    segment.start_min, segment.minutes = body.start_min, body.minutes
    db.flush()
    event.segment_id, event.skipped = segment.id, False
    db.commit()
    return _answered(db, user, event, log)


@router.delete("/events/{event_id}/answer", response_model=AnswerEventOut)
def take_back(event_id: int, user: CurrentUser, db: DB) -> AnswerEventOut:
    """Забрать ответ: событие снова ждёт, его отрезок удаляется."""
    event = _own_event(db, user, event_id)
    log = lock_log(db, user.id, event.day)
    segment = db.get(Segment, event.segment_id) if event.segment_id else None
    event.segment_id, event.skipped = None, False
    db.flush()
    if segment:
        db.delete(segment)
    db.commit()
    return _answered(db, user, event, log)
