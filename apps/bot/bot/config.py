"""Настройки бота: только переменные окружения."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    telegram_bot_token: str = Field(min_length=10, description="токен от @BotFather")
    api_base_url: str = Field(default="http://api:8000")
    bot_api_token: str = Field(min_length=16, description="общий секрет с API, X-Bot-Token")
    web_url: str = Field(default="http://localhost:8080", description="где взять код привязки")
    app_button: str = Field(default="Who Am I", description="подпись кнопки слева от поля ввода")

    challenges_api_url: str = Field(default="", description="API «Челленджей»; пусто — без игры")
    challenges_token: str = Field(default="", description="общий секрет с «Челленджами»")

    log_level: str = "INFO"
    health_port: int = Field(default=8081, description="порт /healthz, /readyz, /metrics")
    reminder_hour: int = Field(default=21, ge=0, le=23, description="час напоминания, местный")
    api_timeout: float = 10.0

    @property
    def mini_app_url(self) -> str | None:
        """Сайт внутри Telegram. Telegram открывает только https, с localhost кнопки не будет."""
        return self.web_url if self.web_url.startswith("https://") else None


@lru_cache
def get_settings() -> Settings:
    return Settings()
