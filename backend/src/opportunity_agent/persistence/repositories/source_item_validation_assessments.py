"""SQLAlchemy repository for append-only, pre-canonical Source Item validation decisions."""

from dataclasses import replace
from typing import cast
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.shared.errors import DomainError
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_assessment import (
    OpportunityFieldEvidenceAssessment,
)
from opportunity_agent.domain.validation.entities.source_item_validation_assessment import (
    SourceItemValidationAssessment,
)
from opportunity_agent.domain.validation.value_objects.source_item_validation_status import (
    SourceItemValidationStatus,
)
from opportunity_agent.persistence.errors import (
    PersistenceMappingError,
    SourceItemValidationIdempotencyConflict,
)
from opportunity_agent.persistence.models.source_item_validation import (
    SourceItemValidationAssessmentModel,
)


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _field_to_json(field: OpportunityFieldEvidenceAssessment) -> dict[str, object]:
    """Serialize exact assertion/evidence references without copying source content."""
    return {
        "field_path": field.field_path,
        "status": field.status.value,
        "required": field.required,
        "critical": field.critical,
        "source_item_ids": [str(identifier) for identifier in field.source_item_ids],
        "assertion_ids": [str(identifier) for identifier in field.assertion_ids],
        "evidence_ids": [str(identifier) for identifier in field.evidence_ids],
        "has_authoritative_explicit_evidence": field.has_authoritative_explicit_evidence,
        "reason": field.reason,
    }


def _json_string_array(value: object, *, name: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise PersistenceMappingError(f"Stored source-item validation {name} must be an array.")
    items = cast(list[object], value)
    if any(type(item) is not str for item in items):
        raise PersistenceMappingError(
            f"Stored source-item validation {name} must contain strings only."
        )
    return tuple(cast(str, item) for item in items)


def _json_id_array(value: object, *, name: str) -> tuple[EntityId, ...]:
    try:
        return tuple(EntityId(UUID(item)) for item in _json_string_array(value, name=name))
    except ValueError as error:
        raise PersistenceMappingError(
            f"Stored source-item validation {name} contains an invalid identifier."
        ) from error


def _field_from_json(value: object) -> OpportunityFieldEvidenceAssessment:
    if not isinstance(value, dict):
        raise PersistenceMappingError("Stored source-item validation field must be an object.")
    payload = cast(dict[str, object], value)
    expected = {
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
    if set(payload) != expected:
        raise PersistenceMappingError("Stored source-item validation field has an invalid shape.")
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
        raise PersistenceMappingError("Stored source-item validation field has invalid values.")
    try:
        return OpportunityFieldEvidenceAssessment(
            field_path=field_path,
            status=AssertionStatus(status),
            required=required,
            critical=critical,
            source_item_ids=_json_id_array(payload["source_item_ids"], name="source_item_ids"),
            assertion_ids=_json_id_array(payload["assertion_ids"], name="assertion_ids"),
            evidence_ids=_json_id_array(payload["evidence_ids"], name="evidence_ids"),
            has_authoritative_explicit_evidence=authoritative,
            reason=reason,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored source-item validation field cannot be reconstructed."
        ) from error


def _assessment_to_model(
    assessment: SourceItemValidationAssessment,
) -> SourceItemValidationAssessmentModel:
    """Serialize one immutable pre-canonical assessment."""
    return SourceItemValidationAssessmentModel(
        assessment_id=_uuid(assessment.assessment_id),
        evaluation_key=assessment.evaluation_key,
        source_item_id=_uuid(assessment.source_item_id),
        source_id=_uuid(assessment.source_id),
        source_item_version=assessment.source_item_version,
        candidate_category=assessment.candidate_category,
        context_key=assessment.context_key,
        status=assessment.status.value,
        policy_version=assessment.policy_version,
        analyzer_version=assessment.analyzer_version,
        prompt_version=assessment.prompt_version,
        schema_version=assessment.schema_version,
        source_authorization_version=assessment.source_authorization_version,
        validation_profile_id=(
            _uuid(assessment.validation_profile_id)
            if assessment.validation_profile_id is not None
            else None
        ),
        validation_profile_revision=assessment.validation_profile_revision,
        validation_profile_version=assessment.validation_profile_version,
        evaluated_at=assessment.evaluated_at,
        fields_json=[_field_to_json(field) for field in assessment.fields],
        reasons_json=list(assessment.reasons),
    )


def _assessment_from_model(
    model: SourceItemValidationAssessmentModel,
) -> SourceItemValidationAssessment:
    """Rebuild and validate an immutable source-item assessment from JSONB."""
    fields_json: object = cast(object, model.fields_json)
    reasons_json: object = cast(object, model.reasons_json)
    if not isinstance(fields_json, list):
        raise PersistenceMappingError("Stored source-item validation fields must be an array.")
    try:
        return SourceItemValidationAssessment(
            assessment_id=EntityId(model.assessment_id),
            source_item_id=EntityId(model.source_item_id),
            source_id=EntityId(model.source_id),
            source_item_version=model.source_item_version,
            candidate_category=model.candidate_category,
            context_key=model.context_key,
            status=SourceItemValidationStatus(model.status),
            policy_version=model.policy_version,
            analyzer_version=model.analyzer_version,
            prompt_version=model.prompt_version,
            schema_version=model.schema_version,
            source_authorization_version=model.source_authorization_version,
            validation_profile_id=(
                EntityId(model.validation_profile_id)
                if model.validation_profile_id is not None
                else None
            ),
            validation_profile_revision=model.validation_profile_revision,
            validation_profile_version=model.validation_profile_version,
            evaluated_at=model.evaluated_at,
            evaluation_key=model.evaluation_key,
            fields=tuple(_field_from_json(item) for item in cast(list[object], fields_json)),
            reasons=_json_string_array(reasons_json, name="reasons"),
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored source-item validation assessment cannot be reconstructed."
        ) from error


def _same_evaluation_result(
    stored: SourceItemValidationAssessment,
    requested: SourceItemValidationAssessment,
) -> bool:
    """Ignore fresh record ID and retry wall-clock time, but compare all decision data."""
    normalized = replace(
        requested,
        assessment_id=stored.assessment_id,
        evaluated_at=stored.evaluated_at,
    )
    return stored == normalized


class SqlAlchemySourceItemValidationAssessmentRepository:
    """Append-only repository with deterministic-key serialization for safe retries."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_evaluation_key(
        self,
        evaluation_key: str,
    ) -> SourceItemValidationAssessment | None:
        result = await self._session.execute(
            select(SourceItemValidationAssessmentModel).where(
                SourceItemValidationAssessmentModel.evaluation_key == evaluation_key
            )
        )
        model = result.scalar_one_or_none()
        return _assessment_from_model(model) if model is not None else None

    async def add_or_get(
        self,
        assessment: SourceItemValidationAssessment,
    ) -> tuple[SourceItemValidationAssessment, bool]:
        """Serialize retries on the deterministic key and append at most one result."""
        lock_key = f"source-item-validation:{assessment.evaluation_key}"
        await self._session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
            {"lock_key": lock_key},
        )
        existing = await self.get_by_evaluation_key(assessment.evaluation_key)
        if existing is not None:
            if not _same_evaluation_result(existing, assessment):
                raise SourceItemValidationIdempotencyConflict()
            return existing, False

        self._session.add(_assessment_to_model(assessment))
        await self._session.flush()
        return assessment, True

    async def list_for_source_item(
        self,
        source_item_id: EntityId,
        source_item_version: int,
        *,
        limit: int,
        offset: int,
    ) -> tuple[tuple[SourceItemValidationAssessment, ...], int]:
        if type(source_item_version) is not int or source_item_version < 1:
            raise ValueError("Source-item validation version must be positive.")
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Source-item validation page size must be between 1 and 100.")
        if type(offset) is not int or not 0 <= offset <= 10_000:
            raise ValueError("Source-item validation offset must be between 0 and 10000.")
        predicate = (
            SourceItemValidationAssessmentModel.source_item_id == _uuid(source_item_id),
            SourceItemValidationAssessmentModel.source_item_version == source_item_version,
        )
        count_result = await self._session.execute(
            select(func.count()).select_from(SourceItemValidationAssessmentModel).where(*predicate)
        )
        total = int(count_result.scalar_one())
        result = await self._session.execute(
            select(SourceItemValidationAssessmentModel)
            .where(*predicate)
            .order_by(
                SourceItemValidationAssessmentModel.evaluated_at.desc(),
                SourceItemValidationAssessmentModel.assessment_id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        return tuple(_assessment_from_model(row) for row in result.scalars().all()), total


__all__ = [
    "SqlAlchemySourceItemValidationAssessmentRepository",
    "_assessment_from_model",
    "_assessment_to_model",
]
