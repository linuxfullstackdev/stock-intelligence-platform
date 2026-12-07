"""Environment-driven application configuration (no hardcoded secrets)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="SIP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Stock Intelligence Platform"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    display_timezone: str = "Asia/Kolkata"
    default_exchange: str = "NSE"
    # Connection URIs must come from runtime env vars (.env / deployment env), never committed secrets.
    database_url: str | None = Field(default=None)
    redis_url: str | None = Field(default=None)
    celery_broker_url: str | None = Field(default=None)
    celery_result_backend: str | None = Field(default=None)
    elasticsearch_url: str | None = Field(default=None)
    readiness_timeout_seconds: float = Field(default=2.0, gt=0.0, le=30.0)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings instance."""
    return Settings()
