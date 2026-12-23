"""Чтение тестов из .md. Один файл — один тест. Эталон лежит в skill_tests/en:

    ---
    id: it
    category: work
    type: ladder
    ---
    # IT and DevOps
    About the test.

    ## Code
    - Write code — 7.2% ^it-code
      - source: [Eurostat, 2025](https://example.org)
      - note: In the last 3 months
      - chain: code

`## Название` начинает подгруппу. Строка `type: choice` под ним (только в эталоне) значит, что
в подгруппе выбирают одну группу людей, как в тесте choice: «<1», «1–4», «>100». Группы идут
от меньшего к большему, их доли вместе дают 100%.

К меткам `^it-code` привязаны ответы в базе, поэтому менять
их нельзя; название пункта — можно. Процент без источника показывается как оценка,
процент можно и не писать.

Перевод (skill_tests/ru, skill_tests/it) — файл с тем же именем и теми же метками по порядку,
но только с текстами. Проценты, ссылки и цепочки берутся из эталона, повторять их нельзя:

    # IT и DevOps
    Пояснение к тесту.

    ## Код
    - Написать код ^it-code
      - source: Eurostat, 2025
      - note: За последние 3 месяца
"""

import re
from dataclasses import dataclass, field, replace

from .catalog import Item, SkillTest, Source, TestKind
from .models import RoleCategory

_ITEM = re.compile(
    r"- (?P<title>.+?)(?: — (?P<share>\d+(?:\.\d+)?)%)? \^(?P<id>[A-Za-z0-9-]{1,50})"
)
_DETAIL = re.compile(r"  - (?P<key>source|note|chain): (?P<value>.+)")
_SOURCE = re.compile(r"\[(?P<label>.+)\]\((?P<url>https?://\S+)\)")
_FRONT = re.compile(r"---\n(?P<meta>.*?)\n---\n(?P<body>.*)", re.DOTALL)


class MdError(ValueError):
    """Ошибка в файле теста: с ней приложение не запустится, это видно сразу, а не на сайте."""


@dataclass
class _State:
    translation: bool
    title: str = ""
    group: str = ""
    about: list[str] = field(default_factory=list)
    items: list[Item] = field(default_factory=list)
    pick: bool = False


def load(text: str, name: str = "тест") -> SkillTest:
    front = _FRONT.fullmatch(text)
    if front is None:
        raise MdError(f"{name}: файл начинается со свойств между строками ---")
    meta = dict(line.split(": ", 1) for line in front["meta"].splitlines())
    try:
        test_id = meta["id"]
        category = RoleCategory(meta["category"])
        kind = TestKind(meta["type"])
    except (KeyError, ValueError) as exc:
        raise MdError(f"{name}: нет свойства или неизвестное значение: {exc}") from exc

    first_line = text[: front.start("body")].count("\n") + 1
    s = _read_body(front["body"], name, first_line, translation=False)
    if kind is TestKind.choice:
        items = [replace(i, pick=True) for i in s.items]
    else:
        items = _with_reach(s.items)
    return SkillTest(test_id, s.title, category, kind, " ".join(s.about), tuple(items))


def _with_reach(items: list[Item]) -> list[Item]:
    """Сколько людей могут столько или больше: доля этой группы и всех следующих."""
    out = []
    for n, item in enumerate(items):
        first = n == 0 or items[n - 1].group != item.group
        if item.pick and not first:
            rest = [i.share or 0 for i in items[n:] if i.group == item.group]
            item = replace(item, reach=round(sum(rest), 4))
        out.append(item)
    return out


def translate(base: SkillTest, text: str, name: str = "перевод") -> SkillTest:
    """Тот же тест с текстами из перевода. Расхождение с эталоном — ошибка."""
    s = _read_body(text, name, 1, translation=True)
    want, got = [i.id for i in base.items], [i.id for i in s.items]
    if want != got:
        differ = next((w or g for w, g in _pairs(want, got) if w != g), "")
        raise MdError(f"{name}: пункты не совпадают с эталоном, начиная с ^{differ}")
    if bool(base.about) != bool(s.about):
        raise MdError(f"{name}: пояснение есть только в одном из файлов")

    items = []
    groups: dict[str, str] = {}
    for b, t in zip(base.items, s.items, strict=True):
        if bool(b.source) != bool(t.source) or bool(b.note) != bool(t.note):
            raise MdError(f"{name}: у ^{b.id} source или note есть только в одном из файлов")
        if groups.setdefault(b.group, t.group) != t.group or bool(b.group) != bool(t.group):
            raise MdError(f"{name}: ^{b.id} лежит в другой подгруппе, чем в эталоне")
        source = Source(t.source.label, b.source.url) if b.source and t.source else None
        items.append(replace(b, title=t.title, note=t.note, group=t.group, source=source))
    if len(set(groups.values())) != len(groups):
        raise MdError(f"{name}: у двух подгрупп одно название")
    return replace(base, title=s.title, about=" ".join(s.about), items=tuple(items))


def _pairs(want: list[str], got: list[str]) -> list[tuple[str, str]]:
    size = max(len(want), len(got))
    return list(zip(want + [""] * (size - len(want)), got + [""] * (size - len(got)), strict=True))


def _read_body(body: str, name: str, first_line: int, *, translation: bool) -> _State:
    state = _State(translation)
    for n, line in enumerate(body.splitlines(), first_line):
        if line.strip() and not _read_line(state, line.rstrip()):
            raise MdError(f"{name}, строка {n}: не понял «{line.strip()}»")
    if not state.title or not state.items:
        raise MdError(f"{name}: нет названия или пунктов")
    return state


def _read_line(s: _State, line: str) -> bool:
    if line.startswith("# ") and not s.title:
        s.title = line[2:]
    elif line.startswith("## "):
        s.group, s.pick = line[3:], False
    elif line == "type: choice" and s.group and not s.translation:
        if s.items and s.items[-1].group == s.group:
            return False
        s.pick = True
    elif m := _ITEM.fullmatch(line):
        if s.translation and m["share"]:
            return False
        share = float(m["share"]) if m["share"] else None
        s.items.append(Item(m["id"], m["title"], share, group=s.group, pick=s.pick))
    elif (m := _DETAIL.fullmatch(line)) and s.items:
        return _detail(s, m["key"], m["value"])
    elif line.startswith((" ", "-", "#")) or s.items or s.group or not s.title:
        return False
    else:
        s.about.append(line)
    return True


def _detail(s: _State, key: str, value: str) -> bool:
    item = s.items[-1]
    if key == "note":
        s.items[-1] = replace(item, note=value)
    elif key == "chain":
        if s.translation:
            return False
        s.items[-1] = replace(item, chain=value)
    elif s.translation:
        if "](" in value:
            return False
        s.items[-1] = replace(item, source=Source(value, ""))
    else:
        m = _SOURCE.fullmatch(value)
        if m is None:
            return False
        s.items[-1] = replace(item, source=Source(m["label"], m["url"]))
    return True
