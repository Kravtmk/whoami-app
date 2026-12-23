"""Метрики Prometheus и middleware: request_id, логи запросов, задержки."""

import logging
import time
import uuid

from prometheus_client import Counter, Histogram
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Match

from .logging import request_id_var

log = logging.getLogger("whoami.http")

HTTP_REQUESTS = Counter(
    "whoami_http_requests_total",
    "HTTP-запросы",
    ["method", "route", "status"],
)
HTTP_LATENCY = Histogram(
    "whoami_http_request_duration_seconds",
    "Время обработки запроса",
    ["method", "route"],
)

# Пути инфраструктуры не засоряют метрики и логи
SKIP_PATHS = {"/healthz", "/readyz", "/metrics"}


def _route_template(request: Request) -> str:
    """Шаблон маршрута (/days/{day}), а не сырой путь: иначе метки метрик раздуваются."""
    for route in request.app.router.routes:
        match, _ = route.matches(request.scope)
        if match is Match.FULL:
            return getattr(route, "path", "unmatched")
    return "unmatched"


class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["x-request-id"] = request_id
            return response
        finally:
            elapsed = time.perf_counter() - start
            if request.url.path not in SKIP_PATHS:
                route = _route_template(request)
                HTTP_REQUESTS.labels(request.method, route, str(status)).inc()
                HTTP_LATENCY.labels(request.method, route).observe(elapsed)
                log.info(
                    "request",
                    extra={
                        "extra_fields": {
                            "method": request.method,
                            "path": request.url.path,
                            "status": status,
                            "duration_ms": round(elapsed * 1000, 1),
                        }
                    },
                )
            request_id_var.reset(token)


# --- бизнес-метрики ---

SEGMENTS_CREATED = Counter(
    "whoami_segments_created_total",
    "Внесённые отрезки времени",
    ["source"],
)
MINUTES_LOGGED = Counter(
    "whoami_minutes_logged_total",
    "Внесённые минуты по категориям ролей",
    ["category"],
)
USERS_REGISTERED = Counter(
    "whoami_users_created_total",
    "Созданные пользователи",
)
TELEGRAM_LINKED = Counter(
    "whoami_telegram_linked_total",
    "Привязки Telegram к аккаунтам",
)
TEST_ANSWERS = Counter(
    "whoami_test_answers_total",
    "Ответы в тестах",
    ["test", "status"],
)
