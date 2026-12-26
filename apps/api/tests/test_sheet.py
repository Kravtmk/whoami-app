from tests.test_days import make_role, sleep_role
from tests.test_profile import answer, lili, my_id  # noqa: F401 — фикстура


def sheet(client, headers, **params):
    r = client.get("/sheet", params={"date": "2026-12-20", **params}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def log(client, headers, day, role, minutes):
    body = {"role_id": role, "minutes": minutes}
    assert client.post(f"/days/{day}/segments", json=body, headers=headers).status_code == 201


def time(role, minutes, category=None):
    return {"role_id": role, "category": category, "minutes": minutes}


def test_grid_is_always_12_weeks_and_period_moves_the_wheel(client, papa):
    sleep = sleep_role(client, papa)
    work = make_role(client, papa, "DevOps", "work")
    log(client, papa, "2026-09-27", sleep, 60)  # за день до первой недели
    log(client, papa, "2026-09-28", sleep, 480)
    log(client, papa, "2026-12-19", work, 100)
    log(client, papa, "2026-12-19", sleep, 420)
    log(client, papa, "2026-12-19", work, 20)
    client.post("/days/2026-12-18/highlights", json={"text": "Лео ДР"}, headers=papa)
    s = sheet(client, papa)
    assert (s["start"], s["end"], s["wheel"]["days"]) == ("2026-09-28", "2026-12-20", 84)
    assert s["days"] == [
        {"day": "2026-09-28", "time": [time(sleep, 480)], "highlights": []},
        {"day": "2026-12-18", "time": [], "highlights": ["Лео ДР"]},
        {
            "day": "2026-12-19",
            "time": [time(sleep, 420), time(work, 120)],
            "highlights": [],
        },
    ]
    month = sheet(client, papa, period="month")
    assert month["days"] == s["days"]
    assert (month["wheel"]["tracked_minutes"], month["wheel"]["counted_days"]) == (540, 1)
    assert client.get("/sheet", params={"period": "day"}, headers=papa).status_code == 422


def test_ideal_is_set_cleared_and_hidden_from_the_family(client, papa, lili):  # noqa: F811
    role = sleep_role(client, papa)
    url = f"/roles/{role}"
    assert client.patch(url, json={"ideal": 33}, headers=papa).json()["ideal"] == 33
    client.patch(url, json={"color": "#112233"}, headers=papa)
    assert sheet(client, papa)["roles"][0]["ideal"] == 33
    seen = client.get("/roles", params={"user_id": my_id(client, papa)}, headers=lili).json()
    assert (seen[0]["id"], seen[0]["ideal"]) == (role, None)
    assert client.patch(url, json={"ideal": 101}, headers=papa).status_code == 422
    assert client.patch(url, json={"ideal": None}, headers=papa).json()["ideal"] is None


def test_best_skills_without_income(client, papa):
    answer(client, papa, "income", "income-home-1000-2000", "claimed")
    answer(client, papa, "body", "body-bench-80", "claimed")
    s = sheet(client, papa)
    assert [x["test_id"] for x in s["skills"]] == ["body"]
    assert "income" not in str(s)


def test_sheet_is_only_mine(client, papa, lili):  # noqa: F811
    assert client.get("/sheet").status_code == 401
    log(client, papa, "2026-12-19", sleep_role(client, papa), 60)
    s = client.get(
        "/sheet", params={"date": "2026-12-20", "user_id": my_id(client, papa)}, headers=lili
    ).json()
    assert (s["name"], s["days"]) == ("Лили", [])
