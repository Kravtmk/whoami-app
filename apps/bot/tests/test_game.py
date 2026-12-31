"""Разговор об игре целиком: настоящий бот-обработчик, вместо API челленджей подделка в памяти."""

import re
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace as NS

import pytest

from bot import game, game_handlers, handlers
from bot.api import ApiError, NotLinked
from bot.i18n import LANGUAGES, RU
from bot.i18n_game import GAME

EN_GAME = GAME["en"]
G = GAME["ru"]


@pytest.mark.parametrize("g", GAME.values(), ids=GAME.keys())
def test_every_phrase_takes_the_same_values(g):
    for name, text in vars(EN_GAME).items():
        translated = getattr(g, name)
        if isinstance(text, dict):
            assert translated.keys() == text.keys(), name
        elif isinstance(text, tuple):
            assert len(translated) == len(text), name
        else:
            assert translated
            assert set(re.findall(r"{\w+}", translated)) == set(re.findall(r"{\w+}", text)), name


def test_game_buttons_do_not_clash_with_the_main_menu():
    from bot import texts

    for code, t in LANGUAGES.items():
        for row in handlers.GAME_MENUS[code].keyboard:
            for b in row:
                assert game.button(b.text) and texts.button(b.text) is None, b.text
        assert game.button(t.btn_week) is None


@pytest.mark.parametrize(
    ("amount", "text"),
    [(100, "1 монета"), (300, "3 монеты"), (5000, "50 монет"), (1100, "11 монет"),
     (250, "2,5 монеты"), (2100, "21 монета")],
)  # fmt: skip
def test_coins(amount, text):
    assert game.coins(G, amount) == text


def test_workout_is_the_same_as_on_the_site():
    draft = {"key": "workout", "own": "", "minutes": 60, "days": list(range(7))}
    assert game.tasks_of(G, draft) == [  # одно и то же каждый день, без лёгких дней
        {"title": "Тренировка, 1 час", "days": list(range(7)), "needs_proof": True,
         "by_steps": True}
    ]  # fmt: skip
    assert game.usual_stake(60, 7) == 7000
    assert game.usual_stake(15, 7) == 1750


# --- разговор ---


@pytest.fixture(autouse=True)
def no_site_button(monkeypatch):
    monkeypatch.setattr(handlers, "get_settings", lambda: NS(mini_app_url=None))


class FakeApi:
    def __init__(self):
        self.linked = True
        self.user = {"id": 2, "name": "Таня", "login": "t", "is_admin": False, "bot_player": True}
        self.members = [
            {"id": 1, "name": "Папа", "telegram_linked": True, "is_admin": True},
            {"id": 2, "name": "Таня", "telegram_linked": False, "is_admin": False,
             "kids_view": True},
            {"id": 3, "name": "Соня", "telegram_linked": False, "is_admin": False},
        ]  # fmt: skip

    async def language(self, tg, code):
        return "ru"

    async def me(self, tg):
        if not self.linked:
            raise NotLinked(404, "x")
        return self.user

    async def link(self, tg, code, language):
        if code != "secret-code" or self.linked:
            raise ApiError(404, "Код не найден или истёк")
        self.linked = True
        return {"user_id": 2, "name": "Таня", "language": "ru", "invited": True}

    async def household(self, tg):
        return {"members": [{"kids_view": False, "bot_player": False} | m for m in self.members]}

    async def invite(self, tg, member):
        return "secret-code"

    async def people(self):
        return [{"user_id": 2, "telegram_id": 42, "language": "ru"}]


class FakeChallenges:
    """Игра идёт третий день, двое уже играют."""

    def __init__(self):
        today = datetime.now(UTC).date()
        self.start = today - timedelta(days=2)
        self.mine = None  # (выбор) после входа
        self.subs = {}
        self.balance = 7000
        self.on = False
        self.queue = []
        self.asked = []  # кого звали в игру
        self.reaches = True  # включены ли у человека сообщения бота
        self.acked = []

    def forget(self, tg):
        pass

    def short(self):
        return {
            "id": 5, "title": "Неделя", "start_day": self.start.isoformat(), "today": 2,
            "playing": bool(self.mine), "invited": False, "open": True, "finished": False,
            "stake": 0,
        }  # fmt: skip

    async def games(self, tg):
        return [self.short()]

    async def game(self, tg, cid):
        assert cid == 5
        days_of = {1: range(7), 2: []}
        mine = [[] for _ in range(7)]
        if self.mine:
            days_of[2] = [d for x in self.mine["tasks"] for d in x["days"]]
            for n, x in enumerate(self.mine["tasks"]):
                steps = ["plan", "process", "result"] if x.get("by_steps") else ["proof"]
                for d in x["days"]:
                    mine[d].append({
                        "id": 10 + n, "title": x["title"], "training": None, "sets": [],
                        "shots": steps if x["needs_proof"] else [],
                        "submission": self.subs.get((10 + n, self.day(d))),
                    })  # fmt: skip
        players = [{"id": 1, "name": "Папа", "stake": 7000}]
        if self.mine:
            players.append({"id": 2, "name": "Таня", "stake": self.mine["stake"]})
        return self.short() | {
            "players": players,
            "invited_players": [{"id": 2, "name": "Таня", "stake": 0}] if self.asked else [],
            "tasks": [{"player_id": 1, "title": "Бег", "training": None}],
            "mine": mine,
            "days": [
                {
                    "day": d, "settled": d < 1,
                    "settles_at": datetime.combine(
                        self.start + timedelta(days=d + 1), datetime.min.time(), UTC
                    ).isoformat(),
                    "cells": [
                        {"player_id": p["id"], "tasks": int(d in days_of[p["id"]]),
                         "accepted": int(p["id"] == 1 and d < 2)}
                        for p in players
                    ],
                }
                for d in range(7)
            ],
        }  # fmt: skip

    def day(self, d):
        return (self.start + timedelta(days=d)).isoformat()

    async def join(self, tg, player, cid, choice=None):
        assert player == 2
        self.mine = choice
        self.balance -= choice["stake"]

    async def invite(self, tg, player, cid):
        self.asked.append(player)
        return self.reaches

    async def wallet(self, tg):
        return {"balance": self.balance, "savings": None}

    async def submit(self, tg, task, day, kind, file, at):
        old = self.subs.get((task, day), {"sent": []})
        needed = 3 if self.mine["tasks"][task - 10].get("by_steps") else 1
        sent = [*old["sent"], kind] if kind not in old["sent"] else old["sent"]
        status = "pending" if len(sent) >= needed or not file else "draft"
        self.subs[task, day] = {"status": status, "sent": sent, "reason": None, "file": file}

    async def withdraw(self, tg, task, day):
        del self.subs[task, day]

    async def notices_on(self, tg):
        return self.on

    async def set_notices(self, tg, on):
        self.on = on

    async def notices(self):
        return self.queue

    async def notices_done(self, ids):
        self.acked += ids


class Chat:
    """Переписка: что написал или нажал человек и что ответил бот."""

    def __init__(self, type_="private"):
        self.api, self.game, self.out, self.type = FakeApi(), FakeChallenges(), [], type_
        data = {"api": self.api, "challenges": self.game}

        async def download_as_bytearray():
            return bytearray(b"\xff\xd8\xff")

        async def get_file(file_id):
            return NS(download_as_bytearray=download_as_bytearray)

        self.ctx = NS(
            user_data={}, args=[], application=NS(bot_data=data),
            bot=NS(username="who_bot", get_file=get_file),
        )  # fmt: skip

    def _update(self, **message):
        async def reply_text(text, **kw):
            self.out.append((text, kw))

        fields = {"text": None, "photo": (), "video": None, "document": None} | message
        msg = NS(reply_text=reply_text, date=datetime.now(UTC), **fields)
        user = NS(id=42, language_code="ru")
        return NS(
            callback_query=None, effective_message=msg, effective_user=user,
            effective_chat=NS(type=self.type),
        )  # fmt: skip

    async def start(self, code=""):
        self.ctx.args = [code] if code else []
        await handlers.start(self._update(text="/start"), self.ctx)

    async def say(self, text):
        await handlers.free_text(self._update(text=text), self.ctx)
        return self.last

    async def photo(self, size=1000):
        photo = (NS(file_id="f", file_size=size),)
        await game_handlers.take_file(self._update(photo=photo), self.ctx)
        return self.last

    async def press(self, label):
        """Нажать кнопку, которая сейчас на экране, через тот же разбор, что и у бота."""
        rows = self.out[-1][1]["reply_markup"].inline_keyboard
        data = next(b.callback_data for row in rows for b in row if b.text.startswith(label))
        assert len(data.encode()) <= 64
        handler = next(h for p, h in game_handlers.BUTTONS.items() if re.fullmatch(f"w:{p}", data))
        update = self._update()

        async def answer(*a, **kw):
            pass

        async def edit_message_text(text, **kw):
            self.out.append((text, kw))

        update.callback_query = NS(data=data, answer=answer, edit_message_text=edit_message_text)
        await handler(update, self.ctx)
        return self.last

    @property
    def last(self):
        return self.out[-1][0]


async def in_game(plan="10 000 шагов"):
    chat = Chat()
    await chat.say("Игра")
    await chat.press("Выбрать занятие")
    await chat.press(plan)
    return chat


async def test_personal_link_opens_the_game():
    chat = Chat()
    chat.api.linked = False
    await chat.start("secret-code")
    assert "Привет, Таня!" in chat.out[0][0]
    assert chat.out[0][1]["reply_markup"] is handlers.GAME_MENUS["ru"]
    assert "Папа" in chat.last and "Как играем" in chat.last
    assert chat.game.on
    await chat.start("secret-code")  # нажали ссылку второй раз
    assert "Не получилось" not in chat.last

    chat.api.linked = False
    await chat.start("old")
    assert "Код не найден" in chat.last


async def test_steps_from_choice_to_photo():
    chat = await in_game()
    assert "Ставка: <b>50 монет</b>, в день на кону 10 монет" in chat.last
    assert "останется 20 монет" in chat.last
    assert "Ты в игре!" in await chat.press("Играю, ставлю 50 монет")
    [task] = chat.game.mine["tasks"]
    assert task == {"title": "10 000 шагов", "days": [2, 3, 4, 5, 6], "needs_proof": True}
    assert (chat.game.mine["stake"], chat.game.mine["minutes"], chat.game.on) == (5000, 60, True)

    assert "На проверку" in (await chat.photo()).title() or "на проверку" in chat.last
    [(where, sub)] = chat.game.subs.items()
    assert where == (10, date.today().isoformat())
    assert sub["file"] == (b"\xff\xd8\xff", "image/jpeg")

    assert "Заменить фото?" in await chat.photo()  # второе фото само ничего не портит
    assert "Принял" in await chat.press("10 000 шагов")
    await chat.press("Отменить")
    assert chat.game.subs == {}

    assert "Ещё в игре: 50 монет" in await chat.say("Кошелёк")
    text = await chat.say("📷 Сдать фото")  # только то, что сделать сейчас и как
    assert text.index("10 000 шагов") < text.index("пришли сюда") < text.index("нажми скрепку")
    assert "Папа" not in text and "reply_markup" not in chat.out[-1][1]
    text = await chat.photo()
    assert "Принял" in text and "За сегодня всё сдано" in text and "Дальше: " in text
    assert "на проверке" in (text := await chat.say("📷 Сдать фото")) and "скрепку" not in text
    assert "Таня: сдано дней 0 из 0" in await chat.say("🏁 Как идёт игра")
    rows = chat.out[-1][1]["reply_markup"].inline_keyboard  # «Не присылать» не первая и не одна
    assert [b.text for row in rows for b in row] == ["📷 Сдать фото", "Не присылать сообщения"]
    assert "За сегодня всё сдано" in await chat.press("📷 Сдать фото")


async def test_challenges_button_brings_the_game_keyboard_back():
    chat = await in_game()
    await chat.press("Играю")
    await chat.say("Ещё")
    assert chat.out[-1][1]["reply_markup"] is handlers.MENUS["ru"]
    await chat.say("Челленджи")
    assert chat.out[-2][1]["reply_markup"] is handlers.GAME_MENUS["ru"]
    assert "пришли сюда" in chat.last
    for name in ("📷 Сдать фото", "Что сегодня"):  # второе — старая клавиатура
        assert "пришли сюда" in await chat.say(name)


async def test_any_words_lead_the_player_to_today():
    chat = await in_game()
    await chat.press("Играю")
    assert "10 000 шагов" in await chat.say("как тут отправить?")
    assert chat.out[-2][1]["reply_markup"] is handlers.GAME_MENUS["ru"]
    chat.api.user |= {"is_admin": True}  # админу бот служит и дневником
    assert "Внести время" in await chat.say("как тут отправить?")


async def test_today_shows_the_game_too(monkeypatch):
    chat = await in_game()
    await chat.press("Играю")

    async def day(tg):
        return {}

    chat.api.day = day
    monkeypatch.setattr(handlers.texts, "day_summary", lambda t, day, me: "дневник")
    await chat.say("Сегодня")
    assert chat.out[-2][0] == "дневник"
    assert "Что сделать сегодня" in chat.last and "10 000 шагов" in chat.last
    chat.api.user |= {"bot_player": False}
    assert await chat.say("Сегодня") == "дневник"


async def test_own_activity_days_and_stake():
    chat = await in_game("Своё занятие")
    await chat.say("Йога <в парке>")
    text = await chat.press("полчаса")
    assert "Йога &lt;в парке&gt;, полчаса" in text
    await chat.press("Другие дни")
    first = chat.out[-1][1]["reply_markup"].inline_keyboard[0][0].text
    await chat.press(first)
    await chat.press("Готово")
    assert "Ставка: <b>20 монет</b>" in chat.last  # 4 дня по 5
    old = len(chat.out) - 1
    await chat.press("Другая ставка")
    assert "от 1 до 70" in await chat.say("500")
    assert "<b>12,5 монеты</b>" in await chat.say("12,5")
    # кнопка со старого экрана не спишет другую сумму
    chat.out.append(chat.out[old])
    await chat.press("Играю, ставлю 20 монет")
    assert chat.game.mine is None
    await chat.press("Играю, ставлю 12,5")
    assert chat.game.mine["stake"] == 1250
    assert chat.game.mine["tasks"][0]["days"] == [3, 4, 5, 6]
    assert "Первый день" in chat.last


async def test_no_days_and_no_coins():
    chat = await in_game()
    await chat.press("Другие дни")
    for _ in range(5):
        await chat.press("✓")
    assert "хотя бы один день" in await chat.press("Готово")
    chat.game.balance = 50
    chat.ctx.user_data["game"]["days"] = [3]
    assert "пусто" in await chat.press("Готово")


async def test_workout_asks_for_three_photos():
    chat = await in_game("Тренировка")
    await chat.press("1 час")
    chat.ctx.user_data["game"]["days"] = [2]
    await chat.press("Играю")
    assert "фото плана" in chat.last
    assert "видно часы" in await chat.photo()
    assert "2 из 3. Теперь пришли фото итога" in await chat.photo()
    assert "Принял: Тренировка" in await chat.photo()
    [sub] = chat.game.subs.values()
    assert sub["sent"] == ["plan", "process", "result"]

    sub["status"] = "rejected"  # после отказа серия начинается сначала
    assert "видно часы" in await chat.photo()
    [sub] = chat.game.subs.values()
    assert sub["sent"] == ["plan"]


async def test_dance_without_a_photo():
    chat = await in_game("Танец")
    await chat.press("15 минут")
    await chat.press("Играю")
    assert "Фото по желанию" in chat.last
    assert "Отметил" in await chat.press("Готово")


async def test_big_file_and_nothing_to_send():
    chat = Chat()
    assert "до 20 МБ" in await chat.photo(size=21 * 1024 * 1024)
    assert "сдавать нечего" in await chat.photo()


async def test_only_invited_play_here():
    chat = Chat()
    chat.api.user |= {"bot_player": False}
    assert "кого позвал админ" in await chat.say("Игра")
    assert "кого позвал админ" in await chat.photo()


async def test_not_in_groups():
    chat = Chat("group")
    assert "только в личном чате" in await chat.say("Игра")


async def test_restart_loses_only_the_draft():
    chat = await in_game()
    chat.ctx.user_data.clear()
    assert "Давай сначала" in await chat.press("Играю")
    assert chat.game.mine is None


async def test_admin_invites_anyone_after_a_warning():
    chat = Chat()
    chat.api.user = chat.api.members[0] | {"bot_player": False, "login": "p"}
    await chat.say("Игра")
    await chat.press("Позвать в игру")
    names = [b.text for row in chat.out[-1][1]["reply_markup"].inline_keyboard for b in row]
    assert names == ["Таня", "Соня"]
    assert "ВНИМАНИЕ" in await chat.press("Соня")
    assert "Кого зовём?" in await chat.press("Назад")
    await chat.press("Таня")
    await chat.press("Понимаю, позвать")
    assert "Перешли" in chat.out[-2][0]
    assert "https://t.me/who_bot?start=secret-code" in chat.last
    assert chat.game.asked == [2]  # и в игре сразу видно, что ответа ещё нет


async def test_admin_invites_again_with_one_tap():
    chat = Chat()
    chat.api.user = chat.api.members[0] | {"bot_player": False, "login": "p"}
    chat.api.members[1] |= {"telegram_linked": True, "bot_player": True}
    await chat.say("Челленджи")
    await chat.press("Позвать в игру")
    await chat.press("Таня")  # уже в боте: без предупреждения и новой ссылки
    assert "Таня получит приглашение" in chat.out[-2][0]
    assert "https://t.me/who_bot?start=game" in chat.last
    await chat.say("Челленджи")
    await chat.press("🔔 Позвать снова: Таня")
    assert chat.game.asked == [2, 2]
    await chat.say("Челленджи")
    await chat.press("Позвать в игру")
    chat.game.reaches = False
    await chat.press("Таня, ещё без ответа")
    assert "сообщения от бота выключены" in chat.out[-2][0]


async def test_reminder_link_opens_the_game():
    chat = Chat()
    await chat.start("game")
    assert "Можно войти" in chat.last
    assert chat.out[-1][1]["reply_markup"].inline_keyboard[0][0].text == "Выбрать занятие"


async def test_minutes_still_work_after_the_game():
    chat = await in_game("Своё занятие")

    async def roles(tg):
        return []

    chat.api.roles = roles
    await handlers.choose_role(chat._update(text="/log"), chat.ctx)
    assert "game_wait" not in chat.ctx.user_data


async def test_server_error_in_words():
    chat = await in_game()

    async def join(*a):
        raise ApiError(409, "game_over")

    chat.game.join = join
    assert await chat.press("Играю") == "Не получилось: эта игра уже закончилась."


async def test_queue_is_delivered_and_confirmed():
    from telegram.error import Forbidden, TimedOut

    chat, sent = Chat(), []
    day = {
        "day": "2026-12-30", "done": True, "coins": 1000, "stake": 1000, "carried": False,
        "balance": 3000, "in_game": 4000, "last": False,
    }  # fmt: skip
    chat.game.queue = [
        {"id": 1, "player_id": 2, "kind": "day", "data": day},
        {"id": 2, "player_id": 9, "kind": "day", "data": day},  # Telegram отвязали
        {"id": 3, "player_id": 2, "kind": "new-kind", "data": {}},
        {"id": 4, "player_id": 2, "kind": "bonus", "data": {"coins": 500}},
        {"id": 5, "player_id": 2, "kind": "invited", "data": {"title": "A"}},
    ]
    fail = {"бонус": TimedOut(), "зовут": Forbidden("blocked")}

    async def send_message(chat_id, text, **kw):
        for word, exc in fail.items():
            if word in text:
                raise exc
        sent.append((chat_id, text))

    chat.ctx.bot.send_message = send_message
    await game_handlers.deliver(chat.ctx)
    assert sent == [
        (42, "Ср: всё сделано, <b>+10 монет</b>.\nВ кошельке: 30 монет, ещё в игре: 40 монет.")
    ]  # noqa: E501
    assert chat.game.acked == [1, 2, 3, 5]  # бонус дойдёт в следующий раз


def test_every_kind_of_notice_reads_well():
    task = {"title": "Шаги", "training": None, "by": "Папа"}
    base = {"day": "2026-12-31", "stake": 1000, "balance": 3000, "in_game": 0, "last": True}
    cases = {
        "accepted": task | {"coins": 1000, "at": "2026-12-31T12:00:00+01:00"},
        "rejected": task | {"reason": "Темно"},
        "left": {"todo": [task]},
        "day": base | {"done": False, "coins": 0, "carried": False},
    }
    for t in LANGUAGES.values():
        for kind, data in cases.items():
            text = game.notice(t.game, kind, data, t.decimal)
            assert text and "{" not in text
    assert "чт, 12:00" in game.notice(RU.game, "accepted", cases["accepted"], ",")
