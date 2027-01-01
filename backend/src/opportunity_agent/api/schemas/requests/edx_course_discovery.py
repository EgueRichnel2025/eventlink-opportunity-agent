"""Validated user-triggered edX catalog discovery requests."""

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EdXCourseDiscoveryRequest(BaseModel):
    """Search only the edX catalog that has been provisioned for EventLink."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    query: str = Field(min_length=2, max_length=120)
    limit: int = Field(default=10, ge=1, le=20)

    @field_validator("query")
    @classmethod
    def normalize_query(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("A course search query must contain at least two characters.")
        return normalized


__all__ = ["EdXCourseDiscoveryRequest"]
