"""Записи, сделанные без сервера: повтор запроса и копия дней для телефона."""

from uuid import uuid4

from .conftest import register

DAY = "2026-12-20"


def _role(client, who, name="Папа", **extra):
    return client.post("/roles", headers=who, json={"name": name, **extra})


def test_segment_retry_is_not_counted_twice(client, papa):
    role = _role(client, papa).json()["id"]
    body = {"role_id": role, "minutes": 800, "client_id": str(uuid4())}
    first = client.post(f"/days/{DAY}/segments", headers=papa, json=body)
    assert first.json()["segments"][0]["client_id"] == body["client_id"]
    # второй раз 800 минут в сутки не влезли бы, и роль уже выключена: повтор всё равно принят
    client.patch(f"/roles/{role}", headers=papa, json={"status": "off"})
    again = client.post(f"/days/{DAY}/segments", headers=papa, json=body)
    assert again.status_code == 201
    assert again.json() == first.json()


def test_entries_without_client_id_are_separate(client, papa):
    role = _role(client, papa).json()["id"]
    for _ in range(2):
        r = client.post(
            f"/days/{DAY}/segments", headers=papa, json={"role_id": role, "minutes": 30}
        )
    assert r.json()["tracked_minutes"] == 60


def test_highlight_and_role_retry(client, papa):
    h = {"text": "50 отжиманий", "client_id": str(uuid4())}
    ids = {
        client.post(f"/days/{DAY}/highlights", headers=papa, json=h).json()["id"] for _ in range(2)
    }
    assert len(ids) == 1
    key = str(uuid4())
    a, b = (_role(client, papa, client_id=key) for _ in range(2))
    assert (a.status_code, b.status_code) == (201, 201)
    assert a.json() == b.json()
    # а другая роль с тем же именем — по-прежнему ошибка
    assert _role(client, papa, client_id=str(uuid4())).status_code == 409


def test_days_since(client, papa):
    role = _role(client, papa).json()["id"]
    for day in ("2026-12-01", "2026-12-20"):
        client.post(f"/days/{day}/segments", headers=papa, json={"role_id": role, "minutes": 60})
    client.post("/days/2026-12-21/highlights", headers=papa, json={"text": "бэкап"})
    # пустой день: запись добавили и убрали
    r = client.post("/days/2026-12-22/highlights", headers=papa, json={"text": "ошибка"})
    client.delete(f"/days/2026-12-22/highlights/{r.json()['id']}", headers=papa)

    days = client.get("/days?since=2026-12-20", headers=papa).json()
    assert [d["day"] for d in days] == ["2026-12-20", "2026-12-21"]
    assert days[0] == client.get("/days/2026-12-20", headers=papa).json()

    other = register(client, login="chuzhoy", household="Другие")
    assert client.get("/days?since=2026-01-01", headers=other).json() == []
    assert client.get("/days", headers=papa).status_code == 422
