"""Настройки приложения. Всё берётся только из переменных окружения."""

from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-secret-change-me"  # noqa: S105 — только для APP_ENV=local


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = Field(default="local", description="local | staging | prod")
    log_level: str = Field(default="INFO")
    database_url: str = Field(
        default="postgresql+psycopg://whoami:whoami@localhost:5432/whoami",
        description="SQLAlchemy URL базы данных",
    )
    db_pool_size: int = Field(default=5, ge=1)
    db_connect_timeout: int = Field(default=3, ge=1, description="секунды")

    jwt_secret: str = Field(default=DEV_JWT_SECRET, min_length=16)
    jwt_ttl_days: int = Field(default=30, ge=1)

    # Общий секрет между API и ботом. Пустой = служебные ручки /bot выключены.
    bot_api_token: str = Field(default="", description="секрет для заголовка X-Bot-Token")
    # Общий секрет с приложением «Челленджи». Пустой = ручка /apps выключена.
    challenges_token: str = Field(default="", description="секрет для заголовка X-App-Token")
    # Токен бота нужен API, чтобы проверить подпись Telegram при входе из Mini App.
    # Пустой = вход из Telegram выключен.
    telegram_bot_token: str = Field(default="", description="токен от @BotFather")
    telegram_api_url: str = Field(default="https://api.telegram.org")
    link_code_ttl_minutes: int = Field(default=10, ge=1)

    # Сайт доступен из интернета, поэтому новые семьи по умолчанию закрыты.
    # Первую семью в пустой базе можно создать всегда.
    registration_open: bool = Field(default=False)

    @model_validator(mode="after")
    def _secret_required_outside_local(self) -> "Settings":
        if self.app_env != "local" and self.jwt_secret == DEV_JWT_SECRET:
            raise ValueError("JWT_SECRET обязателен, когда APP_ENV не local")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
