from app.routers.achievements import MAX_PHOTO_BYTES
from tests.conftest import register
from tests.test_achievements import JPEG
from tests.test_profile import lili, my_id  # noqa: F401 — фикстура


def put(client, headers, data=JPEG):
    headers = {**headers, "Content-Type": "image/jpeg"}
    return client.put("/me/avatar", content=data, headers=headers)


def url(client, headers):
    return f"/household/members/{my_id(client, headers)}/avatar"


def test_set_replace_and_remove(client, papa):
    mine = url(client, papa)
    assert client.get("/me", headers=papa).json()["avatar_at"] is None
    assert client.get(mine, headers=papa).json()["code"] == "avatar_not_found"

    first = put(client, papa).json()["avatar_at"]
    r = client.get(mine, headers=papa)
    assert (r.content, r.headers["content-type"]) == (JPEG, "image/jpeg")
    assert "no-store" in r.headers["cache-control"]

    # по новому времени сайт понимает, что картинку надо взять заново
    assert put(client, papa, JPEG + b"2").json()["avatar_at"] != first
    assert client.get(mine, headers=papa).content == JPEG + b"2"

    assert client.delete("/me/avatar", headers=papa).status_code == 204
    assert client.get("/me", headers=papa).json()["avatar_at"] is None
    assert client.get(mine, headers=papa).status_code == 404


def test_family_sees_it(client, papa, lili):  # noqa: F811
    put(client, papa)
    assert client.get(url(client, papa), headers=lili).content == JPEG
    members = client.get("/household", headers=lili).json()["members"]
    assert {m["name"]: bool(m["avatar_at"]) for m in members} == {"Папа": True, "Лили": False}
    # менять можно только своё: адреса для чужой аватарки нет
    assert client.put(url(client, papa), content=JPEG, headers=lili).status_code == 405
    client.delete("/me/avatar", headers=lili)
    assert client.get(url(client, papa), headers=lili).status_code == 200


def test_nobody_else_sees_it(client, papa):
    put(client, papa)
    papas = url(client, papa)
    other = register(client, login="mama", household="Другая", name="Мама")
    r = client.get(papas, headers=other)
    assert (r.status_code, r.json()["code"]) == (404, "user_not_found")
    assert client.get(papas).status_code == 401
    assert client.put("/me/avatar", content=JPEG).status_code == 401


def test_must_be_a_small_jpeg(client, papa):
    assert put(client, papa, b"<svg onload=alert(1)>").json()["code"] == "photo_not_jpeg"
    assert put(client, papa, JPEG + b"0" * MAX_PHOTO_BYTES).json()["code"] == "photo_too_big"
    assert client.get("/me", headers=papa).json()["avatar_at"] is None


def test_clearing_statistics_keeps_it(client, papa):
    put(client, papa)
    client.delete("/me/statistics", params={"achievements": True}, headers=papa)
    assert client.get(url(client, papa), headers=papa).content == JPEG
