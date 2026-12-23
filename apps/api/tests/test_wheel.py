from datetime import date

import pytest

from app.services import period_bounds
from tests.test_days import make_role, sleep_role


@pytest.mark.parametrize(
    ("period", "anchor", "start", "end"),
    [
        ("day", date(2026, 12, 20), date(2026, 12, 20), date(2026, 12, 20)),
        ("week", date(2026, 12, 20), date(2026, 12, 14), date(2026, 12, 20)),  # вс → пн..вс
        ("12weeks", date(2026, 12, 20), date(2026, 9, 28), date(2026, 12, 20)),
        ("month", date(2026, 2, 10), date(2026, 2, 1), date(2026, 2, 28)),
        ("month", date(2026, 12, 31), date(2026, 12, 1), date(2026, 12, 31)),
        ("year", date(2026, 6, 1), date(2026, 1, 1), date(2026, 12, 31)),
    ],
)
def test_period_bounds(period, anchor, start, end):
    assert period_bounds(period, anchor) == (start, end)


def test_wheel_week(client, papa):
    sleep = sleep_role(client, papa)
    devops = make_role(client, papa, "DevOps", "work")
    make_role(client, papa, "Муж", "life")  # включена, но без времени: «спит»
    paused = make_role(client, papa, "Код", "work", status="paused")

    def log(day, role, minutes):
        r = client.post(
            f"/days/{day}/segments", headers=papa, json={"role_id": role, "minutes": minutes}
        )
        assert r.status_code == 201

    log("2026-12-14", sleep, 480)
    log("2026-12-15", sleep, 420)
    log("2026-12-15", devops, 300)
    log("2026-12-16", paused, 60)
    log("2026-12-21", devops, 999)  # следующая неделя, не попадает

    w = client.get("/wheel?period=week&date=2026-12-17", headers=papa).json()
    assert (w["start"], w["end"], w["days"]) == ("2026-12-14", "2026-12-20", 7)
    assert w["period_minutes"] == 7 * 1440
    assert w["tracked_minutes"] == 1260
    assert w["outside_wheel_minutes"] == 60  # время на paused-роли вне колеса
    assert w["unaccounted_minutes"] == 7 * 1440 - 1260
    assert w["counted_days"] == 3  # дни без записей в колесо не входят
    assert w["rest_minutes"] == 3 * 1440 - 1260
    assert w["rest_share"] == round((3 * 1440 - 1260) / (3 * 1440), 4)

    roles = {r["name"]: r for r in w["roles"]}
    assert set(roles) == {"Сон", "DevOps", "Муж"}  # paused не в колесе
    assert roles["Сон"]["minutes"] == 900
    assert roles["Сон"]["share"] == round(900 / (3 * 1440), 4)
    assert roles["Сон"]["share_of_tracked"] == round(900 / 1260, 4)
    assert roles["DevOps"]["share_of_period"] == round(300 / (7 * 1440), 4)
    assert roles["Муж"]["sleeping"] is True


def test_wheel_empty(client, papa):
    w = client.get("/wheel?period=day", headers=papa).json()
    assert w["tracked_minutes"] == 0
    assert w["roles"][0]["share_of_tracked"] == 0.0
    assert (w["counted_days"], w["rest_minutes"], w["rest_share"]) == (1, 1440, 1.0)
    w = client.get("/wheel?period=week", headers=papa).json()
    assert (w["counted_days"], w["rest_minutes"], w["rest_share"]) == (0, 0, 0.0)
    assert w["roles"][0]["sleeping"] is True


def test_family_can_view_each_others_wheel(client, papa):
    client.post(
        "/household/members",
        headers=papa,
        json={"name": "Мама", "login": "mama", "password": "mama-pass"},
    )
    members = client.get("/household", headers=papa).json()["members"]
    mama_id = next(m["id"] for m in members if m["login"] == "mama")
    r = client.get(f"/wheel?period=month&user_id={mama_id}", headers=papa)
    assert r.status_code == 200
    assert r.json()["user_id"] == mama_id


def test_leisure_day(client, papa):
    """День школьника: сон 8 ч, игры 5 ч, тренировка 1 ч, школа 6 ч. Остаток суток — «Остальное»."""
    minutes = {
        sleep_role(client, papa): 480,
        make_role(client, papa, "Геймер", "leisure"): 300,
        make_role(client, papa, "Спортсмен", "body"): 60,
        make_role(client, papa, "Школьник", "growth"): 360,
    }
    for role, m in minutes.items():
        client.post("/days/2026-12-21/segments", headers=papa, json={"role_id": role, "minutes": m})
    w = client.get("/wheel?period=day&date=2026-12-21", headers=papa).json()
    gamer = next(r for r in w["roles"] if r["name"] == "Геймер")
    assert gamer["category"] == "leisure"
    assert {r["name"]: r["category"] for r in w["roles"]}["Сон"] == "sleep"  # не «Тело»
    assert gamer["share"] == round(5 / 24, 4)
    assert w["rest_minutes"] == 240
    assert sum(r["share"] for r in w["roles"]) + w["rest_share"] == pytest.approx(1, abs=0.001)


def test_role_can_move_to_leisure(client, papa):
    rid = make_role(client, papa, "Геймер", "other")
    r = client.patch(f"/roles/{rid}", headers=papa, json={"category": "leisure"})
    assert r.json()["category"] == "leisure"
