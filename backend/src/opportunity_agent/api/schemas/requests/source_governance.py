"""Validated HTTP request bodies for source governance administration."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
    SourceOperation,
)


class StrictRequestModel(BaseModel):
    """Reject unexpected fields at the public API boundary."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


NonEmptyText = Annotated[str, Field(min_length=1, max_length=500)]


class RegisterSourceRequest(StrictRequestModel):
    """Source registration does not grant permission to fetch or store content."""

    source_name: Annotated[str, Field(min_length=1, max_length=300)]
    change_reason: NonEmptyText


class ApprovedUseRequest(StrictRequestModel):
    """One exact source access operation and its declared purpose."""

    access_method: SourceAccessMethod
    operation: SourceOperation
    content_type: Annotated[str, Field(min_length=3, max_length=127)]
    purpose: Annotated[str, Field(min_length=1, max_length=120)]


class ApproveSourceRequest(StrictRequestModel):
    """Approval must enumerate every permitted tuple and cite reviewed policy."""

    approved_uses: Annotated[list[ApprovedUseRequest], Field(min_length=1, max_length=100)]
    policy_reference: Annotated[str, Field(min_length=1, max_length=2048)]
    policy_version: Annotated[str, Field(min_length=1, max_length=120)]
    change_reason: NonEmptyText
    review_due_at: datetime | None = None


class SourceGovernanceChangeRequest(StrictRequestModel):
    """Reason required for review, suspension, and rejection decisions."""

    change_reason: NonEmptyText


__all__ = [
    "ApproveSourceRequest",
    "ApprovedUseRequest",
    "RegisterSourceRequest",
    "SourceGovernanceChangeRequest",
]
