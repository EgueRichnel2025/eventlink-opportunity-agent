"""Deployment configuration for the project-owner source governance boundary."""

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from opportunity_agent.application.security.project_owner_authorizer import (
    ProjectOwnerSourceGovernanceAuthorizer,
)


class SourceGovernanceSettings(BaseSettings):
    """Owner identity settings loaded from SOURCE_GOVERNANCE_* environment variables.

    The issuer and subject must match the verified identity claims emitted by the
    future authentication adapter. These values are identifiers, not bearer secrets.
    If either value is missing, the authorizer remains fail-closed.
    """

    model_config = SettingsConfigDict(
        env_prefix="SOURCE_GOVERNANCE_",
        extra="ignore",
    )

    owner_issuer: str | None = None
    owner_subject: str | None = None

    @field_validator("owner_issuer", "owner_subject")
    @classmethod
    def normalize_optional_identity(cls, value: str | None) -> str | None:
        """Normalize blank environment values to an unconfigured state."""
        if value is None:
            return None
        return value.strip() or None

    def create_authorizer(self) -> ProjectOwnerSourceGovernanceAuthorizer:
        """Build the fail-closed owner authorizer for application use-case injection."""
        return ProjectOwnerSourceGovernanceAuthorizer(
            owner_issuer=self.owner_issuer,
            owner_subject=self.owner_subject,
        )
