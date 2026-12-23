"""Пароли (scrypt из стандартной библиотеки), JWT-токены и подпись Telegram."""

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qsl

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


# С ним сверяем пароль, когда логина нет: иначе быстрый ответ выдаёт, что такого логина не бывает
NO_USER_HASH = hash_password(secrets.token_hex(16))


@dataclass(frozen=True)
class TokenData:
    user_id: int
    version: int = 0  # токены, выданные до появления версий, считаются нулевыми
    telegram_id: int | None = None  # есть у токенов бота и Mini App


def create_token(
    user_id: int, version: int, ttl: timedelta | None = None, telegram_id: int | None = None
) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    ttl = ttl or timedelta(days=settings.jwt_ttl_days)
    payload = {"sub": str(user_id), "v": version, "iat": now, "exp": now + ttl}
    if telegram_id is not None:
        payload["tg"] = telegram_id
    return jwt.encode(payload, settings.jwt_secret, algorithm=_ALG)


def decode_token(token: str) -> TokenData | None:
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[_ALG])
        return TokenData(int(payload["sub"]), payload.get("v", 0), payload.get("tg"))
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


# Сколько живёт подписанный запуск: этого хватает открыть приложение, а украденная строка быстро
# становится бесполезной. Запас вперёд — на случай, если часы сервера отстают.
INIT_DATA_MAX_AGE = timedelta(hours=1)
INIT_DATA_CLOCK_SKEW = timedelta(minutes=5)


def telegram_id_from_init_data(init_data: str, bot_token: str) -> int | None:
    """Кто открыл Mini App, или None, если подписи Telegram верить нельзя.

    Telegram подписывает данные запуска ключом, который выводится из токена бота. Токен знают
    только Telegram и мы, поэтому совпавшая подпись значит, что id внутри настоящий.
    https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
    """
    if not bot_token:  # с пустым ключом подпись мог бы посчитать кто угодно
        return None
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
        fields = dict(pairs)
        if len(fields) != len(pairs):  # поле дважды: непонятно, какому верить
            return None
        received = fields.pop("hash")
        check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
        key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
        expected = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected.encode(), received.encode()):
            return None
        age = datetime.now(UTC) - datetime.fromtimestamp(int(fields["auth_date"]), UTC)
        if not -INIT_DATA_CLOCK_SKEW <= age <= INIT_DATA_MAX_AGE:
            return None
        return int(json.loads(fields["user"])["id"])
    except (ValueError, KeyError, TypeError, OverflowError, OSError):
        return None
