"""Игра недели словами: что сделать, что сдано, сколько поставить. Чистые функции без Telegram."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from html import escape

from .i18n_game import GAME, GameTexts

DAYS = 7
TEST = 3  # номер контрольного теста в программе: к нему нужно число повторов
COIN = 100  # суммы в API в сотых долях монеты

# Те же занятия, что PLANS в web/src/templates.ts челленджей:
# (минут обычно, спрашивать ли длительность, нужен ли снимок)
PLANS = {
    "steps": (60, False, True),
    "walk": (30, True, True),
    "yoga": (30, True, True),
    "dance": (15, True, False),
    "workout": (30, True, True),
    "run": (30, True, True),
    "bike": (30, True, True),
    "swim": (30, True, True),
    "exercise": (15, True, False),
}


# прежние названия кнопок: клавиатура в чате меняется не сразу
OLD_BUTTONS = {
    "What’s today": "game_today",
    "Что сегодня": "game_today",
    "Cosa c’è oggi": "game_today",
    "Game": "game",
    "Игра": "game",
    "Gioco": "game",
    "Wallet": "game_wallet",
    "Кошелёк": "game_wallet",
    "Portafoglio": "game_wallet",
}


def button(text: str) -> str | None:
    """Какая кнопка игры нажата. На любом языке: клавиатура могла остаться прежней."""
    for g in GAME.values():
        labels = {
            g.btn_game: "game_open",
            g.btn_today: "game_today",
            g.btn_week: "game",
            g.btn_wallet: "game_wallet",
            g.btn_more: "game_more",
        }
        if text in labels:
            return labels[text]
    return OLD_BUTTONS.get(text)


# --- монеты и дни ---


def number(amount: int, decimal: str) -> str:
    return f"{amount / COIN:.2f}".rstrip("0").rstrip(".").replace(".", decimal)


def coins(g: GameTexts, amount: int, decimal: str = ",") -> str:
    one, few, many = g.coin
    n, rest = divmod(abs(amount), COIN)
    if rest:
        word = few
    elif few == many:  # в английском и итальянском две формы
        word = one if n == 1 else many
    elif n % 10 == 1 and n % 100 != 11:
        word = one
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        word = few
    else:
        word = many
    return f"{number(amount, decimal)} {word}"


def parse_coins(text: str) -> int | None:
    try:
        value = round(float(text.strip().replace(",", ".")) * COIN)
    except (ValueError, OverflowError):
        return None
    return value


def date_of(game: dict, day: int) -> date:
    return date.fromisoformat(game["start_day"]) + timedelta(days=day)


def weekday(g: GameTexts, d: date) -> str:
    return g.weekdays[d.weekday()]


def days_text(g: GameTexts, game: dict, days: list[int]) -> str:
    return ", ".join(weekday(g, date_of(game, d)) for d in sorted(days))


# --- выбор занятия ---


def usual_stake(minutes: int, days: int) -> int:
    """Час в день — 10 монет. То же, что hint() в API челленджей."""
    return minutes * 10 * COIN * days // 60


def _hard_days(days: list[int]) -> list[int]:
    """Тяжёлый день через лёгкий, как на сайте."""
    if len(days) == DAYS:
        return [0, 2, 4]
    hard: list[int] = []
    for d in days:
        if not hard or hard[-1] != d - 1:
            hard.append(d)
    return hard


def activity(g: GameTexts, draft: dict) -> str:
    name = draft["own"] if draft["key"] == "own" else g.plans[draft["key"]][0]
    timed = draft["key"] == "own" or PLANS[draft["key"]][1]
    return f"{name}, {g.lengths[draft['minutes']]}" if timed else name


def tasks_of(g: GameTexts, draft: dict) -> list[dict]:
    """Дела на неделю из выбора, в том же виде, в каком их шлёт сайт."""
    key, days, minutes = draft["key"], sorted(draft["days"]), draft["minutes"]
    title = activity(g, draft)
    if key != "workout":
        return [{"title": title, "days": days, "needs_proof": key == "own" or PLANS[key][2]}]
    hard = _hard_days(days)
    light = [d for d in days if d not in hard]
    out = [{"title": title, "days": hard, "needs_proof": True, "by_steps": True}]
    if light:
        short = 30 if minutes == 60 else 15
        name = f"{g.plans[key][1]}, {g.lengths[short]}"
        out.append({"title": name, "days": light, "needs_proof": True, "minutes": short})
    return out


def days_ahead(game: dict) -> list[int]:
    return list(range(max(0, game["today"]), DAYS))


# --- чек-лист ---


@dataclass(frozen=True)
class Item:
    """Дело на один день: сегодняшнее или вчерашнее, пока за него ещё можно отчитаться."""

    id: int
    day: str
    late: bool
    title: str
    needed: tuple[str, ...]
    sent: tuple[str, ...]
    status: str | None
    reason: str | None
    test: bool
    sets: tuple[int, ...]

    @property
    def todo(self) -> bool:
        return self.status in (None, "draft", "rejected")

    @property
    def missing(self) -> tuple[str, ...]:
        """Каких снимков ждём. После отказа серия начинается сначала."""
        if self.status == "rejected":
            return self.needed
        return tuple(k for k in self.needed if k not in self.sent)

    @property
    def key(self) -> str:
        return f"{self.id}:{self.day}"


def items_of(g: GameTexts, game: dict, now: datetime) -> list[Item]:
    out = []
    today = game["today"]
    for day in (today - 1, today):
        if not game["playing"] or not 0 <= day < DAYS:
            continue
        info = game["days"][day]
        if day < today and (info["settled"] or now >= datetime.fromisoformat(info["settles_at"])):
            continue
        for x in game["mine"][day]:
            sub = x["submission"] or {}
            out.append(
                Item(
                    id=x["id"],
                    day=date_of(game, day).isoformat(),
                    late=day < today,
                    title=title_of(g, x),
                    needed=tuple(x["shots"]),
                    sent=tuple(sub.get("sent", ())),
                    status=sub.get("status"),
                    reason=sub.get("reason"),
                    test=x["training"] == TEST,
                    sets=tuple(x["sets"]),
                )
            )
    return out


def title_of(g: GameTexts, task: dict) -> str:
    return task["title"] or g.trainings[task["training"] or 0]


def label(g: GameTexts, item: Item) -> str:
    return f"{item.title} ({g.yesterday})" if item.late else item.title


def next_text(g: GameTexts, games: list[dict]) -> str:
    """Что дальше, когда на сегодня всё: ближайший день, где есть дела."""
    ahead = [
        (date_of(x, d), ", ".join(title_of(g, task) for task in x["mine"][d]))
        for x in games
        for d in days_ahead(x)
        if d > x["today"] and x["mine"][d]
    ]
    if not ahead:
        return ""
    day, task = min(ahead)
    return "\n" + g.next_task.format(day=weekday(g, day), task=escape(task))


def today_text(g: GameTexts, items: list[Item], games: list[dict]) -> str:
    lines = [g.today_title]
    if not items:
        return f"{g.today_title}\n{g.nothing_today}{next_text(g, games)}"
    for i in items:
        mark = "○" if i.todo else "✓"
        status = f": {g.statuses[i.status]}" if i.status else ""
        lines.append(f"\n{mark} <b>{escape(label(g, i))}</b>{status}")
        if i.status == "rejected" and i.reason:
            lines.append(escape(i.reason))
        if not i.todo:
            continue
        if i.sets:
            lines.append(g.sets.format(sets=", ".join(map(str, i.sets))))
        if i.test:
            lines.append(g.in_app)
        elif i.needed:
            shot, total = g.shots[i.missing[0]], len(i.needed)
            text = g.send_shot if total > 1 else g.send_photo
            lines.append(text.format(shot=shot, all=total))
        else:
            lines.append(g.or_done.format(done=g.btn_done.split(":")[0]))
    if not any(i.todo for i in items):
        lines.append(f"\n{g.all_sent}{next_text(g, games)}")
    if any(i.todo and i.needed and not i.test for i in items):
        lines.append(f"\n{g.how_to_send}")
    return "\n".join(lines)


def week_text(g: GameTexts, game: dict) -> str:
    title = escape(game["title"])
    if game["today"] < 0:
        day = f"{weekday(g, date_of(game, 0))}, {date_of(game, 0):%d.%m}"
        lines = [g.starts.format(title=title, day=day), ""]
    else:
        lines = [g.week_title.format(title=title, day=min(game["today"] + 1, DAYS)), ""]
    for p in game["players"]:
        done = passed = 0
        for d in game["days"]:
            cell = next(c for c in d["cells"] if c["player_id"] == p["id"])
            whole = cell["tasks"] and cell["accepted"] == cell["tasks"]
            # сегодняшний день в счёт идёт, только когда он уже принят
            if cell["tasks"] and (d["day"] < game["today"] or whole):
                passed += 1
                done += bool(whole)
        lines.append(g.member_days.format(name=escape(p["name"]), done=done, all=passed))
    if game["invited_players"]:
        names = ", ".join(escape(p["name"]) for p in game["invited_players"])
        lines.append(g.waiting_answer.format(names=names))
    return "\n".join(lines)


def names(game: dict) -> str:
    return ", ".join(escape(p["name"]) for p in game["players"])


def in_game(game: dict, player: int) -> int:
    """Сколько моих монет ещё не разыграно."""
    me = next((p for p in game["players"] if p["id"] == player), None)
    if me is None:
        return 0
    mine = [
        d["settled"]
        for d in game["days"]
        if next(c for c in d["cells"] if c["player_id"] == player)["tasks"]
    ]
    # как day_stake в API: доли по дням в сумме дают ровно ставку
    n = len(mine)
    return sum(
        me["stake"] * (i + 1) // n - me["stake"] * i // n
        for i, settled in enumerate(mine)
        if not settled
    )


# --- сообщения из очереди ---


def notice(g: GameTexts, kind: str, data: dict, decimal: str) -> str | None:
    """Текст сообщения. None — вид незнаком: челленджи обновили раньше бота."""

    def c(amount: int) -> str:
        return coins(g, amount, decimal)

    if kind == "invited":
        return g.n_invited.format(title=escape(data["title"]))
    if kind == "left":
        return g.n_left.format(tasks=escape(", ".join(title_of(g, x) for x in data["todo"])))
    if kind == "bonus":
        return g.n_bonus.format(coins=c(data["coins"]))
    if kind == "accepted":
        lines = [g.n_accepted.format(task=escape(title_of(g, data)))]
        if data["coins"]:
            at = datetime.fromisoformat(data["at"])
            when = f"{weekday(g, at.date())}, {at:%H:%M}"
            lines.append(g.n_accepted_coins.format(coins=c(data["coins"]), when=when))
        lines.append(g.n_reviewer.format(name=escape(data["by"])))
        return "\n".join(lines)
    if kind == "rejected":
        text = g.n_rejected.format(
            task=escape(title_of(g, data)), reason=escape(data["reason"] or "—")
        )
        return f"{text}\n{g.n_reviewer.format(name=escape(data['by']))}"
    if kind == "day":
        d = date.fromisoformat(data["day"])
        day = weekday(g, d).capitalize()
        if data["done"]:
            first = g.n_day_done.format(day=day, coins=c(data["coins"]))
        elif data["coins"]:
            first = g.n_day_refund.format(day=day, coins=c(data["coins"]))
        elif data["carried"]:
            first = g.n_day_carried.format(day=day)
        else:
            first = g.n_day_missed.format(day=day, stake=c(data["stake"]))
        last = g.n_balance_last if data["last"] else g.n_balance
        balance = c(data["balance"])
        return f"{first}\n{last.format(balance=balance, in_game=c(data['in_game']))}"
    return None
