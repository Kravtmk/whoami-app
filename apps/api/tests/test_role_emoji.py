"""Эмодзи роли: своё или пусто, тогда веб берёт его по категории."""

import pytest

from tests.test_days import make_role


def test_emoji_is_set_shown_in_the_wheel_and_cleared(client, papa):
    role = make_role(client, papa, "Время с детьми", "life")
    url = f"/roles/{role}"
    assert client.patch(url, json={"emoji": "👨‍👩‍👧‍👦"}, headers=papa).json()["emoji"] == "👨‍👩‍👧‍👦"
    client.patch(url, json={"status": "on"}, headers=papa)  # другие правки его не трогают
    wheel = client.get("/wheel?period=week&date=2026-12-17", headers=papa).json()
    seen = {r["role_id"]: r["emoji"] for r in wheel["roles"]}
    assert seen.pop(role) == "👨‍👩‍👧‍👦"
    assert set(seen.values()) == {None}  # у остальных своего нет
    assert client.patch(url, json={"emoji": None}, headers=papa).json()["emoji"] is None


@pytest.mark.parametrize("good", ["❤️", "🏋️", "🇮🇹", "👍🏽"])
def test_real_emoji_pass(client, papa, good):
    body = {"name": "Роль", "emoji": good}
    assert client.post("/roles", json=body, headers=papa).json()["emoji"] == good


@pytest.mark.parametrize("bad", ["", "abc", "7", "<b>", "😴 ", "😴" * 17])
def test_text_is_not_an_emoji(client, papa, bad):
    body = {"name": "Роль", "emoji": bad}
    assert client.post("/roles", json=body, headers=papa).status_code == 422
