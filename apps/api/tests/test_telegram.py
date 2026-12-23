from datetime import UTC, datetime, timedelta

import pytest

BOT = {"X-Bot-Token": "test-bot-token-123"}


@pytest.fixture(autouse=True)
def bot_token(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "bot_api_token", BOT["X-Bot-Token"])


def link_code(client, headers, password="secret-pass"):
    return client.post("/telegram/link-code", headers=headers, json={"password": password})


def link(client, headers, telegram_id=777):
    code = link_code(client, headers).json()["code"]
    return client.post("/bot/link", headers=BOT, json={"telegram_id": telegram_id, "code": code})


def test_link_flow(client, papa):
    r = link(client, papa)
    assert r.status_code == 200
    assert r.json()["name"] == "Папа"
    assert client.get("/me", headers=papa).json()["telegram_linked"] is True

    # бот получает токен и ходит в обычные ручки от имени человека
    token = client.post("/bot/token", headers=BOT, json={"telegram_id": 777}).json()
    as_bot = {"Authorization": f"Bearer {token['access_token']}"}
    assert client.get("/me", headers=as_bot).json()["login"] == "papa"


def test_code_is_single_use(client, papa):
    code = link_code(client, papa).json()["code"]
    body = {"telegram_id": 1, "code": code}
    assert client.post("/bot/link", headers=BOT, json=body).status_code == 200
    assert client.post("/bot/link", headers=BOT, json=body).status_code == 404


def test_expired_code(client, papa):
    from sqlalchemy.orm import Session

    from app.db import get_engine
    from app.models import TelegramLinkCode

    code = link_code(client, papa).json()["code"]
    with Session(get_engine()) as s:
        s.get(TelegramLinkCode, code).expires_at = datetime.now(UTC) - timedelta(minutes=1)
        s.commit()
    r = client.post("/bot/link", headers=BOT, json={"telegram_id": 5, "code": code})
    assert r.status_code == 404


def test_bot_endpoints_need_secret(client, papa):
    assert client.post("/bot/token", json={"telegram_id": 1}).status_code == 401
    bad = {"X-Bot-Token": "wrong"}
    assert client.post("/bot/token", headers=bad, json={"telegram_id": 1}).status_code == 401


def test_telegram_cannot_be_linked_twice(client, papa):
    from tests.conftest import register

    assert link(client, papa, 42).status_code == 200
    mama = register(client, login="mama", household="Другая")
    assert link(client, mama, 42).status_code == 409


def bot_headers(client, telegram_id=777):
    token = client.post("/bot/token", headers=BOT, json={"telegram_id": telegram_id}).json()
    return {"Authorization": f"Bearer {token['access_token']}"}


def test_unlink(client, papa):
    link(client, papa)
    as_bot = bot_headers(client)
    assert client.get("/me", headers=as_bot).status_code == 200
    assert client.delete("/telegram/link", headers=papa).status_code == 204
    # уже выданный боту токен перестаёт работать сразу, вход на сайте остаётся
    assert client.get("/me", headers=as_bot).status_code == 401
    assert client.get("/me", headers=papa).status_code == 200
    assert client.post("/bot/token", headers=BOT, json={"telegram_id": 777}).status_code == 404


def test_old_bot_token_stops_when_another_telegram_is_linked(client, papa):
    link(client, papa, 1)
    old = bot_headers(client, 1)
    link(client, papa, 2)
    assert client.get("/me", headers=old).status_code == 401
    assert client.get("/me", headers=bot_headers(client, 2)).status_code == 200


def test_bot_can_unlink_itself(client, papa):
    link(client, papa)
    as_bot = bot_headers(client)
    assert client.delete("/telegram/link", headers=as_bot).status_code == 204
    assert client.get("/me", headers=papa).json()["telegram_linked"] is False


def test_reminders(client, papa, monkeypatch):
    from app.routers import telegram

    link(client, papa)
    monkeypatch.setattr(telegram, "local_hour", lambda user: 21)
    r = client.get("/bot/reminders?hour=21", headers=BOT).json()
    assert r == [{"telegram_id": 777, "name": "Папа", "language": "ru"}]

    sleep_id = client.get("/roles", headers=papa).json()[0]["id"]
    client.post("/days/today/segments", headers=papa, json={"role_id": sleep_id, "minutes": 60})
    assert client.get("/bot/reminders?hour=21", headers=BOT).json() == []
    assert client.get("/bot/reminders?hour=9", headers=BOT).json() == []
