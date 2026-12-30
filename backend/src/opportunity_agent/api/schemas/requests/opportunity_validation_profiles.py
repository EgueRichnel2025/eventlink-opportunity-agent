"""Validated HTTP request bodies for owner-governed validation profiles."""

from typing import Annotated

from pydantic import Field, model_validator

from opportunity_agent.api.schemas.requests.source_governance import (
    NonEmptyText,
    StrictRequestModel,
)


class CreateOpportunityValidationProfileRequest(StrictRequestModel):
    """Propose a complete immutable rule-set definition without activating it."""

    category: Annotated[str, Field(min_length=1, max_length=80)]
    profile_version: Annotated[str, Field(min_length=1, max_length=120)]
    context_key: Annotated[str, Field(min_length=1, max_length=80)]
    required_fields: Annotated[
        list[Annotated[str, Field(min_length=3, max_length=160)]],
        Field(min_length=1, max_length=100),
    ]
    critical_fields: Annotated[
        list[Annotated[str, Field(min_length=3, max_length=160)]],
        Field(max_length=100),
    ] = Field(default_factory=list)
    change_reason: NonEmptyText

    @model_validator(mode="after")
    def validate_field_sets(self) -> CreateOpportunityValidationProfileRequest:
        """Reject duplicate paths and critical paths not present in required paths."""
        if len(set(self.required_fields)) != len(self.required_fields):
            raise ValueError("required_fields cannot contain duplicate paths.")
        if len(set(self.critical_fields)) != len(self.critical_fields):
            raise ValueError("critical_fields cannot contain duplicate paths.")
        if not set(self.critical_fields).issubset(self.required_fields):
            raise ValueError("critical_fields must be a subset of required_fields.")
        return self


class OpportunityValidationProfileChangeRequest(StrictRequestModel):
    """Explicit audit reason for a profile lifecycle transition."""

    change_reason: NonEmptyText


__all__ = [
    "CreateOpportunityValidationProfileRequest",
    "OpportunityValidationProfileChangeRequest",
]
