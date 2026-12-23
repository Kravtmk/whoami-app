from datetime import date

import pytest

from app.routers.achievements import MAX_PHOTO_BYTES
from tests.test_days import sleep_role
from tests.test_profile import answer, lili  # noqa: F401 — фикстура

JPEG = b"\xff\xd8\xff\xe0" + b"photo" * 10


def add(client, headers, **body):
    r = client.post("/achievements", json={"title": "Жим штанги 150 кг"} | body, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def put_photo(client, headers, id_, data=JPEG, mime="image/jpeg"):
    headers = {**headers, "Content-Type": mime}
    return client.put(f"/achievements/{id_}/photo", content=data, headers=headers)


def titles(client, headers):
    return [a["title"] for a in client.get("/achievements", headers=headers).json()]


def test_past_results_newest_first(client, papa):
    add(client, papa, title="Когда-то")
    add(client, papa, title="Давно", year=2016)
    add(client, papa, title="Май", year=2026, month=5)
    add(client, papa, title="Год", year=2026)
    assert titles(client, papa) == ["Май", "Год", "Давно", "Когда-то"]


def test_change_and_delete(client, papa):
    a = add(client, papa, year=2016, note="В зале")
    url = f"/achievements/{a['id']}"
    r = client.put(url, json={"title": "Жим 155 кг", "year": 2015, "month": 3}, headers=papa)
    assert r.json() == a | {"title": "Жим 155 кг", "year": 2015, "month": 3, "note": ""}
    put_photo(client, papa, a["id"])
    assert client.delete(url, headers=papa).status_code == 204
    assert titles(client, papa) == []
    assert client.get(url + "/photo", headers=papa).status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"title": ""},
        {"month": 5},
        {"year": date.today().year + 1},
        {"year": 1899},
        {"year": 2016, "month": 13},
    ],
)
def test_wrong_fields(client, papa, body):
    r = client.post("/achievements", json={"title": "Жим"} | body, headers=papa)
    assert r.status_code == 422


def test_photo(client, papa):
    a = add(client, papa)
    url = f"/achievements/{a['id']}/photo"
    assert a["photo_at"] is None
    assert client.get(url, headers=papa).status_code == 404
    assert put_photo(client, papa, a["id"]).json()["photo_at"]
    r = client.get(url, headers=papa)
    assert (r.content, r.headers["content-type"]) == (JPEG, "image/jpeg")
    assert put_photo(client, papa, a["id"], JPEG + b"2").status_code == 200  # замена
    assert client.get(url, headers=papa).content == JPEG + b"2"
    assert client.get("/achievements", headers=papa).json()[0]["photo_at"]
    assert client.delete(url, headers=papa).status_code == 204
    assert client.get("/achievements", headers=papa).json()[0]["photo_at"] is None


def test_photo_must_be_a_small_jpeg(client, papa):
    a = add(client, papa)
    svg = put_photo(client, papa, a["id"], b"<svg onload=alert(1)>")
    assert (svg.status_code, svg.json()["code"]) == (415, "photo_not_jpeg")
    big = put_photo(client, papa, a["id"], JPEG + b"0" * MAX_PHOTO_BYTES)
    assert (big.status_code, big.json()["code"]) == (413, "photo_too_big")


def test_only_mine(client, papa, lili):  # noqa: F811
    a = add(client, papa)
    put_photo(client, papa, a["id"])
    url = f"/achievements/{a['id']}"
    assert titles(client, lili) == []
    assert client.get(url + "/photo", headers=lili).status_code == 404
    assert put_photo(client, lili, a["id"]).status_code == 404
    assert client.put(url, json={"title": "x"}, headers=lili).status_code == 404
    assert client.delete(url, headers=lili).status_code == 404
    assert client.get("/achievements").status_code == 401


def fill(client, headers):
    role = sleep_role(client, headers)
    client.patch(f"/roles/{role}", json={"ideal": 33}, headers=headers)
    for day in ("2026-12-19", "2026-12-20"):
        body = {"role_id": role, "minutes": 60}
        client.post(f"/days/{day}/segments", json=body, headers=headers)
    client.post("/days/2026-12-20/highlights", json={"text": "Бред"}, headers=headers)
    answer(client, headers, "it", "it-linux", "claimed")
    put_photo(client, headers, add(client, headers)["id"])


def state(client, headers):
    tests = client.get("/tests", headers=headers).json()
    year = {"period": "year", "date": "2026-12-20"}
    return (
        client.get("/wheel", params=year, headers=headers).json()["tracked_minutes"],
        len(client.get("/days/2026-12-20", headers=headers).json()["highlights"]),
        sum(i["status"] is not None for t in tests for i in t["items"]),
        len(titles(client, headers)),
    )


def test_clear_only_my_statistics(client, papa, lili):  # noqa: F811
    fill(client, papa)
    fill(client, lili)
    r = client.delete("/me/statistics", headers=papa)
    assert r.json() == {"days": 2, "answers": 1, "achievements": 0}
    assert state(client, papa) == (0, 0, 0, 1)
    assert client.get("/roles", headers=papa).json()[0]["ideal"] == 33
    assert state(client, lili) == (120, 1, 1, 1)

    r = client.delete("/me/statistics", params={"achievements": True}, headers=papa)
    assert r.json() == {"days": 0, "answers": 0, "achievements": 1}
    assert state(client, papa) == (0, 0, 0, 0)
    assert state(client, lili) == (120, 1, 1, 1)
    assert client.delete("/me/statistics").status_code == 401
