"""Привязка Telegram и служебные ручки для бота.

Схема: человек в вебе получает одноразовый код -> пишет боту /link КОД ->
бот через /bot/link связывает telegram_id с аккаунтом -> дальше бот получает
короткий токен через /bot/token и ходит в обычные ручки API от имени человека.
"""

import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy import delete, func, select

from ..config import get_settings
from ..deps import DB, CurrentUser
from ..metrics import TELEGRAM_LINKED
from ..models import DayLog, Segment, TelegramLinkCode, User
from ..schemas import BotLinkIn, BotLinkOut, BotUserIn, LinkCodeOut, ReminderOut, TokenOut
from ..security import create_token
from ..services import today_for

router = APIRouter(tags=["telegram"])

BOT_TOKEN_TTL = timedelta(hours=1)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime) -> datetime:
    # SQLite в тестах возвращает naive datetime
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


# --- для человека (обычный JWT) ---


@router.post("/telegram/link-code", response_model=LinkCodeOut, status_code=201)
def create_link_code(user: CurrentUser, db: DB) -> LinkCodeOut:
    """Выдать код из 6 цифр. Действует несколько минут, старые коды человека сгорают."""
    db.execute(delete(TelegramLinkCode).where(TelegramLinkCode.user_id == user.id))
    expires = _utcnow() + timedelta(minutes=get_settings().link_code_ttl_minutes)
    for _ in range(10):
        code = f"{secrets.randbelow(10**6):06d}"
        if db.get(TelegramLinkCode, code) is None:
            break
    db.add(TelegramLinkCode(code=code, user_id=user.id, expires_at=expires))
    db.commit()
    return LinkCodeOut(code=code, expires_at=expires)


@router.delete("/telegram/link", status_code=204)
def unlink(user: CurrentUser, db: DB) -> Response:
    user.telegram_id = None
    db.commit()
    return Response(status_code=204)


# --- для бота (секрет X-Bot-Token) ---


def require_bot(x_bot_token: Annotated[str | None, Header()] = None) -> None:
    expected = get_settings().bot_api_token
    if not expected:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "BOT_API_TOKEN не настроен")
    if not x_bot_token or not hmac.compare_digest(x_bot_token, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный X-Bot-Token")


bot = APIRouter(prefix="/bot", tags=["bot"], dependencies=[Depends(require_bot)])


@bot.post("/link", response_model=BotLinkOut)
def bot_link(body: BotLinkIn, db: DB) -> BotLinkOut:
    link = db.get(TelegramLinkCode, body.code)
    if link is None or _aware(link.expires_at) < _utcnow():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Код не найден или истёк")
    owner = db.scalar(select(User).where(User.telegram_id == body.telegram_id))
    if owner is not None and owner.id != link.user_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Этот Telegram уже привязан к другому аккаунту"
        )
    user = db.get(User, link.user_id)
    assert user is not None
    user.telegram_id = body.telegram_id
    db.delete(link)
    db.commit()
    TELEGRAM_LINKED.inc()
    return BotLinkOut(user_id=user.id, name=user.name)


@bot.post("/token", response_model=TokenOut)
def bot_token(body: BotUserIn, db: DB) -> TokenOut:
    """Короткий токен от имени привязанного человека."""
    user = db.scalar(select(User).where(User.telegram_id == body.telegram_id))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Telegram не привязан")
    return TokenOut(access_token=create_token(user.id, ttl=BOT_TOKEN_TTL))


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
            out.append(ReminderOut(telegram_id=user.telegram_id, name=user.name))
    return out


def local_hour(user: User) -> int:
    return datetime.now(ZoneInfo(user.timezone)).hour
