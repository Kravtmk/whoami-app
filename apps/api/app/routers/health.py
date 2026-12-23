"""Пробы для Kubernetes и метрики для Prometheus."""

import logging

from fastapi import APIRouter, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from .. import db

router = APIRouter(tags=["infra"])
log = logging.getLogger("whoami.health")


@router.get("/healthz", summary="Liveness: процесс жив")
def healthz() -> dict:
    return {"status": "ok"}


@router.get("/readyz", summary="Readiness: есть связь с базой")
def readyz(response: Response) -> dict:
    try:
        db.ping()
    except Exception as exc:  # noqa: BLE001 — любая ошибка БД = not ready
        log.warning("db not ready", extra={"extra_fields": {"error": str(exc)}})
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not ready", "db": "unavailable"}
    return {"status": "ready", "db": "ok"}


@router.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
