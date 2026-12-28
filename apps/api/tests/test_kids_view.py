import pytest

from tests.conftest import register


@pytest.fixture
def kid(client, papa):
    body = {"name": "Соня", "login": "sonya", "password": "12345678"}
    member = client.post("/household/members", json=body, headers=papa).json()
    r = client.post("/auth/login", data={"username": "sonya", "password": "12345678"})
    return member["id"], {"Authorization": f"Bearer {r.json()['access_token']}"}


def switch(client, headers, user_id, on=True):
    return client.patch(f"/household/members/{user_id}", json={"kids_view": on}, headers=headers)


def test_admin_switches_it_on_and_off(client, papa, kid):
    kid_id, headers = kid
    assert client.get("/me", headers=headers).json()["kids_view"] is False
    assert switch(client, papa, kid_id).json()["kids_view"] is True
    assert client.get("/me", headers=headers).json()["kids_view"] is True
    members = client.get("/household", headers=papa).json()["members"]
    assert {m["login"]: m["kids_view"] for m in members} == {"papa": False, "sonya": True}
    assert switch(client, papa, kid_id, on=False).json()["kids_view"] is False


def test_only_admin_and_only_own_family(client, papa, kid):
    kid_id, headers = kid
    assert switch(client, headers, kid_id).status_code == 403
    other = register(client, login="mama", household="Другая", name="Мама")
    assert switch(client, other, kid_id).status_code == 404
    assert client.patch(f"/household/members/{kid_id}", json={"kids_view": True}).status_code == 401


def test_admin_cannot_lock_themselves_out(client, papa):
    me = client.get("/me", headers=papa).json()["id"]
    assert switch(client, papa, me).status_code == 409


def test_haze_clears_with_days_alone(client, papa, kid):
    kid_id, headers = kid
    for d in range(1, 8):
        body = {"category": "body", "minutes": 60}
        r = client.post(f"/days/2026-11-{d:02}/segments", json=body, headers=headers)
        assert r.status_code == 201
    assert client.get("/profile", headers=headers).json()["clarity"] == 0.25
    switch(client, papa, kid_id)
    assert client.get("/profile", headers=headers).json()["clarity"] == 0.5
    assert client.get("/profile", params={"user_id": kid_id}, headers=papa).json()["clarity"] == 0.5
