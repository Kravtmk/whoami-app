# Кто Я (WhoAmI)

Семейное приложение, которое показывает, кто ты, по тому, как ты распределяешь время между ролями.

> Кто я = включённые роли × доля времени × доказанные умения

Приложение ничего не оценивает: нет целей, стриков и «хорошо/плохо». Оно отражает реальность
и работает, даже если заполнено 10% данных.

## Структура

| Путь | Что это | Статус |
| --- | --- | --- |
| `apps/api` | FastAPI + PostgreSQL + Alembic | этап 0: каркас, пробы, метрики |
| `apps/bot` | Telegram-бот | этап 2 |
| `apps/web` | React + nginx | этап 3 |
| `deploy/` | Kubernetes, мониторинг, бэкапы, нагрузка | этапы 4–8 |

## Быстрый старт

```bash
cp .env.example .env        # поменяй пароль
docker compose up -d --build
curl localhost:8000/readyz  # {"status":"ready","db":"ok"}
```

Swagger: http://localhost:8000/docs

Разработка без Docker:

```bash
make venv && . apps/api/.venv/bin/activate
make lint test
```

## Контракт сервисов

Что каждый сервис гарантирует инфраструктуре:

| Требование | api |
| --- | --- |
| Конфиг только через переменные окружения | `APP_ENV`, `LOG_LEVEL`, `DATABASE_URL` |
| Liveness | `GET /healthz` → 200, базу не трогает |
| Readiness | `GET /readyz` → 200, если база отвечает, иначе 503 |
| Метрики Prometheus | `GET /metrics`: `whoami_http_requests_total`, `whoami_http_request_duration_seconds` |
| Логи | stdout, одна JSON-строка на событие, с `request_id` (из `X-Request-ID` или новый) |
| Состояние | stateless, можно держать 2+ реплики |
| Миграции | отдельной командой `alembic upgrade head` (Job / initContainer), не при старте |
| Остановка | корректно завершает запросы по SIGTERM (до 20 с) |
| Образ | multi-stage, non-root (uid 10001), порт 8000 |

## Этапы

0. Фундамент: каркас, пробы, метрики, compose ✅
1. API: семья, пользователи, вход, роли, дни, колесо
2. Бот
3. Веб
4. Kubernetes
5. Мониторинг
6. Бэкапы
7. Нагрузка
8. CD (GitOps)
