"""Что именно делал: подпись к записи, сразу или потом."""

import pytest

from .conftest import register
from .test_days import make_role

DAY = "2026-12-20"


@pytest.fixture
def seg(client, papa):
    role = make_role(client, papa, "DevOps", "growth")
    r = client.post(
        f"/days/{DAY}/segments",
        headers=papa,
        json={"role_id": role, "minutes": 60, "note": "Terraform, модули"},
    )
    return r.json()["segments"][0]


def patch(client, who, seg_id, note, day=DAY):
    return client.patch(f"/days/{day}/segments/{seg_id}", headers=who, json={"note": note})


def test_note_can_be_changed_and_removed(client, papa, seg):
    assert seg["note"] == "Terraform, модули"
    r = patch(client, papa, seg["id"], "  Ansible, роли ")
    assert r.status_code == 200, r.text
    # меняется только подпись
    assert r.json()["segments"] == [{**seg, "note": "Ansible, роли"}]
    assert client.get(f"/days/{DAY}", headers=papa).json() == r.json()
    for empty in ("  ", None):
        assert patch(client, papa, seg["id"], empty).json()["segments"][0]["note"] is None


def test_only_own_entry_of_that_day(client, papa, seg):
    other = register(client, login="chuzhoy", household="Другие")
    assert patch(client, other, seg["id"], "взлом").status_code == 404
    assert patch(client, papa, seg["id"], "не тот день", day="2026-12-21").status_code == 404
    assert patch(client, papa, seg["id"], "я" * 2001).status_code == 422
    assert client.get(f"/days/{DAY}", headers=papa).json()["segments"] == [seg]


def test_family_reads_but_does_not_write(client, papa, seg):
    body = {"name": "Мама", "login": "mama", "password": "secret-pass", "timezone": "Europe/Berlin"}
    client.post("/household/members", headers=papa, json=body)
    token = client.post("/auth/login", data={"username": "mama", "password": "secret-pass"})
    mama = {"Authorization": f"Bearer {token.json()['access_token']}"}
    assert patch(client, mama, seg["id"], "чужое").status_code == 404
