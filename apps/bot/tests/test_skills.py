import pytest

from bot import handlers, skills
from bot.i18n import EN, IT, RU

ALL_TESTS = ["t:body", "t:checklist", "t:income"]
SOURCE = {"label": "Опрос <2023>", "url": "https://example.org/?a=1&b=2"}


def item(id_, share=None, status=None, group="", source=None, note="", pick=False, reach=None):
    return {
        "id": id_,
        "title": f"Пункт {id_}",
        "share": share,
        "source": source,
        "note": note,
        "group": group,
        "status": status,
        "pick": pick,
        "reach": reach,
    }


def ladder(**kw):
    return {
        "id": "body",
        "title": "Тело",
        "about": "Без поблажек.",
        "kind": "ladder",
        "best_proven": None,
        "best_claimed": None,
        "items": [
            item("up-1", 67.0, group="Отжимания", source=SOURCE, note="Легко & просто"),
            item("up-10", 45.4, group="Отжимания"),
            item("up-50", 0.15, group="Отжимания"),
            item("hang-10", None, group="Вис"),
        ],
    } | kw


def yes_no(kind):
    return ladder(id=kind, title="Да-нет", kind=kind, items=[item("x-1", 50.0), item("x-2", 20.0)])


def groups():
    items = [
        item("z-1", 50.0, group="Семья", note="В евро", pick=True),
        item("z-2", 50.0, group="Семья", pick=True),
        item("y-1", 100.0, group="Мой", pick=True),
    ]
    return ladder(id="income", kind="choice", items=items)


def scale():
    """Лестница, где в одном упражнении выбирают группу, а в другом идут по ступеням."""
    items = [
        item("pu-0", 80.0, group="Подтягивания", pick=True),
        item("pu-1", 15.0, group="Подтягивания", pick=True, reach=20.0),
        item("pu-30", 5.0, group="Подтягивания", pick=True, reach=5.0),
        item("hang-10", 70.0, group="Вис"),
    ]
    return ladder(items=items)


def test_shares_look_like_on_the_site():
    shares = [skills.fmt_share(RU, x) for x in (67.0, 45.5, 0.15, 0.005, 0.5)]
    assert shares == ["67%", "46%", "0,15%", "0,01%", "0,5%"]
    assert skills.fmt_share(EN, 0.15) == "0.15%"
    assert skills.item_share(RU, item("a", 10.0)) == "≈\u00a010%"
    assert skills.item_share(RU, item("a", 10.0, source=SOURCE)) == "10%"
    assert skills.item_share(RU, item("a")) is None


def test_result_of_each_kind():
    test = ladder()
    assert skills.result_lines(RU, test) == ["Ответов пока нет"]
    test["items"][0]["status"] = "proven"
    test["items"][1]["status"] = "claimed"
    test |= {"best_proven": "up-1", "best_claimed": "up-10"}
    assert skills.result_lines(RU, test) == [
        "Проверено: Пункт up-1 · так могут 67%",
        "На словах: Пункт up-10 · так могут ≈\u00a045%",
    ]
    habits = yes_no("checklist")
    habits["items"][0]["status"] = "claimed"
    habits["items"][1]["status"] = "no"
    assert skills.result_lines(IT, habits) == ["Sì: 1 su 2 con risposta"]
    income = groups()
    assert skills.topic_result(RU, income, skills.topics(income)[0]) == "Пока не выбрано"
    income["items"][0]["status"] = "claimed"
    assert skills.result_lines(RU, income) == ["Семья: Пункт z-1 · столько у ≈\u00a050%"]


def test_scale_inside_a_ladder():
    test = scale()
    topic = skills.topics(test)[0]
    assert skills.topic_result(RU, test, topic) == "Пока не выбрано"
    topic.items[1]["status"] = "claimed"
    test["best_claimed"] = "pu-1"
    # в теме — доля своей группы, в итоге — сколько людей могут столько или больше
    assert skills.topic_result(RU, test, topic) == "Пункт pu-1 · столько у ≈\u00a015%"
    assert skills.result_lines(RU, test)[1] == (
        "На словах: Подтягивания: Пункт pu-1 · так могут ≈\u00a020%"
    )
    assert "Столько или больше: ≈\u00a020%" in skills.topic_summary(RU, test, topic)


def test_only_a_ladder_can_be_proven():
    assert list(skills.answers(RU, ladder()).values()) == ["Нет", "Могу", "Проверено"]
    assert skills.answers(RU, yes_no("checklist")) == {"no": "Нет", "claimed": "Да"}


def test_card_escapes_catalog_texts_and_links_the_source():
    test = ladder()
    topic = skills.topics(test)[0]
    out = skills.item_card(RU, test, topic, topic.items[0])
    assert "Тело · Отжимания · 1/3" in out
    assert '<a href="https://example.org/?a=1&amp;b=2">Опрос &lt;2023&gt;</a>' in out
    assert "Легко &amp; просто" in out
    assert RU.test_estimate in skills.item_card(RU, test, topic, topic.items[1])
    hang = skills.topics(test)[1]
    assert RU.test_unknown_share in skills.item_card(RU, test, hang, hang.items[0])


class _Api:
    def __init__(self):
        self.catalog = [ladder(), yes_no("checklist"), groups()]

    async def language(self, tg, code):
        return "ru"

    async def tests(self, tg):
        return self.catalog

    async def answer_test(self, tg, test_id, item_id, status):
        found = skills.find(self.catalog, item_id)
        assert found.test["id"] == test_id
        if found.item["pick"]:
            for i in found.topic.items:
                i["status"] = None
        found.item["status"] = status
        return found.test


class _Ctx:
    def __init__(self):
        self.user_data = {}
        self.application = type("A", (), {"bot_data": {"api": _Api()}})()


class _Press:
    """Нажатие кнопки под сообщением (или команда, если data=None)."""

    def __init__(self, data, chat="private"):
        self.effective_user = type("U", (), {"id": 42, "language_code": "ru"})()
        self.effective_chat = type("C", (), {"type": chat})()
        self.sent, self.alerts = [], []
        self.effective_message = self
        self.callback_query = self if data else None
        self.data = data

    async def reply_text(self, text, **kw):
        self.sent.append((text, kw))

    edit_message_text = reply_text

    async def answer(self, text=None, **kw):
        if text:
            self.alerts.append(text)

    @property
    def text(self):
        return self.sent[-1][0]

    @property
    def buttons(self):
        rows = self.sent[-1][1]["reply_markup"].inline_keyboard
        return [b.callback_data for row in rows for b in row]


async def press(handler, data, ctx, chat="private"):
    upd = _Press(data, chat)
    await handler(upd, ctx)
    return upd


async def test_from_the_list_to_an_answer():
    ctx = _Ctx()
    assert (await press(handlers.show_tests, None, ctx)).buttons == ALL_TESTS
    topics = await press(handlers.open_test, "t:body", ctx)
    assert topics.buttons == ["g:up-1", "g:hang-10", "tests"]
    topic = await press(handlers.open_item, "g:up-1", ctx)
    assert topic.buttons == ["i:up-1", "i:up-1", "i:up-10", "i:up-50", "t:body"]
    card = await press(handlers.open_item, "i:up-1", ctx)
    assert card.buttons == ["a:up-1:no", "a:up-1:claimed", "a:up-1:proven", "g:up-1"]

    following = await press(handlers.answer_test, "a:up-1:proven", ctx)
    assert following.text.startswith("Записал: Пункт up-1 — Проверено")
    assert "a:up-10:no" in following.buttons
    # двойное нажатие не убирает ответ
    again = await press(handlers.answer_test, "a:up-1:proven", ctx)
    assert again.text == following.text

    await press(handlers.answer_test, "a:up-10:claimed", ctx)
    last = await press(handlers.answer_test, "a:up-50:no", ctx)
    assert "✅ 1. Пункт up-1" in last.text
    assert "☑️ 2. Пункт up-10" in last.text
    assert "✖️ 3. Пункт up-50" in last.text


async def test_answer_can_be_removed():
    ctx = _Ctx()
    await press(handlers.answer_test, "a:up-1:claimed", ctx)
    card = await press(handlers.open_item, "i:up-1", ctx)
    assert card.buttons == ["a:up-1:no", "a:up-1:proven", "a:up-1:clear", "g:up-1"]
    out = await press(handlers.answer_test, "a:up-1:clear", ctx)
    assert out.text.startswith("Ответ убран: Пункт up-1")
    assert "▫️ 1. Пункт up-1" in out.text


async def test_group_is_chosen_with_one_press():
    ctx = _Ctx()
    parts = await press(handlers.open_test, "t:income", ctx)
    assert parts.buttons == ["g:z-1", "g:y-1", "tests"]
    part = await press(handlers.open_item, "g:z-1", ctx)
    assert part.buttons == ["a:z-1:claimed", "a:z-2:claimed", "t:income"]
    assert "В евро" not in part.text
    out = await press(handlers.answer_test, "a:z-1:claimed", ctx)
    assert "✅ 1. Пункт z-1" in out.text and "В евро" in out.text
    assert out.buttons == ["a:z-1:claimed", "a:z-2:claimed", "a:z-1:clear", "t:income"]
    out = await press(handlers.answer_test, "a:z-2:claimed", ctx)
    assert "▫️ 1. Пункт z-1" in out.text and "✅ 2. Пункт z-2" in out.text
    out = await press(handlers.answer_test, "a:z-2:clear", ctx)
    assert "✅" not in out.text


async def test_scale_is_picked_and_then_proven():
    ctx = _Ctx()
    ctx.application.bot_data["api"].catalog = [scale()]
    part = await press(handlers.open_item, "g:pu-0", ctx)
    assert part.buttons == ["a:pu-0:claimed", "a:pu-1:claimed", "a:pu-30:claimed", "t:body"]
    zero = await press(handlers.answer_test, "a:pu-0:claimed", ctx)
    assert "a:pu-0:proven" not in zero.buttons  # «ни разу» проверять незачем
    out = await press(handlers.answer_test, "a:pu-1:claimed", ctx)
    assert out.buttons[3:] == ["a:pu-1:proven", "a:pu-1:clear", "t:body"]
    out = await press(handlers.answer_test, "a:pu-1:proven", ctx)
    assert out.buttons[1] == "a:pu-1:proven"
    assert "Проверено: Пункт pu-1" in out.text
    steps = await press(handlers.open_item, "g:hang-10", ctx)
    assert steps.buttons == ["i:hang-10", "i:hang-10", "t:body"]


async def test_test_without_topics_opens_its_items():
    out = await press(handlers.open_test, "t:checklist", _Ctx())
    assert out.buttons == ["i:x-1", "i:x-1", "i:x-2", "tests"]


@pytest.mark.parametrize(
    ("handler", "data"),
    [
        (handlers.open_test, "t:gone"),
        (handlers.open_item, "i:gone"),
        (handlers.answer_test, "a:gone:no"),
    ],
)
async def test_button_of_a_removed_item_shows_the_list(handler, data):
    assert (await press(handler, data, _Ctx())).buttons == ALL_TESTS


async def test_answers_are_not_shown_in_a_group():
    ctx = _Ctx()
    said = await press(handlers.show_tests, None, ctx, chat="group")
    assert said.sent == [(RU.tests_private, {})]
    for handler, data in [
        (handlers.show_tests, "tests"),
        (handlers.open_test, "t:body"),
        (handlers.open_item, "i:up-1"),
        (handlers.answer_test, "a:up-1:no"),
    ]:
        upd = await press(handler, data, ctx, chat="group")
        assert upd.sent == []
        assert upd.alerts == [RU.tests_private]
    assert ctx.application.bot_data["api"].catalog[0]["items"][0]["status"] is None
