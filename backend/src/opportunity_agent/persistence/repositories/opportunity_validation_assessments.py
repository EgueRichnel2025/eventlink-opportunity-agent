"""SQLAlchemy repository for append-only opportunity evidence assessments."""

from typing import cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.shared.errors import DomainError, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_assessment import (
    OpportunityFieldEvidenceAssessment,
    OpportunityValidationAssessment,
)
from opportunity_agent.domain.validation.value_objects.validation_status import (
    OpportunityValidationStatus,
)
from opportunity_agent.persistence.errors import PersistenceMappingError
from opportunity_agent.persistence.models.opportunity_validation import (
    OpportunityValidationAssessmentModel,
)


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _assessment_to_model(
    assessment: OpportunityValidationAssessment,
) -> OpportunityValidationAssessmentModel:
    """Serialize the complete immutable assessment, including exact proof references."""
    fields: list[dict[str, object]] = []
    for item in assessment.fields:
        fields.append(
            {
                "field_path": item.field_path,
                "status": item.status.value,
                "required": item.required,
                "critical": item.critical,
                "source_item_ids": [str(identifier) for identifier in item.source_item_ids],
                "assertion_ids": [str(identifier) for identifier in item.assertion_ids],
                "evidence_ids": [str(identifier) for identifier in item.evidence_ids],
                "has_authoritative_explicit_evidence": (item.has_authoritative_explicit_evidence),
                "reason": item.reason,
            }
        )
    return OpportunityValidationAssessmentModel(
        assessment_id=_uuid(assessment.assessment_id),
        opportunity_id=_uuid(assessment.opportunity_id),
        opportunity_version=assessment.opportunity_version,
        status=assessment.status.value,
        rule_set_category=assessment.rule_set_category,
        rule_set_version=assessment.rule_set_version,
        policy_version=assessment.policy_version,
        validation_profile_id=(
            _uuid(assessment.validation_profile_id)
            if assessment.validation_profile_id is not None
            else None
        ),
        validation_profile_revision=assessment.validation_profile_revision,
        validation_profile_context_key=assessment.validation_profile_context_key,
        evaluated_at=assessment.evaluated_at,
        fields_json=fields,
        reasons_json=list(assessment.reasons),
    )


def _string_list(value: object, *, field: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise PersistenceMappingError(f"Stored validation {field} must be a string array.")
    items = cast(list[object], value)
    if any(type(item) is not str for item in items):
        raise PersistenceMappingError(f"Stored validation {field} must be a string array.")
    return tuple(cast(str, item) for item in items)


def _id_list(value: object, *, field: str) -> tuple[EntityId, ...]:
    return tuple(EntityId(UUID(identifier)) for identifier in _string_list(value, field=field))


def _field_from_json(value: object) -> OpportunityFieldEvidenceAssessment:
    if not isinstance(value, dict):
        raise PersistenceMappingError("Stored opportunity validation field must be an object.")
    payload = cast(dict[str, object], value)
    expected_keys = {
        "field_path",
        "status",
        "required",
        "critical",
        "source_item_ids",
        "assertion_ids",
        "evidence_ids",
        "has_authoritative_explicit_evidence",
        "reason",
    }
    if set(payload) != expected_keys:
        raise PersistenceMappingError("Stored opportunity validation field has an invalid shape.")
    field_path = payload["field_path"]
    status = payload["status"]
    required = payload["required"]
    critical = payload["critical"]
    authoritative = payload["has_authoritative_explicit_evidence"]
    reason = payload["reason"]
    if (
        not isinstance(field_path, str)
        or not isinstance(status, str)
        or type(required) is not bool
        or type(critical) is not bool
        or type(authoritative) is not bool
        or (reason is not None and not isinstance(reason, str))
    ):
        raise PersistenceMappingError("Stored opportunity validation field has invalid values.")
    try:
        return OpportunityFieldEvidenceAssessment(
            field_path=field_path,
            status=AssertionStatus(status),
            required=required,
            critical=critical,
            source_item_ids=_id_list(payload["source_item_ids"], field="source_item_ids"),
            assertion_ids=_id_list(payload["assertion_ids"], field="assertion_ids"),
            evidence_ids=_id_list(payload["evidence_ids"], field="evidence_ids"),
            has_authoritative_explicit_evidence=authoritative,
            reason=reason,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError("Stored opportunity validation field is invalid.") from error


def _assessment_from_model(
    model: OpportunityValidationAssessmentModel,
) -> OpportunityValidationAssessment:
    """Rebuild and revalidate an immutable assessment loaded from JSONB."""
    fields_json: object = cast(object, model.fields_json)
    reasons_json: object = cast(object, model.reasons_json)
    if not isinstance(fields_json, list):
        raise PersistenceMappingError("Stored opportunity validation fields must be an array.")
    if not isinstance(reasons_json, list):
        raise PersistenceMappingError(
            "Stored opportunity validation reasons must be a string array."
        )
    reason_items = cast(list[object], reasons_json)
    if any(type(item) is not str for item in reason_items):
        raise PersistenceMappingError(
            "Stored opportunity validation reasons must be a string array."
        )
    try:
        return OpportunityValidationAssessment(
            assessment_id=EntityId(model.assessment_id),
            opportunity_id=EntityId(model.opportunity_id),
            opportunity_version=model.opportunity_version,
            status=OpportunityValidationStatus(model.status),
            rule_set_category=model.rule_set_category,
            rule_set_version=model.rule_set_version,
            policy_version=model.policy_version,
            validation_profile_id=(
                EntityId(model.validation_profile_id)
                if model.validation_profile_id is not None
                else None
            ),
            validation_profile_revision=model.validation_profile_revision,
            validation_profile_context_key=model.validation_profile_context_key,
            evaluated_at=model.evaluated_at,
            fields=tuple(_field_from_json(item) for item in cast(list[object], fields_json)),
            reasons=tuple(cast(str, item) for item in reason_items),
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored opportunity validation assessment is invalid."
        ) from error


class SqlAlchemyOpportunityValidationAssessmentRepository:
    """Persist immutable assessment snapshots and retrieve their audit history."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, assessment: OpportunityValidationAssessment) -> None:
        """Append only a profile-bound assessment snapshot; legacy rows remain readable."""
        if (
            assessment.validation_profile_id is None
            or assessment.validation_profile_revision is None
            or assessment.validation_profile_context_key is None
        ):
            raise InvariantViolation(
                "VALIDATION_ASSESSMENT_PROFILE_REFERENCE_REQUIRED",
                "A new persisted assessment must reference an exact validation profile revision.",
            )
        self._session.add(_assessment_to_model(assessment))
        await self._session.flush()

    async def list_for_opportunity(
        self,
        opportunity_id: EntityId,
        *,
        opportunity_version: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[OpportunityValidationAssessment, ...]:
        """Return the newest assessment records without mutating their history."""
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ValueError("Validation assessment page limit must be between 1 and 200.")
        if type(offset) is not int or offset < 0:
            raise ValueError("Validation assessment page offset must be non-negative.")
        statement = select(OpportunityValidationAssessmentModel).where(
            OpportunityValidationAssessmentModel.opportunity_id == _uuid(opportunity_id)
        )
        if opportunity_version is not None:
            if type(opportunity_version) is not int or opportunity_version < 1:
                raise ValueError("Opportunity version must be a positive integer.")
            statement = statement.where(
                OpportunityValidationAssessmentModel.opportunity_version == opportunity_version
            )
        statement = (
            statement.order_by(
                OpportunityValidationAssessmentModel.evaluated_at.desc(),
                OpportunityValidationAssessmentModel.assessment_id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )
        result = await self._session.execute(statement)
        return tuple(_assessment_from_model(item) for item in result.scalars().all())


__all__ = [
    "SqlAlchemyOpportunityValidationAssessmentRepository",
    "_assessment_from_model",
    "_assessment_to_model",
]
