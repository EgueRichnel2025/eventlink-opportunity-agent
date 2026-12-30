"""Fail-closed, category-scoped rollout controls for the pre-canonical Validation Engine."""

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_SUPPORTED_VALIDATION_CATEGORIES = frozenset(
    {
        "scholarship",
        "fellowship",
        "internship",
        "training",
        "business_support",
        "research_funding",
    }
)


class ValidationEngineRolloutSettings(BaseSettings):
    """Enable pre-canonical enforcement only for explicitly listed categories.

    An empty allowlist preserves the legacy projection path. Adding a category to this
    allowlist activates Stage A and Stage B for that category; if no matching approved
    profile exists, the Source Item is durably routed to review and is not projected.
    """

    model_config = SettingsConfigDict(
        env_prefix="VALIDATION_ENGINE_",
        extra="ignore",
    )

    enforced_categories: str = ""
    context_key: str = "general"

    @field_validator("enforced_categories")
    @classmethod
    def normalize_enforced_categories(cls, value: str) -> str:
        """Normalize a comma-separated category allowlist without accepting blanks."""
        entries = tuple(
            dict.fromkeys(part.strip().casefold() for part in value.split(",") if part.strip())
        )
        unknown = sorted(set(entries) - _SUPPORTED_VALIDATION_CATEGORIES)
        if unknown:
            raise ValueError("Unsupported validation categories: " + ", ".join(unknown))
        return ",".join(entries)

    @field_validator("context_key")
    @classmethod
    def normalize_context_key(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if not normalized:
            raise ValueError("Validation context key must not be blank.")
        return normalized

    @model_validator(mode="after")
    def require_explicit_category_allowlist(self) -> ValidationEngineRolloutSettings:
        """Reject wildcard-like values; rollout must always remain category-scoped."""
        if self.enforced_categories.strip() in {"*", "all", "any"}:
            raise ValueError("Validation Engine rollout cannot be enabled globally.")
        return self

    @property
    def enforced_category_keys(self) -> frozenset[str]:
        """Return the normalized category allowlist used by the worker."""
        return frozenset(category for category in self.enforced_categories.split(",") if category)

    def enforces(self, category: str) -> bool:
        """Return whether enforcement is active for one classifier category."""
        return category.strip().casefold() in self.enforced_category_keys


__all__ = ["ValidationEngineRolloutSettings"]
