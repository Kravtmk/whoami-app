import re

import pytest

from app.i18n import MESSAGES, SLEEP_ROLE, Language
from tests.conftest import register


def lang(client, headers):
    return client.get("/me", headers=headers).json()["language"]


def role_names(client, headers):
    return [r["name"] for r in client.get("/roles", headers=headers).json()]


def set_language(client, headers, language):
    return client.patch("/me", json={"language": language}, headers=headers)


def test_every_language_has_every_message():
    reference = MESSAGES[Language.en]
    assert set(MESSAGES) == set(SLEEP_ROLE) == set(Language)
    for messages in MESSAGES.values():
        assert messages.keys() == reference.keys()
        for code, text in messages.items():
            assert re.findall(r"{\w+}", text) == re.findall(r"{\w+}", reference[code])


def test_english_by_default(client):
    body = {"household_name": "F", "name": "Ann", "login": "ann", "password": "12345678"}
    token = client.post("/auth/register", json=body).json()["access_token"]
    ann = {"Authorization": f"Bearer {token}"}
    assert lang(client, ann) == "en"
    assert role_names(client, ann) == ["Sleep"]
    assert client.get("/tests", headers=ann).json()[0]["title"] == "Body"


def test_change_language_renames_only_the_sleep_role(client, papa):
    client.post("/roles", json={"name": "Папа"}, headers=papa)
    assert set_language(client, papa, "it").json()["language"] == "it"
    assert role_names(client, papa) == ["Sonno", "Папа"]
    assert set_language(client, papa, "de").status_code == 422


def test_renamed_or_taken_sleep_role_is_left_alone(client, papa):
    client.post("/roles", json={"name": "Sleep"}, headers=papa)
    set_language(client, papa, "en")
    assert role_names(client, papa) == ["Сон", "Sleep"]


def test_new_member_speaks_admins_language_unless_chosen(client, papa):
    body = {"name": "X", "password": "12345678"}
    url = "/household/members"
    r = client.post(url, json={**body, "login": "son"}, headers=papa)
    assert r.json()["language"] == "ru"
    r = client.post(url, json={**body, "login": "nonna", "language": "it"}, headers=papa)
    assert r.json()["language"] == "it"


@pytest.mark.parametrize(
    ("header", "text"),
    [
        (None, "Wrong login or password"),
        ("it", "Nome utente o password errati"),
        ("de-DE,ru-RU;q=0.8,en;q=0.5", "Неверный логин или пароль"),
    ],
)
def test_errors_before_login_follow_the_browser(client, header, text):
    headers = {"Accept-Language": header} if header else {}
    r = client.post("/auth/login", data={"username": "x", "password": "y"}, headers=headers)
    assert (r.status_code, r.json()) == (401, {"detail": text, "code": "bad_credentials"})


def test_errors_after_login_follow_the_account(client):
    it = register(client, language="it")
    r = client.get("/days/xx", headers={**it, "Accept-Language": "ru"})
    assert r.json()["detail"].startswith("La data")
    assert client.get("/me", headers={"Authorization": "Bearer x"}).headers["www-authenticate"]


def test_field_errors_are_translated(client):
    body = {"household_name": "F", "name": "A", "login": "a b", "password": "123"}
    r = client.post("/auth/register", json=body, headers={"Accept-Language": "ru"})
    assert r.status_code == 422
    errors = {e["loc"][-1]: e["msg"] for e in r.json()["detail"]}
    assert errors == {"login": "есть недопустимые символы", "password": "минимум символов: 8"}
    r = client.post("/auth/register", json={**body, "timezone": "Mars"})
    assert "unknown time zone" in [e["msg"] for e in r.json()["detail"]]
