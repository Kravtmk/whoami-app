def make_role(client, headers, name, category="other", status="on"):
    r = client.post(
        "/roles", headers=headers, json={"name": name, "category": category, "status": status}
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def sleep_role(client, headers):
    return client.get("/roles", headers=headers).json()[0]["id"]


def test_role_crud(client, papa):
    rid = make_role(client, papa, "DevOps", "work")
    assert client.post("/roles", headers=papa, json={"name": "DevOps"}).status_code == 409

    r = client.patch(f"/roles/{rid}", headers=papa, json={"status": "paused", "color": "#3366ff"})
    assert r.json()["status"] == "paused"
    assert r.json()["color"] == "#3366ff"

    assert client.delete(f"/roles/{rid}", headers=papa).status_code == 204
    assert client.patch(f"/roles/{rid}", headers=papa, json={"sort": 1}).status_code == 404


def test_role_with_time_cannot_be_deleted(client, papa):
    rid = make_role(client, papa, "Спорт", "body")
    client.post("/days/2026-12-01/segments", headers=papa, json={"role_id": rid, "minutes": 30})
    assert client.delete(f"/roles/{rid}", headers=papa).status_code == 409


def test_day_flow(client, papa):
    sleep = sleep_role(client, papa)
    kids = make_role(client, papa, "Дети", "life")

    r = client.post(
        "/days/2026-12-20/segments",
        headers=papa,
        json={"role_id": sleep, "minutes": 450, "source": "web"},
    )
    assert r.status_code == 201
    r = client.post(
        "/days/2026-12-20/segments",
        headers=papa,
        json={"role_id": kids, "minutes": 240, "note": "зоопарк"},
    )
    day = r.json()
    assert day["tracked_minutes"] == 690
    assert day["unaccounted_minutes"] == 750
    assert [s["role_name"] for s in day["segments"]] == ["Сон", "Дети"]

    h = client.post(
        "/days/2026-12-20/highlights", headers=papa, json={"text": "50 отжиманий"}
    ).json()
    day = client.get("/days/2026-12-20", headers=papa).json()
    assert day["highlights"][0]["text"] == "50 отжиманий"

    seg_id = day["segments"][1]["id"]
    assert client.delete(f"/days/2026-12-20/segments/{seg_id}", headers=papa).status_code == 204
    assert client.delete(f"/days/2026-12-20/highlights/{h['id']}", headers=papa).status_code == 204
    day = client.get("/days/2026-12-20", headers=papa).json()
    assert day["tracked_minutes"] == 450
    assert day["highlights"] == []


def test_empty_day_is_fine(client, papa):
    day = client.get("/days/today", headers=papa).json()
    assert day["tracked_minutes"] == 0
    assert day["unaccounted_minutes"] == 1440


def test_day_cannot_exceed_1440(client, papa):
    sleep = sleep_role(client, papa)
    url = "/days/2026-12-20/segments"
    assert (
        client.post(url, headers=papa, json={"role_id": sleep, "minutes": 1400}).status_code == 201
    )
    r = client.post(url, headers=papa, json={"role_id": sleep, "minutes": 41})
    assert r.status_code == 409
    assert client.post(url, headers=papa, json={"role_id": sleep, "minutes": 40}).status_code == 201


def test_off_role_rejects_time(client, papa):
    rid = make_role(client, papa, "Охота", status="off")
    r = client.post("/days/today/segments", headers=papa, json={"role_id": rid, "minutes": 10})
    assert r.status_code == 409


def test_cannot_log_to_someone_elses_role(client, papa):
    from tests.conftest import register

    mama = register(client, login="mama", household="Другая")
    mama_role = sleep_role(client, mama)
    r = client.post("/days/today/segments", headers=papa, json={"role_id": mama_role, "minutes": 5})
    assert r.status_code == 404


def test_bad_date(client, papa):
    assert client.get("/days/2026-13-40", headers=papa).status_code == 422


def test_business_metrics(client, papa):
    sleep = sleep_role(client, papa)
    client.post(
        "/days/today/segments",
        headers=papa,
        json={"role_id": sleep, "minutes": 60, "source": "bot"},
    )
    text = client.get("/metrics").text
    assert 'whoami_segments_created_total{source="bot"}' in text
    assert 'whoami_minutes_logged_total{category="body"}' in text


def test_growth_category(client, papa):
    make_role(client, papa, "Студент", category="growth")
    cats = {r["name"]: r["category"] for r in client.get("/roles", headers=papa).json()}
    assert cats["Студент"] == "growth"
    bad = client.post("/roles", headers=papa, json={"name": "X", "category": "nope"})
    assert bad.status_code == 422
