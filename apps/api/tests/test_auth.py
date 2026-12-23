from app.config import get_settings
from tests.conftest import register


def test_register_creates_admin_with_sleep_role(client, papa):
    me = client.get("/me", headers=papa).json()
    assert me["login"] == "papa"
    assert me["is_admin"] is True

    roles = client.get("/roles", headers=papa).json()
    assert [r["name"] for r in roles] == ["Сон"]


def test_login(client, papa):
    r = client.post("/auth/login", data={"username": "PAPA", "password": "secret-pass"})
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"

    bad = client.post("/auth/login", data={"username": "papa", "password": "wrong-pass"})
    assert bad.status_code == 401


def test_duplicate_login_rejected(client, papa):
    r = client.post(
        "/auth/register",
        json={"household_name": "X", "name": "X", "login": "Papa", "password": "12345678"},
    )
    assert r.status_code == 409


def test_requires_token(client):
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_admin_adds_member_who_logs_in_themselves(client, papa):
    r = client.post(
        "/household/members",
        headers=papa,
        json={"name": "Сын", "login": "son", "password": "son-pass-1"},
    )
    assert r.status_code == 201
    assert r.json()["is_admin"] is False

    token = client.post("/auth/login", data={"username": "son", "password": "son-pass-1"})
    son = {"Authorization": f"Bearer {token.json()['access_token']}"}

    household = client.get("/household", headers=son).json()
    assert {m["login"] for m in household["members"]} == {"papa", "son"}

    # не админ не может добавлять людей
    r = client.post(
        "/household/members",
        headers=son,
        json={"name": "Кто-то", "login": "other", "password": "12345678"},
    )
    assert r.status_code == 403


def test_other_household_is_invisible(client, papa):
    stranger = register(client, login="stranger", household="Чужие")
    stranger_id = client.get("/me", headers=stranger).json()["id"]
    assert client.get(f"/roles?user_id={stranger_id}", headers=papa).status_code == 404
    assert client.get(f"/days/today?user_id={stranger_id}", headers=papa).status_code == 404


def test_registration_closes_after_first_family(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "registration_open", False)
    assert client.get("/auth/registration").json() == {"open": True}
    papa = register(client)

    assert client.get("/auth/registration").json() == {"open": False}
    r = client.post(
        "/auth/register",
        json={"household_name": "X", "name": "X", "login": "stranger", "password": "12345678"},
    )
    assert r.status_code == 403
    assert r.json()["code"] == "registration_closed"

    # админ по-прежнему добавляет своих
    member = {"name": "Сын", "login": "son", "password": "son-pass-1"}
    assert client.post("/household/members", headers=papa, json=member).status_code == 201
