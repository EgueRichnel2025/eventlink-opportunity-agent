"""Optional shared-secret authentication for the private opportunity catalog."""

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class OpportunityCatalogServiceAuthSettings(BaseSettings):
    """Bearer-token settings loaded from OPPORTUNITY_CATALOG_* variables.

    The service token is deliberately optional for the existing loopback-only
    development integration. Once the EventLink consumers are configured to send
    the matching Bearer token, setting this value turns the API route fail-closed.
    """

    model_config = SettingsConfigDict(
        env_prefix="OPPORTUNITY_CATALOG_",
        extra="ignore",
    )

    service_token: SecretStr | None = None

    @field_validator("service_token")
    @classmethod
    def validate_service_token(cls, value: SecretStr | None) -> SecretStr | None:
        """Require a high-entropy, header-safe token and normalize empty values."""
        if value is None:
            return None
        token = value.get_secret_value()
        if not token:
            return None
        if len(token) < 32 or len(token) > 512:
            raise ValueError("Opportunity catalog service tokens must contain 32–512 characters.")
        if not token.isascii() or any(character.isspace() for character in token):
            raise ValueError("Opportunity catalog service tokens must be ASCII without whitespace.")
        return value

    @property
    def is_configured(self) -> bool:
        """Whether the catalog requires a service Bearer token."""
        return self.service_token is not None


__all__ = ["OpportunityCatalogServiceAuthSettings"]
