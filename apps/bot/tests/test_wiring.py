from telegram.ext import Application

from bot import handlers


def test_handlers_register():
    app = Application.builder().token("123456:TEST").build()
    handlers.register(app)
    assert len(app.handlers[0]) == 11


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
        self.effective_user = type("U", (), {"id": 42})()


class _FakeApi:
    async def roles(self, tg):
        return [{"id": 7, "name": "Работа", "status": "on"}]


class _Ctx:
    def __init__(self):
        self.user_data = {}
        self.args = []
        self.application = type("A", (), {"bot_data": {"api": _FakeApi()}})()


async def test_old_keyboard_text_gets_new_menu():
    from bot import handlers, texts

    upd = _Upd("➕ Add Time")
    await handlers.free_text(upd, _Ctx())
    text, kw = upd.effective_message.sent[-1]
    assert text == texts.UNKNOWN
    assert kw["reply_markup"] is handlers.MENU


async def test_bare_minutes_ask_role_with_save_buttons():
    from bot import handlers

    upd = _Upd("60")
    await handlers.free_text(upd, _Ctx())
    text, kw = upd.effective_message.sent[-1]
    assert "какая роль" in text
    btn = kw["reply_markup"].inline_keyboard[0][0]
    assert btn.callback_data == "m:7:60"
