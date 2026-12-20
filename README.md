# Кто Я (WhoAmI)

Семейное приложение, которое показывает, кто ты, по тому, как ты распределяешь время между ролями.

> Кто я = включённые роли × доля времени × доказанные умения

Приложение ничего не оценивает: нет целей, стриков и «хорошо/плохо». Оно отражает реальность
и работает, даже если заполнено 10% данных.

## Структура

| Путь | Что это | Статус |
| --- | --- | --- |
| `apps/api` | FastAPI + PostgreSQL + Alembic | этап 1: семья, вход, роли, дни, колесо |
| `apps/bot` | Telegram-бот | этап 2: привязка, ввод времени, сводки, напоминание |
| `apps/web` | React + nginx | этап 3: день, колесо, роли, семья, код для бота |
| `deploy/` | Kubernetes, мониторинг, бэкапы, нагрузка | этапы 4–8 |

## Быстрый старт

```bash
cp .env.example .env        # поменяй пароль
docker compose up -d --build
curl localhost:8000/readyz  # {"status":"ready","db":"ok"}
```

Веб: http://localhost:8080 (порт `WEB_PORT`). Swagger: http://localhost:8000/docs

С ботом (нужны `TELEGRAM_BOT_TOKEN` и `BOT_API_TOKEN` в `.env`):

```bash
docker compose --profile bot up -d --build
```

Разработка без Docker:

```bash
make venv && . apps/api/.venv/bin/activate
make lint test
cd apps/web && npm ci && npm run dev   # веб на :5173, /api проксируется на :8000
```

## API (этап 1)

| Метод | Путь | Что делает |
| --- | --- | --- |
| POST | `/auth/register` | создать семью и её админа, вернуть токен |
| POST | `/auth/login` | вход по логину и паролю (форма OAuth2, кнопка Authorize в Swagger) |
| GET | `/me`, `/household` | кто я, члены семьи |
| POST | `/household/members` | админ добавляет члена семьи со своим логином |
| GET/POST/PATCH/DELETE | `/roles` | свои роли: вкл / пауза / выкл; роль с внесённым временем не удаляется, только выключается |
| GET | `/days/{YYYY-MM-DD или today}` | день: отрезки, хайлайты, учтённое и неучтённое время |
| POST/DELETE | `/days/{day}/segments` | факт времени; сумма за сутки не больше 1440 минут |
| POST/DELETE | `/days/{day}/highlights` | что сегодня можно показать |
| GET | `/wheel?period=day\|week\|month\|year&date=` | колесо по включённым ролям за период |
| POST | `/telegram/link-code` | одноразовый код для команды боту `/link` |
| DELETE | `/telegram/link` | отвязать Telegram |
| POST/GET | `/bot/link`, `/bot/token`, `/bot/reminders` | служебные ручки бота, заголовок `X-Bot-Token` |

Правила: у каждого свои роли, «Сон» создаётся сразу. Вносить время можно только себе.
Члены одной семьи видят дни и колёса друг друга (`?user_id=`), чужие семьи не видны.

## Контракт сервисов

Что гарантирует api (контракт бота: `apps/bot/README.md`, веба: `apps/web/README.md`):

| Требование | api |
| --- | --- |
| Конфиг только через переменные окружения | `APP_ENV`, `LOG_LEVEL`, `DATABASE_URL`, `JWT_SECRET` и `BOT_API_TOKEN` (секреты) |
| Liveness | `GET /healthz` → 200, базу не трогает |
| Readiness | `GET /readyz` → 200, если база отвечает, иначе 503 |
| Метрики Prometheus | `GET /metrics`: `whoami_http_requests_total`, `whoami_http_request_duration_seconds`, `whoami_segments_created_total{source}`, `whoami_minutes_logged_total{category}`, `whoami_users_created_total` |
| Логи | stdout, одна JSON-строка на событие, с `request_id` (из `X-Request-ID` или новый) |
| Состояние | stateless, можно держать 2+ реплики |
| Миграции | отдельной командой `alembic upgrade head` (Job / initContainer), не при старте |
| Остановка | корректно завершает запросы по SIGTERM (до 20 с) |
| Образ | multi-stage, non-root (uid 10001), порт 8000 |

## Этапы

0. Фундамент: каркас, пробы, метрики, compose ✅
1. API: семья, пользователи, вход, роли, дни, колесо ✅
2. Бот ✅
3. Веб ✅
4. Kubernetes
5. Мониторинг
6. Бэкапы
7. Нагрузка
8. CD (GitOps)
