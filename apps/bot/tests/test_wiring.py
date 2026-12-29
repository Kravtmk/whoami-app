from telegram.ext import Application

from bot import handlers
from bot.api import NotLinked
from bot.config import Settings

SECRETS = {"telegram_bot_token": "123456:TEST", "bot_api_token": "x" * 16}


def test_handlers_register():
    app = Application.builder().token("123456:TEST").build()
    handlers.register(app)
    assert len(app.handlers[0]) == 27


async def test_health_server():
    import httpx

    from bot.health import State, start_health_server

    server = start_health_server(0)
    port = server.server_address[1]
    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}") as c:
        assert (await c.get("/healthz")).status_code == 200
        State.polling, State.api_ok = True, False
        assert (await c.get("/readyz")).status_code == 503
        State.api_ok = True
        assert (await c.get("/readyz")).status_code == 200
        assert "whoami_bot_commands_total" in (await c.get("/metrics")).text
    server.shutdown()


class _Msg:
    def __init__(self, text):
        self.text = text
        self.sent = []

    async def reply_text(self, text, **kw):
        self.sent.append((text, kw))


class _Upd:
    callback_query = None

    def __init__(self, text):
        self.effective_message = _Msg(text)
        self.effective_user = type("U", (), {"id": 42, "language_code": "en"})()


class _FakeApi:
    lang = "ru"

    async def language(self, tg, telegram_code):
        return self.lang

    async def set_language(self, tg, language):
        self.lang = language

    def __init__(self):
        self.linked = True
        self.known = [{"id": 7, "name": "Работа", "category": "work", "status": "on"}]

    async def me(self, tg):
        if not self.linked:
            raise NotLinked(404, "not linked")
        return {"name": "Папа", "login": "papa"}

    async def household(self, tg):
        return {"name": "Семья"}

    async def unlink(self, tg):
        self.linked = False

    async def roles(self, tg):
        return self.known

    async def add_role(self, tg, name, category):
        role = {"id": 8, "name": name, "category": category, "status": "on"}
        self.known.append(role)
        return role

    async def set_role_status(self, tg, role_id, status):
        next(r for r in self.known if r["id"] == role_id)["status"] = status


class _Ctx:
    def __init__(self):
        self.user_data = {}
        self.args = []
        self.bot = None  # Telegram здесь не нужен: без https кнопки сайта нет
        self.application = type("A", (), {"bot_data": {"api": _FakeApi()}})()


async def test_old_keyboard_text_gets_new_menu():
    from bot import handlers
    from bot.i18n import RU

    upd = _Upd("➕ Add Time")
    await handlers.free_text(upd, _Ctx())
    text, kw = upd.effective_message.sent[-1]
    assert text == RU.unknown.format(log=RU.btn_log)
    assert kw["reply_markup"] is handlers.MENUS["ru"]


async def test_bare_minutes_ask_role_with_save_buttons():
    from bot import handlers

    upd = _Upd("60")
    await handlers.free_text(upd, _Ctx())
    text, kw = upd.effective_message.sent[-1]
    assert "какая роль" in text
    assert "papa" in text
    btn = kw["reply_markup"].inline_keyboard[0][0]
    assert btn.callback_data == "m:7:60"


async def test_log_time_without_a_role():
    ctx = _Ctx()
    fake = ctx.application.bot_data["api"]
    added = []

    async def add_segment(tg, target, minutes):
        added.append((target, minutes))
        seg = {"role_id": None, "role_name": None, "category": target, "minutes": minutes}
        day = {"tracked_minutes": minutes, "unaccounted_minutes": 1440 - minutes}
        return {"segments": [seg], **day}

    fake.add_segment = add_segment
    ask = _Upd("240")
    await handlers.free_text(ask, ctx)
    assert "k:240" in _buttons(ask.effective_message.sent[-1][1])

    pick = _press("k:240")
    await handlers.choose_category(pick, ctx)
    buttons = _buttons(pick.effective_message.sent[-1][1])
    assert "m:life:240" in buttons
    assert "m:work:240" not in buttons  # роль «Работа» уже есть

    done = _press("m:life:240")
    await handlers.picked_minutes(done, ctx)
    assert "Семья и близкие — 4 ч" in done.effective_message.sent[-1][0]

    # то же без минут заранее: сначала категория, потом минуты текстом
    pick = _press("k")
    await handlers.choose_category(pick, ctx)
    assert "r:life" in _buttons(pick.effective_message.sent[-1][1])
    await handlers.picked_role(_press("r:life"), ctx)
    await handlers.free_text(_Upd("1:30"), ctx)
    assert added == [("life", 240), ("life", 90)]


async def test_language_button_switches_menu():
    from bot import handlers
    from bot.i18n import IT

    upd = _Upd("")

    class Query:
        data = "l:it"

        async def answer(self):
            pass

    upd.callback_query = Query()
    ctx = _Ctx()
    await handlers.picked_language(upd, ctx)
    text, kw = upd.effective_message.sent[-1]
    assert text == IT.language_set
    assert kw["reply_markup"] is handlers.MENUS["it"]
    assert ctx.application.bot_data["api"].lang == "it"


async def test_reminder_uses_each_persons_language(monkeypatch):
    from bot import handlers

    monkeypatch.setattr(handlers, "get_settings", lambda: type("S", (), {"reminder_hour": 21})())
    ctx, sent = _Ctx(), []

    async def reminders(hour):
        return [{"telegram_id": 1, "language": "en"}, {"telegram_id": 2, "language": "it"}]

    async def send_message(chat, text, reply_markup):
        sent.append((chat, text, reply_markup))

    ctx.application.bot_data["api"].reminders = reminders
    ctx.bot = type("B", (), {"send_message": staticmethod(send_message)})()
    await handlers.remind(ctx)
    assert "Log time" in sent[0][1]
    assert "Registra tempo" in sent[1][1]
    assert sent[1][2] is handlers.MENUS["it"]


def _press(data):
    """Нажатие кнопки под сообщением: ответ приходит правкой этого же сообщения."""
    upd = _Upd("")

    class Query:
        def __init__(self):
            self.data = data

        async def answer(self):
            pass

        async def edit_message_text(self, text, **kw):
            upd.effective_message.sent.append((text, kw))

    upd.callback_query = Query()
    return upd


def _buttons(kw):
    return [b.callback_data for row in kw["reply_markup"].inline_keyboard for b in row]


async def test_create_role_in_the_bot():
    ctx = _Ctx()
    ctx.user_data[handlers.PENDING_ROLE] = 7
    await handlers.new_role(_press("new"), ctx)

    taken = _Upd("работа")
    await handlers.free_text(taken, ctx)
    assert "уже есть" in taken.effective_message.sent[-1][0]

    long = _Upd("я" * 51)
    await handlers.free_text(long, ctx)
    assert "50" in long.effective_message.sent[-1][0]

    named = _Upd("  Геймер   60 ")
    await handlers.free_text(named, ctx)
    text, kw = named.effective_message.sent[-1]
    assert "«Геймер 60»" in text
    assert "c:leisure" in _buttons(kw)

    done = _press("c:leisure")
    await handlers.picked_category(done, ctx)
    assert ctx.application.bot_data["api"].known[-1]["name"] == "Геймер 60"
    assert "r:8" in _buttons(done.effective_message.sent[-1][1])
    assert ctx.user_data == {}


async def test_any_other_button_interrupts_role_creation():
    ctx = _Ctx()
    await handlers.new_role(_press("new"), ctx)
    await handlers.free_text(_Upd("Роли"), ctx)
    upd = _Upd("60")
    await handlers.free_text(upd, ctx)
    assert "какая роль" in upd.effective_message.sent[-1][0]


async def test_role_status_changes_from_its_card():
    ctx = _Ctx()
    card = _press("o:7")
    await handlers.open_role(card, ctx)
    assert _buttons(card.effective_message.sent[-1][1]) == ["r:7", "s:7:paused", "s:7:off", "roles"]
    off = _press("s:7:off")
    await handlers.set_role_status(off, ctx)
    text, kw = off.effective_message.sent[-1]
    assert "○ Выкл" in text
    assert _buttons(kw) == ["o:7", "new"]


async def test_account_and_sign_out(monkeypatch):
    monkeypatch.setattr(handlers, "get_settings", lambda: Settings(web_url="http://w", **SECRETS))
    ctx = _Ctx()
    upd = _Upd("Аккаунт")
    await handlers.free_text(upd, ctx)
    text, kw = upd.effective_message.sent[-1]
    assert "Логин: papa" in text
    assert _buttons(kw) == ["out:ask"]

    await handlers.sign_out(_press("out:ask"), ctx)
    await handlers.sign_out(_press("out:no"), ctx)
    assert ctx.application.bot_data["api"].linked

    await handlers.sign_out(_press("out:yes"), ctx)
    assert not ctx.application.bot_data["api"].linked
    upd = _Upd("/me")
    await handlers.account(upd, ctx)
    assert upd.effective_message.sent[-1][0].startswith("Вход не выполнен.")


async def test_account_opens_the_app_only_in_private_chat(monkeypatch):
    settings = Settings(web_url="https://w.example", **SECRETS)
    monkeypatch.setattr(handlers, "get_settings", lambda: settings)
    for chat, first in (("private", "https://w.example"), ("group", None)):
        upd = _Upd("/me")
        upd.effective_chat = type("C", (), {"type": chat})()
        await handlers.account(upd, _Ctx())
        button = upd.effective_message.sent[-1][1]["reply_markup"].inline_keyboard[0][0]
        assert (button.web_app.url if button.web_app else None) == first


async def test_menu_button_is_set_only_for_https(monkeypatch):
    from unittest.mock import AsyncMock, MagicMock

    from bot import main

    people = {1: {"is_admin": True}, 2: {"bot_player": True}, 3: {"bot_player": False}}
    api = AsyncMock()
    api.people.return_value = [{"telegram_id": tg} for tg in people]
    api.me.side_effect = people.get
    monkeypatch.setattr(main, "Api", lambda *a: api)
    for url, expected in (
        # новым и тем, кто играет в чате, — команды; сайт только тем, кто им пользуется
        ("https://w.example", {None: "commands", 1: "web_app", 2: "commands", 3: "web_app"}),
        ("http://localhost:8080", {}),
    ):
        settings = Settings(web_url=url, **SECRETS)
        monkeypatch.setattr(main, "get_settings", lambda s=settings: s)
        monkeypatch.setattr(handlers, "get_settings", lambda s=settings: s)
        app = MagicMock(bot=AsyncMock(), bot_data={})
        await main.on_start(app)
        got = [c.kwargs for c in app.bot.set_chat_menu_button.await_args_list]
        assert {k.get("chat_id"): k["menu_button"].type for k in got} == expected
