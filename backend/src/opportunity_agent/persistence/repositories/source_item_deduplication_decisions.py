"""SQLAlchemy repository for immutable pre-canonical Source Item deduplication decisions."""

from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from typing import cast
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.source_item_deduplication_candidate_evaluation import (  # noqa: E501
    SourceItemDeduplicationCandidateEvaluation,
)
from opportunity_agent.domain.matching.entities.source_item_deduplication_decision import (
    SourceItemDeduplicationDecision,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.source_item_deduplication_outcome import (
    SourceItemDeduplicationOutcome,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import DomainError
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.persistence.errors import (
    PersistenceMappingError,
    SourceItemDeduplicationIdempotencyConflict,
)
from opportunity_agent.persistence.models.source_item_deduplication import (
    SourceItemDeduplicationDecisionModel,
)


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _basis_to_json(basis: tuple[MatchBasis, ...]) -> list[dict[str, object]]:
    return [
        {
            "criterion": item.criterion.value,
            "assertion_ids": [str(identifier) for identifier in item.assertion_ids],
            "explanation": item.explanation,
        }
        for item in basis
    ]


def _basis_from_json(value: object) -> tuple[MatchBasis, ...]:
    if not isinstance(value, list):
        raise PersistenceMappingError("Stored deduplication basis must be an array.")
    result: list[MatchBasis] = []
    for item in cast(list[object], value):
        if not isinstance(item, dict):
            raise PersistenceMappingError("Stored deduplication basis item must be an object.")
        payload = cast(dict[str, object], item)
        if set(payload) != {"criterion", "assertion_ids", "explanation"}:
            raise PersistenceMappingError("Stored deduplication basis item has an invalid shape.")
        criterion_value = payload["criterion"]
        assertion_ids_value = payload["assertion_ids"]
        explanation_value = payload["explanation"]
        if (
            not isinstance(criterion_value, str)
            or not isinstance(assertion_ids_value, list)
            or not isinstance(explanation_value, str)
        ):
            raise PersistenceMappingError("Stored deduplication basis item has invalid values.")
        assertion_ids_items = cast(list[object], assertion_ids_value)
        if any(type(identifier) is not str for identifier in assertion_ids_items):
            raise PersistenceMappingError(
                "Stored deduplication basis item has invalid assertion IDs."
            )
        identifiers = tuple(cast(str, identifier) for identifier in assertion_ids_items)
        try:
            result.append(
                MatchBasis(
                    criterion=MatchCriterion(criterion_value),
                    assertion_ids=tuple(EntityId(UUID(identifier)) for identifier in identifiers),
                    explanation=explanation_value,
                )
            )
        except (DomainError, TypeError, ValueError) as error:
            raise PersistenceMappingError(
                "Stored deduplication basis cannot be reconstructed."
            ) from error
    return tuple(result)


def _candidate_to_json(
    evaluation: SourceItemDeduplicationCandidateEvaluation,
) -> dict[str, object]:
    candidate = evaluation.candidate
    return {
        "source_item_id": str(candidate.source_item_id),
        "source_item_version": candidate.source_item_version,
        "opportunity_id": str(candidate.opportunity_id),
        "opportunity_version": candidate.opportunity_version.value,
        "retrieval_methods": sorted(method.value for method in candidate.retrieval_methods),
        "retrieval_version": candidate.retrieval_version,
        "retrieved_at": candidate.retrieved_at.isoformat(),
        "retrieval_score": str(candidate.retrieval_score)
        if candidate.retrieval_score is not None
        else None,
        "outcome": evaluation.outcome.value if evaluation.outcome is not None else None,
        "basis": _basis_to_json(evaluation.basis),
        "rationale": evaluation.rationale,
    }


def _candidate_from_json(value: object) -> SourceItemDeduplicationCandidateEvaluation:
    if not isinstance(value, dict):
        raise PersistenceMappingError("Stored deduplication candidate must be an object.")
    payload = cast(dict[str, object], value)
    expected = {
        "source_item_id",
        "source_item_version",
        "opportunity_id",
        "opportunity_version",
        "retrieval_methods",
        "retrieval_version",
        "retrieved_at",
        "retrieval_score",
        "outcome",
        "basis",
        "rationale",
    }
    if set(payload) != expected:
        raise PersistenceMappingError("Stored deduplication candidate has an invalid shape.")
    source_item_id_value = payload["source_item_id"]
    source_item_version_value = payload["source_item_version"]
    opportunity_id_value = payload["opportunity_id"]
    opportunity_version_value = payload["opportunity_version"]
    methods_value = payload["retrieval_methods"]
    retrieval_version_value = payload["retrieval_version"]
    retrieved_at_value = payload["retrieved_at"]
    retrieval_score_value = payload["retrieval_score"]
    outcome_value = payload["outcome"]
    rationale_value = payload["rationale"]
    if (
        not isinstance(source_item_id_value, str)
        or type(source_item_version_value) is not int
        or not isinstance(opportunity_id_value, str)
        or type(opportunity_version_value) is not int
        or not isinstance(methods_value, list)
        or not isinstance(retrieval_version_value, str)
        or not isinstance(retrieved_at_value, str)
        or (retrieval_score_value is not None and not isinstance(retrieval_score_value, str))
        or (outcome_value is not None and not isinstance(outcome_value, str))
        or not isinstance(rationale_value, str)
    ):
        raise PersistenceMappingError("Stored deduplication candidate has invalid values.")
    method_values = cast(list[object], methods_value)
    if any(not isinstance(method, str) for method in method_values):
        raise PersistenceMappingError("Stored deduplication candidate methods are invalid.")
    methods = tuple(cast(str, method) for method in method_values)
    try:
        candidate = MatchCandidate(
            source_item_id=EntityId(UUID(source_item_id_value)),
            source_item_version=source_item_version_value,
            opportunity_id=EntityId(UUID(opportunity_id_value)),
            opportunity_version=OpportunityVersion(opportunity_version_value),
            retrieval_methods=frozenset(CandidateRetrievalMethod(method) for method in methods),
            retrieval_version=retrieval_version_value,
            retrieved_at=datetime.fromisoformat(retrieved_at_value),
            retrieval_score=(
                Decimal(retrieval_score_value) if retrieval_score_value is not None else None
            ),
        )
        outcome = MatchOutcome(outcome_value) if outcome_value is not None else None
        return SourceItemDeduplicationCandidateEvaluation(
            candidate=candidate,
            outcome=outcome,
            basis=_basis_from_json(payload["basis"]),
            rationale=rationale_value,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored deduplication candidate cannot be reconstructed."
        ) from error


def _decision_to_model(
    decision: SourceItemDeduplicationDecision,
) -> SourceItemDeduplicationDecisionModel:
    return SourceItemDeduplicationDecisionModel(
        decision_id=_uuid(decision.decision_id),
        evaluation_key=decision.evaluation_key,
        source_item_id=_uuid(decision.source_item_id),
        source_item_version=decision.source_item_version,
        validation_assessment_id=_uuid(decision.validation_assessment_id),
        outcome=decision.outcome.value,
        selected_opportunity_id=(
            _uuid(decision.selected_opportunity_id)
            if decision.selected_opportunity_id is not None
            else None
        ),
        selected_opportunity_version=(
            decision.selected_opportunity_version.value
            if decision.selected_opportunity_version is not None
            else None
        ),
        candidates_json=[_candidate_to_json(item) for item in decision.candidates],
        basis_json=_basis_to_json(
            tuple(basis for item in decision.candidates for basis in item.basis)
        ),
        reasons_json=list(decision.reasons),
        strategy_version=decision.strategy_version,
        evaluated_at=decision.evaluated_at,
    )


def _json_string_array(value: object, *, name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(
        type(item) is not str for item in cast(list[object], value)
    ):
        raise PersistenceMappingError(f"Stored deduplication {name} must be a string array.")
    return tuple(cast(list[str], value))


def _decision_from_model(
    model: SourceItemDeduplicationDecisionModel,
) -> SourceItemDeduplicationDecision:
    candidates_json: object = cast(object, model.candidates_json)
    if not isinstance(candidates_json, list):
        raise PersistenceMappingError("Stored deduplication candidates must be an array.")
    try:
        candidate_evaluations = tuple(
            _candidate_from_json(item) for item in cast(list[object], candidates_json)
        )
        stored_basis = _basis_from_json(model.basis_json)
        expected_basis = tuple(
            basis for candidate in candidate_evaluations for basis in candidate.basis
        )
        if stored_basis != expected_basis:
            raise PersistenceMappingError(
                "Stored deduplication basis does not match its candidate evidence snapshots."
            )
        return SourceItemDeduplicationDecision(
            decision_id=EntityId(model.decision_id),
            evaluation_key=model.evaluation_key,
            source_item_id=EntityId(model.source_item_id),
            source_item_version=model.source_item_version,
            validation_assessment_id=EntityId(model.validation_assessment_id),
            outcome=SourceItemDeduplicationOutcome(model.outcome),
            candidates=candidate_evaluations,
            selected_opportunity_id=(
                EntityId(model.selected_opportunity_id)
                if model.selected_opportunity_id is not None
                else None
            ),
            selected_opportunity_version=(
                OpportunityVersion(model.selected_opportunity_version)
                if model.selected_opportunity_version is not None
                else None
            ),
            strategy_version=model.strategy_version,
            evaluated_at=model.evaluated_at,
            reasons=_json_string_array(model.reasons_json, name="reasons"),
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored Source Item deduplication decision cannot be reconstructed."
        ) from error


def _same_decision(
    stored: SourceItemDeduplicationDecision,
    requested: SourceItemDeduplicationDecision,
) -> bool:
    """Ignore generated ID and retry timestamp, but compare every decision input/output."""
    normalized = replace(
        requested,
        decision_id=stored.decision_id,
        evaluated_at=stored.evaluated_at,
    )
    return stored == normalized


class SqlAlchemySourceItemDeduplicationDecisionRepository:
    """Append-only repository with advisory-lock idempotency by deterministic evaluation key."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_evaluation_key(
        self,
        evaluation_key: str,
    ) -> SourceItemDeduplicationDecision | None:
        result = await self._session.execute(
            select(SourceItemDeduplicationDecisionModel).where(
                SourceItemDeduplicationDecisionModel.evaluation_key == evaluation_key
            )
        )
        model = result.scalar_one_or_none()
        return _decision_from_model(model) if model is not None else None

    async def add_or_get(
        self,
        decision: SourceItemDeduplicationDecision,
    ) -> tuple[SourceItemDeduplicationDecision, bool]:
        lock_key = f"source-item-deduplication:{decision.evaluation_key}"
        await self._session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
            {"lock_key": lock_key},
        )
        existing = await self.get_by_evaluation_key(decision.evaluation_key)
        if existing is not None:
            if not _same_decision(existing, decision):
                raise SourceItemDeduplicationIdempotencyConflict()
            return existing, False
        self._session.add(_decision_to_model(decision))
        await self._session.flush()
        return decision, True

    async def list_for_source_item(
        self,
        source_item_id: EntityId,
        source_item_version: int,
        *,
        limit: int,
        offset: int,
    ) -> tuple[tuple[SourceItemDeduplicationDecision, ...], int]:
        if type(source_item_version) is not int or source_item_version < 1:
            raise ValueError("Deduplication source-item version must be positive.")
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Deduplication page size must be between 1 and 100.")
        if type(offset) is not int or not 0 <= offset <= 10_000:
            raise ValueError("Deduplication offset must be between 0 and 10000.")
        predicate = (
            SourceItemDeduplicationDecisionModel.source_item_id == _uuid(source_item_id),
            SourceItemDeduplicationDecisionModel.source_item_version == source_item_version,
        )
        count = await self._session.execute(
            select(func.count()).select_from(SourceItemDeduplicationDecisionModel).where(*predicate)
        )
        total = int(count.scalar_one())
        result = await self._session.execute(
            select(SourceItemDeduplicationDecisionModel)
            .where(*predicate)
            .order_by(
                SourceItemDeduplicationDecisionModel.evaluated_at.desc(),
                SourceItemDeduplicationDecisionModel.decision_id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        return tuple(_decision_from_model(row) for row in result.scalars().all()), total


__all__ = ["SqlAlchemySourceItemDeduplicationDecisionRepository"]
