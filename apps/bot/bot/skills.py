"""Экраны тестов: что могу и какая доля людей может так же. Чистые функции без Telegram.

Правила те же, что на сайте (apps/web/src/skills.ts). Разметка HTML, поэтому всё, что пришло
из каталога, экранируем.
"""

import math
from dataclasses import dataclass
from html import escape
from itertools import groupby

from .i18n import Texts

MARKS = {None: "▫️", "no": "✖️", "claimed": "☑️", "proven": "✅"}


@dataclass(frozen=True)
class Topic:
    name: str  # пусто — тест без подгрупп
    items: list[dict]


@dataclass(frozen=True)
class Found:
    test: dict
    topic: Topic
    item: dict


def topics(test: dict) -> list[Topic]:
    """Подряд идущие пункты одной подгруппы, в порядке каталога."""
    return [
        Topic(name, list(items)) for name, items in groupby(test["items"], lambda i: i["group"])
    ]


def find(tests: list[dict], item_id: str) -> Found | None:
    for test in tests:
        for topic in topics(test):
            for item in topic.items:
                if item["id"] == item_id:
                    return Found(test, topic, item)
    return None


def next_unanswered(topic: Topic, after: dict | None = None) -> dict | None:
    start = topic.items.index(after) + 1 if after else 0
    return next((i for i in topic.items[start:] if i["status"] is None), None)


def is_choice(test: dict) -> bool:
    """Группы людей, например по доходу: в каждой теме человек выбирает одну."""
    return test["kind"] == "choice"


def picks(topic: Topic) -> bool:
    """Выбирают одну группу: весь тест такой или только эта тема («<1», «1–4», «>100»)."""
    return topic.items[0]["pick"]


def full_title(item: dict) -> str:
    """Вне своей темы «31–50 раз» непонятно, поэтому с названием упражнения."""
    return f"{item['group']}: {item['title']}" if item["pick"] else item["title"]


def chosen(topic: Topic) -> dict | None:
    return next((i for i in topic.items if i["status"]), None)


def answers(t: Texts, test: dict) -> dict[str, str]:
    """Кнопки ответа. Проверить делом можно только навык: привычки — да или нет."""
    if test["kind"] == "ladder":
        return t.test_answers
    return {"no": t.test_answers["no"], "claimed": t.test_yes}


def mark(test: dict, item: dict) -> str:
    if item["status"] == "claimed" and (item["pick"] or test["kind"] != "ladder"):
        return MARKS["proven"]  # здесь «да» — полный ответ, а не «на словах»
    return MARKS[item["status"]]


def fmt_share(t: Texts, share: float) -> str:
    # редкие навыки округляем до сотых: 0,15% и 0,01% различаются в разы
    n = math.floor(share * 100 + 0.5) / 100 if share < 1 else math.floor(share + 0.5)
    return f"{n:g}%".replace(".", t.decimal)


def people(t: Texts, test: dict, item: dict) -> str | None:
    """Доля словами: «так могут 45%»."""
    phrases = {"ladder": t.test_can_do, "choice": t.test_have_it, "checklist": t.test_same}
    phrase = phrases["choice" if item["pick"] else test["kind"]]
    share = item_share(t, item)
    return phrase.format(share=share) if share else None


def can_do(t: Texts, item: dict) -> str | None:
    """Навык в итоге теста: сколько людей могут так же. Для группы — столько или больше."""
    if item["pick"]:
        item = item | {"share": item["reach"]}
    share = item_share(t, item)
    return t.test_can_do.format(share=share) if share else None


def item_share(t: Texts, item: dict) -> str | None:
    """«≈» — оценка без источника, None — доля неизвестна."""
    if item["share"] is None:
        return None
    return ("" if item["source"] else "≈\u00a0") + fmt_share(t, item["share"])


def _with_share(text: str, share: str | None) -> str:
    return f"{text} · {share}" if share else text


def result_lines(t: Texts, test: dict) -> list[str]:
    """Итог теста: к какой доле людей относишься."""
    answered = [i for i in test["items"] if i["status"]]
    if not answered:
        return [t.test_no_answers]
    if is_choice(test):
        return [
            _with_share(f"{escape(i['group'])}: {escape(i['title'])}", people(t, test, i))
            for i in answered
        ]
    if test["kind"] == "checklist":
        yes = sum(i["status"] != "no" for i in answered)
        return [f"{t.test_yes}: {t.test_yes_answered.format(yes=yes, all=len(answered))}"]

    by_id = {i["id"]: i for i in test["items"]}

    def line(label: str, item_id: str | None) -> str:
        if item_id is None:
            return f"{label}: {t.test_nothing}"
        item = by_id[item_id]
        return _with_share(f"{label}: {escape(full_title(item))}", can_do(t, item))

    lines = [line(t.test_answers["proven"], test["best_proven"])]
    if test["best_claimed"]:
        lines.append(line(t.test_claimed, test["best_claimed"]))
    return lines


def topic_result(t: Texts, test: dict, topic: Topic) -> str:
    """Выбранная группа или лучшая ступень темы. Ступени идут от лёгкого к трудному."""
    answered = [i for i in topic.items if i["status"]]
    if picks(topic):
        mine = chosen(topic)
        if mine is None:
            return t.test_not_chosen
        title = escape(mine["title"])
        if test["kind"] == "ladder" and mine["status"] == "proven":
            title = f"{t.test_answers['proven']}: {title}"
        return _with_share(title, people(t, test, mine))
    if not answered:
        return t.test_items.format(n=len(topic.items))
    if test["kind"] == "checklist":
        yes = sum(i["status"] != "no" for i in answered)
        return t.test_yes_of.format(yes=yes, all=len(answered))
    for status, label in (("proven", t.test_answers["proven"]), ("claimed", t.test_claimed)):
        best = next((i for i in reversed(answered) if i["status"] == status), None)
        if best:
            return _with_share(f"{label}: {escape(best['title'])}", item_share(t, best))
    return t.test_none_yet


def topic_button(test: dict, topic: Topic) -> str:
    if picks(topic):
        return f"{MARKS['proven' if chosen(topic) else None]} {topic.name}"
    done = sum(i["status"] is not None for i in topic.items)
    return f"{topic.name} · {done}/{len(topic.items)}"


def tests_summary(t: Texts, tests: list[dict]) -> str:
    blocks = [f"<b>{t.tests_title}</b>\n{t.tests_about}"]
    blocks += [
        "\n".join([f"<b>{escape(test['title'])}</b>", *result_lines(t, test)]) for test in tests
    ]
    return "\n\n".join(blocks)


def _header(t: Texts, test: dict) -> str:
    parts = [f"<b>{escape(test['title'])}</b>"]
    if test["about"]:
        parts.append(escape(test["about"]))
    return "\n".join([*parts, "", *result_lines(t, test)])


def test_summary(t: Texts, test: dict) -> str:
    lines = [_header(t, test), ""]
    lines += [f"• {escape(x.name)}. {topic_result(t, test, x)}" for x in topics(test)]
    return "\n".join(lines)


def topic_summary(t: Texts, test: dict, topic: Topic) -> str:
    if topic.name:
        lines = [f"<b>{escape(test['title'])} · {escape(topic.name)}</b>"]
        lines.append(topic_result(t, test, topic))
    else:
        lines = [_header(t, test)]
    lines.append("")
    for n, item in enumerate(topic.items, 1):
        title = f"{mark(test, item)} {n}. {escape(item['title'])}"
        lines.append(_with_share(title, item_share(t, item)))
    if test["kind"] == "ladder" and not picks(topic) and any(i["status"] for i in topic.items):
        lines += ["", " · ".join(f"{MARKS[s]} {name}" for s, name in t.test_answers.items())]
    if picks(topic):
        mine = chosen(topic)
        if mine:
            lines += ["", *_basis(t, mine)]
            if mine["reach"] is not None:
                share = item_share(t, mine | {"share": mine["reach"]})
                lines.append(t.test_at_least.format(share=share))
        return "\n".join([*lines, "", t.test_pick_group])
    return "\n".join([*lines, "", t.test_pick_number])


def _basis(t: Texts, item: dict) -> list[str]:
    """Откуда цифра: источник или пометка об оценке, и заметка."""
    if item["source"]:
        url, label = escape(item["source"]["url"]), escape(item["source"]["label"])
        lines = [f'<a href="{url}">{label}</a>']
    else:
        lines = [t.test_unknown_share if item["share"] is None else t.test_estimate]
    if item["note"]:
        lines.append(escape(item["note"]))
    return lines


def item_card(t: Texts, test: dict, topic: Topic, item: dict) -> str:
    where = " · ".join(filter(None, [test["title"], topic.name]))
    number = topic.items.index(item) + 1
    lines = [
        f"{escape(where)} · {number}/{len(topic.items)}",
        "",
        f"<b>{escape(item['title'])}</b>",
    ]
    share = people(t, test, item)
    if share:
        lines.append(share)
    lines += _basis(t, item)
    if item["status"]:
        lines += ["", f"{mark(test, item)} {answers(t, test)[item['status']]}"]
    return "\n".join(lines)


def saved(t: Texts, test: dict, item: dict) -> str:
    """Строка над следующим экраном: что именно записали."""
    title = escape(item["title"])
    if item["status"] is None:
        return t.test_cleared.format(item=title) + "\n\n"
    return t.test_saved.format(item=title, answer=answers(t, test)[item["status"]]) + "\n\n"
