"""Каталог тестов: что человек может и какая доля людей может то же самое.

Встроенные тесты лежат файлами в app/skill_tests/*.md (формат: app/mdtests.py), порядок задаёт
номер в имени файла. Цифры меняются коммитом, и видно, кто и на что их поменял.
Ответы хранятся по id пунктов. Поэтому id пункта (метку ^id в файле) менять нельзя.

Правило для цифр: либо ссылка на источник, либо source=None, и тогда это оценка на глаз.
Доли относятся ко взрослым, детей с ними сравнивать нельзя.
"""

import enum
from dataclasses import dataclass

from .models import RoleCategory


class TestKind(enum.StrEnum):
    __test__ = False  # pytest: это не набор тестов

    ladder = "ladder"  # навыки от частых к редким, «могу» можно подтвердить проверкой
    checklist = "checklist"  # привычки: делаю или нет, без уровня
    scale = "scale"  # уровень без проверки, например доход: «да» или «нет» на каждой ступени


@dataclass(frozen=True)
class Source:
    label: str
    url: str


@dataclass(frozen=True)
class Item:
    id: str
    title: str
    share: float | None = None  # % взрослых; None — доля неизвестна
    source: Source | None = None  # None — оценка
    note: str = ""
    # Пункты одной цепочки вложены: кто отжался 50 раз, отожмётся и 30
    chain: str | None = None
    group: str = ""  # подгруппа на экране; на зачёт ответов не влияет


@dataclass(frozen=True)
class SkillTest:
    id: str
    title: str
    category: RoleCategory
    kind: TestKind
    about: str
    items: tuple[Item, ...]
