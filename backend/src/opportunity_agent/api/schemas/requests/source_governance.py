"""Validated HTTP request bodies for source governance administration."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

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
    approved_hosts: Annotated[
        list[Annotated[str, Field(min_length=3, max_length=253)]], Field(max_length=100)
    ] = Field(default_factory=list)
    policy_reference: Annotated[str, Field(min_length=1, max_length=2048)]
    policy_version: Annotated[str, Field(min_length=1, max_length=120)]
    change_reason: NonEmptyText
    review_due_at: datetime | None = None

    @model_validator(mode="after")
    def require_hosts_for_web_page_fetch(self) -> ApproveSourceRequest:
        """Do not approve web-page detail fetching without an exact-host allow-list."""
        requires_hosts = any(
            use.access_method is SourceAccessMethod.PUBLIC_WEB_PAGE
            and use.operation is SourceOperation.FETCH_DETAILS
            for use in self.approved_uses
        )
        if requires_hosts and not self.approved_hosts:
            raise ValueError("PUBLIC_WEB_PAGE/FETCH_DETAILS approval requires approved_hosts.")
        return self


class SourceGovernanceChangeRequest(StrictRequestModel):
    """Reason required for review, suspension, and rejection decisions."""

    change_reason: NonEmptyText


__all__ = [
    "ApproveSourceRequest",
    "ApprovedUseRequest",
    "RegisterSourceRequest",
    "SourceGovernanceChangeRequest",
]
