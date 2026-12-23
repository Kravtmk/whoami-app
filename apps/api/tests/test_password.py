"""Смена пароля: своя, админом и по коду из Telegram."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.i18n import NOTICES, Language
from tests.conftest import register
from tests.test_telegram import BOT, bot_headers, link, link_code
from tests.test_telegram_login import TOKEN, enter, signed

NEW = "brand-new-pass"


@pytest.fixture(autouse=True)
def tokens(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "bot_api_token", BOT["X-Bot-Token"])
    monkeypatch.setattr(get_settings(), "telegram_bot_token", TOKEN)


@pytest.fixture(autouse=True)
def sent(monkeypatch):
    """Вместо Telegram: что и кому ушло."""
    from app.routers import password

    messages = []

    def fake(telegram_id, language, notice, **values):
        messages.append((telegram_id, notice, NOTICES[language][notice].format(**values)))
        return True

    monkeypatch.setattr(password, "send_telegram", fake)
    return messages


def login(client, name="papa", password="secret-pass"):
    return client.post("/auth/login", data={"username": name, "password": password})


def bearer(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def status(client, headers):
    return client.get("/me", headers=headers).status_code


def change(client, headers, old="secret-pass", new=NEW):
    body = {"old_password": old, "new_password": new}
    return client.post("/me/password", headers=headers, json=body)


def add_son(client, papa, **extra):
    body = {"name": "Сын", "login": "son", "password": "son-pass-1", **extra}
    return client.post("/household/members", headers=papa, json=body).json()["id"]


def ask_code(client, name="papa"):
    return client.post("/auth/password/code", json={"login": name})


def last_code(sent):
    return re.search(r"\d{8}", sent[-1][2]).group()


def reset(client, code, name="papa", new=NEW):
    body = {"login": name, "code": code, "new_password": new}
    return client.post("/auth/password/reset", json=body)


def edit_code(**values):
    from app.db import get_engine
    from app.models import PasswordCode

    with Session(get_engine()) as s:
        row = s.query(PasswordCode).one()
        for key, value in values.items():
            setattr(row, key, value)
        s.commit()


# --- свой пароль ---


def test_own_password_signs_out_other_devices(client, papa, sent):
    phone = bearer(login(client))
    r = change(client, papa)
    assert r.status_code == 200
    assert status(client, bearer(r)) == 200  # это устройство остаётся
    assert status(client, papa) == status(client, phone) == 401
    assert login(client).status_code == 401
    assert login(client, password=NEW).status_code == 200
    assert sent == []  # Telegram не привязан


def test_wrong_old_password_changes_nothing(client, papa, sent):
    link(client, papa)
    r = change(client, papa, old="wrong-pass")
    # не 401: иначе сайт выкинул бы человека на страницу входа
    assert (r.status_code, r.json()["code"]) == (403, "wrong_password")
    assert status(client, papa) == 200
    assert login(client).status_code == 200
    assert change(client, papa, new="short").status_code == 422
    assert sent == []


def test_bot_and_mini_app_sessions_end_too(client, papa, sent):
    link(client, papa)
    as_bot, mini_app = bot_headers(client), bearer(enter(client, signed()))
    assert change(client, papa).status_code == 200
    assert status(client, as_bot) == status(client, mini_app) == 401
    assert [m[:2] for m in sent] == [(777, "password_changed")]
    # привязка остаётся: бот и Mini App берут новый токен сами
    assert status(client, bot_headers(client)) == 200
    assert status(client, bearer(enter(client, signed()))) == 200


def test_change_inside_mini_app_keeps_the_telegram_binding(client, papa):
    link(client, papa)
    mini_app = bearer(change(client, bearer(enter(client, signed()))))
    assert status(client, mini_app) == 200
    site = bearer(login(client, password=NEW))
    client.delete("/telegram/link", headers=site)
    assert status(client, mini_app) == 401


def test_tokens_from_before_the_update_still_work(client, papa):
    import jwt

    from app.config import get_settings

    exp = datetime.now(UTC) + timedelta(days=1)
    old = jwt.encode({"sub": "1", "exp": exp}, get_settings().jwt_secret, algorithm="HS256")
    headers = {"Authorization": f"Bearer {old}"}
    assert status(client, headers) == 200
    change(client, papa)
    assert status(client, headers) == 401


# --- админ и член семьи ---


def by_admin(client, headers, member_id, admin_password="secret-pass"):
    body = {"admin_password": admin_password, "new_password": NEW}
    return client.post(f"/household/members/{member_id}/password", headers=headers, json=body)


def test_admin_sets_password_with_their_own(client, papa, sent):
    son_id = add_son(client, papa)
    son = bearer(login(client, "son", "son-pass-1"))
    client.post(
        "/bot/link",
        headers=BOT,
        json={"telegram_id": 5, "code": link_code(client, son, "son-pass-1").json()["code"]},
    )
    r = by_admin(client, papa, son_id, "wrong-pass")
    assert (r.status_code, r.json()["code"]) == (403, "wrong_password")
    assert status(client, son) == 200

    assert by_admin(client, papa, son_id).status_code == 204
    assert status(client, son) == 401
    assert status(client, papa) == 200
    assert login(client, "son", NEW).status_code == 200
    assert [m[:2] for m in sent] == [(5, "password_changed_by_admin")]
    assert "Папа" in sent[0][2]


def test_only_admin_and_only_own_family(client, papa):
    add_son(client, papa)
    son = bearer(login(client, "son", "son-pass-1"))
    r = by_admin(client, son, 1, "son-pass-1")
    assert (r.status_code, r.json()["code"]) == (403, "admin_only_password")

    stranger = register(client, login="stranger", household="Чужие")
    stranger_id = client.get("/me", headers=stranger).json()["id"]
    assert by_admin(client, papa, stranger_id).status_code == 404
    assert by_admin(client, papa, 999).status_code == 404
    assert login(client, "stranger").status_code == 200


# --- код из Telegram ---


def test_reset_by_code(client, papa, sent):
    link(client, papa)
    assert ask_code(client, "PAPA").status_code == 202
    assert sent[0][:2] == (777, "password_code")
    r = reset(client, last_code(sent))
    assert r.status_code == 200
    assert status(client, bearer(r)) == 200
    assert status(client, papa) == 401
    assert login(client, password=NEW).status_code == 200
    assert sent[-1][:2] == (777, "password_changed")
    # второй раз тот же код не работает
    code = re.search(r"\d{8}", sent[0][2]).group()
    assert reset(client, code, new="another-pass").status_code == 400


def test_outsider_cannot_tell_which_logins_exist(client, papa, sent):
    add_son(client, papa)  # Telegram не привязан
    link(client, papa)
    answers = {(r.status_code, r.text) for r in (ask_code(client, n) for n in ("papa", "son", "x"))}
    assert len(answers) == 1
    assert len(sent) == 1
    answers = {
        (r.status_code, r.text) for r in (reset(client, "0", n) for n in ("papa", "son", "x"))
    }
    assert len(answers) == 1
    assert answers.pop()[0] == 400


def test_unknown_login_costs_as_much_as_a_known_one(client, papa, monkeypatch):
    from app.routers import auth

    checked = []
    monkeypatch.setattr(auth, "verify_password", lambda p, h: checked.append(h) or True)
    assert login(client, "nobody").status_code == 401
    assert checked[0].startswith("scrypt$")


def test_five_wrong_codes_burn_the_right_one(client, papa, sent):
    link(client, papa)
    ask_code(client)
    code = last_code(sent)
    wrong = "00000000" if code != "00000000" else "11111111"
    for _ in range(5):
        assert reset(client, wrong).status_code == 400
    assert reset(client, code).status_code == 400
    assert login(client).status_code == 200


def test_code_expires(client, papa, sent):
    link(client, papa)
    ask_code(client)
    edit_code(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    assert reset(client, last_code(sent)).status_code == 400


def test_codes_do_not_flood_telegram(client, papa, sent):
    link(client, papa)
    ask_code(client)
    ask_code(client)
    assert len(sent) == 1  # не чаще раза в минуту
    for _ in range(9):
        edit_code(sent_at=datetime.now(UTC) - timedelta(minutes=2))
        ask_code(client)
    assert len(sent) == 5  # и не больше пяти за час
    edit_code(window_start=datetime.now(UTC) - timedelta(hours=2))
    ask_code(client)
    assert len(sent) == 6


def test_only_the_newest_code_works(client, papa, sent):
    link(client, papa)
    ask_code(client)
    first = last_code(sent)
    edit_code(sent_at=datetime.now(UTC) - timedelta(minutes=2))
    ask_code(client)
    if first != last_code(sent):
        assert reset(client, first).status_code == 400
    assert reset(client, last_code(sent)).status_code == 200


def test_code_dies_with_the_link_or_a_password_change(client, papa, sent):
    link(client, papa)
    ask_code(client)
    client.delete("/telegram/link", headers=papa)
    assert reset(client, last_code(sent)).status_code == 400

    link(client, papa)
    ask_code(client)
    code = last_code(sent)
    change(client, papa)
    assert reset(client, code, new="another-pass").status_code == 400


def test_code_is_not_stored(client, papa, sent):
    from app.db import get_engine
    from app.models import PasswordCode

    link(client, papa)
    ask_code(client)
    with Session(get_engine()) as s:
        assert last_code(sent) not in s.query(PasswordCode).one().code_hash


# --- привязка Telegram ---


def test_link_code_needs_the_password(client, papa):
    # иначе открытого сайта на чужом телефоне хватило бы, чтобы привязать свой Telegram
    # и сменить пароль кодом
    r = link_code(client, papa, "wrong-pass")
    assert (r.status_code, r.json()["code"]) == (403, "wrong_password")
    assert len(link_code(client, papa).json()["code"]) == 8


def test_password_change_cancels_a_pending_link_code(client, papa):
    code = link_code(client, papa).json()["code"]
    change(client, papa)
    r = client.post("/bot/link", headers=BOT, json={"telegram_id": 9, "code": code})
    assert r.status_code == 404


# --- тексты и отправка ---


def test_every_language_has_every_notice():
    reference = NOTICES[Language.en]
    assert set(NOTICES) == set(Language)
    for notices in NOTICES.values():
        assert notices.keys() == reference.keys()
        for name, text in notices.items():
            fields = set(re.findall(r"{\w+}", text))
            assert fields == set(re.findall(r"{\w+}", reference[name]))


def test_failed_sending_is_quiet_and_hides_the_bot_token(monkeypatch, caplog):
    from app import notify
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "telegram_api_url", "http://127.0.0.1:1")
    assert notify.send_telegram(1, Language.ru, "password_changed") is False
    assert "telegram notice failed" in caplog.text
    assert TOKEN not in caplog.text + str([r.__dict__ for r in caplog.records])
