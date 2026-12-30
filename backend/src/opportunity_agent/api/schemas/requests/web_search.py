"""Validated request bodies for authenticated Web search."""

from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WebSearchRequestBody(BaseModel):
    """One bounded query against one explicitly configured search provider."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_id: UUID
    query: Annotated[str, Field(min_length=1, max_length=500)]
    max_results: Annotated[int, Field(ge=1, le=20)] = 10
    topic: str = "general"

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"general", "news"}:
            raise ValueError("Topic must be 'general' or 'news'.")
        return normalized
