"""Пароли (scrypt из стандартной библиотеки) и JWT-токены."""

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from .config import get_settings

_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
_ALG = "HS256"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_b64, digest_b64 = stored.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    salt = base64.b64decode(salt_b64)
    expected = base64.b64decode(digest_b64)
    actual = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return hmac.compare_digest(actual, expected)


@dataclass(frozen=True)
class TokenData:
    user_id: int
    telegram_id: int | None = None  # есть только у токенов бота


def create_token(user_id: int, ttl: timedelta | None = None, telegram_id: int | None = None) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    ttl = ttl or timedelta(days=settings.jwt_ttl_days)
    payload = {"sub": str(user_id), "iat": now, "exp": now + ttl}
    if telegram_id is not None:
        payload["tg"] = telegram_id
    return jwt.encode(payload, settings.jwt_secret, algorithm=_ALG)


def decode_token(token: str) -> TokenData | None:
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[_ALG])
        return TokenData(int(payload["sub"]), payload.get("tg"))
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
