"""Response schemas for transient, evidence-unverified Web search leads."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WebSearchHitResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    url: str
    content: str
    score: float | None = None
    published_date: str | None = None


class WebSearchResponseBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: UUID
    provider_id: str
    query: str
    retrieved_at: datetime
    results: list[WebSearchHitResponse]
    credits_used: int | None = Field(default=None, ge=0)
    results_are_verified_opportunities: bool = False
    persisted: bool = False
