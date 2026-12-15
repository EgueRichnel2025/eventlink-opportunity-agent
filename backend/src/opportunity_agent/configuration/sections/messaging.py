"""RabbitMQ transport configuration for the background worker process."""

from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class MessagingSettings(BaseSettings):
    """RabbitMQ URL loaded from RABBITMQ_URL and never exposed in repr output."""

    model_config = SettingsConfigDict(env_prefix="RABBITMQ_", extra="ignore")

    url: SecretStr | None = None

    @field_validator("url")
    @classmethod
    def validate_broker_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        raw = value.get_secret_value().strip()
        parsed = urlsplit(raw)
        if parsed.scheme not in {"amqp", "amqps"} or not parsed.hostname:
            raise ValueError("RabbitMQ URL must be an absolute amqp:// or amqps:// URL.")
        if parsed.fragment:
            raise ValueError("RabbitMQ URL must not contain a fragment.")
        return SecretStr(raw)

    @property
    def is_configured(self) -> bool:
        """Whether an explicit RabbitMQ endpoint has been provided."""
        return self.url is not None

    def require_url(self) -> str:
        """Return the broker URL or fail rather than silently selecting a local broker."""
        if self.url is None:
            raise RuntimeError("RABBITMQ_URL must be configured for the worker or scheduler.")
        return self.url.get_secret_value()


__all__ = ["MessagingSettings"]
