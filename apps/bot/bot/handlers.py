"""Обработчики Telegram. Вся логика данных в API, здесь только диалог."""

import logging
from functools import wraps

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, filters
from telegram.ext import MessageHandler as Msg

from . import texts
from .api import Api, ApiError, NotLinked
from .config import get_settings
from .metrics import COMMANDS, REMINDERS_SENT

log = logging.getLogger("whoami.bot")

MENU = ReplyKeyboardMarkup(
    [
        [KeyboardButton(texts.BTN_LOG)],
        [KeyboardButton(texts.BTN_TODAY), KeyboardButton(texts.BTN_WEEK)],
    ],
    resize_keyboard=True,
)
PENDING_ROLE = "pending_role"  # ключ в user_data: роль выбрана, ждём минуты текстом


def api(ctx: ContextTypes.DEFAULT_TYPE) -> Api:
    return ctx.application.bot_data["api"]


def command(name: str):
    """Метрика + единая обработка ошибок API для каждого обработчика."""

    def deco(fn):
        @wraps(fn)
        async def wrapper(update: Update, ctx: ContextTypes.DEFAULT_TYPE, *args):
            COMMANDS.labels(name).inc()
            try:
                await fn(update, ctx, *args)
            except NotLinked:
                # ставим нашу клавиатуру: у старых ботов на этом токене могла остаться своя
                kb = None if update.callback_query else MENU
                await reply(update, texts.start_unlinked(get_settings().web_url), reply_markup=kb)
            except ApiError as exc:
                log.warning(
                    "api error", extra={"extra_fields": {"cmd": name, "status": exc.status}}
                )
                await reply(update, f"Не получилось: {exc.detail}")

        return wrapper

    return deco


async def reply(update: Update, text: str, **kw) -> None:
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text, **kw)
    elif update.effective_message:
        await update.effective_message.reply_text(text, **kw)


def tg_id(update: Update) -> int:
    assert update.effective_user is not None
    return update.effective_user.id


# --- команды ---


@command("start")
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    me = await api(ctx).me(tg_id(update))
    await update.effective_message.reply_text(texts.start_linked(me["name"]), reply_markup=MENU)


@command("link")
async def link(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not ctx.args:
        await reply(update, "Пришли код так: /link 123456")
        return
    try:
        res = await api(ctx).link(tg_id(update), ctx.args[0].strip())
    except ApiError as exc:
        await reply(update, f"Не получилось привязать: {exc.detail}")
        return
    await update.effective_message.reply_text(
        f"Готово, {res['name']}! Telegram привязан.", reply_markup=MENU
    )


@command("log")
async def choose_role(
    update: Update, ctx: ContextTypes.DEFAULT_TYPE, minutes: int | None = None
) -> None:
    """Выбор роли. Если минуты уже известны (написали «60»), кнопка сразу сохраняет."""
    roles = [r for r in await api(ctx).roles(tg_id(update)) if r["status"] != "off"]
    if not roles:
        await reply(update, "У тебя нет включённых ролей. Добавь их в вебе.")
        return
    rows, row = [], []
    for r in roles:
        data = f"r:{r['id']}" if minutes is None else f"m:{r['id']}:{minutes}"
        row.append(InlineKeyboardButton(r["name"], callback_data=data))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    question = "Какая роль?" if minutes is None else f"{texts.fmt_minutes(minutes)} — какая роль?"
    await update.effective_message.reply_text(question, reply_markup=InlineKeyboardMarkup(rows))


@command("pick_role")
async def picked_role(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    role_id = int(update.callback_query.data.split(":")[1])
    ctx.user_data[PENDING_ROLE] = role_id
    buttons = [
        InlineKeyboardButton(texts.fmt_minutes(m), callback_data=f"m:{role_id}:{m}")
        for m in texts.MINUTE_PRESETS
    ]
    rows = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    await reply(
        update,
        "Сколько? Нажми кнопку или напиши, например: 40, 1:30, 2ч, 1ч15",
        reply_markup=InlineKeyboardMarkup(rows),
    )


@command("pick_minutes")
async def picked_minutes(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    _, role_id, minutes = update.callback_query.data.split(":")
    ctx.user_data.pop(PENDING_ROLE, None)
    await save(update, ctx, int(role_id), int(minutes))


@command("text")
async def free_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.effective_message.text or ""
    if text == texts.BTN_LOG:
        await choose_role(update, ctx)
        return
    if text == texts.BTN_TODAY:
        await today(update, ctx)
        return
    if text == texts.BTN_WEEK:
        await week(update, ctx)
        return
    role_id = ctx.user_data.get(PENDING_ROLE)
    minutes = texts.parse_minutes(text)
    if role_id is None:
        if minutes is not None:
            await choose_role(update, ctx, minutes)
            return
        # незнакомый текст (в том числе кнопки старого бота): заменяем клавиатуру на нашу
        await update.effective_message.reply_text(texts.UNKNOWN, reply_markup=MENU)
        return
    if minutes is None:
        await reply(update, "Не понял, сколько это. Примеры: 40, 1:30, 2ч, 1ч15")
        return
    ctx.user_data.pop(PENDING_ROLE, None)
    await save(update, ctx, role_id, minutes)


async def save(update: Update, ctx: ContextTypes.DEFAULT_TYPE, role_id: int, minutes: int) -> None:
    day = await api(ctx).add_segment(tg_id(update), role_id, minutes)
    role_name = next(
        (s["role_name"] for s in reversed(day["segments"]) if s["role_id"] == role_id), "Роль"
    )
    await reply(update, texts.logged(role_name, minutes, day))


@command("today")
async def today(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    day = await api(ctx).day(tg_id(update))
    await update.effective_message.reply_text(texts.day_summary(day), reply_markup=MENU)


@command("week")
async def week(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        texts.wheel_summary(await api(ctx).wheel(tg_id(update), "week"))
    )


@command("month")
async def month(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        texts.wheel_summary(await api(ctx).wheel(tg_id(update), "month"))
    )


@command("highlight")
async def highlight(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    text = " ".join(ctx.args or []).strip()
    if not text:
        await reply(update, "Напиши так: /hl 50 отжиманий")
        return
    await api(ctx).add_highlight(tg_id(update), text)
    await reply(update, f"Хайлайт записан: {text}")


@command("undo")
async def undo(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    day = await api(ctx).day(tg_id(update))
    if not day["segments"]:
        await reply(update, "За сегодня нечего убирать.")
        return
    last = day["segments"][-1]
    await api(ctx).delete_segment(tg_id(update), last["id"])
    await reply(update, f"Убрал: {last['role_name']} — {texts.fmt_minutes(last['minutes'])}.")


COMMAND_MENU = [
    ("start", "Начать и показать кнопки"),
    ("log", "Внести время"),
    ("today", "Что внесено за сегодня"),
    ("week", "Колесо за неделю"),
    ("month", "Колесо за месяц"),
    ("hl", "Хайлайт дня: /hl текст"),
    ("undo", "Убрать последний отрезок"),
    ("link", "Привязать аккаунт: /link КОД"),
]


# --- напоминание ---


async def remind(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    hour = get_settings().reminder_hour
    try:
        users = await api(ctx).reminders(hour)
    except ApiError as exc:
        log.warning("reminders failed", extra={"extra_fields": {"status": exc.status}})
        return
    for u in users:
        try:
            await ctx.bot.send_message(u["telegram_id"], texts.REMINDER, reply_markup=MENU)
            REMINDERS_SENT.inc()
        except Exception:  # noqa: BLE001 — один заблокировавший бота не мешает остальным
            log.exception("reminder send failed")


def register(app: Application) -> None:
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("link", link))
    app.add_handler(CommandHandler("log", choose_role))
    app.add_handler(CommandHandler("today", today))
    app.add_handler(CommandHandler("week", week))
    app.add_handler(CommandHandler("month", month))
    app.add_handler(CommandHandler("hl", highlight))
    app.add_handler(CommandHandler("undo", undo))
    app.add_handler(CallbackQueryHandler(picked_role, pattern=r"^r:\d+$"))
    app.add_handler(CallbackQueryHandler(picked_minutes, pattern=r"^m:\d+:\d+$"))
    app.add_handler(Msg(filters.TEXT & ~filters.COMMAND, free_text))
