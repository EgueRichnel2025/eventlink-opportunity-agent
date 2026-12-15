"""Database runtime configuration for independent Dramatiq workers."""

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

from opportunity_agent.persistence.database import DatabasePoolSettings


class WorkerRuntimeSettings(BaseSettings):
    """Database URL and bounded pool controls loaded from EVENTLINK_* variables."""

    model_config = SettingsConfigDict(env_prefix="EVENTLINK_", extra="ignore")

    database_url: SecretStr | None = None
    database_pool_size: int = Field(default=3, ge=1, le=20)
    database_max_overflow: int = Field(default=2, ge=0, le=20)
    database_pool_timeout_seconds: float = Field(default=15.0, gt=0, le=120)
    database_pool_recycle_seconds: int = Field(default=1800, ge=1, le=86400)

    @field_validator("database_url")
    @classmethod
    def require_postgres_driver(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        parsed = make_url(value.get_secret_value())
        if parsed.drivername not in {"postgresql", "postgresql+psycopg"}:
            raise ValueError("Worker runtime requires a PostgreSQL Psycopg 3 URL.")
        return value

    @property
    def is_configured(self) -> bool:
        """Whether a database endpoint has been explicitly provided."""
        return self.database_url is not None

    def require_database_url(self) -> str:
        """Return the database URL or fail before consuming a task."""
        if self.database_url is None:
            raise RuntimeError("EVENTLINK_DATABASE_URL must be configured for workers.")
        return self.database_url.get_secret_value()

    def create_pool_settings(self) -> DatabasePoolSettings:
        """Convert environment settings to the persistence adapter's bounded pool value."""
        return DatabasePoolSettings(
            pool_size=self.database_pool_size,
            max_overflow=self.database_max_overflow,
            pool_timeout_seconds=self.database_pool_timeout_seconds,
            pool_recycle_seconds=self.database_pool_recycle_seconds,
        )


__all__ = ["WorkerRuntimeSettings"]
