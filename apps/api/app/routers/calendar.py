"""План дня из Гугл Календаря. Видит его только сам человек, время даёт только его ответ."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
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
from ..schemas import (
    AnswerEventIn,
    AnswerEventOut,
    CalendarHintIn,
    CalendarIn,
    CalendarOut,
    OneCalendar,
    PlanEvent,
    PlanTopic,
)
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
MAX_CALENDARS = 10

Target = tuple[int | None, RoleCategory | None]


def _calendars(db: DB, user_id: int) -> list[Calendar]:
    return list(
        db.scalars(select(Calendar).where(Calendar.user_id == user_id).order_by(Calendar.id))
    )


def _active_roles(db: DB, user: User) -> list[Role]:
    return list(
        db.scalars(select(Role).where(Role.user_id == user.id, Role.status != RoleStatus.off))
    )


def _guesser(db: DB, user: User) -> Callable[[CalendarEvent], Target | None]:
    """Сначала по названию события, а если оно ничего не говорит, то по календарю."""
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
    roles = _active_roles(db, user)
    by_title: Guesser[Target] = Guesser(
        [(note, (role_id, category)) for note, role_id, category in notes],
        [(r.name, (r.id, None)) for r in roles],
    )
    active = {r.id for r in roles}
    by_calendar = {
        c.id: (c.role_id, c.category)
        for c in _calendars(db, user.id)
        if c.category or c.role_id in active
    }
    return lambda e: by_title.guess(e.title) or by_calendar.get(e.calendar_id)


def _first_hint(db: DB, user: User, name: str | None) -> Target:
    """«Работа» → категория work, а если в ней одна роль, то сразу эта роль."""
    if not name:
        return None, None
    roles = _active_roles(db, user)
    category = gcal.category_of(name)
    same = [r for r in roles if gcal.words(r.name) == gcal.words(name)]
    fits = same or [r for r in roles if r.category == category]
    return (fits[0].id, None) if len(fits) == 1 else (None, category)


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


def _utc(moment: datetime | None) -> datetime | None:
    """SQLite в тестах отдаёт время без пояса."""
    return moment.replace(tzinfo=UTC) if moment and moment.tzinfo is None else moment


def _is_stale(calendar: Calendar) -> bool:
    checked = _utc(calendar.checked_at)
    return checked is None or datetime.now(UTC) - checked > FRESH


def _out(db: DB, user: User) -> CalendarOut:
    calendars = _calendars(db, user.id)
    if not calendars:
        return CalendarOut(connected=False)
    rows = db.execute(
        select(CalendarEvent, Segment)
        .outerjoin(Segment, CalendarEvent.segment_id == Segment.id)
        .where(CalendarEvent.user_id == user.id, CalendarEvent.day >= today_for(user) - SHOWN)
        .order_by(CalendarEvent.day, CalendarEvent.start_min, CalendarEvent.id)
    ).all()
    guess = _guesser(db, user)
    topics: dict[str, PlanTopic] = {}
    for event, segment in reversed(rows):
        if segment and (word := gcal.topic(event.title)):
            topics.setdefault(
                word.lower(),
                PlanTopic(word=word, role_id=segment.role_id, category=segment.category),
            )
    ones = [
        OneCalendar(
            id=c.id,
            name=c.name,
            role_id=c.role_id,
            category=c.category,
            fetched_at=_utc(c.fetched_at),
            problem=MESSAGES[user.language][c.problem] if c.problem else None,
        )
        for c in calendars
    ]
    return CalendarOut(
        connected=True,
        stale=any(_is_stale(c) for c in calendars),
        calendars=ones,
        fetched_at=min((c.fetched_at for c in ones if c.fetched_at), default=None),
        problem=next((c.problem for c in ones if c.problem), None),
        events=[_event_out(e, s, guess(e)) for e, s in rows],
        topics=list(topics.values())[:20],
    )


def _window(user: User, since: date) -> tuple[date, date]:
    today = today_for(user)
    return max(since, today - BACK), today + AHEAD


def _lock(db: DB, user_id: int) -> None:
    """Календари человека меняет один запрос за раз: два сразу вставили бы событие дважды."""
    db.execute(select(User.id).where(User.id == user_id).with_for_update(key_share=True))


def _save_plan(db: DB, user_id: int, read: dict[int, tuple[date, list[Planned]]]) -> None:
    """Привести план к тому, что в прочитанных календарях: {календарь: (с какого дня, события)}.

    Событие с ответом не меняется: план был таким. Календари, которых нет в read, не трогаем.
    """
    # одно событие бывает сразу в двух календарях (позвал сам себя), в плане оно одно
    plan: dict[str, tuple[int, Planned]] = {}
    for calendar_id, (_, events) in read.items():
        for p in events:
            plan.setdefault(p.key, (calendar_id, p))
    known = {
        e.key: e for e in db.scalars(select(CalendarEvent).where(CalendarEvent.user_id == user_id))
    }
    # ответ мог прийти, пока мы ждали Google, поэтому условие проверяет сама база
    waiting = (CalendarEvent.segment_id.is_(None), CalendarEvent.skipped.is_(False))
    for calendar_id, p in plan.values():
        values = {
            "calendar_id": calendar_id,
            "day": p.day,
            "title": p.title,
            "start_min": p.start_min,
            "end_min": p.end_min,
        }
        old = known.get(p.key)
        if old is None:
            db.add(CalendarEvent(user_id=user_id, key=p.key, **values))
        elif any(getattr(old, k) != v for k, v in values.items()):
            db.execute(
                update(CalendarEvent).where(CalendarEvent.id == old.id, *waiting).values(values)
            )
    gone = [
        e.id
        for e in known.values()
        if e.key not in plan and e.calendar_id in read and e.day >= read[e.calendar_id][0]
    ]
    db.execute(delete(CalendarEvent).where(CalendarEvent.id.in_(gone), *waiting))


@router.get("", response_model=CalendarOut)
def get_calendar(user: CurrentUser, db: DB) -> CalendarOut:
    return _out(db, user)


def _is_from(calendar: Calendar, owner: str) -> bool:
    try:
        return gcal.owner_of(gcal.unseal(calendar.secret_url)) == owner
    except CalendarProblem:  # сменили JWT_SECRET, адрес уже не узнать
        return False


@router.put("", response_model=CalendarOut)
def connect(body: CalendarIn, user: CurrentUser, db: DB) -> CalendarOut:
    """Подключить ещё один календарь или сменить ссылку того же.

    Сохраняем, только если календарь по ней прочитался.
    """
    first, last = _window(user, today_for(user))
    db.commit()  # не держим соединение с базой, пока отвечает Google
    try:
        url = gcal.clean_url(body.url)
        name, plan = gcal.read_plan(url, ZoneInfo(user.timezone), first, last)
    except CalendarProblem as exc:
        raise Problem(status.HTTP_422_UNPROCESSABLE_CONTENT, exc.code) from exc
    _lock(db, user.id)
    mine = _calendars(db, user.id)
    calendar = next((c for c in mine if _is_from(c, gcal.owner_of(url))), None)
    if calendar is None:
        if len(mine) >= MAX_CALENDARS:
            db.rollback()
            raise Problem(status.HTTP_409_CONFLICT, "calendar_too_many")
        role_id, category = _first_hint(db, user, name)
        calendar = Calendar(user_id=user.id, since=first, role_id=role_id, category=category)
        db.add(calendar)
    calendar.secret_url, calendar.name, calendar.problem = gcal.seal(url), name, None
    calendar.checked_at = calendar.fetched_at = datetime.now(UTC)
    db.flush()
    _save_plan(db, user.id, {calendar.id: (first, plan)})
    db.commit()
    return _out(db, user)


def _own_calendar(db: DB, user: User, calendar_id: int) -> Calendar:
    calendar = db.get(Calendar, calendar_id)
    if calendar is None or calendar.user_id != user.id:
        raise Problem(status.HTTP_404_NOT_FOUND, "calendar_not_found")
    return calendar


@router.patch("/{calendar_id}", response_model=CalendarOut)
def set_hint(calendar_id: int, body: CalendarHintIn, user: CurrentUser, db: DB) -> CalendarOut:
    """Куда относить события этого календаря, если по названию непонятно."""
    calendar = _own_calendar(db, user, calendar_id)
    if body.role_id is not None:
        own_role(db, user.id, body.role_id)
    calendar.role_id, calendar.category = body.role_id, body.category
    db.commit()
    return _out(db, user)


def _unanswered(user: User) -> tuple:
    return (
        CalendarEvent.user_id == user.id,
        CalendarEvent.segment_id.is_(None),
        CalendarEvent.skipped.is_(False),
    )


@router.delete("/{calendar_id}", status_code=204)
def disconnect_one(calendar_id: int, user: CurrentUser, db: DB) -> Response:
    """Забыть ссылку и план без ответа. Внесённое время и то, что уже отмечено, остаётся."""
    calendar = _own_calendar(db, user, calendar_id)
    db.execute(
        delete(CalendarEvent).where(CalendarEvent.calendar_id == calendar_id, *_unanswered(user))
    )
    db.delete(calendar)
    db.commit()
    return Response(status_code=204)


@router.delete("", status_code=204)
def disconnect(user: CurrentUser, db: DB) -> Response:
    """Отключить все календари сразу."""
    db.execute(delete(CalendarEvent).where(*_unanswered(user)))
    db.execute(delete(Calendar).where(Calendar.user_id == user.id))
    db.commit()
    return Response(status_code=204)


@router.post("/refresh", response_model=CalendarOut)
def refresh(user: CurrentUser, db: DB, force: bool = Query(default=False)) -> CalendarOut:
    """Перечитать календари. Если Google молчит, остаётся прежний план, а причина — в problem."""
    before = _out(db, user)
    if not before.connected or not (before.stale or force):
        return before
    tz = ZoneInfo(user.timezone)
    asked = {
        c.id: (c.secret_url, *_window(user, c.since))
        for c in _calendars(db, user.id)
        if force or _is_stale(c)
    }
    db.commit()  # не держим соединение с базой, пока отвечает Google

    def read(one: tuple[str, date, date]) -> tuple[str | None, list[Planned]] | str:
        sealed, first, last = one
        try:
            return gcal.read_plan(gcal.unseal(sealed), tz, first, last)
        except CalendarProblem as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=MAX_CALENDARS) as pool:
        answers = dict(zip(asked, pool.map(read, asked.values()), strict=True))
    _lock(db, user.id)
    plans = {}
    for calendar in _calendars(db, user.id):
        # отключили, сменили или подключили, пока ждали
        if calendar.id not in asked or calendar.secret_url != asked[calendar.id][0]:
            continue
        got = answers[calendar.id]
        calendar.checked_at = datetime.now(UTC)
        calendar.problem = got if isinstance(got, str) else None
        if not isinstance(got, str):
            calendar.fetched_at = calendar.checked_at
            calendar.name, plan = got
            plans[calendar.id] = (asked[calendar.id][1], plan)
    _save_plan(db, user.id, plans)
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
    guess = None if segment else _guesser(db, user)(event)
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
