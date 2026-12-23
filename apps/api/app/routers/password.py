"""Смена пароля.

Свой: старый пароль и новый. Члену семьи: админ задаёт новый и подтверждает своим паролем.
Забыл и привязан Telegram: бот присылает одноразовый код. После смены все прежние токены
перестают работать, а в привязанный Telegram уходит сообщение.
"""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import new_session
from ..deps import DB, CurrentUser, check_password
from ..i18n import Problem
from ..models import PasswordCode, TelegramLinkCode, User
from ..notify import send_telegram
from ..schemas import MemberPasswordIn, PasswordCodeIn, PasswordIn, PasswordResetIn, TokenOut
from ..security import create_token, hash_password
from .telegram import MINI_APP_TOKEN_TTL

router = APIRouter(tags=["password"])

CODE_DIGITS = 8
CODE_TTL = timedelta(minutes=10)
CODE_ATTEMPTS = 5
# Код может запросить кто угодно, зная логин. Чужой Telegram не должен превращаться в спам.
CODE_PAUSE = timedelta(minutes=1)
CODE_WINDOW = timedelta(hours=1)
CODES_PER_WINDOW = 5


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime) -> datetime:
    # SQLite в тестах возвращает naive datetime
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _code_hash(user_id: int, code: str) -> str:
    # обычный хеш восьми цифр перебирается за секунды, поэтому с секретом
    key = get_settings().jwt_secret.encode()
    return hmac.new(key, f"password-code:{user_id}:{code}".encode(), hashlib.sha256).hexdigest()


def _set_password(
    db: Session, user: User, password: str, tasks: BackgroundTasks, notice: str, **values: str
) -> None:
    """Новый пароль. Старые токены и ещё не использованные коды больше не действуют."""
    user.password_hash = hash_password(password)
    user.token_version = User.token_version + 1
    db.execute(delete(PasswordCode).where(PasswordCode.user_id == user.id))
    db.execute(delete(TelegramLinkCode).where(TelegramLinkCode.user_id == user.id))
    db.commit()
    if user.telegram_id is not None:
        tasks.add_task(send_telegram, user.telegram_id, user.language, notice, **values)


@router.post("/me/password", response_model=TokenOut)
def change_my_password(
    body: PasswordIn, request: Request, user: CurrentUser, db: DB, tasks: BackgroundTasks
) -> TokenOut:
    """Сменить свой пароль. Возвращает новый токен: остальные устройства выходят из аккаунта."""
    check_password(user, body.old_password)
    _set_password(db, user, body.new_password, tasks, "password_changed")
    telegram_id = request.state.token.telegram_id  # из Mini App остаёмся в Mini App
    ttl = MINI_APP_TOKEN_TTL if telegram_id is not None else None
    return TokenOut(access_token=create_token(user.id, user.token_version, ttl, telegram_id))


@router.post("/household/members/{member_id}/password", status_code=204)
def set_member_password(
    member_id: int, body: MemberPasswordIn, user: CurrentUser, db: DB, tasks: BackgroundTasks
) -> Response:
    """Админ задаёт новый пароль тому, кто забыл свой. Подтверждение — пароль самого админа."""
    if not user.is_admin:
        raise Problem(status.HTTP_403_FORBIDDEN, "admin_only_password")
    check_password(user, body.admin_password)
    member = db.get(User, member_id)
    if member is None or member.household_id != user.household_id:
        raise Problem(status.HTTP_404_NOT_FOUND, "user_not_found")
    _set_password(
        db, member, body.new_password, tasks, "password_changed_by_admin", admin=user.name
    )
    return Response(status_code=204)


@router.post("/auth/password/code", status_code=202)
def request_code(body: PasswordCodeIn, tasks: BackgroundTasks) -> dict[str, str]:
    """Прислать код в привязанный Telegram.

    Ответ всегда один и тот же, и база трогается уже после него: ни по тексту, ни по времени
    не понять, есть ли такой логин и привязан ли у него Telegram.
    """
    tasks.add_task(_send_code, body.login)
    return {"status": "accepted"}


def _send_code(login: str) -> None:
    with new_session() as db:
        # блокируем человека, чтобы два запроса сразу не прислали два кода
        user = db.scalar(select(User).where(User.login == login.lower()).with_for_update())
        if user is None or user.telegram_id is None:
            return
        now = _utcnow()
        row = db.get(PasswordCode, user.id)
        if row is None:
            row = PasswordCode(user_id=user.id, window_start=now, sent=0)
            db.add(row)
        else:
            if now - _aware(row.sent_at) < CODE_PAUSE:
                return
            if now - _aware(row.window_start) >= CODE_WINDOW:
                row.window_start, row.sent = now, 0
            if row.sent >= CODES_PER_WINDOW:
                return
        code = f"{secrets.randbelow(10**CODE_DIGITS):0{CODE_DIGITS}d}"
        row.code_hash = _code_hash(user.id, code)
        row.expires_at = now + CODE_TTL
        row.sent_at = now
        row.sent += 1
        row.attempts = 0
        db.commit()
        send_telegram(
            user.telegram_id,
            user.language,
            "password_code",
            login=user.login,
            code=code,
            minutes=str(int(CODE_TTL.total_seconds() // 60)),
        )


@router.post("/auth/password/reset", response_model=TokenOut)
def reset_by_code(body: PasswordResetIn, db: DB, tasks: BackgroundTasks) -> TokenOut:
    """Новый пароль по коду из Telegram. Нет логина, нет кода, код истёк — ответ один."""
    wrong = Problem(status.HTTP_400_BAD_REQUEST, "bad_password_code")
    user = db.scalar(select(User).where(User.login == body.login.lower()))
    row = db.get(PasswordCode, user.id, with_for_update=True) if user else None
    if row is None or _aware(row.expires_at) < _utcnow() or row.attempts >= CODE_ATTEMPTS:
        raise wrong
    # попытка записана до ответа: оборванный запрос её не вернёт
    row.attempts += 1
    code_hash = row.code_hash
    db.commit()
    if not hmac.compare_digest(code_hash, _code_hash(user.id, body.code)):
        raise wrong
    db.refresh(user, with_for_update=True)  # тот же порядок блокировок, что и в _send_code
    # код одноразовый: из двух одновременных запросов дальше проходит только один
    used = db.execute(
        delete(PasswordCode).where(
            PasswordCode.user_id == user.id, PasswordCode.code_hash == code_hash
        )
    )
    if used.rowcount != 1:
        raise wrong
    _set_password(db, user, body.new_password, tasks, "password_changed")
    return TokenOut(access_token=create_token(user.id, user.token_version))
