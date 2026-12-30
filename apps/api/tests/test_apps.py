from uuid import uuid4

import pytest

APP = {"X-App-Token": "test-app-token-123"}
DAY = "2027-01-04"


@pytest.fixture(autouse=True)
def app_token(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "challenges_token", APP["X-App-Token"])


@pytest.fixture
def put(client, papa):
    user_id = client.get("/me", headers=papa).json()["id"]

    def send(key, minutes, headers=APP, **more):
        body = {"user_id": user_id, "category": "home", "minutes": minutes, "note": "Дела"} | more
        return client.put(f"/apps/time/{DAY}/{key}", headers=headers, json=body)

    return send


def day(client, papa):
    return client.get(f"/days/{DAY}", headers=papa).json()


def test_time_is_written_once_and_can_be_taken_back(client, papa, put):
    key = uuid4()
    for _ in range(3):  # ответ мог потеряться, приложение повторяет
        assert put(key, 60).json() == {"minutes": 60}
    [seg] = day(client, papa)["segments"]
    assert (seg["category"], seg["minutes"], seg["note"]) == ("home", 60, "Дела")
    assert put(key, 30).json() == {"minutes": 30}
    assert day(client, papa)["tracked_minutes"] == 30
    assert put(key, 0).json() == put(key, 0).json() == {"minutes": 0}
    assert day(client, papa)["segments"] == []


def test_day_never_gets_longer_than_24_hours(client, papa, put):
    def add(minutes):
        body = {"category": "work", "minutes": minutes}
        assert client.post(f"/days/{DAY}/segments", headers=papa, json=body).status_code == 201

    add(1400)
    first, second = uuid4(), uuid4()
    assert put(first, 60).json() == {"minutes": 40}
    assert put(first, 60).json() == {"minutes": 40}
    assert put(second, 30, category="body").json() == {"minutes": 0}
    assert day(client, papa)["tracked_minutes"] == 1440


def test_only_with_the_secret_and_only_what_is_allowed(client, papa, put, monkeypatch):
    from app.config import get_settings

    assert put(uuid4(), 60, headers={}).status_code == 401
    assert put(uuid4(), 60, headers={"X-App-Token": "другой".encode()}).status_code == 401
    assert put(uuid4(), 60, headers=papa).status_code == 401
    assert put(uuid4(), 60, category="work").status_code == 422
    assert put(uuid4(), 600).status_code == 422
    assert put(uuid4(), 60, user_id=999).status_code == 404
    assert client.get("/me", headers=APP).status_code == 401
    monkeypatch.setattr(get_settings(), "challenges_token", "")
    assert put(uuid4(), 60).status_code == 503
    assert day(client, papa)["segments"] == []


def role(client, papa, name, category, **more):
    body = {"name": name, "category": category} | more
    r = client.post("/roles", headers=papa, json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


@pytest.mark.parametrize(
    ("category", "name"),
    [("body", "Спорт"), ("body", "Allenamento"), ("body", "Morning workout")]
    + [("home", "Домашние Дела"), ("home", "Помощь по дому"), ("home", "Faccende di casa")],
)
def test_time_goes_to_the_fitting_role(client, papa, put, category, name):
    role(client, papa, "Работа", "work")
    fitting = role(client, papa, name, category)
    key = uuid4()
    for minutes in (60, 30):
        put(key, minutes, category=category)
        [seg] = day(client, papa)["segments"]
        assert (seg["role_id"], seg["category"], seg["minutes"]) == (fitting, None, minutes)
    put(key, 0, category=category)
    assert day(client, papa)["segments"] == []


def test_without_one_clear_role_time_stays_on_the_category(client, papa, put):
    def written():
        key = uuid4()
        put(key, 15, category="body")
        [seg] = day(client, papa)["segments"]
        put(key, 0, category="body")
        return seg["role_id"], seg["category"]

    role(client, papa, "Танцы", "body")  # отжимания это не танцы
    role(client, papa, "Спортивные новости", "leisure")  # чужая категория
    assert written() == (None, "body")
    sport = role(client, papa, "Спорт", "body")
    assert written() == (sport, None)
    second = role(client, papa, "Тренировка с детьми", "body")
    assert written() == (None, "body")  # какая из двух, не гадаем
    client.patch(f"/roles/{second}", headers=papa, json={"status": "off"})
    assert written() == (sport, None)
