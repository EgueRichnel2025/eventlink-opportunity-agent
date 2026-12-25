"""Response schemas for source governance administrative decisions."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    SourceAccessMethod,
    SourceOperation,
)


class SourceGovernanceResponseModel(BaseModel):
    """Serialize only the immutable governance decision and its audit evidence."""

    model_config = ConfigDict(extra="forbid")


class ApprovedUseResponse(SourceGovernanceResponseModel):
    """One exact permission recorded by a governance decision."""

    access_method: SourceAccessMethod
    operation: SourceOperation
    content_type: str
    purpose: str


class SourceGovernanceRevisionResponse(SourceGovernanceResponseModel):
    """Persisted decision snapshot returned after an administrative transition."""

    source_id: UUID
    source_name: str
    governance_status: GovernanceStatus
    version: int
    recorded_at: datetime
    decided_by: str
    change_reason: str
    approved_uses: list[ApprovedUseResponse] | None
    approved_hosts: list[str]
    policy_reference: str | None
    policy_version: str | None
    reviewed_at: datetime | None
    review_due_at: datetime | None


class SourceGovernanceListResponse(SourceGovernanceResponseModel):
    """Paginated current source registry; historical revisions are not included."""

    items: list[SourceGovernanceRevisionResponse]
    total_count: int
    limit: int
    offset: int


__all__ = [
    "ApprovedUseResponse",
    "SourceGovernanceListResponse",
    "SourceGovernanceRevisionResponse",
]
