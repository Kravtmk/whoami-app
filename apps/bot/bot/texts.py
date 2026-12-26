"""Сборка сообщений и разбор ввода. Чистые функции без Telegram: их легко тестировать.

Сами фразы на трёх языках лежат в i18n.py.
"""

import re

from .i18n import LANGUAGES, Texts

ROLE_NAME_MAX = 50  # как в API
STATUS_MARKS = {"on": "●", "paused": "◐", "off": "○"}
MINUTE_PRESETS = [15, 30, 45, 60, 90, 120, 180, 240, 360, 480]

# Понимаем все три языка сразу: человек может писать не на том, на котором показан бот
_DURATION = re.compile(
    r"^\s*(?:(?P<h>\d+(?:[.,]\d+)?)\s*(?:час[а-я]*|ч|hours?|hrs?|h|or[ae])\s*)?"
    r"(?:(?P<m>\d+)\s*(?:мин[а-я]*|м|minut(?:es?|[oi])|mins?|m)?\s*)?$",
    re.IGNORECASE,
)
_CLOCK = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")


def button(text: str) -> str | None:
    """Какая кнопка меню нажата. На любом языке: клавиатура могла остаться прежней."""
    for t in LANGUAGES.values():
        labels = {
            t.btn_log: "log",
            t.btn_today: "today",
            t.btn_week: "week",
            t.btn_tests: "tests",
            t.btn_roles: "roles",
            t.btn_account: "account",
        }
        if text in labels:
            return labels[text]
    return None


def parse_minutes(text: str) -> int | None:
    """«90», «1:30», «1ч30», «2 hours», «1 ora 15», «45 мин», «1.5h» -> минуты. Иначе None."""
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


def fmt_minutes(t: Texts, minutes: int) -> str:
    h, m = divmod(minutes, 60)
    if h and m:
        return f"{h} {t.hours} {m} {t.minutes}"
    if h:
        return f"{h} {t.hours}"
    return f"{m} {t.minutes}"


def bar(share: float, width: int = 10) -> str:
    filled = round(share * width)
    return "█" * filled + "░" * (width - filled)


def account_line(t: Texts, me: dict) -> str:
    return t.account_line.format(name=me["name"], login=me["login"])


def start_linked(t: Texts, me: dict) -> str:
    return t.start_linked.format(
        account=account_line(t, me),
        log=t.btn_log,
        today=t.btn_today,
        week=t.btn_week,
        tests=t.btn_tests,
        roles=t.btn_roles,
        account_btn=t.btn_account,
    )


def role_button(role: dict) -> str:
    return f"{STATUS_MARKS[role['status']]} {role['name']}"


def roles_summary(t: Texts, roles: list[dict]) -> str:
    """Роли по группам: включены, на паузе, выключены. Пустые группы не показываем."""
    lines = [t.roles_title]
    for status, title in t.statuses.items():
        group = [r for r in roles if r["status"] == status]
        if not group:
            continue
        lines += ["", f"{STATUS_MARKS[status]} {title}: {t.status_help[status]}"]
        for r in group:
            category = t.categories.get(r["category"], r["category"])
            lines.append(f"• {r['name']}" + ("" if category == r["name"] else f" · {category}"))
    lines.append("")
    no_own_roles = all(r["category"] == "sleep" for r in roles)
    lines.append(t.no_own_roles if no_own_roles else t.roles_hint)
    return "\n".join(lines)


def role_card(t: Texts, role: dict) -> str:
    card = t.role_card.format(
        role=role["name"],
        category=t.categories.get(role["category"], role["category"]),
        status=t.statuses[role["status"]],
    )
    explained = [f"{title}: {t.status_help[status]}" for status, title in t.statuses.items()]
    return "\n".join([card, "", *explained])


def free_categories(t: Texts, roles: list[dict]) -> dict[str, str]:
    """Категории для времени без роли. «Сон» не повторяем: он уже есть среди ролей."""
    taken = {r["name"].casefold() for r in roles if r["status"] != "off"}
    return {code: name for code, name in t.categories.items() if name.casefold() not in taken}


def segment_name(t: Texts, segment: dict) -> str:
    """Роль, а у времени без роли — категория."""
    return segment["role_name"] or t.categories[segment["category"]]


def day_summary(t: Texts, day: dict, me: dict) -> str:
    lines = [account_line(t, me), "", f"{day['day']}"]
    if not day["segments"]:
        lines.append(t.nothing_today)
    else:
        totals: dict[str, int] = {}
        for s in day["segments"]:
            name = segment_name(t, s) + (f" ({s['note']})" if s["note"] else "")
            totals[name] = totals.get(name, 0) + s["minutes"]
        for name, minutes in sorted(totals.items(), key=lambda kv: -kv[1]):
            lines.append(f"{name}: {fmt_minutes(t, minutes)}")
    lines.append("")
    lines.append(t.tracked.format(time=fmt_minutes(t, day["tracked_minutes"])))
    if day["unaccounted_minutes"]:
        lines.append(f"{t.rest}: {fmt_minutes(t, day['unaccounted_minutes'])}")
    if day["highlights"]:
        lines.append("")
        lines.append(t.highlights)
        lines.extend(f"• {h['text']}" for h in day["highlights"])
    return "\n".join(lines)


def wheel_summary(t: Texts, wheel: dict) -> str:
    title = t.periods.get(wheel["period"], wheel["period"])
    lines = [f"{title}: {wheel['start']} — {wheel['end']}"]
    if not wheel["tracked_minutes"]:
        lines.append(t.nothing_period)
        return "\n".join(lines)
    for r in sorted(wheel["roles"], key=lambda r: -r["minutes"]):
        if r["sleeping"]:
            lines.append(f"{r['name']}: {t.asleep}")
            continue
        pct = round(r["share"] * 100)
        lines.append(f"{bar(r['share'])} {pct}% {r['name']} · {fmt_minutes(t, r['minutes'])}")
    for c in sorted(wheel["no_role"], key=lambda c: -c["minutes"]):
        pct = round(c["share"] * 100)
        name = t.without_role.format(category=t.categories[c["category"]])
        lines.append(f"{bar(c['share'])} {pct}% {name} · {fmt_minutes(t, c['minutes'])}")
    if wheel["rest_minutes"]:
        pct = round(wheel["rest_share"] * 100)
        rest = fmt_minutes(t, wheel["rest_minutes"])
        lines.append(f"{bar(wheel['rest_share'])} {pct}% {t.rest} · {rest}")
    lines.append("")
    lines.append(t.tracked.format(time=fmt_minutes(t, wheel["tracked_minutes"])))
    if wheel["outside_wheel_minutes"]:
        lines.append(t.paused.format(time=fmt_minutes(t, wheel["outside_wheel_minutes"])))
    if wheel["period"] != "day":
        lines.append(t.counted_days.format(counted=wheel["counted_days"], days=wheel["days"]))
    return "\n".join(lines)


def logged(t: Texts, role_name: str, minutes: int, day: dict) -> str:
    return t.logged.format(
        role=role_name,
        time=fmt_minutes(t, minutes),
        tracked=fmt_minutes(t, day["tracked_minutes"]),
        rest=fmt_minutes(t, day["unaccounted_minutes"]),
    )
