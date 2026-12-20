"""Настройки приложения. Всё берётся только из переменных окружения."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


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


@lru_cache
def get_settings() -> Settings:
    return Settings()
