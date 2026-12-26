"""Время без роли: в записи вместо роли стоит категория («Семья и близкие», были у друзей)."""

from uuid import uuid4

import pytest

from .test_days import make_role, sleep_role

DAY = "2026-12-20"


def log(client, who, minutes=240, **body):
    return client.post(
        f"/days/{DAY}/segments", headers=who, json={"minutes": minutes, "source": "web", **body}
    )


def test_log_a_category_with_a_note(client, papa):
    r = log(client, papa, category="life", note="были у друзей")
    assert r.status_code == 201, r.text
    seg = r.json()["segments"][0]
    assert (seg["role_id"], seg["role_name"], seg["category"]) == (None, None, "life")
    assert seg["note"] == "были у друзей"
    assert client.get(f"/days?since={DAY}", headers=papa).json() == [r.json()]
    client.delete(f"/days/{DAY}/segments/{seg['id']}", headers=papa)
    assert client.get(f"/days/{DAY}", headers=papa).json()["tracked_minutes"] == 0


@pytest.mark.parametrize("both", [True, False])
def test_needs_a_role_or_a_category_but_not_both(client, papa, both):
    body = {"role_id": sleep_role(client, papa), "category": "life"} if both else {}
    r = log(client, papa, **body)
    assert r.status_code == 422
    assert r.json()["detail"][0]["msg"] == "нужна либо роль, либо категория"
    assert log(client, papa, category="friends").status_code == 422


def test_retry_and_full_day_work_the_same(client, papa):
    body = {"category": "life", "client_id": str(uuid4())}
    first = log(client, papa, 800, **body)
    assert log(client, papa, 800, **body).json() == first.json()
    assert log(client, papa, 800, category="body").status_code == 409


def test_wheel_keeps_it_apart_from_roles(client, papa):
    husband = make_role(client, papa, "Муж", "life")
    paused = make_role(client, papa, "Код", "work", status="paused")
    log(client, papa, 60, role_id=husband)
    log(client, papa, 30, role_id=paused)
    log(client, papa, 200, category="life")
    log(client, papa, 40, category="life")
    log(client, papa, 90, category="body")
    w = client.get(f"/wheel?period=day&date={DAY}", headers=papa).json()
    assert w["no_role"] == [
        {"category": "life", "minutes": 240, "share": round(240 / 1440, 4)},
        {"category": "body", "minutes": 90, "share": round(90 / 1440, 4)},
    ]
    assert w["tracked_minutes"] == 420
    assert w["outside_wheel_minutes"] == 30  # только пауза
    inside = sum(r["minutes"] for r in w["roles"]) + 240 + 90
    assert inside + w["outside_wheel_minutes"] + w["rest_minutes"] == 1440


def test_sheet_shows_it_after_roles(client, papa):
    log(client, papa, 240, category="life")
    sleep = sleep_role(client, papa)
    log(client, papa, 480, role_id=sleep)
    days = client.get(f"/sheet?date={DAY}", headers=papa).json()["days"]
    assert days[0]["time"] == [
        {"role_id": sleep, "category": None, "minutes": 480},
        {"role_id": None, "category": "life", "minutes": 240},
    ]
