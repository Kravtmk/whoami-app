"""Точка входа API «Кто Я»."""

import logging

from fastapi import FastAPI

from .config import get_settings
from .logging import setup_logging
from .metrics import ObservabilityMiddleware
from .routers import auth, days, health, roles, telegram, wheel

VERSION = "0.3.0"


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level)

    app = FastAPI(
        title="WhoAmI API",
        version=VERSION,
        description="Кто я = включённые роли × доля времени × доказанные умения",
    )
    app.add_middleware(ObservabilityMiddleware)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(roles.router)
    app.include_router(days.router)
    app.include_router(wheel.router)
    app.include_router(telegram.router)
    app.include_router(telegram.bot)

    logging.getLogger("whoami").info(
        "api started", extra={"extra_fields": {"env": settings.app_env, "version": VERSION}}
    )
    return app


app = create_app()
