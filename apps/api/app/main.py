"""Точка входа API «Кто Я»."""

import logging

from fastapi import FastAPI

from .config import get_settings
from .logging import setup_logging
from .metrics import ObservabilityMiddleware
from .routers import health

VERSION = "0.1.0"


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level)

    app = FastAPI(title="WhoAmI API", version=VERSION)
    app.add_middleware(ObservabilityMiddleware)
    app.include_router(health.router)

    logging.getLogger("whoami").info(
        "api started", extra={"extra_fields": {"env": settings.app_env, "version": VERSION}}
    )
    return app


app = create_app()
