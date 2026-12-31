"""Bounded response contract with field-level evidence, never raw page text."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AkinOfficialPageFactResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
    quote: str
    source_url: str
    observed_at: datetime
    locator: str


class AkinOfficialPageFieldResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_path: str
    status: str
    reason: str | None = None
    facts: tuple[AkinOfficialPageFactResponse, ...] = ()


class AkinOfficialPageInspectionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_source_id: str
    page_title: str | None
    page_description: str | None
    page_url: str
    fetched_at: datetime
    fields: tuple[AkinOfficialPageFieldResponse, ...]


__all__ = [
    "AkinOfficialPageInspectionResponse",
    "AkinOfficialPageFieldResponse",
    "AkinOfficialPageFactResponse",
]
