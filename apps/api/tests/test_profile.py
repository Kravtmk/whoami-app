import pytest

from tests.conftest import register


@pytest.fixture
def lili(client, papa):
    body = {"name": "Лили", "login": "lili", "password": "12345678", "language": "en"}
    assert client.post("/household/members", json=body, headers=papa).status_code == 201
    r = client.post("/auth/login", data={"username": "lili", "password": "12345678"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def profile(client, headers, user_id=None):
    params = {"user_id": user_id} if user_id else {}
    r = client.get("/profile", params=params, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def answer(client, headers, test, item, status):
    r = client.put(f"/tests/{test}/items/{item}", json={"status": status}, headers=headers)
    assert r.status_code == 200, r.text


def log_day(client, headers, day):
    role = client.get("/roles", headers=headers).json()[0]["id"]
    body = {"role_id": role, "minutes": 60}
    assert client.post(f"/days/{day}/segments", json=body, headers=headers).status_code == 201


def my_id(client, headers):
    return client.get("/me", headers=headers).json()["id"]


def test_new_profile_is_foggy_and_closed(client, papa):
    p = profile(client, papa)
    assert (p["figure"], p["clarity"], p["skills_shared"], p["skills"]) == ("shadow", 0, False, [])


def test_pick_figure_keeps_the_rest(client, papa):
    client.patch("/profile", json={"skills_shared": True}, headers=papa)
    p = client.patch("/profile", json={"figure": "samurai"}, headers=papa).json()
    assert (p["figure"], p["skills_shared"]) == ("samurai", True)
    assert client.patch("/profile", json={"figure": "ninja"}, headers=papa).status_code == 422


def test_best_result_of_every_exercise(client, papa):
    answer(client, papa, "body", "body-pushup-30", "proven")
    answer(client, papa, "body", "body-pullup-5", "proven")
    answer(client, papa, "body", "body-squat-0", "claimed")  # «ни разу» — не навык
    answer(client, papa, "body", "body-bench-150", "claimed")
    answer(client, papa, "body", "body-plank-60", "proven")  # тянет за собой 15 и 30 сек.
    answer(client, papa, "body", "body-plank-120", "claimed")  # проверенное важнее слов
    answer(client, papa, "it", "it-linux", "claimed")
    answer(
        client, papa, "hands", client.get("/tests", headers=papa).json()[2]["items"][0]["id"], "no"
    )
    answer(client, papa, "father", "father-read", "claimed")  # у списка привычек нет ступеней
    skills = profile(client, papa)["skills"]
    # сначала проверенные, самые редкие сверху
    assert [(s["item_id"], s["status"]) for s in skills] == [
        ("body-pullup-5", "proven"),
        ("body-pushup-30", "proven"),
        ("body-plank-60", "proven"),
        ("body-bench-150", "claimed"),
        ("it-linux", "claimed"),
    ]
    # группа названа вместе с упражнением, доля — «столько или больше»
    assert (skills[1]["title"], skills[1]["share"]) == ("Отжимания от пола: 31–50 раз", 25)


def test_separate_skills_do_not_hide_each_other(client, papa):
    answer(client, papa, "languages", "lang-it", "proven")
    answer(client, papa, "languages", "lang-uk", "proven")
    skills = profile(client, papa)["skills"]
    assert [s["title"] for s in skills] == ["Украинский", "Итальянский"]
    assert {s["group"] for s in skills} == {"Другие языки: поддержу разговор"}


def test_family_sees_skills_only_when_opened(client, papa, lili):
    papa_id = my_id(client, papa)
    answer(client, papa, "body", "body-pushup-30", "proven")
    seen = profile(client, lili, papa_id)
    assert (seen["skills"], seen["clarity"]) == (None, 0)  # дымка тоже не выдаёт тесты
    client.patch("/profile", json={"skills_shared": True}, headers=papa)
    seen = profile(client, lili, papa_id)
    assert seen["skills"][0]["test_title"] == "Body"  # на языке того, кто смотрит
    assert seen["clarity"] > 0
    client.patch("/profile", json={"skills_shared": False}, headers=papa)
    assert profile(client, lili, papa_id)["skills"] is None


def test_income_is_never_shown(client, papa, lili):
    client.patch("/profile", json={"skills_shared": True}, headers=papa)
    answer(client, papa, "income", "income-home-1000-2000", "claimed")
    for p in (profile(client, papa), profile(client, lili, my_id(client, papa))):
        assert (p["skills"], p["clarity"]) == ([], 0)


def test_other_household_is_closed(client, papa):
    other = register(client, login="mama", household="Другая", name="Мама")
    r = client.get("/profile", params={"user_id": my_id(client, papa)}, headers=other)
    assert r.status_code == 404
    assert client.get("/profile").status_code == 401


def test_haze_clears_with_days_and_tests(client, papa):
    for d in range(1, 8):
        log_day(client, papa, f"2026-11-{d:02}")
    log_day(client, papa, "2026-11-01")  # второй отрезок дня не считается отдельно
    assert profile(client, papa)["clarity"] == 0.25
    answer(client, papa, "body", "body-plank-30", "no")  # «нет» — тоже известно
    answer(client, papa, "it", "it-linux", "claimed")
    assert profile(client, papa)["clarity"] == 0.5
