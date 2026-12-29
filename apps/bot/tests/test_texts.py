import re

import pytest

from bot import texts
from bot.i18n import EN, IT, LANGUAGES, RU, pick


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
        ("1 hour 30 minutes", 90),
        ("2 hrs", 120),
        ("1h15", 75),
        ("45 mins", 45),
        ("1 ora 30 minuti", 90),
        ("2 ore", 120),
        ("1 minuto", 1),
    ],
)
def test_parse_minutes(raw, minutes):
    assert texts.parse_minutes(raw) == minutes


@pytest.mark.parametrize("raw", ["", "abc", "0", "25ч", "1.5", "-5", "1ч ч"])
def test_parse_minutes_rejects(raw):
    assert texts.parse_minutes(raw) is None


def test_fmt_minutes():
    assert texts.fmt_minutes(RU, 45) == "45 мин"
    assert texts.fmt_minutes(RU, 120) == "2 ч"
    assert texts.fmt_minutes(RU, 90) == "1 ч 30 мин"
    assert texts.fmt_minutes(EN, 90) == texts.fmt_minutes(IT, 90) == "1 h 30 min"


ME = {"name": "Папа", "login": "papa"}


def test_day_summary():
    day = {
        "day": "2026-12-20",
        "tracked_minutes": 690,
        "unaccounted_minutes": 750,
        "segments": [
            {"role_name": "Сон", "category": None, "note": None, "minutes": 450},
            {"role_name": "Дети", "category": None, "note": None, "minutes": 200},
            {"role_name": "Дети", "category": None, "note": None, "minutes": 40},
            {"role_name": None, "category": "life", "note": "у друзей", "minutes": 60},
            {"role_name": None, "category": "life", "note": None, "minutes": 30},
        ],
        "highlights": [{"text": "50 отжиманий"}],
    }
    out = texts.day_summary(RU, day, ME)
    assert out.startswith("Аккаунт: Папа (логин papa)")
    assert "Сон: 7 ч 30 мин" in out
    assert "Дети: 4 ч" in out
    assert "Семья и близкие (у друзей): 1 ч" in out
    assert "Семья и близкие: 30 мин" in out
    assert "Остальное: 12 ч 30 мин" in out
    assert "• 50 отжиманий" in out


def test_wheel_summary_has_no_judgement():
    wheel = {
        "period": "week",
        "start": "2026-12-14",
        "end": "2026-12-20",
        "tracked_minutes": 600,
        "days": 7,
        "counted_days": 1,
        "rest_minutes": 840,
        "rest_share": 0.5833,
        "outside_wheel_minutes": 0,
        "no_role": [{"category": "life", "minutes": 240, "share": 0.1667}],
        "roles": [
            {"name": "Сон", "minutes": 450, "share": 0.3125, "sleeping": False},
            {"name": "DevOps", "minutes": 150, "share": 0.1042, "sleeping": False},
            {"name": "Муж", "minutes": 0, "share": 0.0, "sleeping": True},
        ],
    }
    out = texts.wheel_summary(RU, wheel)
    assert out.splitlines()[1].endswith("Сон · 7 ч 30 мин")
    assert "Муж: спит" in out
    assert "17% Семья и близкие, без роли · 4 ч" in out
    assert "58% Остальное · 14 ч" in out
    assert "Дней с записями: 1 из 7" in out
    for word in ("молодец", "плохо", "хорошо", "цель"):
        assert word not in out.lower()


@pytest.mark.parametrize("t", LANGUAGES.values(), ids=LANGUAGES.keys())
def test_every_phrase_takes_the_same_values(t):
    """Забытая или лишняя {подстановка} в переводе сломала бы сообщение."""
    for name, text in (vars(EN) | {"game": None}).items():
        if name == "game":  # проверяет test_game.py
            continue
        translated = getattr(t, name)
        if isinstance(text, dict):
            assert translated.keys() == text.keys()
            assert all(translated.values())
        else:
            assert translated
            assert set(re.findall(r"{\w+}", translated)) == set(re.findall(r"{\w+}", text)), name


def test_buttons_work_in_any_language():
    assert [
        texts.button(x)
        for x in ("Log time", "Сегодня", "Settimana", "Тесты", "Роли", "Account", "?")
    ] == [
        "log",
        "today",
        "week",
        "tests",
        "roles",
        "account",
        None,
    ]


def test_pick_falls_back_to_english():
    assert [pick(x) for x in ("ru", "it-IT", "de", None)] == ["ru", "it", "en", "en"]


def test_messages_in_english_and_italian():
    day = {"day": "2026-12-20", "tracked_minutes": 60, "unaccounted_minutes": 1380}
    day |= {"segments": [], "highlights": []}
    assert "Nothing logged yet." in texts.day_summary(EN, day, ME)
    assert "Il resto: 23 h" in texts.day_summary(IT, day, ME)
    assert texts.logged(EN, "Sleep", 60, day) == (
        "Logged: Sleep, 1 h.\nToday: 1 h logged, 23 h for the rest."
    )


def test_roles_are_grouped_by_status():
    roles = [
        {"name": "Сон", "category": "sleep", "status": "on"},
        {"name": "Геймер", "category": "leisure", "status": "off"},
        {"name": "Папа", "category": "life", "status": "on"},
    ]
    out = texts.roles_summary(RU, roles).splitlines()
    assert out.index("• Сон") < out.index("• Папа · Семья и близкие")
    assert out.index("• Папа · Семья и близкие") < out.index("• Геймер · Досуг")
    assert not any("Пауза" in line for line in out)  # пустую группу не показываем
    assert out[-1] == RU.roles_hint
    assert texts.roles_summary(RU, roles[:1]).endswith(RU.no_own_roles)


@pytest.mark.parametrize("t", LANGUAGES.values(), ids=LANGUAGES.keys())
def test_start_shows_the_account(t):
    out = texts.start_linked(t, ME)
    assert "Папа" in out.splitlines()[0]
    assert "papa" in out.splitlines()[0]
    assert "{" not in out
