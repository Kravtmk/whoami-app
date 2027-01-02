"""План из Гугл Календаря: чтение iCal, догадка о роли, ответы «было» и «не было»."""

import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app import gcal
from app.gcal import CalendarProblem, Guesser

from .conftest import register
from .test_days import make_role

URL = "https://calendar.google.com/calendar/ical/papa%40gmail.com/private-0abc12/basic.ics"
BERLIN = ZoneInfo("Europe/Berlin")
SAT = date(2027, 1, 2)


def ics(*events: str) -> bytes:
    body = "".join(f"BEGIN:VEVENT\n{e.strip()}\nEND:VEVENT\n" for e in events)
    return f"BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//Google Inc//EN\n{body}END:VCALENDAR\n".encode()


def event(uid: str, start: str, end: str, title: str, *extra: str) -> str:
    return "\n".join([f"UID:{uid}", f"DTSTART{start}", f"DTEND{end}", f"SUMMARY:{title}", *extra])


def local(uid, day: date, start: str, end: str, title: str, *extra: str) -> str:
    tz = ";TZID=Europe/Berlin:"
    return event(uid, f"{tz}{day:%Y%m%d}T{start}00", f"{tz}{day:%Y%m%d}T{end}00", title, *extra)


def plan(*events: str, first=SAT, last=SAT, owner=""):
    return [
        (p.day.day, p.start_min, p.end_min, p.title)
        for p in gcal.parse(ics(*events), BERLIN, first, last, owner)
    ]


# --- iCal ---


def test_time_is_by_the_persons_clock():
    assert plan(
        event("a", ":20270102T100000Z", ":20270102T113000Z", "Тренировка\\, грудь"),
        event("b", ";TZID=America/New_York:20270102T030000", ":20270102T090000Z", "Созвон"),
    ) == [(2, 540, 600, "Созвон"), (2, 660, 750, "Тренировка, грудь")]


def test_what_is_not_a_plan_for_hours():
    assert (
        plan(
            event("a", ";VALUE=DATE:20270102", ";VALUE=DATE:20270103", "День рождения"),
            local("b", SAT, "1000", "1100", "Отменили", "STATUS:CANCELLED"),
            local("c", SAT, "1000", "1000", "Ноль минут"),
            local(
                "d",
                SAT,
                "1000",
                "1100",
                "Отказался",
                "ATTENDEE;PARTSTAT=DECLINED:mailto:papa@gmail.com",
                "ATTENDEE;PARTSTAT=ACCEPTED:mailto:x@gmail.com",
            ),
            owner="papa@gmail.com",
        )
        == []
    )


def test_night_event_is_split_by_days():
    night = event("a", ":20270102T220000Z", ":20270103T003000Z", "Ночь")
    assert plan(night, last=SAT + timedelta(1)) == [(2, 1380, 1440, "Ночь"), (3, 0, 90, "Ночь")]


SERIES = local(
    "s",
    date(2026, 12, 1),
    "1800",
    "1930",
    "Terraform",
    "RRULE:FREQ=WEEKLY;BYDAY=TU,SA",
    "EXDATE;TZID=Europe/Berlin:20270105T180000",
)


def test_series_with_a_moved_and_a_removed_day():
    moved = local(
        "s", SAT, "2000", "2100", "Terraform", "RECURRENCE-ID;TZID=Europe/Berlin:20270102T180000"
    )
    assert plan(SERIES, moved, last=date(2027, 1, 9)) == [
        (2, 1200, 1260, "Terraform"),
        (9, 1080, 1170, "Terraform"),
    ]


def test_key_survives_a_move():
    def keys(*events):
        return [p.key for p in gcal.parse(ics(*events), BERLIN, SAT, SAT + timedelta(7))]

    assert keys(local("a", SAT, "1000", "1100", "x")) == keys(
        local("a", SAT + timedelta(1), "1200", "1300", "y")
    )
    moved = local("s", SAT, "2000", "2100", "x", "RECURRENCE-ID;TZID=Europe/Berlin:20270102T180000")
    assert set(keys(SERIES, moved)) == set(keys(SERIES))
    assert len(set(keys(SERIES))) == 2


def test_not_a_calendar():
    for body in (b"<html>", b""):
        with pytest.raises(CalendarProblem):
            gcal.parse(body, BERLIN, SAT, SAT)


# --- адрес ---


@pytest.mark.parametrize(
    "url",
    [
        "http://calendar.google.com/calendar/ical/a/private-1/basic.ics",
        "https://calendar.google.com.evil.org/calendar/ical/a/private-1/basic.ics",
        "https://calendar.google.com@evil.org/calendar/ical/a/private-1/basic.ics",
        "https://127.0.0.1/calendar/ical/a/private-1/basic.ics",
        "https://calendar.google.com/calendar/u/0/r",
        URL + "?x=1",
        "file:///etc/passwd",
    ],
)
def test_only_google_calendar_address(client, papa, url):
    r = client.put("/calendar", headers=papa, json={"url": url})
    assert r.status_code == 422
    assert "закрытый адрес" in r.json()["detail"]


def test_download_does_not_follow_redirects(monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            code = int(self.path.strip("/"))
            self.send_response(code)
            self.send_header("Location", "/200")
            self.end_headers()
            self.wfile.write(b"ok" if code == 200 else b"")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(gcal, "clean_url", lambda u: u)
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    base = f"http://127.0.0.1:{server.server_port}"
    assert gcal.download(f"{base}/200") == b"ok"
    for code, problem in (
        (302, "calendar_silent"),
        (404, "calendar_gone"),
        (500, "calendar_silent"),
    ):
        with pytest.raises(CalendarProblem) as e:
            gcal.download(f"{base}/{code}")
        assert e.value.code == problem
    server.shutdown()
    server.server_close()
    with pytest.raises(CalendarProblem):
        gcal.download(f"{base}/200")


# --- роль ---


def test_guess():
    g = Guesser(
        [("Тренировка, ноги", "спорт"), ("Каток", "папа"), ("Тренировка, грудь", "старое")],
        [("DevOps", "devops")],
    )
    assert g.guess("тренировка, спина") == "спорт"
    assert g.guess("Каток с детьми") == "папа"
    assert g.guess("Учу DevOps: Terraform") == "devops"
    assert g.guess("Катокомбы") is None
    assert g.guess("") is None


# --- ответы ---


@pytest.fixture
def feed(monkeypatch):
    """То, что сейчас «в Google». Можно менять между запросами."""
    box = {"body": ics(), "problem": None}

    def download(url):
        if url in box:
            return box[url]
        assert url == URL
        if box["problem"]:
            raise CalendarProblem(box["problem"])
        return box["body"]

    monkeypatch.setattr(gcal, "download", download)
    return box


def today(client, who) -> date:
    return date.fromisoformat(client.get("/days/today", headers=who).json()["day"])


def connect(client, who, feed, *events):
    feed["body"] = ics(*events)
    r = client.put("/calendar", headers=who, json={"url": f" {URL}\n"})
    assert r.status_code == 200, r.text
    return r.json()


def refresh(client, who):
    return client.post("/calendar/refresh?force=true", headers=who).json()


def answer(client, who, event_id, **body):
    return client.put(f"/calendar/events/{event_id}/answer", headers=who, json=body)


def test_event_becomes_time_only_after_the_answer(client, papa, feed):
    role = make_role(client, papa, "Спорт", "body")
    day = today(client, papa)
    cal = connect(client, papa, feed, local("a", day, "1100", "1200", "Тренировка\\, грудь"))
    assert (cal["connected"], cal["stale"], cal["problem"]) == (True, False, None)
    [e] = cal["events"]
    assert (e["start_min"], e["end_min"], e["role_id"], e["segment_id"]) == (660, 720, None, None)
    assert client.get(f"/days/{day}", headers=papa).json()["segments"] == []

    sent = {"start_min": 675, "minutes": 60, "role_id": role, "client_id": str(uuid4())}
    r = answer(client, papa, e["id"], **sent)
    assert r.status_code == 200, r.text
    [s] = r.json()["day"]["segments"]
    assert (s["start_min"], s["minutes"], s["role_id"]) == (675, 60, role)
    assert (s["note"], s["client_id"]) == ("Тренировка, грудь", sent["client_id"])
    assert r.json()["event"]["segment_id"] == s["id"]
    # повтор запроса ничего не добавляет, новое время поправляет ту же запись
    assert answer(client, papa, e["id"], **sent).json() == r.json()
    fixed = answer(client, papa, e["id"], start_min=660, minutes=30, role_id=role).json()
    assert [(x["id"], x["minutes"]) for x in fixed["day"]["segments"]] == [(s["id"], 30)]

    cal = client.get("/calendar", headers=papa).json()
    assert cal["topics"] == [{"word": "Тренировка", "role_id": role, "category": None}]


def test_skip_and_take_back(client, papa, feed):
    day = today(client, papa)
    [e] = connect(client, papa, feed, local("a", day, "1100", "1200", "Гости"))["events"]
    answer(client, papa, e["id"], start_min=660, minutes=60, category="life")
    r = answer(client, papa, e["id"], skipped=True).json()
    assert r["event"]["skipped"] and r["event"]["segment_id"] is None
    assert r["day"]["segments"] == []
    r = client.delete(f"/calendar/events/{e['id']}/answer", headers=papa).json()
    assert not r["event"]["skipped"]


def test_deleted_entry_waits_for_an_answer_again(client, papa, feed):
    day = today(client, papa)
    [e] = connect(client, papa, feed, local("a", day, "1100", "1200", "Гости"))["events"]
    seg = answer(client, papa, e["id"], start_min=660, minutes=60, category="life").json()["event"]
    client.delete(f"/days/{day}/segments/{seg['segment_id']}", headers=papa)
    [e] = client.get("/calendar", headers=papa).json()["events"]
    assert (e["segment_id"], e["skipped"]) == (None, False)


def test_bad_answers(client, papa, feed):
    day = today(client, papa)
    role = make_role(client, papa, "Спорт", "body")
    [e] = connect(client, papa, feed, local("a", day, "1100", "1200", "x"))["events"]
    time = {"start_min": 660, "minutes": 60}
    assert answer(client, papa, e["id"], **time).status_code == 422
    assert (
        answer(client, papa, e["id"], start_min=1400, minutes=60, role_id=role).status_code == 422
    )
    assert answer(client, papa, e["id"], role_id=role).status_code == 422
    other = register(client, login="chuzhoy", household="Другие")
    assert answer(client, other, e["id"], skipped=True).status_code == 404
    assert client.get("/calendar", headers=other).json()["connected"] is False
    client.patch(f"/roles/{role}", headers=papa, json={"status": "off"})
    assert answer(client, papa, e["id"], **time, role_id=role).status_code == 409
    client.post(f"/days/{day}/segments", headers=papa, json={"category": "home", "minutes": 1400})
    assert answer(client, papa, e["id"], **time, category="body").status_code == 409


def test_refresh_follows_google_but_keeps_answers(client, papa, feed):
    day = today(client, papa)
    a, b, c = (local(u, day, "1000", "1100", u) for u in "abc")
    ids = {e["title"]: e["id"] for e in connect(client, papa, feed, a, b, c)["events"]}
    answer(client, papa, ids["a"], start_min=600, minutes=60, category="home")
    answer(client, papa, ids["b"], skipped=True)
    # a и b убрали из календаря, c перенесли, d добавили
    feed["body"] = ics(
        local("c", day + timedelta(1), "1200", "1300", "c2"), local("d", day, "0900", "0930", "d")
    )
    events = {e["title"]: e for e in refresh(client, papa)["events"]}
    assert set(events) == {"a", "b", "c2", "d"}
    assert events["c2"]["id"] == ids["c"]
    assert (events["c2"]["day"], events["c2"]["start_min"]) == (str(day + timedelta(1)), 720)
    assert events["a"]["segment_id"] and events["b"]["skipped"]
    # Google замолчал: план остаётся, причина видна
    feed["problem"] = "calendar_silent"
    cal = refresh(client, papa)
    assert len(cal["events"]) == 4
    assert "не отвечает" in cal["problem"]
    feed["problem"] = None
    assert refresh(client, papa)["problem"] is None


def test_refresh_does_not_ask_google_too_often(client, papa, feed):
    day = today(client, papa)
    connect(client, papa, feed)
    feed["body"] = ics(local("a", day, "1000", "1100", "a"))
    assert client.post("/calendar/refresh", headers=papa).json()["events"] == []
    assert len(refresh(client, papa)["events"]) == 1


def test_days_before_connecting_are_not_asked_about(client, papa, feed):
    day = today(client, papa)
    old, new = (local(str(d), d, "1000", "1100", "x") for d in (day - timedelta(1), day))
    assert [e["day"] for e in connect(client, papa, feed, old, new)["events"]] == [str(day)]


def test_disconnect_keeps_time_and_forgets_the_address(client, papa, feed):
    from app.db import new_session
    from app.models import Calendar, CalendarEvent

    day = today(client, papa)
    a, b = (local(u, day, "1000", "1100", u) for u in "ab")
    ids = {e["title"]: e["id"] for e in connect(client, papa, feed, a, b)["events"]}
    answer(client, papa, ids["a"], start_min=600, minutes=60, category="home")
    with new_session() as db:
        assert "google" not in db.query(Calendar).one().secret_url  # в базе только шифр
    assert client.delete("/calendar", headers=papa).status_code == 204
    assert client.get("/calendar", headers=papa).json()["connected"] is False
    assert client.get(f"/days/{day}", headers=papa).json()["tracked_minutes"] == 60
    with new_session() as db:
        assert [e.title for e in db.query(CalendarEvent)] == ["a"]
        assert db.query(Calendar).count() == 0


def test_bad_link_is_not_saved(client, papa, feed):
    feed["problem"] = "calendar_gone"
    assert client.put("/calendar", headers=papa, json={"url": URL}).status_code == 422
    assert client.get("/calendar", headers=papa).json()["connected"] is False


def test_clear_statistics_clears_the_plan(client, papa, feed):
    day = today(client, papa)
    [e] = connect(client, papa, feed, local("a", day, "1000", "1100", "a"))["events"]
    answer(client, papa, e["id"], start_min=600, minutes=60, category="home")
    assert client.delete("/me/statistics", headers=papa).status_code == 200
    cal = client.get("/calendar", headers=papa).json()
    assert (cal["connected"], cal["stale"], cal["events"]) == (True, True, [])


# --- несколько календарей ---

WORK = "https://calendar.google.com/calendar/ical/w%40group.calendar.google.com/private-1/basic.ics"
GROWTH = WORK.replace("/w%40", "/g%40")


def named(name: str, *events: str) -> bytes:
    return ics(*events).replace(b"VERSION:2.0", f"VERSION:2.0\nX-WR-CALNAME:{name}".encode())


def put(client, who, url):
    return client.put("/calendar", headers=who, json={"url": url})


def test_calendar_name():
    assert gcal.name_of(named("Работа", local("a", SAT, "1000", "1100", "x"))) == "Работа"
    assert gcal.name_of(named("Работа")) == "Работа"
    assert gcal.name_of(ics()) is None
    assert gcal.category_of("Моя Работа") == "work"
    assert gcal.category_of("Поролон") is None
    assert gcal.category_of("work@gmail.com") is None


def test_several_calendars_make_one_plan(client, papa, feed):
    day = today(client, papa)
    devops = make_role(client, papa, "DevOps", "work")
    both = local("both", day, "0800", "0830", "Общее")
    feed[WORK] = named("Работа", local("w", day, "1000", "1100", "Созвон"), both)
    feed[GROWTH] = named("Развитие", local("g", day, "1200", "1300", "Курс"), both)
    put(client, papa, WORK)
    cal = put(client, papa, GROWTH).json()
    assert [(c["name"], c["role_id"], c["category"]) for c in cal["calendars"]] == [
        ("Работа", devops, None),  # в категории одна роль
        ("Развитие", None, "growth"),
    ]
    events = {e["title"]: e for e in cal["events"]}
    assert len(cal["events"]) == len(events) == 3
    assert events["Созвон"]["role_id"] == devops
    assert events["Курс"]["category"] == "growth"

    # сбросили закрытую ссылку в Google: это тот же календарь
    fresh = WORK.replace("private-1", "private-2")
    feed[fresh] = feed[WORK]
    assert len(put(client, papa, fresh).json()["calendars"]) == 2

    # событие переехало в другой календарь
    feed[fresh] = named("Работа", both)
    feed[GROWTH] = named("Развитие", local("w", day, "1000", "1100", "Созвон"))
    events = {e["title"]: e for e in refresh(client, papa)["events"]}
    assert set(events) == {"Созвон", "Общее"}
    assert events["Созвон"]["category"] == "growth"

    work, growth = (c["id"] for c in cal["calendars"])
    assert client.delete(f"/calendar/{growth}", headers=papa).status_code == 204
    cal = client.get("/calendar", headers=papa).json()
    assert [c["id"] for c in cal["calendars"]] == [work]
    assert [e["title"] for e in cal["events"]] == ["Общее"]


def test_one_silent_calendar_does_not_spoil_the_others(client, papa, feed):
    day = today(client, papa)
    connect(client, papa, feed, local("a", day, "1000", "1100", "a"))
    feed[WORK] = named("Работа", local("w", day, "1000", "1100", "w"))
    put(client, papa, WORK)
    feed["problem"] = "calendar_silent"
    feed[WORK] = named("Работа", local("w", day, "1200", "1300", "w2"))
    cal = refresh(client, papa)
    assert [bool(c["problem"]) for c in cal["calendars"]] == [True, False]
    assert [e["title"] for e in cal["events"]] == ["a", "w2"]
    assert cal["problem"]


def test_hint_is_changed_by_hand_and_the_title_wins(client, papa, feed):
    day = today(client, papa)
    papa_role = make_role(client, papa, "Папа", "life")
    dance = make_role(client, papa, "Танцы", "body")
    cal = connect(
        client,
        papa,
        feed,
        local("a", day, "1000", "1100", "Каток"),
        local("b", day, "1200", "1300", "Танцы"),
    )
    one = f"/calendar/{cal['calendars'][0]['id']}"
    r = client.patch(one, headers=papa, json={"role_id": papa_role}).json()
    assert [e["role_id"] for e in r["events"]] == [papa_role, dance]
    assert client.patch(one, headers=papa, json={}).json()["events"][0]["role_id"] is None
    both = {"role_id": papa_role, "category": "life"}
    assert client.patch(one, headers=papa, json=both).status_code == 422
    client.patch(one, headers=papa, json={"role_id": papa_role})
    client.patch(f"/roles/{papa_role}", headers=papa, json={"status": "off"})
    assert client.get("/calendar", headers=papa).json()["events"][0]["role_id"] is None
    other = register(client, login="chuzhoy", household="Другие")
    assert client.patch(one, headers=other, json={}).status_code == 404
    assert client.delete(one, headers=other).status_code == 404


def test_too_many_calendars(client, papa, feed):
    for n in range(11):
        url = WORK.replace("/w%40", f"/n{n}%40")
        feed[url] = named(str(n))
        r = put(client, papa, url)
    assert r.status_code == 409
    assert len(client.get("/calendar", headers=papa).json()["calendars"]) == 10
