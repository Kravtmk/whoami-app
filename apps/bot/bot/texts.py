"""Тексты и разбор ввода. Чистые функции без Telegram: их легко тестировать.

Правило проекта: никаких оценок. Только факты: сколько, где, что не учтено.
"""

import re

BTN_LOG = "Внести время"
BTN_TODAY = "Сегодня"
BTN_WEEK = "Неделя"

MINUTE_PRESETS = [15, 30, 45, 60, 90, 120, 180, 240, 360, 480]

PERIOD_TITLES = {"day": "День", "week": "Неделя", "month": "Месяц", "year": "Год"}

_DURATION = re.compile(
    r"^\s*(?:(?P<h>\d+(?:[.,]\d+)?)\s*(?:ч|час[а-я]*|h)\s*)?"
    r"(?:(?P<m>\d+)\s*(?:м|мин[а-я]*|m)?\s*)?$",
    re.IGNORECASE,
)
_CLOCK = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")


def parse_minutes(text: str) -> int | None:
    """«90», «1:30», «1ч30», «1ч 30м», «2ч», «45 мин», «1.5ч» -> минуты. Иначе None."""
    text = text.strip().lower()
    if not text:
        return None
    clock = _CLOCK.match(text)
    if clock:
        minutes = int(clock[1]) * 60 + int(clock[2])
    else:
        m = _DURATION.match(text)
        if not m or not (m["h"] or m["m"]):
            return None
        hours = float(m["h"].replace(",", ".")) if m["h"] else 0.0
        minutes = round(hours * 60) + (int(m["m"]) if m["m"] else 0)
    return minutes if 0 < minutes <= 1440 else None


def fmt_minutes(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    if h and m:
        return f"{h} ч {m} мин"
    if h:
        return f"{h} ч"
    return f"{m} мин"


def bar(share: float, width: int = 10) -> str:
    filled = round(share * width)
    return "█" * filled + "░" * (width - filled)


def start_unlinked(web_url: str) -> str:
    return (
        "Привет! Это «Кто Я»: здесь видно, на что уходит твоё время по ролям.\n\n"
        "Чтобы начать, привяжи аккаунт:\n"
        f"1. Открой {web_url} и войди.\n"
        "2. Во вкладке «Семья» нажми «Получить код для бота».\n"
        "3. Пришли мне: /link 123456"
    )


def start_linked(name: str) -> str:
    return (
        f"{name}, ты на связи.\n\n"
        f"«{BTN_LOG}» — внести время по роли\n"
        f"«{BTN_TODAY}» — что уже внесено за день\n"
        f"«{BTN_WEEK}» — колесо за неделю\n\n"
        "Ещё: /month, /hl текст — хайлайт дня, /undo — убрать последний отрезок."
    )


def day_summary(day: dict) -> str:
    lines = [f"{day['day']}"]
    if not day["segments"]:
        lines.append("Пока ничего не внесено.")
    else:
        totals: dict[str, int] = {}
        for s in day["segments"]:
            totals[s["role_name"]] = totals.get(s["role_name"], 0) + s["minutes"]
        for name, minutes in sorted(totals.items(), key=lambda kv: -kv[1]):
            lines.append(f"{name}: {fmt_minutes(minutes)}")
    lines.append("")
    lines.append(f"Учтено: {fmt_minutes(day['tracked_minutes'])}")
    if day["unaccounted_minutes"]:
        lines.append(f"Не учтено: {fmt_minutes(day['unaccounted_minutes'])}")
    if day["highlights"]:
        lines.append("")
        lines.append("Хайлайты:")
        lines.extend(f"• {h['text']}" for h in day["highlights"])
    return "\n".join(lines)


def wheel_summary(wheel: dict) -> str:
    title = PERIOD_TITLES.get(wheel["period"], wheel["period"])
    lines = [f"{title}: {wheel['start']} — {wheel['end']}"]
    if not wheel["tracked_minutes"]:
        lines.append("За период ничего не внесено.")
        return "\n".join(lines)
    for r in sorted(wheel["roles"], key=lambda r: -r["minutes"]):
        if r["sleeping"]:
            lines.append(f"{r['name']}: спит")
            continue
        pct = round(r["share_of_tracked"] * 100)
        lines.append(
            f"{bar(r['share_of_tracked'])} {pct}% {r['name']} · {fmt_minutes(r['minutes'])}"
        )
    lines.append("")
    lines.append(f"Учтено: {fmt_minutes(wheel['tracked_minutes'])}")
    if wheel["outside_wheel_minutes"]:
        lines.append(f"На ролях на паузе: {fmt_minutes(wheel['outside_wheel_minutes'])}")
    lines.append(f"Не учтено: {fmt_minutes(wheel['unaccounted_minutes'])}")
    return "\n".join(lines)


def logged(role_name: str, minutes: int, day: dict) -> str:
    return (
        f"Записал: {role_name} — {fmt_minutes(minutes)}.\n"
        f"За день учтено {fmt_minutes(day['tracked_minutes'])}, "
        f"не учтено {fmt_minutes(day['unaccounted_minutes'])}."
    )


UNKNOWN = f"Не понял. Нажми «{BTN_LOG}» или просто напиши минуты, например 60 или 1:30."

REMINDER = f"За сегодня пока ничего не внесено. Если хочешь, нажми «{BTN_LOG}»."
