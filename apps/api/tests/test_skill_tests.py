import pytest

from app.catalog import TestKind
from app.i18n import Language
from app.mdtests import MdError, load, translate
from app.skills import CATALOG, CATALOGS
from tests.conftest import register


def put(client, headers, test, item, status):
    return client.put(f"/tests/{test}/items/{item}", json={"status": status}, headers=headers)


def statuses(test):
    return {i["id"]: i["status"] for i in test["items"]}


def test_catalog_is_consistent():
    ids = [i.id for t in CATALOG for i in t.items]
    assert len(ids) == len(set(ids))
    assert len({t.id for t in CATALOG}) == len(CATALOG)
    for t in CATALOG:
        assert all(0 < i.share <= 100 for i in t.items if i.share is not None)
        if t.kind is TestKind.choice:  # группы людей: вместе это все
            for group in {i.group for i in t.items}:
                assert sum(i.share for i in t.items if i.group == group) == pytest.approx(100)
            assert all(i.chain is None and i.pick for i in t.items)
            continue
        if t.kind is TestKind.checklist:  # привычки без уровня: порядок ни на что не влияет
            assert all(i.chain is None for i in t.items)
            continue
        # от частых к редким: на порядке держатся цепочки и подпись подгруппы
        for key in ("chain", "group"):
            for value in {getattr(i, key) for i in t.items} - {None, ""}:
                members = [i for i in t.items if getattr(i, key) == value]
                if members[0].pick:
                    assert all(i.pick and i.chain is None for i in members)
                    assert sum(i.share for i in members) == pytest.approx(100)
                    members = members[1:]  # «<1» — не навык, доли «столько или больше» у него нет
                shares = [i.can for i in members if i.can]
                assert shares == sorted(shares, reverse=True)


def test_old_item_ids_are_alive():
    """К этим id уже привязаны ответы людей: пункт можно переименовать, но не потерять."""
    ids = {i.id for t in CATALOG for i in t.items}
    kept = "body-run-100m body-pushup-1 body-pushup-11 body-pushup-21 body-pushup-30"
    kept += " body-pushup-50 body-pushup-100 body-toes body-run-mile body-run-8km body-handstand"
    kept += " it-phone it-files it-install it-settings it-excel it-windows it-code it-linux"
    kept += " it-deploy it-cloud english-talk english-good money-400 sleep-7h"
    kept += " hands-wound hands-swim hands-compass hands-cpr hands-weather hands-engine"
    assert set(kept.split()) <= ids


@pytest.mark.parametrize("language", Language)
def test_shares_of_children_name_the_age(language):
    """Процент про детей без возраста ничего не говорит, а без источника это гадание."""
    teenager = next(t for t in CATALOGS[language] if t.id == "teenager")
    shares = [i for i in teenager.items if i.share is not None]
    assert shares
    for i in shares:
        assert i.source, i.id
        assert any(c.isdigit() for c in i.note), i.id


MD = """---
id: x
category: work
type: ladder
---
# Test
About.

## Code
- Write code — 7.2% ^x-code
  - source: [Survey](https://example.org/a_(b))
  - note: In 3 months
  - chain: code
- No share ^x-none
"""
MD_RU = """# Тест
Пояснение.

## Код
- Писать код ^x-code
  - source: Опрос
  - note: За 3 месяца
- Без доли ^x-none
"""


def test_md_format():
    t = load(MD)
    code, none = t.items
    assert (t.id, t.title, t.about, t.kind) == ("x", "Test", "About.", TestKind.ladder)
    assert (code.title, code.share, code.group, code.chain) == ("Write code", 7.2, "Code", "code")
    assert (code.source.url, code.note) == ("https://example.org/a_(b)", "In 3 months")
    assert none.share is None


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (" ^x-none", "", "строка 14"),
        ("note", "notes", "строка 12"),
        ("https://example.org/a_(b)", "javascript:alert(1)", "строка 11"),
        ("work", "space", "space"),
        ("id: x\n", "", "id"),
        ("- No share", "type: choice\n- No share", "строка 14"),  # только сразу под подгруппой
    ],
)
def test_md_errors_name_the_place(old, new, message):
    with pytest.raises(MdError, match=message):
        load(MD.replace(old, new))


def test_translation_takes_numbers_from_the_reference():
    code, none = translate(load(MD), MD_RU).items
    assert (code.title, code.group, code.note) == ("Писать код", "Код", "За 3 месяца")
    assert (code.share, code.chain) == (7.2, "code")
    assert (code.source.label, code.source.url) == ("Опрос", "https://example.org/a_(b)")
    assert none.title == "Без доли"


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("- Без доли ^x-none\n", "", "x-none"),  # пункт забыли
        ("^x-none", "^x-nine", "x-none"),
        ("Писать код ^", "Писать код — 7.2% ^", "строка 5"),  # цифры только в эталоне
        ("  - note: За 3 месяца\n", "", "x-code"),
        ("- Без доли", "## Другое\n- Без доли", "подгруппе"),
    ],
)
def test_translation_must_match_the_reference(old, new, message):
    with pytest.raises(MdError, match=message):
        translate(load(MD), MD_RU.replace(old, new))


def test_only_russian_catalog_has_cyrillic():
    for language in Language:
        text = repr(CATALOGS[language])
        assert any("а" <= c <= "я" for c in text.lower()) == (language == "ru"), language


def test_rep_scales_start_below_one_and_end_with_more():
    body = next(t for t in CATALOGS[Language.ru] if t.id == "body")
    scales = {}
    for i in body.items:
        if i.pick:
            scales.setdefault(i.group, []).append(i)
    ends = [(s[0].title.split(",")[0], s[-1].title) for s in scales.values()]
    assert ends == [
        ("<1", ">100 раз"),
        ("<1", ">30 раз"),
        ("<1", ">200 раз"),
        ("<20 кг", ">200 кг"),
        ("<1", ">10 раз"),
        ("Совсем не могу", ">60 сек."),
    ]
    reach = {i.id: i.reach for i in body.items}
    # сходится с опросом: больше 10, больше 20 и больше 50 отжиманий
    assert [reach[f"body-pushup-{n}"] for n in (11, 21, 50)] == [46.2, 32.2, 11.8]
    assert reach["body-pushup-0"] is None


def test_one_group_per_exercise(client, papa):
    put(client, papa, "body", "body-bench-150", "claimed")
    put(client, papa, "body", "body-pullup-0", "claimed")
    t = put(client, papa, "body", "body-bench-80", "claimed").json()
    answered = {i: s for i, s in statuses(t).items() if s}
    assert answered == {"body-pullup-0": "claimed", "body-bench-80": "claimed"}
    assert t["best_claimed"] == "body-bench-80"
    t = put(client, papa, "body", "body-bench-80", "proven").json()
    assert (t["best_proven"], t["best_claimed"]) == ("body-bench-80", None)
    assert put(client, papa, "body", "body-bench-80", "no").status_code == 422


def test_zero_is_an_answer_but_not_a_skill(client, papa):
    t = put(client, papa, "body", "body-pushup-0", "claimed").json()
    assert statuses(t)["body-pushup-0"] == "claimed"
    assert t["best_claimed"] is None


def test_answers_survive_language_change(client, papa):
    put(client, papa, "body", "body-pushup-30", "proven")
    before = client.get("/tests", headers=papa).json()[0]
    client.patch("/me", json={"language": "en"}, headers=papa)
    after = client.get("/tests", headers=papa).json()[0]
    assert (before["title"], after["title"]) == ("Тело", "Body")
    assert statuses(before) == statuses(after)
    assert after["best_proven"] == "body-pushup-30"


def chosen(test):
    assert set(statuses(test).values()) <= {None, "claimed"}
    return [i for i, s in statuses(test).items() if s]


def test_choice_keeps_one_group_in_each_part(client, papa):
    put(client, papa, "income", "income-own-1000-2000", "claimed")
    put(client, papa, "income", "income-home-200-300", "claimed")
    t = put(client, papa, "income", "income-home-500-1000", "claimed").json()
    assert chosen(t) == ["income-home-500-1000", "income-own-1000-2000"]
    assert t["best_claimed"] is None
    # повтор ничего не меняет, а вторая часть и другие тесты от выбора не зависят
    put(client, papa, "it", "it-linux", "claimed")
    t = put(client, papa, "income", "income-home-500-1000", "claimed").json()
    assert chosen(t) == ["income-home-500-1000", "income-own-1000-2000"]
    assert statuses(client.get("/tests", headers=papa).json()[1])["it-linux"] == "claimed"

    t = put(client, papa, "income", "income-home-500-1000", None).json()
    assert chosen(t) == ["income-own-1000-2000"]
    for status in ("no", "proven"):
        assert put(client, papa, "income", "income-home-0-50", status).status_code == 422


def test_unknown_by_default(client, papa):
    tests = client.get("/tests", headers=papa).json()
    assert [t["id"] for t in tests] == [t.id for t in CATALOG]
    assert all(s is None for t in tests for s in statuses(t).values())
    assert all(t["best_proven"] is None and t["best_claimed"] is None for t in tests)


def test_requires_login(client):
    assert client.get("/tests").status_code == 401


def test_chain_fills_easier_and_harder(client, papa):
    put(client, papa, "body", "body-plank-60", "proven")
    t = put(client, papa, "body", "body-plank-120", "claimed").json()
    s = statuses(t)
    assert s["body-plank-15"] == s["body-plank-60"] == "proven"  # не понизилось
    assert s["body-plank-120"] == "claimed"
    assert s["body-plank-180"] is None
    assert s["body-run-mile"] is None  # другая цепочка
    assert (t["best_proven"], t["best_claimed"]) == ("body-plank-60", "body-plank-120")

    s = statuses(put(client, papa, "body", "body-plank-60", "no").json())
    assert s["body-plank-30"] == "proven"
    assert s["body-plank-60"] == s["body-plank-120"] == s["body-plank-180"] == "no"


def test_claimed_hidden_when_proven_is_rarer(client, papa):
    put(client, papa, "it", "it-install", "claimed")
    t = put(client, papa, "it", "it-linux", "proven").json()
    assert (t["best_proven"], t["best_claimed"]) == ("it-linux", None)
    assert statuses(t)["it-windows"] is None  # без цепочки ничего не додумываем


def test_clear_answer(client, papa):
    put(client, papa, "it", "it-linux", "claimed")
    t = put(client, papa, "it", "it-linux", None).json()
    assert statuses(t)["it-linux"] is None


def test_checklist_has_no_level(client, papa):
    t = put(client, papa, "father", "father-read", "claimed").json()
    assert statuses(t)["father-read"] == "claimed"
    assert t["best_claimed"] is None
    assert put(client, papa, "father", "father-read", "proven").status_code == 422


def test_unknown_item(client, papa):
    assert put(client, papa, "body", "it-linux", "no").status_code == 404
    assert put(client, papa, "nope", "it-linux", "no").status_code == 404


def test_answers_are_private(client, papa):
    put(client, papa, "money", "money-400", "no")
    other = register(client, login="mama", household="Другая", name="Мама")
    tests = client.get("/tests", headers=other).json()
    assert all(s is None for t in tests for s in statuses(t).values())
