"""Привязка Telegram и служебные ручки для бота.

Схема: человек в вебе получает одноразовый код -> пишет боту /link КОД ->
бот через /bot/link связывает telegram_id с аккаунтом -> дальше бот получает
короткий токен через /bot/token и ходит в обычные ручки API от имени человека.

Сайт внутри Telegram (Mini App) входит по той же привязке, без пароля: /auth/telegram.
"""

import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, Response, status
from sqlalchemy import delete, func, select

from ..config import get_settings
from ..deps import DB, CurrentUser, check_password
from ..i18n import Problem
from ..metrics import TELEGRAM_LINKED
from ..models import DayLog, PasswordCode, Segment, TelegramLinkCode, User
from ..schemas import (
    BotLinkIn,
    BotLinkOut,
    BotUserIn,
    LinkCodeIn,
    LinkCodeOut,
    ReminderOut,
    TelegramLoginIn,
    TokenOut,
)
from ..security import create_token, telegram_id_from_init_data
from ..services import today_for

router = APIRouter(tags=["telegram"])

BOT_TOKEN_TTL = timedelta(hours=1)
MINI_APP_TOKEN_TTL = timedelta(hours=12)  # при каждом открытии приложения выдаётся новый


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime) -> datetime:
    # SQLite в тестах возвращает naive datetime
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


# --- для человека (обычный JWT) ---


@router.post("/telegram/link-code", response_model=LinkCodeOut, status_code=201)
def create_link_code(body: LinkCodeIn, user: CurrentUser, db: DB) -> LinkCodeOut:
    """Выдать код из 8 цифр. Действует несколько минут, старые коды человека сгорают.

    Нужен пароль: через привязанный Telegram можно сменить пароль, поэтому чужого телефона
    с открытым сайтом для привязки мало.
    """
    check_password(user, body.password)
    db.execute(delete(TelegramLinkCode).where(TelegramLinkCode.user_id == user.id))
    expires = _utcnow() + timedelta(minutes=get_settings().link_code_ttl_minutes)
    for _ in range(10):
        code = f"{secrets.randbelow(10**8):08d}"
        if db.get(TelegramLinkCode, code) is None:
            break
    db.add(TelegramLinkCode(code=code, user_id=user.id, expires_at=expires))
    db.commit()
    return LinkCodeOut(code=code, expires_at=expires)


@router.delete("/telegram/link", status_code=204)
def unlink(user: CurrentUser, db: DB) -> Response:
    user.telegram_id = None
    # код для пароля ушёл в этот Telegram, вместе с ним и сгорает
    db.execute(delete(PasswordCode).where(PasswordCode.user_id == user.id))
    db.commit()
    return Response(status_code=204)


# --- вход из Mini App (подпись Telegram) ---


@router.post("/auth/telegram", response_model=TokenOut)
def telegram_login(body: TelegramLoginIn, db: DB) -> TokenOut:
    """Вход без пароля для того, чей Telegram уже привязан. Аккаунты здесь не создаются."""
    bot_token_value = get_settings().telegram_bot_token
    if not bot_token_value:
        raise Problem(status.HTTP_503_SERVICE_UNAVAILABLE, "telegram_login_off")
    telegram_id = telegram_id_from_init_data(body.init_data, bot_token_value)
    if telegram_id is None:
        raise Problem(status.HTTP_401_UNAUTHORIZED, "bad_telegram_login")
    user = db.scalar(select(User).where(User.telegram_id == telegram_id))
    if user is None:
        raise Problem(status.HTTP_404_NOT_FOUND, "telegram_not_linked")
    # токен помнит telegram_id: после отвязки он перестаёт работать сразу
    value = create_token(user.id, user.token_version, MINI_APP_TOKEN_TTL, telegram_id)
    return TokenOut(access_token=value)


# --- для бота (секрет X-Bot-Token) ---


def require_bot(x_bot_token: Annotated[str | None, Header()] = None) -> None:
    expected = get_settings().bot_api_token
    if not expected:
        raise Problem(status.HTTP_503_SERVICE_UNAVAILABLE, "bot_token_missing")
    if not x_bot_token or not hmac.compare_digest(x_bot_token, expected):
        raise Problem(status.HTTP_401_UNAUTHORIZED, "bad_bot_token")


bot = APIRouter(prefix="/bot", tags=["bot"], dependencies=[Depends(require_bot)])


@bot.post("/link", response_model=BotLinkOut)
def bot_link(body: BotLinkIn, db: DB) -> BotLinkOut:
    link = db.get(TelegramLinkCode, body.code)
    if link is None or _aware(link.expires_at) < _utcnow():
        raise Problem(status.HTTP_404_NOT_FOUND, "code_not_found")
    owner = db.scalar(select(User).where(User.telegram_id == body.telegram_id))
    if owner is not None and owner.id != link.user_id:
        raise Problem(status.HTTP_409_CONFLICT, "telegram_taken")
    user = db.get(User, link.user_id)
    assert user is not None
    user.telegram_id = body.telegram_id
    db.execute(delete(PasswordCode).where(PasswordCode.user_id == user.id))
    db.delete(link)
    db.commit()
    TELEGRAM_LINKED.inc()
    return BotLinkOut(user_id=user.id, name=user.name, language=user.language)


@bot.post("/token", response_model=TokenOut)
def bot_token(body: BotUserIn, db: DB) -> TokenOut:
    """Короткий токен от имени привязанного человека."""
    user = db.scalar(select(User).where(User.telegram_id == body.telegram_id))
    if user is None:
        raise Problem(status.HTTP_404_NOT_FOUND, "telegram_not_linked")
    value = create_token(user.id, user.token_version, BOT_TOKEN_TTL, body.telegram_id)
    return TokenOut(access_token=value)


@bot.get("/reminders", response_model=list[ReminderOut])
def reminders(db: DB, hour: int = 21) -> list[ReminderOut]:
    """Кому напомнить сейчас: у кого по местному времени идёт час `hour` и за день ничего нет."""
    out: list[ReminderOut] = []
    users = db.scalars(select(User).where(User.telegram_id.is_not(None)))
    for user in users:
        if local_hour(user) != hour:
            continue
        logged = db.scalar(
            select(func.count(Segment.id))
            .join(DayLog, Segment.day_log_id == DayLog.id)
            .where(DayLog.user_id == user.id, DayLog.day == today_for(user))
        )
        if not logged:
            out.append(
                ReminderOut(telegram_id=user.telegram_id, name=user.name, language=user.language)
            )
    return out


def local_hour(user: User) -> int:
    return datetime.now(ZoneInfo(user.timezone)).hour
