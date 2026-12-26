"""Strict request contract for project-owner official provider page reviews."""

from typing import Annotated
from uuid import UUID

from pydantic import Field

from opportunity_agent.api.schemas.requests.source_governance import StrictRequestModel


class ReviewOfficialOpportunityPageRequest(StrictRequestModel):
    """Request one saved RSS publication to be checked against an allowlisted provider URL.

    The caller cannot provide a provider source ID, expected hostname, MIME type,
    source-use purpose, or analyzer versions. Those values are resolved server-side.
    """

    rss_source_id: UUID
    source_item_id: UUID
    source_item_version: Annotated[int, Field(ge=1, le=1_000_000)]
    provider_page_url: Annotated[str, Field(min_length=12, max_length=2048)]


__all__ = ["ReviewOfficialOpportunityPageRequest"]
