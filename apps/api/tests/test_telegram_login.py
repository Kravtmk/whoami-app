"""Вход из Mini App: верим только данным с подписью Telegram."""

import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest

from tests.test_telegram import BOT, link

TOKEN = "123456:TEST-TOKEN"


@pytest.fixture(autouse=True)
def tokens(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "bot_api_token", BOT["X-Bot-Token"])
    monkeypatch.setattr(get_settings(), "telegram_bot_token", TOKEN)


def signed(telegram_id=777, age=0, token=TOKEN, **extra):
    """Строка запуска, как её делает Telegram."""
    fields = {
        "query_id": "AAE",
        "user": json.dumps({"id": telegram_id, "first_name": "Папа & Ко"}, ensure_ascii=False),
        "auth_date": str(int(time.time()) - age),
        "signature": "third-party-signature",
        **extra,
    }
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def enter(client, init_data):
    return client.post("/auth/telegram", json={"init_data": init_data})


def test_linked_person_enters_without_password(client, papa):
    link(client, papa)
    r = enter(client, signed())
    assert r.status_code == 200
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/me", headers=headers).json()["login"] == "papa"

    # отвязал Telegram — открытое приложение сразу теряет доступ
    client.delete("/telegram/link", headers=papa)
    assert client.get("/me", headers=headers).status_code == 401
    assert enter(client, signed()).status_code == 404


def test_not_linked_person_gets_no_account(client, papa):
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from app.db import get_engine
    from app.models import User

    r = enter(client, signed(555))
    assert (r.status_code, r.json()["code"]) == (404, "telegram_not_linked")
    with Session(get_engine()) as s:
        assert s.scalar(select(func.count(User.id))) == 1


@pytest.mark.parametrize(
    "init_data",
    [
        signed(token="654321:OTHER"),  # подписано другим ботом
        signed(token=""),
        signed().replace("777", "778"),  # подменили id
        signed(age=3700),  # старый запуск
        signed(age=-600),  # из будущего
        signed() + "&user=%7B%22id%22%3A778%7D",  # поле дважды
        signed(user="{}"),
        signed(user="[]"),
        signed(auth_date="soon"),
        signed(auth_date="9" * 30),
        signed().split("&hash=")[0],
        signed().split("&hash=")[0] + "&hash=%D1%8F",
        "junk",
        "hash=",
    ],
)
def test_forged_or_stale_launch_is_rejected(client, papa, init_data):
    link(client, papa)
    r = enter(client, init_data)
    assert (r.status_code, r.json()["code"]) == (401, "bad_telegram_login")


def test_without_bot_token_the_door_is_shut(client, papa, monkeypatch):
    from app.config import get_settings

    link(client, papa)
    monkeypatch.setattr(get_settings(), "telegram_bot_token", "")
    assert enter(client, signed(token="")).status_code == 503
