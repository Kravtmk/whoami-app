"""Гугл Календарь по закрытой ссылке iCal: скачать, разобрать, зашифровать адрес. Без базы."""

import base64
import hashlib
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import recurring_ical_events
from cryptography.fernet import Fernet, InvalidToken
from icalendar import Calendar

from .config import get_settings
from .models import RoleCategory

# Только Google и только https: сервер ходит по адресу, который прислал человек
GOOGLE_ICAL = re.compile(
    r"https://calendar\.google\.com/calendar/ical/(?P<owner>[^/?#\s]+)/"
    r"(private-[0-9A-Za-z]+|public)/(basic|full)\.ics"
)
MAX_BYTES = 20 * 1024 * 1024
TIMEOUT_S = 10


class CalendarProblem(Exception):
    """Календарь не прочитался. code — ключ текста в i18n."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Planned:
    key: str
    day: date
    title: str
    start_min: int
    end_min: int


# --- адрес ---


def _fernet() -> Fernet:
    secret = hashlib.sha256(b"calendar-url:" + get_settings().jwt_secret.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(secret))


def seal(url: str) -> str:
    """Адрес открывает весь календарь. В базе и в её копиях он лежит зашифрованным."""
    return _fernet().encrypt(url.encode()).decode()


def unseal(sealed: str) -> str:
    try:
        return _fernet().decrypt(sealed.encode()).decode()
    except InvalidToken as exc:  # сменили JWT_SECRET: адрес нужно вставить заново
        raise CalendarProblem("calendar_gone") from exc


def clean_url(raw: str) -> str:
    url = raw.strip()
    if not GOOGLE_ICAL.fullmatch(url):
        raise CalendarProblem("calendar_bad_url")
    return url


# --- скачать ---


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Перенаправление увело бы с проверенного адреса на любой другой."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


def download(url: str) -> bytes:
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(clean_url(url), timeout=TIMEOUT_S) as response:
            body = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        gone = exc.code in (400, 401, 403, 404, 410)
        raise CalendarProblem("calendar_gone" if gone else "calendar_silent") from exc
    except OSError as exc:
        raise CalendarProblem("calendar_silent") from exc
    if len(body) > MAX_BYTES:
        raise CalendarProblem("calendar_unreadable")
    return body


# --- разобрать ---


def _minute(moment: datetime, day: date) -> int:
    """Минута суток на часах; до этого дня 0, после него 1440."""
    if moment.date() != day:
        return 0 if moment.date() < day else 1440
    return moment.hour * 60 + moment.minute


def _declined(event: dict, owner: str) -> bool:
    people = event.get("ATTENDEE", [])
    return any(
        str(p).lower().removeprefix("mailto:") == owner and p.params.get("PARTSTAT") == "DECLINED"
        for p in (people if isinstance(people, list) else [people])
    )


def parse(body: bytes, tz: ZoneInfo, first: date, last: date, owner: str = "") -> list[Planned]:
    """События с часами за дни first..last включительно, по часам человека.

    События на весь день, отменённые и те, от которых человек отказался, в план не входят.
    Событие через полночь делится на дни.
    """
    try:
        calendar = Calendar.from_ical(body)
        # в повторяющейся серии у всех событий один UID, различаем их исходным временем
        series = {
            str(e.get("UID"))
            for e in calendar.walk("VEVENT")
            if "RRULE" in e or "RECURRENCE-ID" in e
        } | {str(e.get("UID")) for e in calendar.walk("VEVENT") if "RDATE" in e}
        # день запаса: границы считаются не в поясе человека
        found = recurring_ical_events.of(calendar).between(
            first - timedelta(days=1), last + timedelta(days=2)
        )
        planned = {}
        for event in found:
            start, end = event["DTSTART"].dt, event["DTEND"].dt
            if not isinstance(start, datetime) or not isinstance(end, datetime):
                continue
            if event.get("STATUS") == "CANCELLED" or _declined(event, owner):
                continue
            uid = str(event.get("UID"))
            origin = event["RECURRENCE-ID"].dt.isoformat() if uid in series else ""
            start, end = (
                x.replace(tzinfo=tz) if x.tzinfo is None else x.astimezone(tz) for x in (start, end)
            )
            title = " ".join(str(event.get("SUMMARY", "")).split())[:200]
            for n in range((end.date() - start.date()).days + 1):
                day = start.date() + timedelta(days=n)
                begin, finish = _minute(start, day), _minute(end, day)
                if begin >= finish or not first <= day <= last:
                    continue
                key = hashlib.sha256(f"{uid}|{origin}|{n}".encode()).hexdigest()
                planned[key] = Planned(key, day, title, begin, finish)
    except (ValueError, KeyError, AttributeError, TypeError) as exc:
        raise CalendarProblem("calendar_unreadable") from exc
    return sorted(planned.values(), key=lambda p: (p.day, p.start_min, p.end_min, p.key))


def owner_of(url: str) -> str:
    """Чей это адрес. У одного календаря он не меняется, даже если закрытую часть сбросили."""
    return urllib.request.unquote(GOOGLE_ICAL.fullmatch(clean_url(url))["owner"]).lower()


def name_of(body: bytes) -> str | None:
    head, event, _ = body.partition(b"BEGIN:VEVENT")
    try:
        calendar = Calendar.from_ical(head + b"END:VCALENDAR\r\n" if event else body)
        return " ".join(str(calendar.get("X-WR-CALNAME", "")).split())[:100] or None
    except (ValueError, KeyError, AttributeError, TypeError):
        return None  # без названия календарь всё равно полезен


def read_plan(url: str, tz: ZoneInfo, first: date, last: date) -> tuple[str | None, list[Planned]]:
    body = download(url)
    return name_of(body), parse(body, tz, first, last, owner_of(url))


# --- роль по названию ---


def words(text: str) -> str:
    """«Каток, с детьми!» → « каток с детьми »: так слова ищутся целиком."""
    return f" {re.sub(r'\W+', ' ', text.lower()).strip()} "


CATEGORY_WORDS = {
    RoleCategory.work: "работа work job lavoro",
    RoleCategory.growth: "развитие учеба учёба школа growth study school crescita studio scuola",
    RoleCategory.life: "семья дети близкие family kids famiglia",
    RoleCategory.body: "спорт тренировки здоровье тело sport fitness gym health palestra salute",
    RoleCategory.home: "дом быт home casa",
    RoleCategory.leisure: "досуг хобби отдых leisure hobby svago",
    RoleCategory.other: "разное другое other misc altro varie",
}


def category_of(name: str) -> RoleCategory | None:
    """«Моя работа» → work. Адрес почты (так зовут основной календарь) ни о чём не говорит."""
    mine = set() if "@" in name else set(words(name).split())
    return next((c for c, known in CATEGORY_WORDS.items() if mine & set(known.split())), None)


def topic(text: str) -> str:
    """Тема — всё до первой запятой, как в истории роли на сайте."""
    return text.split(",", 1)[0].strip()


class Guesser[T]:
    """Роль события: та, куда человек сам записал такую тему, иначе та, что названа в событии."""

    def __init__(self, notes: list[tuple[str, T]], names: list[tuple[str, T]]) -> None:
        # первым идёт самое свежее: что выбрал в последний раз, то и верно
        self.notes: dict[str, T] = {}
        for note, target in notes:
            if (key := words(topic(note))).strip():
                self.notes.setdefault(key, target)
        self.names = {words(name): target for name, target in names}

    def guess(self, title: str) -> T | None:
        whole = words(title)
        if (exact := self.notes.get(words(topic(title)))) is not None:
            return exact
        for known in (self.notes, self.names):
            inside = [k for k in known if len(k) > 4 and k in whole]
            if inside:
                return known[max(inside, key=len)]
        return None
