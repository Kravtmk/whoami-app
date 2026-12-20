import pytest

from bot import texts


@pytest.mark.parametrize(
    ("raw", "minutes"),
    [
        ("90", 90),
        ("1:30", 90),
        ("1ч30", 90),
        ("1ч 30м", 90),
        ("1 час 30 минут", 90),
        ("2ч", 120),
        ("2h", 120),
        ("45 мин", 45),
        ("1.5ч", 90),
        ("1,5 ч", 90),
        ("24ч", 1440),
    ],
)
def test_parse_minutes(raw, minutes):
    assert texts.parse_minutes(raw) == minutes


@pytest.mark.parametrize("raw", ["", "abc", "0", "25ч", "1.5", "-5", "1ч ч"])
def test_parse_minutes_rejects(raw):
    assert texts.parse_minutes(raw) is None


def test_fmt_minutes():
    assert texts.fmt_minutes(45) == "45 мин"
    assert texts.fmt_minutes(120) == "2 ч"
    assert texts.fmt_minutes(90) == "1 ч 30 мин"


def test_day_summary():
    day = {
        "day": "2026-12-20",
        "tracked_minutes": 690,
        "unaccounted_minutes": 750,
        "segments": [
            {"role_name": "Сон", "minutes": 450},
            {"role_name": "Дети", "minutes": 200},
            {"role_name": "Дети", "minutes": 40},
        ],
        "highlights": [{"text": "50 отжиманий"}],
    }
    out = texts.day_summary(day)
    assert "Сон: 7 ч 30 мин" in out
    assert "Дети: 4 ч" in out
    assert "Не учтено: 12 ч 30 мин" in out
    assert "• 50 отжиманий" in out


def test_wheel_summary_has_no_judgement():
    wheel = {
        "period": "week",
        "start": "2026-12-14",
        "end": "2026-12-20",
        "tracked_minutes": 600,
        "unaccounted_minutes": 9480,
        "outside_wheel_minutes": 0,
        "roles": [
            {"name": "Сон", "minutes": 450, "share_of_tracked": 0.75, "sleeping": False},
            {"name": "DevOps", "minutes": 150, "share_of_tracked": 0.25, "sleeping": False},
            {"name": "Муж", "minutes": 0, "share_of_tracked": 0.0, "sleeping": True},
        ],
    }
    out = texts.wheel_summary(wheel)
    assert out.splitlines()[1].endswith("Сон · 7 ч 30 мин")
    assert "Муж: спит" in out
    for word in ("молодец", "плохо", "хорошо", "цель"):
        assert word not in out.lower()
