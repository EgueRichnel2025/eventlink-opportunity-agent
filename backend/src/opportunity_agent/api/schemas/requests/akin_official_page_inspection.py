"""Strict request contract for Akin's internal official-page inspection."""

from typing import Annotated

from pydantic import Field

from opportunity_agent.api.schemas.requests.source_governance import StrictRequestModel


class AkinOfficialPageInspectionRequest(StrictRequestModel):
    """The caller supplies only a URL; provider identity is resolved server-side."""

    page_url: Annotated[str, Field(min_length=12, max_length=2048)]


__all__ = ["AkinOfficialPageInspectionRequest"]
