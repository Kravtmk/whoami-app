"""Обработчики Telegram. Вся логика данных в API, здесь только диалог."""

import logging
from functools import wraps

from telegram import (
    Bot,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    LinkPreviewOptions,
    MenuButtonCommands,
    MenuButtonWebApp,
    ReplyKeyboardMarkup,
    Update,
    WebAppInfo,
)
from telegram.constants import ChatType, ParseMode
from telegram.error import BadRequest, TelegramError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, filters
from telegram.ext import MessageHandler as Msg

from . import skills, texts
from .api import Api, ApiError, NotLinked
from .config import get_settings
from .i18n import LANGUAGES, Texts, pick
from .metrics import COMMANDS, REMINDERS_SENT

log = logging.getLogger("whoami.bot")

MENUS = {
    code: ReplyKeyboardMarkup(
        [
            [KeyboardButton(t.btn_log)],
            [KeyboardButton(t.btn_today), KeyboardButton(t.btn_week)],
            [
                KeyboardButton(t.btn_tests),
                KeyboardButton(t.btn_roles),
                KeyboardButton(t.btn_account),
            ],
        ],
        resize_keyboard=True,
    )
    for code, t in LANGUAGES.items()
}
GAME_MENUS = {
    code: ReplyKeyboardMarkup(
        [
            [KeyboardButton(t.game.btn_today)],
            [KeyboardButton(t.game.btn_week), KeyboardButton(t.game.btn_wallet)],
            [KeyboardButton(t.game.btn_more)],
        ],
        resize_keyboard=True,
    )
    for code, t in LANGUAGES.items()
}
PENDING_ROLE = "pending_role"  # ключ в user_data: роль или категория выбрана, ждём минуты текстом
NEW_ROLE = "new_role"  # создаём роль: "" — ждём название текстом, иначе название, ждём категорию
GAME_WAIT = "game_wait"  # «Челленджи» ждут текст: "own" — название занятия, "stake" — ставка
CREATING_ROLE = {"text", "pick_category"}  # остальные кнопки и команды прерывают создание роли


def api(ctx: ContextTypes.DEFAULT_TYPE) -> Api:
    return ctx.application.bot_data["api"]


async def language(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> str:
    code = update.effective_user.language_code if update.effective_user else None
    return await api(ctx).language(tg_id(update), code)


def error_text(t: Texts, exc: ApiError) -> str:
    return exc.detail if exc.status else t.api_down


def command(name: str):
    """Метрика, язык человека и единая обработка ошибок API для каждого обработчика.

    Обработчик получает третьим аргументом тексты на нужном языке, menu(t) — клавиатуру к ним.
    """

    def deco(fn):
        @wraps(fn)
        async def wrapper(update: Update, ctx: ContextTypes.DEFAULT_TYPE, *args):
            COMMANDS.labels(name).inc()
            if name not in CREATING_ROLE:
                ctx.user_data.pop(NEW_ROLE, None)
            if name != "text" and not name.startswith("game"):
                ctx.user_data.pop(GAME_WAIT, None)
            t = LANGUAGES[await language(update, ctx)]
            try:
                await fn(update, ctx, t, *args)
            except NotLinked:
                # ставим нашу клавиатуру: у старых ботов на этом токене могла остаться своя
                kb = None if update.callback_query else menu(t)
                text = t.start_unlinked.format(url=get_settings().web_url)
                await reply(update, text, reply_markup=kb)
            except ApiError as exc:
                log.warning(
                    "api error", extra={"extra_fields": {"cmd": name, "status": exc.status}}
                )
                await reply(update, t.failed.format(error=error_text(t, exc)))

        return wrapper

    return deco


def menu(t: Texts) -> ReplyKeyboardMarkup:
    return next(MENUS[code] for code, known in LANGUAGES.items() if known is t)


def game_menu(t: Texts) -> ReplyKeyboardMarkup:
    return next(GAME_MENUS[code] for code, known in LANGUAGES.items() if known is t)


def add_game_button() -> None:
    """«Челленджи» в общем меню: только если они подключены к этому боту."""
    for code, t in LANGUAGES.items():
        rows = [*MENUS[code].keyboard, [KeyboardButton(t.game.btn_game)]]
        MENUS[code] = ReplyKeyboardMarkup(rows, resize_keyboard=True)


async def reply(update: Update, text: str, **kw) -> None:
    if update.callback_query:
        await update.callback_query.answer()
        try:
            await update.callback_query.edit_message_text(text, **kw)
        except BadRequest as exc:  # двойное нажатие: сообщение уже такое
            if "not modified" not in str(exc).lower():
                raise
    elif update.effective_message:
        await update.effective_message.reply_text(text, **kw)


def tg_id(update: Update) -> int:
    assert update.effective_user is not None
    return update.effective_user.id


# --- команды ---


@command("start")
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    # t.me/бот?start=game — напоминание тому, кто уже в боте: кода в нём нет
    if ctx.args and ctx.args[0] != "game" and await enter_by_link(update, ctx, t, ctx.args[0]):
        return
    me = await api(ctx).me(tg_id(update))
    await set_app_button(ctx.bot, tg_id(update), me)
    if me.get("bot_player") and not me.get("is_admin"):  # пришёл играть: общее меню по «Ещё»
        from . import game_handlers

        await game_handlers.open_game(update, ctx)
        return
    await update.effective_message.reply_text(texts.start_linked(t, me), reply_markup=menu(t))


async def enter_by_link(
    update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts, code: str
) -> bool:
    """Личная ссылка от админа: t.me/бот?start=код. False — обычный /start."""
    from . import game_handlers  # он сам берёт отсюда команды и меню

    try:
        res = await api(ctx).link(tg_id(update), code, await language(update, ctx))
    except ApiError as exc:
        try:
            await api(ctx).me(tg_id(update))
        except NotLinked:
            await reply(update, t.link_failed.format(error=error_text(t, exc)))
            return True
        return False  # уже вошёл и нажал ту же ссылку ещё раз
    t = LANGUAGES[pick(res["language"])]
    await set_app_button(ctx.bot, tg_id(update), await api(ctx).me(tg_id(update)))
    await game_handlers.welcome(update, ctx, t, res["name"])
    return True


@command("link")
async def link(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    if not ctx.args:
        await reply(update, t.link_usage)
        return
    try:
        res = await api(ctx).link(tg_id(update), ctx.args[0].strip(), await language(update, ctx))
        me = await api(ctx).me(tg_id(update))
    except ApiError as exc:
        await reply(update, t.link_failed.format(error=error_text(t, exc)))
        return
    await set_app_button(ctx.bot, tg_id(update), me)
    t = LANGUAGES[pick(res["language"])]  # дальше на языке аккаунта, а не Telegram
    await update.effective_message.reply_text(
        t.linked.format(account=texts.account_line(t, me), roles=t.btn_roles), reply_markup=menu(t)
    )


async def set_app_button(bot: Bot, telegram_id: int, me: dict | None) -> None:
    """Кнопка сайта слева от поля ввода. Не нужна, если человек вышел или играет только в чате."""
    s = get_settings()
    if not s.mini_app_url:
        return
    button = MenuButtonCommands()
    if me and (me.get("is_admin") or not me.get("bot_player")):
        button = MenuButtonWebApp(s.app_button, WebAppInfo(s.mini_app_url))
    try:
        await bot.set_chat_menu_button(chat_id=telegram_id, menu_button=button)
    except TelegramError:
        log.warning("set_chat_menu_button failed")


@command("log")
async def choose_role(
    update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts, minutes: int | None = None
) -> None:
    """Выбор роли. Если минуты уже известны (написали «60»), кнопка сразу сохраняет."""
    roles = [r for r in await api(ctx).roles(tg_id(update)) if r["status"] != "off"]
    rows, row = [], []
    for r in roles:
        data = f"r:{r['id']}" if minutes is None else f"m:{r['id']}:{minutes}"
        row.append(InlineKeyboardButton(r["name"], callback_data=data))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    no_role = "k" if minutes is None else f"k:{minutes}"
    rows.append([InlineKeyboardButton(t.btn_no_role, callback_data=no_role)])
    rows.append([InlineKeyboardButton(t.btn_new_role, callback_data="new")])
    question = t.which_role
    if not roles:
        question = t.no_roles.format(roles=t.btn_roles)
    elif minutes is not None:
        question = t.which_role_for.format(time=texts.fmt_minutes(t, minutes))
    who = texts.account_line(t, await api(ctx).me(tg_id(update)))
    await update.effective_message.reply_text(
        f"{who}\n\n{question}", reply_markup=InlineKeyboardMarkup(rows)
    )


@command("no_role")
async def choose_category(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    """Подходящей роли нет: записать время просто на категорию."""
    minutes = update.callback_query.data.partition(":")[2]
    free = texts.free_categories(t, await api(ctx).roles(tg_id(update)))
    buttons = [
        InlineKeyboardButton(name, callback_data=f"m:{code}:{minutes}" if minutes else f"r:{code}")
        for code, name in free.items()
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    await reply(update, t.which_category, reply_markup=InlineKeyboardMarkup(rows))


@command("pick_role")
async def picked_role(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    target = update.callback_query.data.split(":")[1]
    ctx.user_data[PENDING_ROLE] = target
    buttons = [
        InlineKeyboardButton(texts.fmt_minutes(t, m), callback_data=f"m:{target}:{m}")
        for m in texts.MINUTE_PRESETS
    ]
    rows = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    await reply(
        update,
        t.how_long,
        reply_markup=InlineKeyboardMarkup(rows),
    )


@command("pick_minutes")
async def picked_minutes(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    _, target, minutes = update.callback_query.data.split(":")
    ctx.user_data.pop(PENDING_ROLE, None)
    await save(update, ctx, t, target, int(minutes))


@command("text")
async def free_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    text = update.effective_message.text or ""
    pressed = {
        "log": choose_role,
        "today": today,
        "week": week,
        "tests": show_tests,
        "roles": show_roles,
        "account": account,
    }.get(texts.button(text) or "")
    if pressed:
        await pressed(update, ctx)
        return
    from . import game, game_handlers

    if in_game := game_handlers.ON_TEXT.get(game.button(text) or ""):
        await in_game(update, ctx)
        return
    if GAME_WAIT in ctx.user_data:
        await game_handlers.text(update, ctx)
        return
    if NEW_ROLE in ctx.user_data:
        await name_role(update, ctx, t, text)
        return
    target = ctx.user_data.get(PENDING_ROLE)
    minutes = texts.parse_minutes(text)
    if target is None:
        if minutes is not None:
            await choose_role(update, ctx, minutes)
            return
        if await game_handlers.is_player(update, ctx):
            await game_handlers.lost(update, ctx)
            return
        # незнакомый текст (в том числе кнопки старого бота): заменяем клавиатуру на нашу
        await update.effective_message.reply_text(
            t.unknown.format(log=t.btn_log), reply_markup=menu(t)
        )
        return
    if minutes is None:
        await reply(update, t.bad_minutes)
        return
    ctx.user_data.pop(PENDING_ROLE, None)
    await save(update, ctx, t, target, minutes)


async def save(
    update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts, target: str, minutes: int
) -> None:
    day = await api(ctx).add_segment(tg_id(update), target, minutes)
    saved = (
        texts.segment_name(t, s)
        for s in reversed(day["segments"])
        if target in (str(s["role_id"]), s["category"])
    )
    await reply(update, texts.logged(t, next(saved, t.role), minutes, day))


@command("today")
async def today(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    day = await api(ctx).day(tg_id(update))
    me = await api(ctx).me(tg_id(update))
    await update.effective_message.reply_text(texts.day_summary(t, day, me), reply_markup=menu(t))
    from . import game_handlers

    await game_handlers.add_today(update, ctx, t, me)


@command("week")
async def week(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    await update.effective_message.reply_text(
        texts.wheel_summary(t, await api(ctx).wheel(tg_id(update), "week"))
    )


@command("month")
async def month(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    await update.effective_message.reply_text(
        texts.wheel_summary(t, await api(ctx).wheel(tg_id(update), "month"))
    )


@command("highlight")
async def highlight(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    text = " ".join(ctx.args or []).strip()
    if not text:
        await reply(update, t.highlight_usage)
        return
    await api(ctx).add_highlight(tg_id(update), text)
    await reply(update, t.highlight_saved.format(text=text))


@command("undo")
async def undo(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    day = await api(ctx).day(tg_id(update))
    if not day["segments"]:
        await reply(update, t.nothing_to_undo)
        return
    last = day["segments"][-1]
    await api(ctx).delete_segment(tg_id(update), last["id"])
    time = texts.fmt_minutes(t, last["minutes"])
    await reply(update, t.undone.format(role=texts.segment_name(t, last), time=time))


@command("language")
async def choose_language(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    await api(ctx).me(tg_id(update))  # без аккаунта язык хранить негде: подскажем, как привязать
    row = [
        InlineKeyboardButton(known.language_name, callback_data=f"l:{code}")
        for code, known in LANGUAGES.items()
    ]
    await update.effective_message.reply_text(
        t.choose_language, reply_markup=InlineKeyboardMarkup([row])
    )


@command("pick_language")
async def picked_language(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    code = update.callback_query.data.split(":")[1]
    await api(ctx).set_language(tg_id(update), code)
    t = LANGUAGES[code]
    await update.callback_query.answer()
    # новым сообщением, а не правкой старого: только так меняется нижняя клавиатура
    await update.effective_message.reply_text(t.language_set, reply_markup=menu(t))


# --- аккаунт ---


@command("account")
async def account(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    me = await api(ctx).me(tg_id(update))
    household = await api(ctx).household(tg_id(update))
    text = t.account.format(name=me["name"], login=me["login"], household=household["name"])
    rows = [[InlineKeyboardButton(t.btn_sign_out, callback_data="out:ask")]]
    url = get_settings().mini_app_url
    # такие кнопки Telegram разрешает только в личном чате
    if url and update.effective_chat.type == ChatType.PRIVATE:
        rows.insert(0, [InlineKeyboardButton(t.btn_open_app, web_app=WebAppInfo(url))])
    await update.effective_message.reply_text(text, reply_markup=InlineKeyboardMarkup(rows))


@command("sign_out")
async def sign_out(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    """Выход в два шага: вернуться можно только с новым кодом, случайное нажатие дорого."""
    step = update.callback_query.data.split(":")[1]
    if step == "no":
        await reply(update, t.signed_in_still)
        return
    login = (await api(ctx).me(tg_id(update)))["login"]
    if step == "ask":
        row = [
            InlineKeyboardButton(t.btn_sign_out_yes, callback_data="out:yes"),
            InlineKeyboardButton(t.btn_cancel, callback_data="out:no"),
        ]
        text = t.sign_out_confirm.format(login=login)
        await reply(update, text, reply_markup=InlineKeyboardMarkup([row]))
        return
    await api(ctx).unlink(tg_id(update))
    await set_app_button(ctx.bot, tg_id(update), None)
    ctx.user_data.clear()
    await reply(update, t.signed_out.format(login=login))


# --- роли ---


def roles_keyboard(t: Texts, roles: list[dict]) -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(texts.role_button(r), callback_data=f"o:{r['id']}") for r in roles
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton(t.btn_new_role, callback_data="new")])
    return InlineKeyboardMarkup(rows)


@command("roles")
async def show_roles(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    """Список ролей: новым сообщением по кнопке меню или на месте старого по «К ролям»."""
    roles = await api(ctx).roles(tg_id(update))
    await reply(update, texts.roles_summary(t, roles), reply_markup=roles_keyboard(t, roles))


@command("open_role")
async def open_role(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    role_id = int(update.callback_query.data.split(":")[1])
    roles = await api(ctx).roles(tg_id(update))
    role = next((r for r in roles if r["id"] == role_id), None)
    if role is None:  # роль удалили на сайте, а сообщение в чате осталось
        await reply(update, texts.roles_summary(t, roles), reply_markup=roles_keyboard(t, roles))
        return
    statuses = [
        InlineKeyboardButton(title, callback_data=f"s:{role_id}:{status}")
        for status, title in t.statuses.items()
        if status != role["status"]
    ]
    rows = [statuses, [InlineKeyboardButton(t.btn_back, callback_data="roles")]]
    if role["status"] != "off":
        rows.insert(0, [InlineKeyboardButton(t.btn_log_role, callback_data=f"r:{role_id}")])
    await reply(update, texts.role_card(t, role), reply_markup=InlineKeyboardMarkup(rows))


@command("role_status")
async def set_role_status(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    _, role_id, status = update.callback_query.data.split(":")
    await api(ctx).set_role_status(tg_id(update), int(role_id), status)
    await show_roles(update, ctx)


@command("new_role")
async def new_role(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    await api(ctx).me(tg_id(update))  # без аккаунта роль создавать негде: подскажем, как войти
    ctx.user_data.pop(PENDING_ROLE, None)  # иначе название «60» записалось бы как минуты
    ctx.user_data[NEW_ROLE] = ""
    cancel = InlineKeyboardButton(t.btn_cancel, callback_data="roles")
    await reply(update, t.ask_role_name, reply_markup=InlineKeyboardMarkup([[cancel]]))


async def name_role(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts, text: str) -> None:
    name = " ".join(text.split())
    if len(name) > texts.ROLE_NAME_MAX:
        await reply(update, t.role_name_long.format(max=texts.ROLE_NAME_MAX))
        return
    known = {r["name"].casefold(): r["name"] for r in await api(ctx).roles(tg_id(update))}
    if name.casefold() in known:
        await reply(update, t.role_name_taken.format(role=known[name.casefold()]))
        return
    ctx.user_data[NEW_ROLE] = name
    buttons = [
        InlineKeyboardButton(title, callback_data=f"c:{category}")
        for category, title in t.categories.items()
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton(t.btn_cancel, callback_data="roles")])
    text = t.ask_category.format(role=name)
    await reply(update, text, reply_markup=InlineKeyboardMarkup(rows))


@command("pick_category")
async def picked_category(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    name = ctx.user_data.pop(NEW_ROLE, None)
    if not name:  # старая кнопка или бот перезапускался: название уже не помним
        await show_roles(update, ctx)
        return
    category = update.callback_query.data.split(":")[1]
    role = await api(ctx).add_role(tg_id(update), name, category)
    rows = [
        [InlineKeyboardButton(t.btn_log_role, callback_data=f"r:{role['id']}")],
        [
            InlineKeyboardButton(t.btn_new_role, callback_data="new"),
            InlineKeyboardButton(t.btn_back, callback_data="roles"),
        ],
    ]
    text = t.role_added.format(role=role["name"])
    await reply(update, text, reply_markup=InlineKeyboardMarkup(rows))


# --- тесты ---


async def show(update: Update, text: str, rows: list[list[InlineKeyboardButton]]) -> None:
    """Экран теста: разметка нужна для ссылок на источники, их превью только мешает."""
    await reply(
        update,
        text,
        reply_markup=InlineKeyboardMarkup(rows),
        parse_mode=ParseMode.HTML,
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )


async def only_private(update: Update, t: Texts) -> bool:
    """Ответы видит только их автор, поэтому в группе тесты не показываем."""
    if update.effective_chat.type == ChatType.PRIVATE:
        return True
    if update.callback_query:  # чужое сообщение не трогаем, пишем только нажавшему
        await update.callback_query.answer(t.tests_private, show_alert=True)
    else:
        await reply(update, t.tests_private)
    return False


async def tests_screen(update: Update, t: Texts, tests: list[dict]) -> None:
    rows = [[InlineKeyboardButton(x["title"], callback_data=f"t:{x['id']}")] for x in tests]
    await show(update, skills.tests_summary(t, tests), rows)


async def test_screen(update: Update, t: Texts, test: dict) -> None:
    """Темы теста. Если тем нет, сразу пункты."""
    topics = skills.topics(test)
    if len(topics) == 1:
        await topic_screen(update, t, test, topics[0])
        return
    buttons = [
        InlineKeyboardButton(skills.topic_button(test, x), callback_data=f"g:{x.items[0]['id']}")
        for x in topics
    ]
    rows = [[b] for b in buttons]
    rows.append([InlineKeyboardButton(t.tests_all, callback_data="tests")])
    await show(update, skills.test_summary(t, test), rows)


async def topic_screen(
    update: Update, t: Texts, test: dict, topic: skills.Topic, done: str = ""
) -> None:
    choice = skills.picks(topic)  # выбрать группу можно сразу, отдельный экран пункта не нужен

    def press(item: dict) -> str:
        # повторное нажатие на свою группу не понижает «Проверено»
        return f"a:{item['id']}:{item['status'] or 'claimed'}" if choice else f"i:{item['id']}"

    numbers = [
        InlineKeyboardButton(str(n), callback_data=press(item))
        for n, item in enumerate(topic.items, 1)
    ]
    rows = [numbers[i : i + 5] for i in range(0, len(numbers), 5)]
    first = skills.next_unanswered(topic)
    if choice:
        mine = skills.chosen(topic)
        if mine:
            if mine["reach"] is not None and mine["status"] == "claimed":
                proven = t.test_answers["proven"]
                rows.append([InlineKeyboardButton(proven, callback_data=f"a:{mine['id']}:proven")])
            clear = InlineKeyboardButton(t.btn_test_clear, callback_data=f"a:{mine['id']}:clear")
            rows.append([clear])
    elif first:
        rows.insert(0, [InlineKeyboardButton(t.btn_test_go, callback_data=f"i:{first['id']}")])
    if len(skills.topics(test)) > 1:
        back = InlineKeyboardButton(t.tests_topics, callback_data=f"t:{test['id']}")
    else:
        back = InlineKeyboardButton(t.tests_all, callback_data="tests")
    rows.append([back])
    await show(update, done + skills.topic_summary(t, test, topic), rows)


async def item_screen(
    update: Update, t: Texts, test: dict, topic: skills.Topic, item: dict, done: str = ""
) -> None:
    rows = [
        [
            InlineKeyboardButton(title, callback_data=f"a:{item['id']}:{status}")
            for status, title in skills.answers(t, test).items()
            if status != item["status"]
        ],
        [InlineKeyboardButton(t.btn_test_list, callback_data=f"g:{topic.items[0]['id']}")],
    ]
    if item["status"]:
        clear = InlineKeyboardButton(t.btn_test_clear, callback_data=f"a:{item['id']}:clear")
        rows.insert(1, [clear])
    await show(update, done + skills.item_card(t, test, topic, item), rows)


@command("tests")
async def show_tests(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    if await only_private(update, t):
        await tests_screen(update, t, await api(ctx).tests(tg_id(update)))


@command("open_test")
async def open_test(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    if not await only_private(update, t):
        return
    test_id = update.callback_query.data.split(":")[1]
    tests = await api(ctx).tests(tg_id(update))
    test = next((x for x in tests if x["id"] == test_id), None)
    if test is None:  # тест убрали из каталога, а сообщение в чате осталось
        await tests_screen(update, t, tests)
        return
    await test_screen(update, t, test)


@command("open_item")
async def open_item(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    """Тема (g) или один её пункт (i). Обоих находим по id пункта: он в каталоге не меняется."""
    if not await only_private(update, t):
        return
    what, item_id = update.callback_query.data.split(":")
    tests = await api(ctx).tests(tg_id(update))
    found = skills.find(tests, item_id)
    if found is None:
        await tests_screen(update, t, tests)
    elif what == "g" or skills.picks(found.topic):
        await topic_screen(update, t, found.test, found.topic)
    else:
        await item_screen(update, t, found.test, found.topic, found.item)


@command("test_answer")
async def answer_test(update: Update, ctx: ContextTypes.DEFAULT_TYPE, t: Texts) -> None:
    """Записать ответ и сразу показать следующий пункт темы без ответа."""
    if not await only_private(update, t):
        return
    _, item_id, status = update.callback_query.data.split(":")
    new = None if status == "clear" else status
    tests = await api(ctx).tests(tg_id(update))
    found = skills.find(tests, item_id)
    if found is None:
        await tests_screen(update, t, tests)
        return
    test = await api(ctx).answer_test(tg_id(update), found.test["id"], item_id, new)
    found = skills.find([test], item_id)
    if skills.picks(found.topic):  # что выбрано, видно на самом экране
        await topic_screen(update, t, found.test, found.topic)
        return
    done = skills.saved(t, found.test, found.item)
    # убранный ответ не предлагаем тут же заново: возвращаемся к списку
    following = skills.next_unanswered(found.topic, after=found.item) if new else None
    if following:
        await item_screen(update, t, found.test, found.topic, following, done)
    else:
        await topic_screen(update, t, found.test, found.topic, done)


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
            t = LANGUAGES[pick(u["language"])]
            text = t.reminder.format(log=t.btn_log)
            await ctx.bot.send_message(u["telegram_id"], text, reply_markup=menu(t))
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
    app.add_handler(CommandHandler("language", choose_language))
    app.add_handler(CommandHandler("me", account))
    app.add_handler(CommandHandler("roles", show_roles))
    app.add_handler(CommandHandler("tests", show_tests))
    app.add_handler(CallbackQueryHandler(show_tests, pattern=r"^tests$"))
    app.add_handler(CallbackQueryHandler(open_test, pattern=r"^t:[\w-]+$"))
    app.add_handler(CallbackQueryHandler(open_item, pattern=r"^[gi]:[A-Za-z0-9-]+$"))
    app.add_handler(
        CallbackQueryHandler(answer_test, pattern=r"^a:[A-Za-z0-9-]+:(no|claimed|proven|clear)$")
    )
    app.add_handler(CallbackQueryHandler(sign_out, pattern=r"^out:(ask|yes|no)$"))
    app.add_handler(CallbackQueryHandler(show_roles, pattern=r"^roles$"))
    app.add_handler(CallbackQueryHandler(open_role, pattern=r"^o:\d+$"))
    app.add_handler(CallbackQueryHandler(set_role_status, pattern=r"^s:\d+:(on|paused|off)$"))
    app.add_handler(CallbackQueryHandler(new_role, pattern=r"^new$"))
    app.add_handler(CallbackQueryHandler(picked_category, pattern=r"^c:[a-z]+$"))
    app.add_handler(CallbackQueryHandler(picked_language, pattern=r"^l:(en|ru|it)$"))
    app.add_handler(CallbackQueryHandler(choose_category, pattern=r"^k(:\d+)?$"))
    app.add_handler(CallbackQueryHandler(picked_role, pattern=r"^r:(\d+|[a-z]+)$"))
    app.add_handler(CallbackQueryHandler(picked_minutes, pattern=r"^m:(\d+|[a-z]+):\d+$"))
    app.add_handler(Msg(filters.TEXT & ~filters.COMMAND, free_text))
