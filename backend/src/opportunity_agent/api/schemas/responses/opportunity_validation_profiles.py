"""Response schemas for the owner-only validation-profile registry."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)


class OpportunityValidationProfileResponseModel(BaseModel):
    """Serialize only the immutable profile definition and audit lifecycle evidence."""

    model_config = ConfigDict(extra="forbid")


class OpportunityValidationProfileRevisionResponse(OpportunityValidationProfileResponseModel):
    """One exact profile revision, including rule definition and decision metadata."""

    profile_id: UUID
    revision: int
    category: str
    profile_version: str
    context_key: str
    status: OpportunityValidationProfileStatus
    required_fields: list[str]
    critical_fields: list[str]
    recorded_at: datetime
    decided_by: str
    change_reason: str
    reviewed_at: datetime | None


class OpportunityValidationProfileHistoryResponse(OpportunityValidationProfileResponseModel):
    """Immutable, newest-first revisions for one profile identity."""

    profile_id: UUID
    items: list[OpportunityValidationProfileRevisionResponse]
    total_count: int
    limit: int
    offset: int


class OpportunityValidationProfileListResponse(OpportunityValidationProfileResponseModel):
    """Paginated current registry entries, not their full revision history."""

    items: list[OpportunityValidationProfileRevisionResponse]
    total_count: int
    limit: int
    offset: int


__all__ = [
    "OpportunityValidationProfileHistoryResponse",
    "OpportunityValidationProfileListResponse",
    "OpportunityValidationProfileRevisionResponse",
]
