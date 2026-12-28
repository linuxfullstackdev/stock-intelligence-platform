"""Environment-driven application configuration (no hardcoded secrets)."""

from functools import lru_cache

from pydantic import Field, SecretStr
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
    # Connection URIs come from runtime env vars (.env / deploy env), never committed secrets.
    database_url: str | None = Field(default=None)
    redis_url: str | None = Field(default=None)
    celery_broker_url: str | None = Field(default=None)
    celery_result_backend: str | None = Field(default=None)
    elasticsearch_url: str | None = Field(default=None)
    readiness_timeout_seconds: float = Field(default=2.0, gt=0.0, le=30.0)
    # Authentication / JWT configuration (fail closed when jwt_secret_key is unset or short).
    jwt_secret_key: SecretStr | None = Field(default=None)
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "sip-platform"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    allow_public_registration: bool = False
    # Read-only Upstox Analytics Token. Leave unset to keep the Upstox adapter off.
    upstox_analytics_token: SecretStr | None = Field(default=None)
    # Scheduled price downloads stay off until the owner turns them on.
    price_ingestion_enabled: bool = False
    price_backfill_days_eod: int = Field(default=3653, ge=1, le=9000)
    price_backfill_days_15m: int = Field(default=730, ge=1, le=1500)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings instance."""
    return Settings()
