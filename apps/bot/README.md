# bot

Telegram-бот «Кто Я»: внести день за 2 минуты. Ходит только в API, в базу никогда.

## Как привязать Telegram

1. Войди в API (Swagger: `/docs` → Authorize).
2. `POST /telegram/link-code` вернёт код из 6 цифр, он живёт 10 минут.
3. Напиши боту `/link 123456`.

## Команды

| Команда / кнопка | Что делает |
| --- | --- |
| `/start` | меню |
| «Внести время», `/log` | выбрать роль кнопкой, потом минуты кнопкой или текстом: `40`, `1:30`, `2ч`, `1ч15` |
| «Сегодня», `/today` | что внесено за день, учтено и не учтено |
| «Неделя», `/week`, `/month` | колесо по включённым ролям |
| `/hl текст` | хайлайт дня |
| `/undo` | убрать последний отрезок за сегодня |

Каждый час бот спрашивает у API, кому напомнить: у кого сейчас местные `REMINDER_HOUR` (по умолчанию 21)
и за день ничего не внесено.

## Контракт для инфраструктуры

| Требование | Значение |
| --- | --- |
| Конфиг | `TELEGRAM_BOT_TOKEN`, `BOT_API_TOKEN` (секреты), `API_BASE_URL`, `WEB_URL`, `REMINDER_HOUR`, `HEALTH_PORT`, `LOG_LEVEL` |
| Пробы | `:8081/healthz` (процесс жив), `:8081/readyz` (polling запущен и API отвечает) |
| Метрики | `:8081/metrics`: `whoami_bot_commands_total{command}`, `whoami_bot_api_errors_total{status}`, `whoami_bot_reminders_sent_total` |
| Реплики | ровно 1 (long polling). Для 2+ нужен webhook |
| Логи | stdout, JSON |
| Образ | multi-stage, non-root (uid 10001) |
