"""PostgreSQL repository for versioned field assessments, assertions, and evidence."""

from datetime import date, datetime
from decimal import Decimal
from typing import cast
from uuid import UUID

from sqlalchemy import and_, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.domain.assertions import (
    AssertionStatus,
    Evidence,
    EvidenceLocator,
    EvidenceLocatorKind,
    ExtractedAssertion,
    FieldAssertionAssessment,
    SourceFieldAssessment,
)
from opportunity_agent.domain.assertions.entities.extracted_assertion import AssertionValue
from opportunity_agent.domain.matching.entities.match_resolution_evidence_change import (
    MatchResolutionEvidenceChange,
)
from opportunity_agent.domain.shared.errors import DomainError
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.persistence.errors import PersistenceMappingError
from opportunity_agent.persistence.models.assertions import (
    ExtractedAssertionEvidenceModel,
    ExtractedAssertionModel,
    SourceEvidenceModel,
    SourceFieldAssessmentModel,
)
from opportunity_agent.persistence.models.matching import MatchResolutionEvidenceChangeModel


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _value_to_json(value: AssertionValue) -> tuple[str, object]:
    """Preserve the Python value type alongside its JSONB-compatible payload."""
    if type(value) is str:
        return "str", value
    if type(value) is bool:
        return "bool", value
    if type(value) is int:
        return "int", value
    if type(value) is Decimal:
        return "decimal", str(value)
    if type(value) is datetime:
        return "datetime", value.isoformat()
    if type(value) is date:
        return "date", value.isoformat()
    if type(value) is tuple:
        return "tuple_str", list(value)
    raise PersistenceMappingError("Assertion value uses an unsupported persisted type.")


def _value_from_json(value_type: str, payload: object) -> AssertionValue:
    """Decode only the declared value type; never coerce ambiguous JSON values."""
    if value_type == "str" and type(payload) is str:
        return payload
    if value_type == "bool" and type(payload) is bool:
        return payload
    if value_type == "int" and type(payload) is int:
        return payload
    if value_type == "decimal" and type(payload) is str:
        return Decimal(payload)
    if value_type == "date" and type(payload) is str:
        return date.fromisoformat(payload)
    if value_type == "datetime" and type(payload) is str:
        return datetime.fromisoformat(payload)
    if (
        value_type == "tuple_str"
        and type(payload) is list
        and all(type(item) is str for item in cast(list[object], payload))
    ):
        return tuple(cast(list[str], payload))
    raise PersistenceMappingError("Stored assertion value does not match its declared type.")


def _assertion_to_model(
    assertion: ExtractedAssertion,
    *,
    analyzer_version: str,
    prompt_version: str,
    schema_version: str,
) -> ExtractedAssertionModel:
    value_type, value_json = _value_to_json(assertion.value)
    return ExtractedAssertionModel(
        assertion_id=_uuid(assertion.assertion_id),
        source_item_id=_uuid(assertion.source_item_id),
        source_item_version=assertion.source_item_version,
        analyzer_version=analyzer_version,
        prompt_version=prompt_version,
        schema_version=schema_version,
        field_path=assertion.field_path,
        value_type=value_type,
        value_json=value_json,
        status=assertion.status.value,
        confidence=assertion.confidence,
        inference_rule=assertion.inference_rule,
        extracted_at=assertion.extracted_at,
    )


def _evidence_to_model(evidence: Evidence) -> SourceEvidenceModel:
    return SourceEvidenceModel(
        evidence_id=_uuid(evidence.evidence_id),
        source_item_id=_uuid(evidence.source_item_id),
        source_item_version=evidence.source_item_version,
        locator_kind=evidence.locator.kind.value,
        locator=evidence.locator.locator,
        quote=evidence.locator.quote,
        observed_value=evidence.observed_value,
        captured_at=evidence.captured_at,
    )


def _evidence_from_model(model: SourceEvidenceModel) -> Evidence:
    try:
        return Evidence(
            evidence_id=EntityId(model.evidence_id),
            source_item_id=EntityId(model.source_item_id),
            source_item_version=model.source_item_version,
            locator=EvidenceLocator(
                kind=EvidenceLocatorKind(model.locator_kind),
                locator=model.locator,
                quote=model.quote,
            ),
            observed_value=model.observed_value,
            captured_at=model.captured_at,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError("Stored source evidence cannot be reconstructed.") from error


def _evidence_change_to_model(
    event: MatchResolutionEvidenceChange,
) -> MatchResolutionEvidenceChangeModel:
    """Map a domain evidence-change event into its transactional outbox row."""
    return MatchResolutionEvidenceChangeModel(
        event_id=_uuid(event.event_id),
        source_item_id=_uuid(event.source_item_id),
        source_item_version=event.source_item_version,
        analyzer_version=event.analyzer_version,
        prompt_version=event.prompt_version,
        schema_version=event.schema_version,
        occurred_at=event.occurred_at,
        processed_at=event.processed_at,
    )


def _assessment_signature(assessment: FieldAssertionAssessment) -> tuple[object, ...]:
    """Compare extraction meaning without depending on freshly generated UUIDs."""
    return (
        assessment.field_path,
        assessment.status.value,
        assessment.reason,
        tuple(
            (
                assertion.value,
                assertion.status.value,
                assertion.confidence,
                assertion.analyzer_version,
                assertion.prompt_version,
                assertion.schema_version,
                assertion.inference_rule,
                tuple(
                    (
                        evidence.locator.kind.value,
                        evidence.locator.locator,
                        evidence.locator.quote,
                        evidence.observed_value,
                    )
                    for evidence in assertion.evidence
                ),
            )
            for assertion in assessment.assertions
        ),
    )


def _assertion_from_model(
    model: ExtractedAssertionModel,
    evidence: tuple[Evidence, ...],
) -> ExtractedAssertion:
    try:
        return ExtractedAssertion(
            assertion_id=EntityId(model.assertion_id),
            source_item_id=EntityId(model.source_item_id),
            source_item_version=model.source_item_version,
            field_path=model.field_path,
            value=_value_from_json(model.value_type, model.value_json),
            status=AssertionStatus(model.status),
            evidence=evidence,
            confidence=Decimal(model.confidence),
            analyzer_version=model.analyzer_version,
            prompt_version=model.prompt_version,
            schema_version=model.schema_version,
            extracted_at=model.extracted_at,
            inference_rule=model.inference_rule,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored extracted assertion cannot be reconstructed."
        ) from error


class SqlAlchemySourceAssertionRepository:
    """Persist complete extraction batches idempotently and retain every source locator."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _batch_predicate(
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
    ):
        return (
            SourceFieldAssessmentModel.source_item_id == _uuid(source_item_id),
            SourceFieldAssessmentModel.source_item_version == source_item_version,
            SourceFieldAssessmentModel.analyzer_version == analyzer_version,
            SourceFieldAssessmentModel.prompt_version == prompt_version,
            SourceFieldAssessmentModel.schema_version == schema_version,
        )

    async def add_assessments(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
        assessed_at: datetime,
        assessments: tuple[FieldAssertionAssessment, ...],
    ) -> bool:
        """Write one complete batch once; concurrent retries serialize on source version."""
        if type(source_item_version) is not int or source_item_version < 1:
            raise PersistenceMappingError("Assertion batch source version must be positive.")
        if assessed_at.tzinfo is None or assessed_at.utcoffset() is None:
            raise PersistenceMappingError("Assertion batch timestamp must be timezone-aware.")
        versions = (analyzer_version, prompt_version, schema_version)
        if any(not value.strip() for value in versions):
            raise PersistenceMappingError("Assertion batch versions must not be blank.")
        if not assessments:
            raise PersistenceMappingError("Assertion batch must contain field assessments.")
        if any(type(item) is not FieldAssertionAssessment for item in assessments):
            raise PersistenceMappingError("Assertion batch contains an invalid field assessment.")
        if len({item.field_path for item in assessments}) != len(assessments):
            raise PersistenceMappingError("Assertion batch repeats a field path.")

        lock_key = (
            f"source-assertion-batch:{_uuid(source_item_id).hex}:{source_item_version}:"
            f"{analyzer_version}:{prompt_version}:{schema_version}"
        )
        await self._session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
            {"lock_key": lock_key},
        )
        predicate = self._batch_predicate(
            source_item_id=source_item_id,
            source_item_version=source_item_version,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
        )
        existing_result = await self._session.execute(
            select(SourceFieldAssessmentModel).where(*predicate)
        )
        existing = tuple(existing_result.scalars().all())
        requested_paths = {item.field_path for item in assessments}
        if existing:
            existing_paths = {item.field_path for item in existing}
            if existing_paths != requested_paths:
                raise PersistenceMappingError(
                    "An extraction batch exists but does not contain the complete field set."
                )
            stored_assessments = await self.list_assessments(
                source_item_id=source_item_id,
                source_item_version=source_item_version,
                analyzer_version=analyzer_version,
                prompt_version=prompt_version,
                schema_version=schema_version,
            )
            requested_signature = tuple(
                _assessment_signature(item)
                for item in sorted(assessments, key=lambda value: value.field_path)
            )
            stored_signature = tuple(_assessment_signature(item) for item in stored_assessments)
            if requested_signature != stored_signature:
                raise PersistenceMappingError(
                    "One extractor version produced different results for the same source version; "
                    "increment analyzer_version or schema_version."
                )
            return False

        assessment_models: list[SourceFieldAssessmentModel] = []
        assertion_models: list[ExtractedAssertionModel] = []
        evidence_by_id: dict[UUID, Evidence] = {}
        evidence_models: dict[UUID, SourceEvidenceModel] = {}
        evidence_links: list[ExtractedAssertionEvidenceModel] = []

        for assessment in assessments:
            assessment_models.append(
                SourceFieldAssessmentModel(
                    source_item_id=_uuid(source_item_id),
                    source_item_version=source_item_version,
                    analyzer_version=analyzer_version,
                    prompt_version=prompt_version,
                    schema_version=schema_version,
                    field_path=assessment.field_path,
                    status=assessment.status.value,
                    reason=assessment.reason,
                    assessed_at=assessed_at,
                )
            )
            for assertion in assessment.assertions:
                if (
                    assertion.source_item_id != source_item_id
                    or assertion.source_item_version != source_item_version
                    or assertion.field_path != assessment.field_path
                    or assertion.analyzer_version != analyzer_version
                    or assertion.prompt_version != prompt_version
                    or assertion.schema_version != schema_version
                ):
                    raise PersistenceMappingError(
                        "Assertion metadata must match its extraction batch and field."
                    )
                assertion_models.append(
                    _assertion_to_model(
                        assertion,
                        analyzer_version=analyzer_version,
                        prompt_version=prompt_version,
                        schema_version=schema_version,
                    )
                )
                for evidence in assertion.evidence:
                    evidence_id = _uuid(evidence.evidence_id)
                    previous = evidence_by_id.get(evidence_id)
                    if previous is not None and previous != evidence:
                        raise PersistenceMappingError(
                            "One evidence identifier cannot describe two observations."
                        )
                    if previous is None:
                        evidence_by_id[evidence_id] = evidence
                        evidence_models[evidence_id] = _evidence_to_model(evidence)
                    evidence_links.append(
                        ExtractedAssertionEvidenceModel(
                            assertion_id=_uuid(assertion.assertion_id),
                            evidence_id=evidence_id,
                            source_item_id=_uuid(source_item_id),
                            source_item_version=source_item_version,
                        )
                    )

        self._session.add_all(assessment_models)
        await self._session.flush()
        self._session.add_all(assertion_models)
        self._session.add_all(list(evidence_models.values()))
        await self._session.flush()
        self._session.add_all(evidence_links)
        await self._session.flush()
        # The outbox row shares this transaction: a crash cannot persist a new
        # assertion batch while losing its evidence-change notification.
        evidence_change = MatchResolutionEvidenceChange.create(
            source_item_id=source_item_id,
            source_item_version=source_item_version,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
            occurred_at=assessed_at,
        )
        self._session.add(_evidence_change_to_model(evidence_change))
        await self._session.flush()
        return True

    async def list_assessments(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
    ) -> tuple[FieldAssertionAssessment, ...]:
        """Rebuild the complete assessment batch and its assertions/evidence."""
        predicate = self._batch_predicate(
            source_item_id=source_item_id,
            source_item_version=source_item_version,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
        )
        assessment_result = await self._session.execute(
            select(SourceFieldAssessmentModel)
            .where(*predicate)
            .order_by(SourceFieldAssessmentModel.field_path)
        )
        assessment_models = tuple(assessment_result.scalars().all())
        if not assessment_models:
            return ()

        assertion_result = await self._session.execute(
            select(ExtractedAssertionModel)
            .where(
                ExtractedAssertionModel.source_item_id == _uuid(source_item_id),
                ExtractedAssertionModel.source_item_version == source_item_version,
                ExtractedAssertionModel.analyzer_version == analyzer_version,
                ExtractedAssertionModel.prompt_version == prompt_version,
                ExtractedAssertionModel.schema_version == schema_version,
            )
            .order_by(ExtractedAssertionModel.field_path, ExtractedAssertionModel.assertion_id)
        )
        assertion_models = tuple(assertion_result.scalars().all())
        assertion_ids = [model.assertion_id for model in assertion_models]
        evidence_by_assertion: dict[UUID, list[Evidence]] = {
            assertion_id: [] for assertion_id in assertion_ids
        }
        if assertion_ids:
            evidence_result = await self._session.execute(
                select(ExtractedAssertionEvidenceModel, SourceEvidenceModel)
                .join(
                    SourceEvidenceModel,
                    ExtractedAssertionEvidenceModel.evidence_id == SourceEvidenceModel.evidence_id,
                )
                .where(ExtractedAssertionEvidenceModel.assertion_id.in_(assertion_ids))
            )
            for link_model, evidence_model in evidence_result.all():
                evidence_by_assertion[link_model.assertion_id].append(
                    _evidence_from_model(evidence_model)
                )

        assertions_by_field: dict[str, list[ExtractedAssertion]] = {}
        for model in assertion_models:
            assertion = _assertion_from_model(
                model,
                tuple(evidence_by_assertion[model.assertion_id]),
            )
            assertions_by_field.setdefault(model.field_path, []).append(assertion)

        try:
            return tuple(
                FieldAssertionAssessment(
                    field_path=model.field_path,
                    status=AssertionStatus(model.status),
                    assertions=tuple(assertions_by_field.get(model.field_path, ())),
                    reason=model.reason,
                )
                for model in assessment_models
            )
        except (DomainError, TypeError, ValueError) as error:
            raise PersistenceMappingError(
                "Stored source field assessments cannot be reconstructed."
            ) from error

    async def list_source_field_assessments(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
    ) -> tuple[SourceFieldAssessment, ...]:
        """Return source-field outcomes with their persisted extraction timestamps."""
        predicate = self._batch_predicate(
            source_item_id=source_item_id,
            source_item_version=source_item_version,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
        )
        metadata_result = await self._session.execute(
            select(SourceFieldAssessmentModel)
            .where(*predicate)
            .order_by(SourceFieldAssessmentModel.field_path)
        )
        metadata = tuple(metadata_result.scalars().all())
        if not metadata:
            return ()
        assessments = await self.list_assessments(
            source_item_id=source_item_id,
            source_item_version=source_item_version,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
        )
        by_path = {item.field_path: item for item in assessments}
        if set(by_path) != {item.field_path for item in metadata}:
            raise PersistenceMappingError(
                "Stored extraction batch metadata does not match its field outcomes."
            )
        try:
            return tuple(
                SourceFieldAssessment(
                    source_item_id=source_item_id,
                    source_item_version=source_item_version,
                    analyzer_version=analyzer_version,
                    prompt_version=prompt_version,
                    schema_version=schema_version,
                    assessed_at=model.assessed_at,
                    assessment=by_path[model.field_path],
                )
                for model in metadata
            )
        except (DomainError, TypeError, ValueError) as error:
            raise PersistenceMappingError(
                "Stored source-field assessment batch cannot be reconstructed."
            ) from error

    async def list_field_assessments_by_assertion_ids(
        self,
        assertion_ids: tuple[EntityId, ...],
    ) -> tuple[SourceFieldAssessment, ...]:
        """Read complete field outcomes for each exact extraction batch referenced."""
        identifiers = tuple(dict.fromkeys(_uuid(item) for item in assertion_ids))
        if not identifiers:
            return ()

        referenced_result = await self._session.execute(
            select(ExtractedAssertionModel)
            .where(ExtractedAssertionModel.assertion_id.in_(identifiers))
            .order_by(ExtractedAssertionModel.assertion_id)
        )
        referenced_models = tuple(referenced_result.scalars().all())
        referenced_by_id = {model.assertion_id: model for model in referenced_models}
        missing = set(identifiers).difference(referenced_by_id)
        if missing:
            raise PersistenceMappingError(
                "A field assessment references an extracted assertion missing from storage."
            )

        batch_keys = tuple(
            dict.fromkeys(
                (
                    model.source_item_id,
                    model.source_item_version,
                    model.analyzer_version,
                    model.prompt_version,
                    model.schema_version,
                )
                for model in (referenced_by_id[identifier] for identifier in identifiers)
            )
        )

        assessment_predicates = [
            and_(
                SourceFieldAssessmentModel.source_item_id == source_item_id,
                SourceFieldAssessmentModel.source_item_version == source_item_version,
                SourceFieldAssessmentModel.analyzer_version == analyzer_version,
                SourceFieldAssessmentModel.prompt_version == prompt_version,
                SourceFieldAssessmentModel.schema_version == schema_version,
            )
            for (
                source_item_id,
                source_item_version,
                analyzer_version,
                prompt_version,
                schema_version,
            ) in batch_keys
        ]
        assertion_predicates = [
            and_(
                ExtractedAssertionModel.source_item_id == source_item_id,
                ExtractedAssertionModel.source_item_version == source_item_version,
                ExtractedAssertionModel.analyzer_version == analyzer_version,
                ExtractedAssertionModel.prompt_version == prompt_version,
                ExtractedAssertionModel.schema_version == schema_version,
            )
            for (
                source_item_id,
                source_item_version,
                analyzer_version,
                prompt_version,
                schema_version,
            ) in batch_keys
        ]

        assessment_result = await self._session.execute(
            select(SourceFieldAssessmentModel)
            .where(or_(*assessment_predicates))
            .order_by(
                SourceFieldAssessmentModel.source_item_id,
                SourceFieldAssessmentModel.source_item_version,
                SourceFieldAssessmentModel.analyzer_version,
                SourceFieldAssessmentModel.prompt_version,
                SourceFieldAssessmentModel.schema_version,
                SourceFieldAssessmentModel.field_path,
            )
        )
        assessment_models = tuple(assessment_result.scalars().all())

        assertion_result = await self._session.execute(
            select(ExtractedAssertionModel)
            .where(or_(*assertion_predicates))
            .order_by(
                ExtractedAssertionModel.source_item_id,
                ExtractedAssertionModel.source_item_version,
                ExtractedAssertionModel.analyzer_version,
                ExtractedAssertionModel.prompt_version,
                ExtractedAssertionModel.schema_version,
                ExtractedAssertionModel.field_path,
                ExtractedAssertionModel.assertion_id,
            )
        )
        assertion_models = tuple(assertion_result.scalars().all())
        assertion_ids_for_evidence = tuple(model.assertion_id for model in assertion_models)
        evidence_by_assertion: dict[UUID, list[Evidence]] = {
            identifier: [] for identifier in assertion_ids_for_evidence
        }
        if assertion_ids_for_evidence:
            evidence_result = await self._session.execute(
                select(ExtractedAssertionEvidenceModel, SourceEvidenceModel)
                .join(
                    SourceEvidenceModel,
                    ExtractedAssertionEvidenceModel.evidence_id == SourceEvidenceModel.evidence_id,
                )
                .where(ExtractedAssertionEvidenceModel.assertion_id.in_(assertion_ids_for_evidence))
                .order_by(
                    ExtractedAssertionEvidenceModel.assertion_id,
                    SourceEvidenceModel.captured_at,
                    SourceEvidenceModel.evidence_id,
                )
            )
            for link_model, evidence_model in evidence_result.all():
                evidence_by_assertion[link_model.assertion_id].append(
                    _evidence_from_model(evidence_model)
                )

        assertions_by_batch_and_field: dict[
            tuple[UUID, int, str, str, str], dict[str, list[ExtractedAssertion]]
        ] = {}
        for model in assertion_models:
            batch_key = (
                model.source_item_id,
                model.source_item_version,
                model.analyzer_version,
                model.prompt_version,
                model.schema_version,
            )
            assertion = _assertion_from_model(
                model, tuple(evidence_by_assertion[model.assertion_id])
            )
            assertions_by_batch_and_field.setdefault(batch_key, {}).setdefault(
                model.field_path, []
            ).append(assertion)

        assessments_by_batch: dict[tuple[UUID, int, str, str, str], list[SourceFieldAssessment]] = {
            key: [] for key in batch_keys
        }
        try:
            for model in assessment_models:
                batch_key = (
                    model.source_item_id,
                    model.source_item_version,
                    model.analyzer_version,
                    model.prompt_version,
                    model.schema_version,
                )
                field_assessment = FieldAssertionAssessment(
                    field_path=model.field_path,
                    status=AssertionStatus(model.status),
                    assertions=tuple(
                        assertions_by_batch_and_field.get(batch_key, {}).get(model.field_path, ())
                    ),
                    reason=model.reason,
                )
                assessments_by_batch[batch_key].append(
                    SourceFieldAssessment(
                        source_item_id=EntityId(model.source_item_id),
                        source_item_version=model.source_item_version,
                        analyzer_version=model.analyzer_version,
                        prompt_version=model.prompt_version,
                        schema_version=model.schema_version,
                        assessed_at=model.assessed_at,
                        assessment=field_assessment,
                    )
                )
            return tuple(
                assessment
                for batch_key in batch_keys
                for assessment in assessments_by_batch[batch_key]
            )
        except (DomainError, TypeError, ValueError) as error:
            raise PersistenceMappingError(
                "Stored versioned source field assessments cannot be reconstructed."
            ) from error

    async def list_assertions_by_ids(
        self,
        assertion_ids: tuple[EntityId, ...],
    ) -> tuple[ExtractedAssertion, ...]:
        """Read exact immutable assertions and their evidence by stable identifiers."""
        identifiers = tuple(dict.fromkeys(_uuid(item) for item in assertion_ids))
        if not identifiers:
            return ()
        assertion_result = await self._session.execute(
            select(ExtractedAssertionModel)
            .where(ExtractedAssertionModel.assertion_id.in_(identifiers))
            .order_by(ExtractedAssertionModel.assertion_id)
        )
        assertion_models = tuple(assertion_result.scalars().all())
        evidence_by_assertion: dict[UUID, list[Evidence]] = {
            model.assertion_id: [] for model in assertion_models
        }
        if assertion_models:
            evidence_result = await self._session.execute(
                select(ExtractedAssertionEvidenceModel, SourceEvidenceModel)
                .join(
                    SourceEvidenceModel,
                    ExtractedAssertionEvidenceModel.evidence_id == SourceEvidenceModel.evidence_id,
                )
                .where(
                    ExtractedAssertionEvidenceModel.assertion_id.in_(
                        tuple(model.assertion_id for model in assertion_models)
                    )
                )
                .order_by(
                    ExtractedAssertionEvidenceModel.assertion_id,
                    SourceEvidenceModel.captured_at,
                    SourceEvidenceModel.evidence_id,
                )
            )
            for link_model, evidence_model in evidence_result.all():
                evidence_by_assertion[link_model.assertion_id].append(
                    _evidence_from_model(evidence_model)
                )
        mapped = {
            model.assertion_id: _assertion_from_model(
                model,
                tuple(evidence_by_assertion[model.assertion_id]),
            )
            for model in assertion_models
        }
        missing = set(identifiers).difference(mapped)
        if missing:
            raise PersistenceMappingError(
                "A referenced extracted assertion is missing from persistent storage."
            )
        return tuple(mapped[identifier] for identifier in identifiers)


__all__ = ["SqlAlchemySourceAssertionRepository"]
