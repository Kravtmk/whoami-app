"""«Челленджи» в чате: войти в игру, сдать день, посмотреть монеты.

Что выбрано, но ещё не подтверждено, живёт в user_data["game"] и теряется при перезапуске бота:
тогда предлагаем начать сначала. Всё остальное каждый раз читаем из API.
"""

import logging
from contextlib import suppress
from datetime import UTC, datetime
from html import escape

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatType, ParseMode
from telegram.error import Forbidden, RetryAfter, TelegramError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, filters
from telegram.ext import MessageHandler as Msg

from . import game
from .api import ApiError
from .challenges import Challenges
from .handlers import GAME_WAIT as WAIT
from .handlers import PENDING_ROLE, api, command, game_menu, menu, reply, tg_id
from .i18n import LANGUAGES, Texts, pick
from .i18n_game import GameTexts

log = logging.getLogger("whoami.bot.game")

DRAFT = "game"  # выбор занятия, дней и ставки
FILE = "game_file"  # снимок пришёл, но непонятно, за что он
REPLACE = "game_replace"  # следующий снимок заменит прежний: «номер дела:день»
MAX_FILE = 20 * 1024 * 1024  # больше Telegram ботам не отдаёт
NAME_MAX = 150

Rows = list[list[InlineKeyboardButton]]
Ctx = ContextTypes.DEFAULT_TYPE


def client(ctx: Ctx) -> Challenges | None:
    return ctx.application.bot_data.get("challenges")


def screen(name: str):
    """Обработчик игры: свои тексты, доступ только тем, кого позвал админ, и ошибки словами."""

    def deco(fn):
        @command(name)
        async def wrapper(update: Update, ctx: Ctx, t: Texts, *args):
            g = t.game
            if name not in ("game_text", "game_photo"):
                ctx.user_data.pop(WAIT, None)
            if client(ctx) is None:
                await reply(update, g.off)
                return
            if update.effective_chat.type != ChatType.PRIVATE:
                if update.callback_query:
                    await update.callback_query.answer(g.private_only, show_alert=True)
                else:
                    await reply(update, g.private_only)
                return
            me = await api(ctx).me(tg_id(update))
            if not (me["is_admin"] or me["bot_player"]):
                await reply(update, g.invited_only)
                return
            try:
                await fn(update, ctx, t, me, *args)
            except ApiError as exc:
                if exc.detail not in g.problems:
                    log.warning("challenges error", extra={"extra_fields": {"code": exc.detail}})
                error = g.problems.get(exc.detail, escape(exc.detail))
                await say(update, g.problem.format(error=error))

        return wrapper

    return deco


async def say(update: Update, text: str, rows: Rows | None = None, new: bool = False) -> None:
    """Экран игры. new — отдельным сообщением, даже если нажали кнопку."""
    kw = {"parse_mode": ParseMode.HTML}
    if rows:
        kw["reply_markup"] = InlineKeyboardMarkup(rows)
    if new and update.callback_query:
        with suppress(TelegramError):  # на нажатие могли уже ответить
            await update.callback_query.answer()
        await update.effective_message.reply_text(text, **kw)
    else:
        await reply(update, text, **kw)


def key(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text, callback_data=data)


def args(update: Update) -> list[str]:
    return update.callback_query.data.split(":")[2:]


async def current(ctx: Ctx, tg: int) -> tuple[list[dict], list[dict]]:
    """(в каких играх я сейчас, куда ещё можно войти). Вчерашнюю игру держим до расчёта."""
    games = [x for x in await client(ctx).games(tg) if x["today"] <= game.DAYS]
    mine = [x for x in games if x["playing"] and not x["finished"]]
    mine.sort(key=lambda x: (x["today"] < 0, -x["today"]))
    live = [x for x in games if x["today"] < game.DAYS and not x["playing"]]
    doors = [x for x in live if x["invited"] or x["open"]]
    doors.sort(key=lambda x: (not x["invited"], x["today"] < 0))
    return [await client(ctx).game(tg, x["id"]) for x in mine], doors


# --- вход и меню ---


async def welcome(update: Update, ctx: Ctx, t: Texts, name: str) -> None:
    """Первый экран того, кто пришёл по личной ссылке."""
    if client(ctx) is None:
        return
    client(ctx).forget(tg_id(update))
    try:
        await client(ctx).set_notices(tg_id(update), True)
    except ApiError:
        log.warning("notices not turned on")
    text = t.game.welcome.format(name=name)
    await update.effective_message.reply_text(text, reply_markup=game_menu(t))
    await show_home(update, ctx)


async def is_player(update: Update, ctx: Ctx) -> bool:
    """Пришёл в бота ради игры: сайтом «Кто Я» отсюда он не управляет."""
    if client(ctx) is None or update.effective_chat.type != ChatType.PRIVATE:
        return False
    me = await api(ctx).me(tg_id(update))
    return bool(me.get("bot_player")) and not me.get("is_admin")


async def show_menu(update: Update, t: Texts, text: str) -> None:
    await update.effective_message.reply_text(text, reply_markup=game_menu(t))


@screen("game_open")
async def open_game(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """«Челленджи» в общем меню: ставим кнопки игры и показываем, что сделать сейчас."""
    await show_menu(update, t, t.game.menu_shown.format(button=t.game.btn_today))
    await home_screen(update, ctx, t, me)


@screen("game_lost")
async def lost(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """Игрок написал непонятное: возвращаем его к сегодняшнему делу."""
    await show_menu(update, t, t.game.lost)
    await home_screen(update, ctx, t, me)


@command("game_more")
async def more(update: Update, ctx: Ctx, t: Texts) -> None:
    text = t.game.more_shown.format(game=t.game.btn_game)
    await update.effective_message.reply_text(text, reply_markup=menu(t))


# --- игра ---


@screen("game_home")
async def show_home(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    await home_screen(update, ctx, t, me)


async def home_screen(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """Главный экран: что сделать сейчас. Счёт и настройки живут отдельно."""
    g = t.game
    mine, doors = await current(ctx, tg_id(update))
    invited = bool(doors) and doors[0]["invited"]
    if doors and (not mine or invited):
        await door_screen(update, ctx, t, me, doors[0])
        if not mine:
            return
    items = today_items(g, mine)
    rows = today_rows(g, items)
    text = game.today_text(g, items, mine) if mine else g.no_game
    if me["is_admin"]:
        names = [p["name"] for p in waiting(mine)]
        if names:  # чтобы приглашение без ответа не терялось
            text += "\n\n" + g.waiting_answer.format(names=escape(", ".join(names)))
        rows += call_rows(g, mine)
    await say(update, text, rows, new=invited)


@screen("game")
async def show_week(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """Как идёт игра: кто сколько сдал."""
    g, tg = t.game, tg_id(update)
    mine, doors = await current(ctx, tg)
    if doors and not mine:
        await door_screen(update, ctx, t, me, doors[0])
        return
    rows: Rows = [[key(g.btn_today, "w:today")]] if mine else []
    if me["is_admin"]:
        rows += call_rows(g, mine)
    on = await client(ctx).notices_on(tg)
    rows.append([key(g.btn_notices_off, "w:off") if on else key(g.btn_notices_on, "w:on")])
    await say(update, "\n\n".join(game.week_text(g, x) for x in mine) or g.no_game, rows)


async def door_screen(update: Update, ctx: Ctx, t: Texts, me: dict, short: dict) -> None:
    """Приглашение или идущая игра, в которую можно войти."""
    g, tg, cid = t.game, tg_id(update), short["id"]
    full = await client(ctx).game(tg, cid)
    title, who = escape(full["title"]), game.names(full)
    rows: Rows = []
    text = (g.invited if short["invited"] else g.can_join).format(title=title, names=who)
    ready = [x for x in full["tasks"] if x["player_id"] in (None, me["id"])]
    if short["invited"] and ready:
        wallet = await client(ctx).wallet(tg)
        titles = ", ".join(dict.fromkeys(game.title_of(g, x) for x in ready))
        stake = game.coins(g, full["stake"], t.decimal)
        balance = game.coins(g, wallet["balance"], t.decimal)
        text += "\n" + g.invited_task.format(tasks=escape(titles), stake=stake, balance=balance)
        rows.append([key(g.btn_play.format(stake=stake), f"w:inv:{cid}")])
        if short["open"]:
            rows.append([key(g.btn_own_choice, f"w:new:{cid}")])
    else:
        rows.append([key(g.btn_join, f"w:new:{cid}")])
    if short["invited"]:
        rows.append([key(g.btn_decline, f"w:no:{cid}")])
    elif me["is_admin"]:
        rows += call_rows(g, [full])
    await say(update, f"{text}\n\n{g.rules}", rows)


@screen("game_accept")
async def accept(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    cid = int(args(update)[0])
    await client(ctx).join(tg_id(update), me["id"], cid)
    await joined(update, ctx, t, cid)


@screen("game_decline")
async def decline(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    await client(ctx).decline(tg_id(update), me["id"], int(args(update)[0]))
    ctx.user_data.pop(DRAFT, None)
    await say(update, t.game.declined)


@screen("game_drop")
async def drop(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """Передумал входить в идущую игру, куда лично не звали."""
    ctx.user_data.pop(DRAFT, None)
    await say(update, t.game.declined)


async def joined(update: Update, ctx: Ctx, t: Texts, cid: int) -> None:
    """Ставка сделана. Кто играет в чате, тому и пишем сюда."""
    g, tg = t.game, tg_id(update)
    await client(ctx).set_notices(tg, True)
    full = await client(ctx).game(tg, cid)
    first = next((d for d in game.days_ahead(full) if full["mine"][d]), 0)
    if first > full["today"]:
        day = game.date_of(full, first)
        await say(update, g.joined_later.format(day=f"{game.weekday(g, day)}, {day:%d.%m}"))
        return
    items = game.items_of(g, full, datetime.now(UTC))
    await say(update, f"{g.joined}\n\n{game.today_text(g, items, [full])}", today_rows(g, items))


# --- выбор: занятие, длительность, дни, ставка ---


@screen("game_new")
async def new_choice(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    cid = int(args(update)[0])
    full = await client(ctx).game(tg_id(update), cid)
    ahead = game.days_ahead(full)
    ctx.user_data[DRAFT] = {
        "cid": cid, "start_day": full["start_day"], "days": ahead, "ahead": ahead, "stake": None,
        "invited": full["invited"],
    }  # fmt: skip
    await pick_screen(update, t)


async def pick_screen(update: Update, t: Texts, before: str = "") -> None:
    g = t.game
    buttons = [key(names[0], f"w:p:{k}") for k, names in g.plans.items()]
    buttons.append(key(g.btn_own, "w:p:own"))
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    await say(update, f"{before}{g.pick_activity}", rows)


async def draft_of(update: Update, ctx: Ctx, t: Texts, *fields: str) -> dict | None:
    """Черновик выбора. Нет его после перезапуска бота: просим начать сначала."""
    draft = ctx.user_data.get(DRAFT)
    if draft and all(f in draft for f in fields):
        return draft
    ctx.user_data.pop(DRAFT, None)
    await say(update, t.game.forgot, [[key(t.game.btn_open, "w:home")]])
    return None


@screen("game_plan")
async def pick_plan(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    draft = await draft_of(update, ctx, t)
    if draft is None:
        return
    plan = args(update)[0]
    draft |= {"key": plan, "stake": None}
    if plan == "own":
        wait(ctx, "own")
        await say(update, t.game.ask_own)
        return
    minutes, timed, _ = game.PLANS[plan]
    draft["minutes"] = minutes
    if timed:
        await length_screen(update, t)
    else:
        await confirm_screen(update, ctx, t, draft)


async def length_screen(update: Update, t: Texts) -> None:
    rows = [[key(text, f"w:n:{n}") for n, text in t.game.lengths.items()]]
    await say(update, t.game.ask_length, rows)


@screen("game_length")
async def pick_length(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    draft = await draft_of(update, ctx, t, "key")
    if draft:
        draft |= {"minutes": int(args(update)[0]), "stake": None}
        await confirm_screen(update, ctx, t, draft)


async def days_screen(update: Update, t: Texts, draft: dict, before: str = "") -> None:
    g = t.game
    buttons = [
        key(
            ("✓ " if d in draft["days"] else "") + game.weekday(g, game.date_of(draft, d)),
            f"w:d:{d}",
        )
        for d in draft["ahead"]
    ]
    rows = [buttons[i : i + 4] for i in range(0, len(buttons), 4)]
    rows.append([key(g.btn_days_ok, "w:ok")])
    await say(update, f"{before}{g.pick_days}", rows)


@screen("game_days")
async def show_days(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    draft = await draft_of(update, ctx, t, "key", "minutes")
    if draft:
        await days_screen(update, t, draft)


@screen("game_day")
async def toggle_day(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    draft = await draft_of(update, ctx, t, "key", "minutes")
    if draft:
        day = {int(args(update)[0])} & set(draft["ahead"])
        draft |= {"days": sorted(set(draft["days"]) ^ day), "stake": None}
        await days_screen(update, t, draft)


@screen("game_confirm")
async def show_confirm(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    draft = await draft_of(update, ctx, t, "key", "minutes")
    if draft:
        await confirm_screen(update, ctx, t, draft)


async def confirm_screen(update: Update, ctx: Ctx, t: Texts, draft: dict) -> None:
    g = t.game
    if not draft["days"]:
        await days_screen(update, t, draft, f"{g.no_days}\n\n")
        return
    balance = (await client(ctx).wallet(tg_id(update)))["balance"]
    if balance < game.COIN:
        await say(update, g.no_coins, [[key(g.btn_open, "w:home")]])
        return
    if draft["stake"] is None:
        draft["stake"] = min(game.usual_stake(draft["minutes"], len(draft["days"])), balance)

    def c(amount: int) -> str:
        return game.coins(g, amount, t.decimal)

    stake = draft["stake"]
    text = g.confirm.format(
        activity=escape(game.activity(g, draft)),
        days=game.days_text(g, draft, draft["days"]),
        stake=c(stake),
        per_day=c(stake // len(draft["days"])),
        balance=c(balance),
        left=c(balance - stake),
    )
    # ставка в самой кнопке: старая кнопка не спишет сумму, которую человек на ней не видел
    rows = [
        [key(g.btn_play.format(stake=c(stake)), f"w:yes:{draft['cid']}:{stake}")],
        [key(g.btn_days, "w:days"), key(g.btn_stake, "w:stake")],
        [key(g.btn_decline, f"w:no:{draft['cid']}" if draft["invited"] else "w:drop")],
    ]
    await say(update, text, rows)


def wait(ctx: Ctx, what: str) -> None:
    ctx.user_data[WAIT] = what
    ctx.user_data.pop(PENDING_ROLE, None)  # иначе число ставки записалось бы как минуты


@screen("game_stake")
async def ask_stake(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    if await draft_of(update, ctx, t, "key", "minutes"):
        balance = (await client(ctx).wallet(tg_id(update)))["balance"]
        wait(ctx, "stake")
        await say(update, t.game.ask_stake.format(balance=game.coins(t.game, balance, t.decimal)))


@screen("game_text")
async def text(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """Ответ словами на «как называется» и «сколько монет»."""
    g = t.game
    draft = await draft_of(update, ctx, t, "key")
    if draft is None:
        ctx.user_data.pop(WAIT, None)
        return
    said = " ".join((update.effective_message.text or "").split())
    if ctx.user_data[WAIT] == "own":
        if len(said) > NAME_MAX:
            await say(update, g.own_long)
            return
        draft["own"] = said
        ctx.user_data.pop(WAIT)
        await length_screen(update, t)
        return
    balance = (await client(ctx).wallet(tg_id(update)))["balance"]
    stake = game.parse_coins(said)
    if stake is None or not game.COIN <= stake <= balance:
        await say(update, g.bad_stake.format(max=game.number(balance, t.decimal)))
        return
    draft["stake"] = stake
    ctx.user_data.pop(WAIT)
    await confirm_screen(update, ctx, t, draft)


@screen("game_join")
async def join(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    draft = await draft_of(update, ctx, t, "key", "minutes")
    if draft is None:
        return
    cid, stake = map(int, args(update))
    if (cid, stake) != (draft["cid"], draft["stake"]):  # кнопка от прежнего выбора
        await confirm_screen(update, ctx, t, draft)
        return
    choice = {"stake": stake, "minutes": draft["minutes"], "tasks": game.tasks_of(t.game, draft)}
    await client(ctx).join(tg_id(update), me["id"], cid, choice)
    ctx.user_data.pop(DRAFT)
    await joined(update, ctx, t, cid)


# --- сдать день ---


async def load_items(update: Update, ctx: Ctx, t: Texts) -> list[game.Item]:
    mine, _ = await current(ctx, tg_id(update))
    now = datetime.now(UTC)
    return [i for x in mine for i in game.items_of(t.game, x, now)]


def today_rows(g: GameTexts, items: list[game.Item]) -> Rows:
    rows: Rows = []
    for i in items:
        name = game.label(g, i)
        if i.todo and not i.needed and not i.test:
            rows.append([key(g.btn_done.format(task=name), f"w:done:{i.key}")])
        elif i.status in ("pending", "draft") and not i.test:
            if i.status == "pending" and i.sent:
                rows.append([key(g.btn_replace.format(task=name), f"w:r:{i.key}")])
            rows.append([key(g.btn_undo.format(task=name), f"w:x:{i.key}")])
    return rows


def today_items(g: GameTexts, mine: list[dict]) -> list[game.Item]:
    now = datetime.now(UTC)
    items = [i for x in mine for i in game.items_of(g, x, now)]
    return [i for i in items if i.todo or not i.late]  # сданное вчера сегодня не касается


async def add_today(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """«Сегодня» в общем меню — дневник времени. Кто играет, тому следом и дело из игры."""
    if client(ctx) is None or update.effective_chat.type != ChatType.PRIVATE:
        return
    if not (me.get("is_admin") or me.get("bot_player")):
        return
    try:
        mine, _ = await current(ctx, tg_id(update))
    except ApiError:  # дневник уже показали, а игра сейчас недоступна
        log.warning("game is not available")
        return
    if mine:
        items = today_items(t.game, mine)
        await say(update, game.today_text(t.game, items, mine), today_rows(t.game, items))


async def find_item(update: Update, ctx: Ctx, t: Texts, item_key: str) -> game.Item | None:
    found = next((i for i in await load_items(update, ctx, t) if i.key == item_key), None)
    if found is None:
        await say(update, t.game.problem.format(error=t.game.problems["not_today"]))
    return found


@screen("game_done")
async def mark_done(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    item = await find_item(update, ctx, t, ":".join(args(update)))
    if item:
        at = datetime.now(UTC).isoformat()
        await client(ctx).submit(tg_id(update), item.id, item.day, "proof", None, at)
        text = t.game.marked.format(task=escape(item.title))
        await say(update, text, [[key(t.game.btn_undo.format(task=item.title), f"w:x:{item.key}")]])


@screen("game_undo")
async def undo(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    item = await find_item(update, ctx, t, ":".join(args(update)))
    if item:
        await client(ctx).withdraw(tg_id(update), item.id, item.day)
        await say(update, t.game.undone.format(task=escape(item.title)))


@screen("game_replace")
async def replace(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    ctx.user_data[REPLACE] = ":".join(args(update))
    await say(update, t.game.send_new)


def file_of(update: Update) -> tuple[str, str, int] | None:
    """(id файла, тип, размер) или None, если это не фото и не видео."""
    m = update.effective_message
    if m.photo:
        return m.photo[-1].file_id, "image/jpeg", m.photo[-1].file_size or 0
    if f := m.video or m.document:
        kind = f.mime_type or ("video/mp4" if m.video else "")
        if kind.startswith(("image/", "video/")):
            return f.file_id, kind, f.file_size or 0
    return None


@screen("game_photo")
async def take_file(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """Пришёл снимок. Одно дело ждёт — кладём туда, несколько — спрашиваем."""
    g = t.game
    ctx.user_data.pop(WAIT, None)
    file = file_of(update)
    if file is None:
        await say(update, g.wrong_file)
        return
    if file[2] > MAX_FILE:
        await say(update, g.too_big)
        return
    sent_at = update.effective_message.date.isoformat()
    items = [i for i in await load_items(update, ctx, t) if not i.test]
    wanted = ctx.user_data.pop(REPLACE, None)
    if target := next((i for i in items if i.key == wanted and i.status == "pending"), None):
        await send_file(update, ctx, t, target, (*file, sent_at))
        return
    open_ = [i for i in items if i.todo]
    if len(open_) == 1:
        await send_file(update, ctx, t, open_[0], (*file, sent_at))
        return
    choices = open_ or [i for i in items if i.status == "pending"]
    if not choices:
        await say(update, g.nothing_to_send)
        return
    ctx.user_data[FILE] = (*file, sent_at)
    rows = [[key(game.label(g, i), f"w:f:{i.key}")] for i in choices]
    await say(update, g.which_task if open_ else g.replace_which, rows)


@screen("game_file")
async def file_for(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    file = ctx.user_data.pop(FILE, None)
    if file is None:
        await say(update, t.game.send_new)
        return
    item = await find_item(update, ctx, t, ":".join(args(update)))
    if item:
        await send_file(update, ctx, t, item, file)


async def what_next(update: Update, ctx: Ctx, t: Texts) -> str:
    """После сданного фото: что ещё осталось или что на сегодня всё."""
    g = t.game
    mine, _ = await current(ctx, tg_id(update))
    if left := [game.label(g, i) for i in today_items(g, mine) if i.todo]:
        return g.still_left.format(tasks=escape(", ".join(left)))
    return g.all_sent + game.next_text(g, mine)


async def send_file(update: Update, ctx: Ctx, t: Texts, item: game.Item, file: tuple) -> None:
    g, tg = t.game, tg_id(update)
    file_id, kind, _, sent_at = file
    try:
        body = bytes(await (await ctx.bot.get_file(file_id)).download_as_bytearray())
    except TelegramError:
        log.warning("file download failed")
        await say(update, g.problem.format(error=g.problems["network"]))
        return
    # серию снимков после отказа и при замене начинаем сначала: какой из них плох, не угадать
    again = len(item.needed) > 1 and item.status in ("rejected", "pending")
    if again:
        await client(ctx).withdraw(tg, item.id, item.day)
    missing = item.needed if again else item.missing
    shot = (missing or item.needed or ("proof",))[0]
    await client(ctx).submit(tg, item.id, item.day, shot, (body, kind), sent_at)
    if len(missing) > 1:
        await say(
            update,
            g.got_part.format(
                n=len(item.needed) - len(missing) + 1,
                all=len(item.needed),
                shot=g.shots[missing[1]],
            ),
        )
        return
    rows = [
        [key(g.btn_replace.format(task=item.title), f"w:r:{item.key}")],
        [key(g.btn_undo.format(task=item.title), f"w:x:{item.key}")],
    ]
    got = g.got.format(task=escape(game.label(g, item)))
    await say(update, f"{got}\n\n{await what_next(update, ctx, t)}", rows)


# --- кошелёк ---


@screen("game_wallet")
async def show_wallet(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    g = t.game
    wallet = await client(ctx).wallet(tg_id(update))
    mine, _ = await current(ctx, tg_id(update))
    playing = sum(game.in_game(x, me["id"]) for x in mine)

    def c(amount: int) -> str:
        return game.coins(g, amount, t.decimal)

    lines = [g.wallet.format(balance=c(wallet["balance"]))]
    if playing:
        lines.append(g.wallet_in_game.format(amount=c(playing)))
    if wallet["savings"]:
        lines.append(g.wallet_savings.format(amount=c(wallet["savings"]["amount"])))
    await say(update, "\n".join(lines))


# --- сообщения и приглашения ---


@screen("game_notices")
async def switch_notices(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    on = update.callback_query.data == "w:on"
    await client(ctx).set_notices(tg_id(update), on)
    await say(update, t.game.notices_on if on else t.game.notices_off)


def waiting(games: list[dict]) -> list[dict]:
    """Кого позвали, но ответа ещё нет."""
    return [p for x in games if x["today"] < game.DAYS for p in x["invited_players"]]


def call_rows(g: GameTexts, games: list[dict]) -> Rows:
    again = [
        [key(g.btn_call_again.format(name=p["name"]), f"w:c:{p['id']}")] for p in waiting(games)
    ]
    return [*again, [key(g.btn_call, "w:call")]]


async def game_to_call(ctx: Ctx, tg: int) -> dict | None:
    """Игра, в которую сейчас можно позвать: своя, а если своей нет, любая открытая."""
    mine, doors = await current(ctx, tg)
    for x in mine:
        if x["today"] < game.DAYS and (x["open"] or x["invited_players"]):
            return x
    open_ = next((x for x in doors if x["open"]), None)
    return await client(ctx).game(tg, open_["id"]) if open_ else None


def in_bot(m: dict) -> bool:
    return m["telegram_linked"] and (m["bot_player"] or m["is_admin"])


async def member(update: Update, ctx: Ctx) -> dict | None:
    """Кого выбрали кнопкой. None — в семье такого уже нет."""
    family = (await api(ctx).household(tg_id(update)))["members"]
    return next((m for m in family if m["id"] == int(args(update)[0])), None)


@screen("game_call")
async def whom_to_call(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """Все, кто ещё не в игре: и те, кого в боте нет, и те, кто не ответил."""
    g, tg = t.game, tg_id(update)
    family = (await api(ctx).household(tg))["members"]
    full = await game_to_call(ctx, tg)
    playing = {p["id"] for p in full["players"]} if full else set()
    asked = {p["id"] for p in waiting([full])} if full else set()
    # кто играет в приложении, того в бот позвать всё ещё можно
    free = [m for m in family if m["id"] != me["id"] and not (m["id"] in playing and in_bot(m))]
    if not free:
        await say(update, g.nobody_to_call)
        return
    rows = [
        [
            key(
                g.not_answered.format(name=m["name"]) if m["id"] in asked else m["name"],
                f"w:c:{m['id']}",
            )
        ]
        for m in free
    ]
    await say(update, g.who_to_call, rows)


@screen("game_warning")
async def warn_first(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """Кого звать, решает админ. Наше дело — ярко предупредить, куда пойдут снимки.

    Кто уже в боте, про того предупреждали: ему приглашение уходит сразу.
    """
    g, m = t.game, await member(update, ctx)
    if m is None:
        await say(update, g.problem.format(error=g.problems["not_found"]))
        return
    if in_bot(m):
        await call_again(update, ctx, t, m)
        return
    rows = [[key(g.btn_call_anyway, f"w:y:{m['id']}")], [key(g.btn_back, "w:call")]]
    await say(update, g.call_warning.format(name=escape(m["name"])), rows)


async def call_again(update: Update, ctx: Ctx, t: Texts, m: dict) -> None:
    """Позвать того, кто уже в боте: сообщение ему и ещё одно, которое можно переслать."""
    g, tg, name = t.game, tg_id(update), escape(m["name"])
    full = await game_to_call(ctx, tg)
    if full is None:
        await say(update, g.no_game_to_call)
        return
    sent = await client(ctx).invite(tg, m["id"], full["id"])
    if sent:
        await say(update, f"{g.called.format(name=name)}\n{g.forward_again}")
    else:
        await say(update, g.forward_quiet.format(name=name))
    await say(
        update, g.invitation_again.format(name=name, link=start_link(ctx, g, "game")), new=True
    )


def start_link(ctx: Ctx, g: GameTexts, code: str) -> str:
    return f'<a href="https://t.me/{ctx.bot.username}?start={code}">{g.invitation_link}</a>'


@screen("game_invite")
async def call(update: Update, ctx: Ctx, t: Texts, me: dict) -> None:
    """Личная ссылка отдельным сообщением: его остаётся только переслать."""
    g, tg, m = t.game, tg_id(update), await member(update, ctx)
    if m is None:
        await say(update, g.problem.format(error=g.problems["not_found"]))
        return
    code = await api(ctx).invite(tg, m["id"])
    if code is None:  # Telegram привязан раньше, теперь ему открыта и игра
        await call_again(update, ctx, t, m)
        return
    try:  # в игре он сразу виден среди тех, кто не ответил
        if full := await game_to_call(ctx, tg):
            await client(ctx).invite(tg, m["id"], full["id"])
    except ApiError:  # уже играет в приложении или игра закрыта: ссылка всё равно нужна
        log.info("not invited to a game")
    name = escape(m["name"])
    await say(update, g.forward_this.format(name=name))
    await say(update, g.invitation.format(name=name, link=start_link(ctx, g, code)), new=True)


# --- очередь сообщений ---


async def deliver(ctx: Ctx) -> None:
    """Раз в полминуты забрать у челленджей, что пора сказать. Отправил — убрал из очереди."""
    challenges = client(ctx)
    try:
        waiting = await challenges.notices()
        people = {p["user_id"]: p for p in await api(ctx).people()} if waiting else {}
    except ApiError as exc:
        log.warning("notices failed", extra={"extra_fields": {"status": exc.status}})
        return
    done = []
    for n in waiting:
        person = people.get(n["player_id"])
        try:
            if person:  # Telegram могли отвязать: тогда писать некуда
                await deliver_one(ctx, person, n)
            done.append(n["id"])
        except Forbidden:  # человек остановил бота
            done.append(n["id"])
        except RetryAfter:
            break
        except TelegramError:  # сеть: попробуем в следующий раз
            log.warning("notice not sent")
        except Exception:  # noqa: BLE001 — одно кривое сообщение не держит очередь
            log.exception("notice dropped")
            done.append(n["id"])
    if done:
        try:
            await challenges.notices_done(done)
        except ApiError:
            log.warning("notices not confirmed")


async def deliver_one(ctx: Ctx, person: dict, n: dict) -> None:
    t = LANGUAGES[pick(person["language"])]
    text = game.notice(t.game, n["kind"], n["data"], t.decimal)
    if text is None:
        return
    rows = {
        "invited": [[key(t.game.btn_open, "w:home")]],
        "left": [[key(t.game.btn_today, "w:today")]],
    }.get(n["kind"])
    await ctx.bot.send_message(
        person["telegram_id"],
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(rows) if rows else None,
    )


ON_TEXT = {
    "game_open": open_game,
    "game": show_week,
    "game_today": show_home,
    "game_wallet": show_wallet,
    "game_more": more,
}

BUTTONS = {
    r"home": show_home,
    r"today": show_home,
    r"new:\d+": new_choice,
    r"p:\w+": pick_plan,
    r"n:(15|30|60)": pick_length,
    r"days": show_days,
    r"d:\d": toggle_day,
    r"ok": show_confirm,
    r"stake": ask_stake,
    r"yes:\d+:\d+": join,
    r"inv:\d+": accept,
    r"no:\d+": decline,
    r"drop": drop,
    r"done:\d+:[\d-]+": mark_done,
    r"x:\d+:[\d-]+": undo,
    r"r:\d+:[\d-]+": replace,
    r"f:\d+:[\d-]+": file_for,
    r"(on|off)": switch_notices,
    r"call": whom_to_call,
    r"c:\d+": warn_first,
    r"y:\d+": call,
}


def register(app: Application) -> None:
    app.add_handler(CommandHandler("game", open_game))
    for pattern, handler in BUTTONS.items():
        app.add_handler(CallbackQueryHandler(handler, pattern=f"^w:{pattern}$"))
    files = filters.PHOTO | filters.VIDEO | filters.Document.ALL
    private = filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE
    app.add_handler(Msg(files & private, take_file))
