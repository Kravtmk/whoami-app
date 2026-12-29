"""Точка входа бота: long polling, одна реплика.

Для 2+ реплик бота нужен webhook вместо polling: Telegram отдаёт обновления только одному
получателю. Для семейного MVP одной реплики достаточно.
"""

import datetime as dt
import logging

from telegram import MenuButtonCommands, Update
from telegram.ext import Application, ContextTypes

from . import game_handlers, handlers
from .api import Api
from .challenges import Challenges
from .config import get_settings
from .health import State, start_health_server
from .i18n import DEFAULT_LANGUAGE, LANGUAGES
from .logging import setup_logging

log = logging.getLogger("whoami.bot")


async def check_api(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    State.api_ok = await handlers.api(ctx).healthy()


async def on_start(app: Application) -> None:
    s = get_settings()
    app.bot_data["api"] = Api(s.api_base_url, s.bot_api_token, s.api_timeout)
    if s.challenges_api_url:
        app.bot_data["challenges"] = Challenges(
            s.challenges_api_url, s.challenges_token, app.bot_data["api"], s.api_timeout
        )
        app.job_queue.run_repeating(game_handlers.deliver, interval=30, first=5, name="notices")
    State.api_ok = await app.bot_data["api"].healthy()
    State.polling = True
    # меню команд заменяет то, что осталось от прежних ботов на этом токене
    try:
        for code, t in LANGUAGES.items():
            # меню на эталонном языке видят и те, чей язык Telegram нам незнаком
            language_code = None if code == DEFAULT_LANGUAGE else code
            await app.bot.set_my_commands(list(t.commands.items()), language_code=language_code)
    except Exception:  # noqa: BLE001 — без меню бот всё равно работает
        log.warning("set_my_commands failed")
    # Кнопка слева от поля ввода открывает сайт, но только тем, кто уже вошёл и пользуется им.
    # Новый человек и игрок из чата вместо игры попали бы по ней на форму входа.
    if s.mini_app_url:
        try:
            await app.bot.set_chat_menu_button(menu_button=MenuButtonCommands())
            for p in await app.bot_data["api"].people():
                me = await app.bot_data["api"].me(p["telegram_id"])
                await handlers.set_app_button(app.bot, p["telegram_id"], me)
        except Exception:  # noqa: BLE001 — без кнопки бот всё равно работает
            log.warning("set_chat_menu_button failed")
    jq = app.job_queue
    jq.run_repeating(check_api, interval=30, first=30, name="api-check")
    # Каждый час в :00 (UTC). API само решает, у кого сейчас местный час напоминания.
    now = dt.datetime.now(dt.UTC)
    next_hour = (now + dt.timedelta(hours=1)).replace(minute=0, second=5, microsecond=0)
    jq.run_repeating(handlers.remind, interval=3600, first=next_hour, name="reminders")
    log.info("bot started", extra={"extra_fields": {"api": s.api_base_url, "api_ok": State.api_ok}})


async def on_stop(app: Application) -> None:
    State.polling = False
    await app.bot_data["api"].close()
    if "challenges" in app.bot_data:
        await app.bot_data["challenges"].close()
    log.info("bot stopped")


async def on_error(update: object, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("handler error", exc_info=ctx.error)


def main() -> None:
    s = get_settings()
    setup_logging(s.log_level)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # не логировать URL с токеном бота
    start_health_server(s.health_port)

    app = (
        Application.builder()
        .token(s.telegram_bot_token)
        .post_init(on_start)
        .post_shutdown(on_stop)
        .build()
    )
    if s.challenges_api_url:
        handlers.add_game_button()
        game_handlers.register(app)
    handlers.register(app)
    app.add_error_handler(on_error)
    # run_polling сам ловит SIGTERM и корректно останавливается
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=False)


if __name__ == "__main__":
    main()
