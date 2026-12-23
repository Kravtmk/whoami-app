"""Личные сообщения в Telegram от имени бота: код для пароля и «пароль сменили».

Здесь нужна только отправка, поэтому идём прямо в Bot API, без очереди между api и ботом.
"""

import json
import logging
import urllib.error
import urllib.request

from .config import get_settings
from .i18n import NOTICES, Language

log = logging.getLogger("whoami.notify")


def send_telegram(telegram_id: int, language: Language, notice: str, **values: str) -> bool:
    """Отправить текст из NOTICES. Ошибка не мешает основному действию: пишем её в лог и всё."""
    settings = get_settings()
    if not settings.telegram_bot_token:
        log.warning("telegram notice skipped: no bot token")
        return False
    text = NOTICES[language][notice].format(**values)
    request = urllib.request.Request(  # noqa: S310 — адрес из настроек, не от человека
        f"{settings.telegram_api_url}/bot{settings.telegram_bot_token}/sendMessage",
        data=json.dumps({"chat_id": telegram_id, "text": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10):  # noqa: S310
            return True
    except (urllib.error.URLError, OSError) as exc:
        # в адресе токен бота, поэтому в лог только вид ошибки
        status = getattr(exc, "code", None)
        log.warning(
            "telegram notice failed",
            extra={
                "extra_fields": {"notice": notice, "error": type(exc).__name__, "status": status}
            },
        )
        return False
