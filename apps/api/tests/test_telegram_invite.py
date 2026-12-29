from datetime import UTC, datetime, timedelta

import pytest

from tests.test_telegram import BOT, bot_headers, link


@pytest.fixture(autouse=True)
def bot_token(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "bot_api_token", BOT["X-Bot-Token"])


@pytest.fixture
def mama(client, papa):
    body = {"login": "mama", "password": "mama-secret", "name": "Мама", "timezone": "Europe/Rome"}
    return client.post("/household/members", headers=papa, json=body).json()["id"]


def invite(client, headers, member_id):
    return client.post(f"/household/members/{member_id}/telegram-invite", headers=headers)


def enter(client, code, telegram_id=55):
    return client.post("/bot/link", headers=BOT, json={"telegram_id": telegram_id, "code": code})


def test_enters_without_login_and_password(client, papa, mama):
    code = invite(client, papa, mama).json()["code"]
    assert len(code) <= 64  # больше Telegram в ссылке не пропустит
    r = enter(client, code)
    assert r.json() == {"user_id": mama, "name": "Мама", "language": "ru", "invited": True}
    assert client.get("/me", headers=bot_headers(client, 55)).json()["login"] == "mama"
    assert client.get("/bot/people", headers=BOT).json() == [
        {"user_id": mama, "telegram_id": 55, "language": "ru"}
    ]
    assert enter(client, code, 56).status_code == 404  # одноразовая


def test_new_link_replaces_the_old_one(client, papa, mama):
    old = invite(client, papa, mama).json()["code"]
    new = invite(client, papa, mama).json()["code"]
    assert enter(client, old).status_code == 404
    assert enter(client, new).status_code == 200


def test_link_expires(client, papa, mama):
    from sqlalchemy.orm import Session

    from app.db import get_engine
    from app.models import TelegramLinkCode

    code = invite(client, papa, mama).json()["code"]
    with Session(get_engine()) as s:
        s.get(TelegramLinkCode, code).expires_at = datetime.now(UTC) - timedelta(minutes=1)
        s.commit()
    assert enter(client, code).status_code == 404


def test_only_admin_of_the_same_family(client, papa, mama):
    from tests.conftest import register

    stranger = register(client, login="other", household="Другая")
    assert invite(client, stranger, mama).status_code == 404
    form = {"username": "mama", "password": "mama-secret"}
    token = client.post("/auth/login", data=form).json()["access_token"]
    me = {"Authorization": f"Bearer {token}"}
    assert invite(client, me, mama).status_code == 403


def test_linked_telegram_cannot_be_replaced(client, papa, mama):
    code = invite(client, papa, mama).json()["code"]
    from tests.test_telegram import link_code

    form = {"username": "mama", "password": "mama-secret"}
    token = client.post("/auth/login", data=form).json()["access_token"]
    me = {"Authorization": f"Bearer {token}"}
    own = link_code(client, me, "mama-secret").json()["code"]  # свой код гасит ссылку
    assert enter(client, code).status_code == 404
    enter(client, own)
    assert client.get("/me", headers=me).json()["bot_player"] is False
    assert invite(client, papa, mama).json() == {"code": None}  # уже в боте: просто пускаем
    assert client.get("/me", headers=me).json()["bot_player"] is True


def test_kids_view_does_not_matter(client, papa, mama):
    # он о простоте сайта, а не о возрасте; кого звать, решает админ
    client.patch(f"/household/members/{mama}", headers=papa, json={"kids_view": True})
    assert invite(client, papa, mama).json()["code"]


def test_no_time_reminders_for_the_invited(client, papa, mama, monkeypatch):
    from app.routers import telegram

    monkeypatch.setattr(telegram, "local_hour", lambda user: 21)
    link(client, papa)
    enter(client, invite(client, papa, mama).json()["code"])
    got = client.get("/bot/reminders?hour=21", headers=BOT).json()
    assert [x["telegram_id"] for x in got] == [777]
