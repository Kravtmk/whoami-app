"""Точка входа API «Кто Я»."""

import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from .config import get_settings
from .i18n import Problem, problem_handler, validation_handler
from .logging import setup_logging
from .metrics import ObservabilityMiddleware
from .routers import (
    achievements,
    apps,
    auth,
    avatar,
    calendar,
    days,
    health,
    password,
    profile,
    roles,
    sheet,
    telegram,
    tests,
    wheel,
)

VERSION = "0.17.0"


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level)

    app = FastAPI(
        title="WhoAmI API",
        version=VERSION,
        description="Кто я = включённые роли × доля времени × доказанные умения",
    )
    app.add_middleware(ObservabilityMiddleware)
    app.add_exception_handler(Problem, problem_handler)
    app.add_exception_handler(RequestValidationError, validation_handler)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(password.router)
    app.include_router(avatar.router)
    app.include_router(roles.router)
    app.include_router(days.router)
    app.include_router(calendar.router)
    app.include_router(wheel.router)
    app.include_router(tests.router)
    app.include_router(profile.router)
    app.include_router(sheet.router)
    app.include_router(achievements.router)
    app.include_router(telegram.router)
    app.include_router(telegram.bot)
    app.include_router(apps.router)

    logging.getLogger("whoami").info(
        "api started", extra={"extra_fields": {"env": settings.app_env, "version": VERSION}}
    )
    return app


app = create_app()
