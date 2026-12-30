"""Response schemas for source governance administrative decisions."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from opportunity_agent.domain.source_governance.value_objects.authoritative_field_grant import (
    FieldAuthorityBasis,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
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


class AuthoritativeFieldGrantResponse(SourceGovernanceResponseModel):
    """Reviewed source authority for one category and normalized fact field."""

    category: str
    field_path: str
    basis: FieldAuthorityBasis
    basis_reference: str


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
    authoritative_fields: list[AuthoritativeFieldGrantResponse]
    policy_reference: str | None
    policy_version: str | None
    reviewed_at: datetime | None
    review_due_at: datetime | None


class SourceGovernanceHistoryResponse(SourceGovernanceResponseModel):
    """Immutable, newest-first decision history for one registered source."""

    source_id: UUID
    items: list[SourceGovernanceRevisionResponse]
    total_count: int
    limit: int
    offset: int


class SourceOperationalStateResponse(SourceGovernanceResponseModel):
    """Latest technical observation, explicitly separate from governance approval."""

    status: OperationalStatus
    version: int
    observed_at: datetime
    observed_by: str
    change_reason: str


class SourceGovernanceListItemResponse(SourceGovernanceRevisionResponse):
    """Current governance decision with an optional independent health observation."""

    operational_state: SourceOperationalStateResponse | None = None


class SourceGovernanceListResponse(SourceGovernanceResponseModel):
    """Paginated current source registry; historical revisions are not included."""

    items: list[SourceGovernanceListItemResponse]
    total_count: int
    limit: int
    offset: int


__all__ = [
    "ApprovedUseResponse",
    "SourceGovernanceListItemResponse",
    "SourceGovernanceListResponse",
    "SourceGovernanceHistoryResponse",
    "SourceGovernanceRevisionResponse",
    "SourceOperationalStateResponse",
]
