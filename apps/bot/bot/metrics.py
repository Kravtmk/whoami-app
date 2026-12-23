"""Метрики бота для Prometheus."""

from prometheus_client import Counter

COMMANDS = Counter("whoami_bot_commands_total", "Команды и кнопки бота", ["command"])
API_ERRORS = Counter("whoami_bot_api_errors_total", "Ошибки запросов к API", ["status"])
REMINDERS_SENT = Counter("whoami_bot_reminders_sent_total", "Отправленные напоминания")
