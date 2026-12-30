"""SQLAlchemy async repositories implementing the matching application ports."""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import cast
from uuid import UUID

from sqlalchemy import and_, exists, func, literal, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.application.ports.repositories.matching_repositories import (
    CannotLinkConstraintRepository,
    MatchCandidateRepository,
    MatchResolutionAcquisitionAttemptRepository,
    OpportunityMatchDecisionRepository,
    OpportunityMatchEvaluationRepository,
    OpportunityMatchResolutionCaseRepository,
)
from opportunity_agent.domain.matching.entities.cannot_link_constraint import (
    CannotLinkConstraint,
    ConstraintStatus,
)
from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.match_resolution_acquisition_attempt import (
    MatchResolutionAcquisitionAttempt,
    MatchResolutionAcquisitionOutcome,
)
from opportunity_agent.domain.matching.entities.match_resolution_evidence_change import (
    MatchResolutionEvidenceChange,
)
from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)
from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)
from opportunity_agent.domain.matching.entities.opportunity_match_resolution_case import (
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.matching.entities.opportunity_match_resolution_case_revision import (
    OpportunityMatchResolutionCaseRevision,
)
from opportunity_agent.domain.matching.policies.match_resolution_acquisition_budget import (
    MatchResolutionAcquisitionBudget,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.match_resolution_case_event_type import (
    MatchResolutionCaseEventType,
)
from opportunity_agent.domain.matching.value_objects.match_resolution_case_status import (
    MatchResolutionCaseStatus,
    MatchResolutionResumeCondition,
    MatchResolutionTriggerReason,
)
from opportunity_agent.domain.matching.value_objects.opportunity_match_evaluation_status import (
    OpportunityMatchEvaluationStatus,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import DomainError
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.persistence.errors import (
    ActiveConstraintConflict,
    PersistenceConcurrencyConflict,
    PersistenceMappingError,
)
from opportunity_agent.persistence.models.assertions import ExtractedAssertionModel
from opportunity_agent.persistence.models.catalog import (
    CanonicalOpportunityModel,
    CanonicalOpportunitySourceLinkModel,
    CanonicalOpportunityVersionModel,
)
from opportunity_agent.persistence.models.matching import (
    CannotLinkConstraintModel,
    CannotLinkConstraintRevisionModel,
    MatchCandidateModel,
    MatchResolutionAcquisitionAttemptModel,
    MatchResolutionEvidenceChangeModel,
    OpportunityMatchDecisionModel,
    OpportunityMatchEvaluationModel,
    OpportunityMatchResolutionCaseModel,
    OpportunityMatchResolutionCaseRevisionModel,
)


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _basis_to_json(basis: tuple[MatchBasis, ...]) -> list[dict[str, object]]:
    """Serialize decision bases into a stable JSONB representation."""
    return [
        {
            "criterion": item.criterion.value,
            "assertion_ids": [str(identifier) for identifier in item.assertion_ids],
            "explanation": item.explanation,
        }
        for item in basis
    ]


def _basis_from_json(value: object) -> tuple[MatchBasis, ...]:
    """Reconstruct typed domain bases from stored JSONB, rejecting malformed rows."""
    if not isinstance(value, list):
        raise PersistenceMappingError("Stored match decision basis must be a JSON array.")

    result: list[MatchBasis] = []
    entries = cast(list[object], value)
    try:
        for item in entries:
            if not isinstance(item, dict):
                raise TypeError("A match basis entry must be an object.")
            entry = cast(dict[str, object], item)
            criterion = MatchCriterion(str(entry["criterion"]))
            assertion_values = entry["assertion_ids"]
            if not isinstance(assertion_values, list):
                raise TypeError("Match basis assertion_ids must be an array.")
            assertion_items = cast(list[object], assertion_values)
            assertion_ids = tuple(EntityId(UUID(str(identifier))) for identifier in assertion_items)
            explanation = entry["explanation"]
            if not isinstance(explanation, str):
                raise TypeError("Match basis explanation must be a string.")
            result.append(
                MatchBasis(
                    criterion=criterion,
                    assertion_ids=assertion_ids,
                    explanation=explanation,
                )
            )
    except (DomainError, KeyError, TypeError, ValueError) as error:
        raise PersistenceMappingError("Stored match decision basis is malformed.") from error
    return tuple(result)


def _decision_to_model(
    decision: OpportunityMatchDecision,
) -> OpportunityMatchDecisionModel:
    """Map a validated domain decision to its append-only database row."""
    score = (
        Decimal(str(decision.similarity_score)) if decision.similarity_score is not None else None
    )
    return OpportunityMatchDecisionModel(
        decision_id=_uuid(decision.decision_id),
        opportunity_a_id=_uuid(decision.opportunity_a_id),
        opportunity_b_id=_uuid(decision.opportunity_b_id),
        outcome=decision.outcome.value,
        basis=_basis_to_json(decision.basis),
        rationale=decision.rationale,
        decided_by=decision.decided_by,
        authority=decision.authority.value,
        decided_at=decision.decided_at,
        similarity_score=score,
    )


def decision_from_model(
    model: OpportunityMatchDecisionModel,
) -> OpportunityMatchDecision:
    """Map a stored row back through domain validation."""
    try:
        return OpportunityMatchDecision(
            decision_id=EntityId(model.decision_id),
            opportunity_a_id=EntityId(model.opportunity_a_id),
            opportunity_b_id=EntityId(model.opportunity_b_id),
            outcome=MatchOutcome(model.outcome),
            basis=_basis_from_json(model.basis),
            rationale=model.rationale,
            decided_by=model.decided_by,
            authority=DecisionAuthority(model.authority),
            decided_at=model.decided_at,
            similarity_score=(
                float(model.similarity_score) if model.similarity_score is not None else None
            ),
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored match decision cannot be reconstructed as a valid domain object."
        ) from error


def _integrity_constraint_name(error: IntegrityError) -> str | None:
    """Return a database constraint name when the driver exposes one."""
    diagnostics: object = getattr(error.orig, "diag", None)
    if diagnostics is None:
        return None
    name: object = getattr(diagnostics, "constraint_name", None)
    return name if isinstance(name, str) else None


def _constraint_from_rows(
    aggregate: CannotLinkConstraintModel,
    revision: CannotLinkConstraintRevisionModel,
) -> CannotLinkConstraint:
    """Reconstruct one current constraint revision from its aggregate and history row."""
    try:
        if aggregate.current_version != revision.version:
            raise PersistenceMappingError(
                "Constraint aggregate and revision versions do not agree."
            )
        if aggregate.current_status != revision.status:
            raise PersistenceMappingError(
                "Constraint aggregate and revision statuses do not agree."
            )
        return CannotLinkConstraint(
            constraint_id=EntityId(aggregate.constraint_id),
            revision_id=EntityId(revision.revision_id),
            opportunity_a_id=EntityId(aggregate.opportunity_a_id),
            opportunity_b_id=EntityId(aggregate.opportunity_b_id),
            version=revision.version,
            status=ConstraintStatus(revision.status),
            source_decision_id=EntityId(revision.source_decision_id),
            rationale=revision.rationale,
            recorded_at=revision.recorded_at,
            previous_revision_id=(
                EntityId(revision.previous_revision_id)
                if revision.previous_revision_id is not None
                else None
            ),
        )
    except (DomainError, TypeError, ValueError) as error:
        if isinstance(error, PersistenceMappingError):
            raise
        raise PersistenceMappingError(
            "Stored cannot-link constraint cannot be reconstructed as a valid domain object."
        ) from error


def _acquisition_attempt_to_model(
    attempt: MatchResolutionAcquisitionAttempt,
) -> MatchResolutionAcquisitionAttemptModel:
    """Map one typed acquisition attempt to its durable audit row."""
    return MatchResolutionAcquisitionAttemptModel(
        attempt_id=_uuid(attempt.attempt_id),
        case_id=_uuid(attempt.case_id),
        case_revision=attempt.case_revision,
        source_id=_uuid(attempt.source_id),
        connector_id=attempt.connector_id,
        attempt_number=attempt.attempt_number,
        keyword_fingerprint=attempt.keyword_fingerprint,
        started_at=attempt.started_at,
        completed_at=attempt.completed_at,
        retry_at=attempt.retry_at,
        outcome=attempt.outcome.value if attempt.outcome is not None else None,
        result_count=attempt.result_count,
        error_code=attempt.error_code,
    )


def _acquisition_attempt_from_model(
    model: MatchResolutionAcquisitionAttemptModel,
) -> MatchResolutionAcquisitionAttempt:
    """Reconstruct the acquisition audit record, rejecting unknown outcome values."""
    try:
        return MatchResolutionAcquisitionAttempt(
            attempt_id=EntityId(model.attempt_id),
            case_id=EntityId(model.case_id),
            case_revision=model.case_revision,
            source_id=EntityId(model.source_id),
            connector_id=model.connector_id,
            attempt_number=model.attempt_number,
            keyword_fingerprint=model.keyword_fingerprint,
            started_at=model.started_at,
            completed_at=model.completed_at,
            retry_at=model.retry_at,
            outcome=(
                MatchResolutionAcquisitionOutcome(model.outcome)
                if model.outcome is not None
                else None
            ),
            result_count=model.result_count,
            error_code=model.error_code,
        )
    except (DomainError, TypeError, ValueError) as error:
        if isinstance(error, PersistenceMappingError):
            raise
        raise PersistenceMappingError("Stored acquisition attempt is malformed.") from error


class SqlAlchemyMatchResolutionAcquisitionAttemptRepository(
    MatchResolutionAcquisitionAttemptRepository
):
    """Lock a case before budget checks so competing workers cannot overspend it."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def reserve_attempt(
        self,
        *,
        case_id: EntityId,
        case_revision: int,
        source_id: EntityId,
        connector_id: str,
        keyword_fingerprint: str,
        at: datetime,
        budget: MatchResolutionAcquisitionBudget,
    ) -> MatchResolutionAcquisitionAttempt | None:
        """Reserve and flush a STARTED row while holding the parent case row lock."""
        case_result = await self._session.execute(
            select(OpportunityMatchResolutionCaseModel)
            .where(OpportunityMatchResolutionCaseModel.case_id == _uuid(case_id))
            .with_for_update()
        )
        case_model = case_result.scalar_one_or_none()
        if (
            case_model is None
            or case_model.revision != case_revision
            or case_model.status != MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE.value
        ):
            return None

        # The rolling source budget spans multiple identity cases. Locking only the
        # parent case would let concurrent workers reserve the same final source slot
        # from different cases, so serialize budget checks by configured source too.
        await self._session.execute(
            text(
                "SELECT pg_advisory_xact_lock("
                "hashtextextended('matching-acquisition-source:' || :source_key, 0))"
            ),
            {"source_key": _uuid(source_id).hex},
        )

        latest_result = await self._session.execute(
            select(MatchResolutionAcquisitionAttemptModel)
            .where(
                MatchResolutionAcquisitionAttemptModel.case_id == _uuid(case_id),
                MatchResolutionAcquisitionAttemptModel.source_id == _uuid(source_id),
            )
            .order_by(MatchResolutionAcquisitionAttemptModel.attempt_number.desc())
            .limit(1)
        )
        latest_model = latest_result.scalar_one_or_none()
        if latest_model is not None:
            latest = _acquisition_attempt_from_model(latest_model)
            if not latest.is_finished:
                lease_expired_at = at - timedelta(seconds=budget.attempt_lease_seconds)
                if latest.started_at > lease_expired_at:
                    return None
                retry_at = budget.retry_at(
                    failed_attempt_number=latest.attempt_number,
                    at=at,
                )
                latest = latest.finish(
                    outcome=MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE,
                    at=at,
                    error_code="ACQUISITION_WORKER_INTERRUPTED",
                    retry_at=retry_at,
                )
                await self.finish_attempt(latest)
            if (
                latest.case_revision == case_revision
                and latest.outcome is MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE
                and latest.retry_at is not None
                and latest.retry_at > at
            ):
                return None
            if (
                latest.case_revision == case_revision
                and latest.outcome is not MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE
            ):
                return None

        case_count_result = await self._session.execute(
            select(func.count())
            .select_from(MatchResolutionAcquisitionAttemptModel)
            .where(MatchResolutionAcquisitionAttemptModel.case_id == _uuid(case_id))
        )
        case_attempt_count = int(case_count_result.scalar_one())
        source_count_result = await self._session.execute(
            select(func.count())
            .select_from(MatchResolutionAcquisitionAttemptModel)
            .where(
                MatchResolutionAcquisitionAttemptModel.case_id == _uuid(case_id),
                MatchResolutionAcquisitionAttemptModel.source_id == _uuid(source_id),
            )
        )
        source_attempt_count = int(source_count_result.scalar_one())
        window_count_result = await self._session.execute(
            select(func.count())
            .select_from(MatchResolutionAcquisitionAttemptModel)
            .where(
                MatchResolutionAcquisitionAttemptModel.source_id == _uuid(source_id),
                MatchResolutionAcquisitionAttemptModel.started_at >= at - budget.window,
            )
        )
        source_attempts_in_window = int(window_count_result.scalar_one())
        if not budget.permits_attempt(
            case_attempt_count=case_attempt_count,
            source_attempt_count=source_attempt_count,
            source_attempts_in_window=source_attempts_in_window,
        ):
            return None

        attempt = MatchResolutionAcquisitionAttempt.start(
            case_id=case_id,
            case_revision=case_revision,
            source_id=source_id,
            connector_id=connector_id,
            attempt_number=source_attempt_count + 1,
            keyword_fingerprint=keyword_fingerprint,
            at=at,
        )
        self._session.add(_acquisition_attempt_to_model(attempt))
        await self._session.flush()
        return attempt

    async def finish_attempt(self, attempt: MatchResolutionAcquisitionAttempt) -> None:
        """Update exactly one still-open attempt; completed audit rows are immutable."""
        if not attempt.is_finished:
            raise ValueError("A finished acquisition attempt is required.")
        statement = (
            update(MatchResolutionAcquisitionAttemptModel)
            .where(
                MatchResolutionAcquisitionAttemptModel.attempt_id == _uuid(attempt.attempt_id),
                MatchResolutionAcquisitionAttemptModel.completed_at.is_(None),
            )
            .values(
                completed_at=attempt.completed_at,
                retry_at=attempt.retry_at,
                outcome=attempt.outcome.value if attempt.outcome is not None else None,
                result_count=attempt.result_count,
                error_code=attempt.error_code,
            )
            .returning(MatchResolutionAcquisitionAttemptModel.attempt_id)
        )
        result = await self._session.execute(statement)
        if result.scalar_one_or_none() is None:
            raise PersistenceConcurrencyConflict(
                "Acquisition attempt was already completed or no longer exists."
            )

    async def list_for_case(
        self,
        case_id: EntityId,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[MatchResolutionAcquisitionAttempt, ...]:
        """Return a bounded attempt-history page in reservation order."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Acquisition attempt history limit must be between 1 and 100.")
        if type(offset) is not int or not 0 <= offset <= 10_000:
            raise ValueError("Acquisition attempt history offset must be between 0 and 10000.")
        statement = (
            select(MatchResolutionAcquisitionAttemptModel)
            .where(MatchResolutionAcquisitionAttemptModel.case_id == _uuid(case_id))
            .order_by(
                MatchResolutionAcquisitionAttemptModel.started_at,
                MatchResolutionAcquisitionAttemptModel.attempt_id,
            )
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(statement)
        return tuple(_acquisition_attempt_from_model(model) for model in result.scalars().all())

    async def count_for_case(self, case_id: EntityId) -> int:
        """Count all acquisition attempts for one resolution case."""
        result = await self._session.execute(
            select(func.count())
            .select_from(MatchResolutionAcquisitionAttemptModel)
            .where(MatchResolutionAcquisitionAttemptModel.case_id == _uuid(case_id))
        )
        return int(result.scalar_one())


class SqlAlchemyOpportunityMatchDecisionRepository(OpportunityMatchDecisionRepository):
    """Append-only persistence for matching decisions."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_equivalent(
        self,
        opportunity_a_id: EntityId,
        opportunity_b_id: EntityId,
        outcome: MatchOutcome,
        basis: tuple[MatchBasis, ...],
    ) -> OpportunityMatchDecision | None:
        """Serialize pair decisions and find the same outcome with the same proof basis."""
        first, second = sorted(
            (_uuid(opportunity_a_id), _uuid(opportunity_b_id)),
            key=lambda identifier: identifier.int,
        )
        pair_key = f"{first.hex}:{second.hex}"
        await self._session.execute(
            text(
                "SELECT pg_advisory_xact_lock("
                "hashtextextended('matching-cannot-link:' || :pair_key, 0))"
            ),
            {"pair_key": pair_key},
        )
        statement = (
            select(OpportunityMatchDecisionModel)
            .where(
                OpportunityMatchDecisionModel.opportunity_a_id == first,
                OpportunityMatchDecisionModel.opportunity_b_id == second,
                OpportunityMatchDecisionModel.outcome == outcome.value,
                OpportunityMatchDecisionModel.basis == _basis_to_json(basis),
            )
            .order_by(
                OpportunityMatchDecisionModel.decided_at.desc(),
                OpportunityMatchDecisionModel.decision_id,
            )
            .limit(1)
        )
        result = await self._session.execute(statement)
        model = result.scalar_one_or_none()
        return decision_from_model(model) if model is not None else None

    async def add(self, decision: OpportunityMatchDecision) -> None:
        self._session.add(_decision_to_model(decision))
        await self._session.flush()


class SqlAlchemyCannotLinkConstraintRepository(CannotLinkConstraintRepository):
    """Persistence adapter for current constraints plus immutable revision rows."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _canonical_pair(
        first: EntityId,
        second: EntityId,
    ) -> tuple[UUID, UUID] | None:
        first_uuid = _uuid(first)
        second_uuid = _uuid(second)
        if first_uuid == second_uuid:
            return None
        return (
            (first_uuid, second_uuid)
            if first_uuid.int < second_uuid.int
            else (second_uuid, first_uuid)
        )

    async def _lock_pair(self, pair: tuple[UUID, UUID]) -> None:
        """Serialize create-or-read operations for one canonical pair per transaction."""
        await self._session.execute(
            text(
                "SELECT pg_advisory_xact_lock("
                "hashtextextended('matching-cannot-link:' || :pair_key, 0))"
            ),
            {"pair_key": f"{pair[0].hex}:{pair[1].hex}"},
        )

    async def _current_rows(
        self,
        *,
        constraint_id: UUID | None = None,
        pair: tuple[UUID, UUID] | None = None,
        active_only: bool = False,
    ) -> tuple[CannotLinkConstraint, ...]:
        if pair is not None:
            await self._lock_pair(pair)
        statement = select(CannotLinkConstraintModel, CannotLinkConstraintRevisionModel).join(
            CannotLinkConstraintRevisionModel,
            (
                CannotLinkConstraintRevisionModel.constraint_id
                == CannotLinkConstraintModel.constraint_id
            )
            & (
                CannotLinkConstraintRevisionModel.version
                == CannotLinkConstraintModel.current_version
            ),
        )
        if constraint_id is not None:
            statement = statement.where(CannotLinkConstraintModel.constraint_id == constraint_id)
        if pair is not None:
            statement = statement.where(
                CannotLinkConstraintModel.opportunity_a_id == pair[0],
                CannotLinkConstraintModel.opportunity_b_id == pair[1],
            )
        if active_only:
            statement = statement.where(
                CannotLinkConstraintModel.current_status == ConstraintStatus.ACTIVE.value
            )

        result = await self._session.execute(statement)
        return tuple(
            _constraint_from_rows(aggregate, revision) for aggregate, revision in result.all()
        )

    async def list_active_for_pair(
        self,
        opportunity_a_id: EntityId,
        opportunity_b_id: EntityId,
    ) -> tuple[CannotLinkConstraint, ...]:
        pair = self._canonical_pair(opportunity_a_id, opportunity_b_id)
        if pair is None:
            return ()
        return await self._current_rows(pair=pair, active_only=True)

    async def get_current(self, constraint_id: EntityId) -> CannotLinkConstraint | None:
        rows = await self._current_rows(constraint_id=_uuid(constraint_id))
        if len(rows) > 1:
            raise PersistenceMappingError("A constraint has more than one current revision.")
        return rows[0] if rows else None

    async def add_initial(self, constraint: CannotLinkConstraint) -> None:
        if (
            constraint.version != 1
            or constraint.previous_revision_id is not None
            or constraint.status is not ConstraintStatus.ACTIVE
        ):
            raise PersistenceMappingError(
                "Initial constraint persistence requires an active version one "
                "without a predecessor."
            )
        pair = self._canonical_pair(
            constraint.opportunity_a_id,
            constraint.opportunity_b_id,
        )
        if pair is None:
            raise PersistenceMappingError(
                "Initial cannot-link persistence requires two different opportunities."
            )
        await self._lock_pair(pair)
        aggregate = CannotLinkConstraintModel(
            constraint_id=_uuid(constraint.constraint_id),
            opportunity_a_id=_uuid(constraint.opportunity_a_id),
            opportunity_b_id=_uuid(constraint.opportunity_b_id),
            current_version=constraint.version,
            current_status=constraint.status.value,
        )
        revision = CannotLinkConstraintRevisionModel(
            revision_id=_uuid(constraint.revision_id),
            constraint_id=_uuid(constraint.constraint_id),
            version=constraint.version,
            status=constraint.status.value,
            source_decision_id=_uuid(constraint.source_decision_id),
            rationale=constraint.rationale,
            recorded_at=constraint.recorded_at,
            previous_revision_id=None,
        )
        self._session.add(aggregate)
        try:
            await self._session.flush()
            self._session.add(revision)
            await self._session.flush()
        except IntegrityError as error:
            if _integrity_constraint_name(error) != "uq_cannot_link_constraints_active_pair":
                raise
            raise ActiveConstraintConflict() from error

    async def add_revision(
        self,
        revision: CannotLinkConstraint,
        *,
        expected_previous_revision_id: EntityId,
    ) -> None:
        aggregate_result = await self._session.execute(
            select(CannotLinkConstraintModel)
            .where(CannotLinkConstraintModel.constraint_id == _uuid(revision.constraint_id))
            .with_for_update()
        )
        aggregate = aggregate_result.scalar_one_or_none()
        if aggregate is None:
            raise PersistenceConcurrencyConflict(
                "Cannot-link constraint disappeared before its revision could be stored."
            )

        current_rows = await self._current_rows(constraint_id=_uuid(revision.constraint_id))
        if len(current_rows) != 1:
            raise PersistenceMappingError(
                "Cannot-link aggregate must have exactly one current revision."
            )
        current = current_rows[0]
        if (
            current.revision_id != expected_previous_revision_id
            or revision.previous_revision_id != expected_previous_revision_id
            or aggregate.current_version != current.version
            or revision.version != current.version + 1
            or revision.opportunity_a_id != current.opportunity_a_id
            or revision.opportunity_b_id != current.opportunity_b_id
        ):
            raise PersistenceConcurrencyConflict(
                "Cannot-link constraint revision is stale or does not follow the current state."
            )

        aggregate.current_version = revision.version
        aggregate.current_status = revision.status.value
        self._session.add(
            CannotLinkConstraintRevisionModel(
                revision_id=_uuid(revision.revision_id),
                constraint_id=_uuid(revision.constraint_id),
                version=revision.version,
                status=revision.status.value,
                source_decision_id=_uuid(revision.source_decision_id),
                rationale=revision.rationale,
                recorded_at=revision.recorded_at,
                previous_revision_id=(
                    _uuid(revision.previous_revision_id)
                    if revision.previous_revision_id is not None
                    else None
                ),
            )
        )
        await self._session.flush()


def _candidate_to_model(candidate: MatchCandidate) -> MatchCandidateModel:
    """Map a candidate observation to a row with a persistence-local identifier."""
    score = (
        Decimal(str(candidate.retrieval_score)) if candidate.retrieval_score is not None else None
    )
    return MatchCandidateModel(
        candidate_id=_uuid(new_entity_id()),
        source_item_id=_uuid(candidate.source_item_id),
        source_item_version=candidate.source_item_version,
        opportunity_id=_uuid(candidate.opportunity_id),
        opportunity_version=candidate.opportunity_version.value,
        retrieval_methods=sorted(method.value for method in candidate.retrieval_methods),
        retrieval_version=candidate.retrieval_version,
        retrieved_at=candidate.retrieved_at,
        retrieval_score=score,
    )


def _candidate_retrieval_methods(value: object) -> frozenset[CandidateRetrievalMethod]:
    """Validate and reconstruct retrieval methods from untrusted JSONB data."""
    if not isinstance(value, list):
        raise TypeError("Stored candidate retrieval_methods must be an array of strings.")
    entries = cast(list[object], value)
    if not all(isinstance(method, str) for method in entries):
        raise TypeError("Stored candidate retrieval_methods must be an array of strings.")
    return frozenset(
        CandidateRetrievalMethod(method) for method in entries if isinstance(method, str)
    )


def _candidate_from_model(model: MatchCandidateModel) -> MatchCandidate:
    """Reconstruct candidate retrieval metadata without asserting opportunity identity."""
    try:
        methods = _candidate_retrieval_methods(model.retrieval_methods)
        return MatchCandidate(
            source_item_id=EntityId(model.source_item_id),
            source_item_version=model.source_item_version,
            opportunity_id=EntityId(model.opportunity_id),
            opportunity_version=OpportunityVersion(model.opportunity_version),
            retrieval_methods=methods,
            retrieval_version=model.retrieval_version,
            retrieved_at=model.retrieved_at,
            retrieval_score=(
                Decimal(model.retrieval_score) if model.retrieval_score is not None else None
            ),
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored match candidate cannot be reconstructed as a valid domain object."
        ) from error


class SqlAlchemyMatchCandidateRepository(MatchCandidateRepository):
    """Append-only storage plus PostgreSQL retrieval for version-scoped candidates."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def retrieve_for_opportunity(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        source_opportunity_id: EntityId,
        title: str,
        category: str,
        organizer: str | None,
        retrieved_at: datetime,
        retrieval_version: str,
        similarity_threshold: Decimal,
        limit: int,
    ) -> tuple[MatchCandidate, ...]:
        """Find title-near or same-organizer records among current canonical snapshots."""
        source_title = title.strip()
        source_organizer = organizer.strip().lower() if organizer and organizer.strip() else None
        if not source_title:
            return ()
        if not Decimal(0) <= similarity_threshold <= Decimal(1):
            raise ValueError("Candidate similarity threshold must be between zero and one.")
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Candidate retrieval limit must be between 1 and 100.")

        candidate_title = func.lower(CanonicalOpportunityVersionModel.title)
        normalized_source_title = func.lower(source_title)
        similarity = func.similarity(candidate_title, normalized_source_title)
        trigram_match = and_(
            candidate_title.op("%")(normalized_source_title),
            similarity >= float(similarity_threshold),
        )
        same_organizer = (
            func.lower(func.trim(CanonicalOpportunityVersionModel.organizer)) == source_organizer
            if source_organizer is not None
            else literal(False)
        )
        same_category = (
            CanonicalOpportunityVersionModel.category == category
            if category and category != "UNCLASSIFIED"
            else literal(False)
        )
        already_linked = exists(
            select(1).where(
                and_(
                    CanonicalOpportunitySourceLinkModel.opportunity_id
                    == CanonicalOpportunityModel.opportunity_id,
                    CanonicalOpportunitySourceLinkModel.source_item_id == _uuid(source_item_id),
                )
            )
        )
        statement = (
            select(
                CanonicalOpportunityVersionModel.opportunity_id.label("opportunity_id"),
                CanonicalOpportunityVersionModel.version.label("opportunity_version"),
                similarity.label("retrieval_score"),
                same_organizer.label("same_organizer"),
                same_category.label("same_category"),
            )
            .join(
                CanonicalOpportunityModel,
                and_(
                    CanonicalOpportunityModel.opportunity_id
                    == CanonicalOpportunityVersionModel.opportunity_id,
                    CanonicalOpportunityModel.current_version
                    == CanonicalOpportunityVersionModel.version,
                ),
            )
            .where(CanonicalOpportunityModel.opportunity_id != _uuid(source_opportunity_id))
            .where(~already_linked)
            .where(or_(trigram_match, same_organizer))
            .order_by(
                similarity.desc(),
                CanonicalOpportunityVersionModel.updated_at.desc(),
                CanonicalOpportunityVersionModel.opportunity_id,
            )
            .limit(limit)
        )
        result = await self._session.execute(statement)
        candidates: list[MatchCandidate] = []
        for row in result.all():
            methods: set[CandidateRetrievalMethod] = set()
            score = Decimal(str(row.retrieval_score))
            if score >= similarity_threshold:
                methods.add(CandidateRetrievalMethod.TRIGRAM_SIMILARITY)
            if row.same_organizer or row.same_category:
                methods.add(CandidateRetrievalMethod.STRUCTURED_FILTER)
            if not methods:
                continue
            candidates.append(
                MatchCandidate(
                    source_item_id=source_item_id,
                    source_item_version=source_item_version,
                    opportunity_id=EntityId(row.opportunity_id),
                    opportunity_version=OpportunityVersion(row.opportunity_version),
                    retrieval_methods=frozenset(methods),
                    retrieval_version=retrieval_version,
                    retrieved_at=retrieved_at,
                    retrieval_score=(
                        score if CandidateRetrievalMethod.TRIGRAM_SIMILARITY in methods else None
                    ),
                )
            )
        return tuple(candidates)

    async def retrieve_for_source_item(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        title: str,
        category: str,
        organizer: str | None,
        trusted_identity_claims: tuple[tuple[str, str], ...],
        retrieved_at: datetime,
        retrieval_version: str,
        similarity_threshold: Decimal,
        limit: int,
    ) -> tuple[MatchCandidate, ...]:
        """Find current canonical candidates before this Source Item has a canonical row.

        Exact trusted identifiers are queried against the assertions linked to current
        canonical snapshots. Title similarity and organizer are retrieval signals only.
        """
        source_title = title.strip()
        source_organizer = organizer.strip().lower() if organizer and organizer.strip() else None
        if type(source_item_version) is not int or source_item_version < 1:
            raise ValueError("Candidate source-item version must be positive.")
        if not source_title and not source_organizer and not trusted_identity_claims:
            return ()
        if not Decimal(0) <= similarity_threshold <= Decimal(1):
            raise ValueError("Candidate similarity threshold must be between zero and one.")
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Candidate retrieval limit must be between 1 and 100.")

        exact_conditions = [
            and_(
                ExtractedAssertionModel.field_path == field_path,
                ExtractedAssertionModel.value_type == "str",
                ExtractedAssertionModel.value_json == func.to_jsonb(value),
            )
            for field_path, value in trusted_identity_claims
            if field_path.strip() and value.strip()
        ]
        exact_identifier = (
            exists(
                select(1)
                .select_from(CanonicalOpportunitySourceLinkModel)
                .join(
                    ExtractedAssertionModel,
                    and_(
                        ExtractedAssertionModel.source_item_id
                        == CanonicalOpportunitySourceLinkModel.source_item_id,
                        ExtractedAssertionModel.source_item_version
                        == CanonicalOpportunitySourceLinkModel.source_item_version,
                    ),
                )
                .where(
                    CanonicalOpportunitySourceLinkModel.opportunity_id
                    == CanonicalOpportunityModel.opportunity_id,
                    CanonicalOpportunitySourceLinkModel.attached_in_version
                    <= CanonicalOpportunityModel.current_version,
                    or_(*exact_conditions),
                    ExtractedAssertionModel.status == "explicit",
                )
            )
            if exact_conditions
            else literal(False)
        )
        trigram_match = literal(False)
        similarity = literal(Decimal("0"))
        if source_title:
            candidate_title = func.lower(CanonicalOpportunityVersionModel.title)
            normalized_source_title = func.lower(source_title)
            similarity = func.similarity(candidate_title, normalized_source_title)
            trigram_match = and_(
                candidate_title.op("%")(normalized_source_title),
                similarity >= float(similarity_threshold),
            )
        same_organizer = (
            func.lower(func.trim(CanonicalOpportunityVersionModel.organizer)) == source_organizer
            if source_organizer is not None
            else literal(False)
        )
        same_category = (
            CanonicalOpportunityVersionModel.category == category
            if category and category != "UNCLASSIFIED"
            else literal(False)
        )
        already_linked = exists(
            select(1).where(
                and_(
                    CanonicalOpportunitySourceLinkModel.opportunity_id
                    == CanonicalOpportunityModel.opportunity_id,
                    CanonicalOpportunitySourceLinkModel.source_item_id == _uuid(source_item_id),
                )
            )
        )
        statement = (
            select(
                CanonicalOpportunityVersionModel.opportunity_id.label("opportunity_id"),
                CanonicalOpportunityVersionModel.version.label("opportunity_version"),
                similarity.label("retrieval_score"),
                same_organizer.label("same_organizer"),
                same_category.label("same_category"),
                exact_identifier.label("exact_identifier"),
            )
            .join(
                CanonicalOpportunityModel,
                and_(
                    CanonicalOpportunityModel.opportunity_id
                    == CanonicalOpportunityVersionModel.opportunity_id,
                    CanonicalOpportunityModel.current_version
                    == CanonicalOpportunityVersionModel.version,
                ),
            )
            .where(~already_linked)
            .where(or_(exact_identifier, trigram_match, same_organizer))
            .order_by(
                exact_identifier.desc(),
                similarity.desc(),
                CanonicalOpportunityVersionModel.updated_at.desc(),
                CanonicalOpportunityVersionModel.opportunity_id,
            )
            .limit(limit)
        )
        result = await self._session.execute(statement)
        candidates: list[MatchCandidate] = []
        for row in result.all():
            methods: set[CandidateRetrievalMethod] = set()
            score = Decimal(str(row.retrieval_score))
            if row.exact_identifier:
                methods.add(CandidateRetrievalMethod.EXACT_EXTERNAL_IDENTIFIER)
            if source_title and score >= similarity_threshold:
                methods.add(CandidateRetrievalMethod.TRIGRAM_SIMILARITY)
            if row.same_organizer or row.same_category:
                methods.add(CandidateRetrievalMethod.STRUCTURED_FILTER)
            if not methods:
                continue
            candidates.append(
                MatchCandidate(
                    source_item_id=source_item_id,
                    source_item_version=source_item_version,
                    opportunity_id=EntityId(row.opportunity_id),
                    opportunity_version=OpportunityVersion(row.opportunity_version),
                    retrieval_methods=frozenset(methods),
                    retrieval_version=retrieval_version,
                    retrieved_at=retrieved_at,
                    retrieval_score=(
                        score if CandidateRetrievalMethod.TRIGRAM_SIMILARITY in methods else None
                    ),
                )
            )
        return tuple(candidates)

    async def add(self, candidate: MatchCandidate) -> None:
        self._session.add(_candidate_to_model(candidate))
        await self._session.flush()

    async def list_for_source_item(
        self,
        source_item_id: EntityId,
        source_item_version: int,
    ) -> tuple[MatchCandidate, ...]:
        statement = (
            select(MatchCandidateModel)
            .where(
                MatchCandidateModel.source_item_id == _uuid(source_item_id),
                MatchCandidateModel.source_item_version == source_item_version,
            )
            .order_by(
                MatchCandidateModel.retrieved_at,
                MatchCandidateModel.candidate_id,
            )
        )
        result = await self._session.execute(statement)
        return tuple(_candidate_from_model(row) for row in result.scalars().all())

    async def list_page_after(
        self,
        cursor: EntityId | None,
        *,
        limit: int,
        newest_first: bool = False,
    ) -> tuple[tuple[EntityId, MatchCandidate], ...]:
        """Read a deterministic keyset page in UUID order, newest first when requested."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Candidate maintenance page size must be between 1 and 100.")
        statement = select(MatchCandidateModel)
        if cursor is not None:
            comparison = (
                MatchCandidateModel.candidate_id < _uuid(cursor)
                if newest_first
                else MatchCandidateModel.candidate_id > _uuid(cursor)
            )
            statement = statement.where(comparison)
        ordering = (
            MatchCandidateModel.candidate_id.desc()
            if newest_first
            else MatchCandidateModel.candidate_id.asc()
        )
        statement = statement.order_by(ordering).limit(limit)
        result = await self._session.execute(statement)
        return tuple(
            (EntityId(row.candidate_id), _candidate_from_model(row))
            for row in result.scalars().all()
        )


def _evaluation_to_model(
    evaluation: OpportunityMatchEvaluation,
) -> OpportunityMatchEvaluationModel:
    """Map a validated evidence evaluation and its exact candidate reference."""
    candidate = evaluation.candidate
    return OpportunityMatchEvaluationModel(
        evaluation_id=_uuid(evaluation.evaluation_id),
        evaluation_fingerprint=evaluation.fingerprint,
        source_item_id=_uuid(candidate.source_item_id),
        source_item_version=candidate.source_item_version,
        opportunity_id=_uuid(candidate.opportunity_id),
        opportunity_version=candidate.opportunity_version.value,
        retrieval_methods=sorted(method.value for method in candidate.retrieval_methods),
        retrieval_version=candidate.retrieval_version,
        candidate_retrieved_at=candidate.retrieved_at,
        retrieval_score=candidate.retrieval_score,
        evaluation_version=evaluation.evaluation_version,
        status=evaluation.status.value,
        suggested_outcome=(
            evaluation.suggested_outcome.value if evaluation.suggested_outcome is not None else None
        ),
        basis=_basis_to_json(evaluation.basis),
        rationale=evaluation.rationale,
        compared_source_item_count=evaluation.compared_source_item_count,
        evaluated_at=evaluation.evaluated_at,
    )


def _evaluation_from_model(
    model: OpportunityMatchEvaluationModel,
) -> OpportunityMatchEvaluation:
    """Reconstruct both candidate and evaluation through domain validation."""
    try:
        candidate = MatchCandidate(
            source_item_id=EntityId(model.source_item_id),
            source_item_version=model.source_item_version,
            opportunity_id=EntityId(model.opportunity_id),
            opportunity_version=OpportunityVersion(model.opportunity_version),
            retrieval_methods=_candidate_retrieval_methods(model.retrieval_methods),
            retrieval_version=model.retrieval_version,
            retrieved_at=model.candidate_retrieved_at,
            retrieval_score=(
                Decimal(model.retrieval_score) if model.retrieval_score is not None else None
            ),
        )
        return OpportunityMatchEvaluation(
            evaluation_id=EntityId(model.evaluation_id),
            candidate=candidate,
            status=OpportunityMatchEvaluationStatus(model.status),
            suggested_outcome=(
                MatchOutcome(model.suggested_outcome)
                if model.suggested_outcome is not None
                else None
            ),
            basis=_basis_from_json(model.basis),
            rationale=model.rationale,
            compared_source_item_count=model.compared_source_item_count,
            evaluated_at=model.evaluated_at,
            evaluation_version=model.evaluation_version,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored opportunity match evaluation cannot be reconstructed as a valid domain object."
        ) from error


class SqlAlchemyOpportunityMatchEvaluationRepository(OpportunityMatchEvaluationRepository):
    """Append-only, fingerprint-idempotent repository for candidate evaluations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_fingerprint(
        self,
        fingerprint: str,
    ) -> OpportunityMatchEvaluation | None:
        statement = select(OpportunityMatchEvaluationModel).where(
            OpportunityMatchEvaluationModel.evaluation_fingerprint == fingerprint
        )
        result = await self._session.execute(statement)
        model = result.scalar_one_or_none()
        return _evaluation_from_model(model) if model is not None else None

    async def add_if_absent(self, evaluation: OpportunityMatchEvaluation) -> bool:
        model = _evaluation_to_model(evaluation)
        values = {
            column.key: getattr(model, column.key)
            for column in OpportunityMatchEvaluationModel.__table__.columns
        }
        statement = (
            pg_insert(OpportunityMatchEvaluationModel)
            .values(**values)
            .on_conflict_do_nothing(
                index_elements=[OpportunityMatchEvaluationModel.evaluation_fingerprint]
            )
            .returning(OpportunityMatchEvaluationModel.evaluation_id)
        )
        result = await self._session.execute(statement)
        return result.scalar_one_or_none() is not None

    async def get_many_by_ids(
        self,
        evaluation_ids: tuple[EntityId, ...],
    ) -> tuple[OpportunityMatchEvaluation, ...]:
        """Load historical evaluations once and restore the caller's exact ID order."""
        if not evaluation_ids:
            return ()
        requested_ids = tuple(evaluation_ids)
        unique_ids = tuple(dict.fromkeys(requested_ids))
        result = await self._session.execute(
            select(OpportunityMatchEvaluationModel).where(
                OpportunityMatchEvaluationModel.evaluation_id.in_(
                    [_uuid(identifier) for identifier in unique_ids]
                )
            )
        )
        evaluations = {
            EntityId(model.evaluation_id): _evaluation_from_model(model)
            for model in result.scalars().all()
        }
        missing_ids = tuple(
            identifier for identifier in unique_ids if identifier not in evaluations
        )
        if missing_ids:
            raise PersistenceMappingError(
                "A resolution-case audit revision references a missing historical evaluation."
            )
        return tuple(evaluations[identifier] for identifier in requested_ids)


def _resolution_case_to_model(
    case: OpportunityMatchResolutionCase,
) -> OpportunityMatchResolutionCaseModel:
    """Map the aggregate's current pointer while keeping all history in revisions."""
    candidate = case.current_evaluation.candidate
    return OpportunityMatchResolutionCaseModel(
        case_id=_uuid(case.case_id),
        case_fingerprint=case.case_fingerprint,
        source_item_id=_uuid(candidate.source_item_id),
        source_item_version=candidate.source_item_version,
        opportunity_id=_uuid(candidate.opportunity_id),
        opportunity_version=candidate.opportunity_version.value,
        current_evaluation_id=_uuid(case.current_evaluation.evaluation_id),
        trigger_reason=case.trigger_reason.value,
        status=case.status.value,
        revision=case.revision,
        resume_condition=(
            case.resume_condition.value if case.resume_condition is not None else None
        ),
        opened_at=case.opened_at,
        updated_at=case.updated_at,
        closed_at=case.closed_at,
        closure_rationale=case.closure_rationale,
    )


def _resolution_case_revision_to_model(
    case: OpportunityMatchResolutionCase,
    *,
    event_type: str,
    occurred_at: datetime,
) -> OpportunityMatchResolutionCaseRevisionModel:
    """Create one immutable revision event for the case's latest state."""
    return OpportunityMatchResolutionCaseRevisionModel(
        revision_id=_uuid(new_entity_id()),
        case_id=_uuid(case.case_id),
        revision=case.revision,
        event_type=event_type,
        evaluation_id=_uuid(case.current_evaluation.evaluation_id),
        status=case.status.value,
        trigger_reason=case.trigger_reason.value,
        resume_condition=(
            case.resume_condition.value if case.resume_condition is not None else None
        ),
        closure_rationale=case.closure_rationale,
        occurred_at=occurred_at,
    )


def _resolution_case_revision_from_model(
    model: OpportunityMatchResolutionCaseRevisionModel,
) -> OpportunityMatchResolutionCaseRevision:
    """Reconstruct and validate one immutable resolution-case audit snapshot."""
    try:
        return OpportunityMatchResolutionCaseRevision(
            revision_id=EntityId(model.revision_id),
            case_id=EntityId(model.case_id),
            revision=model.revision,
            event_type=MatchResolutionCaseEventType(model.event_type),
            evaluation_id=EntityId(model.evaluation_id),
            status=MatchResolutionCaseStatus(model.status),
            trigger_reason=MatchResolutionTriggerReason(model.trigger_reason),
            resume_condition=(
                MatchResolutionResumeCondition(model.resume_condition)
                if model.resume_condition is not None
                else None
            ),
            closure_rationale=model.closure_rationale,
            occurred_at=model.occurred_at,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored resolution-case audit revision violates its domain contract."
        ) from error


def _resolution_case_from_models(
    model: OpportunityMatchResolutionCaseModel,
    evaluation_model: OpportunityMatchEvaluationModel,
) -> OpportunityMatchResolutionCase:
    """Reconstruct a case and verify its stored candidate key against the evaluation."""
    try:
        evaluation = _evaluation_from_model(evaluation_model)
        case = OpportunityMatchResolutionCase(
            case_id=EntityId(model.case_id),
            current_evaluation=evaluation,
            trigger_reason=MatchResolutionTriggerReason(model.trigger_reason),
            status=MatchResolutionCaseStatus(model.status),
            revision=model.revision,
            opened_at=model.opened_at,
            updated_at=model.updated_at,
            resume_condition=(
                MatchResolutionResumeCondition(model.resume_condition)
                if model.resume_condition is not None
                else None
            ),
            closed_at=model.closed_at,
            closure_rationale=model.closure_rationale,
        )
        candidate = evaluation.candidate
        expected_key = (
            candidate.source_item_id,
            candidate.source_item_version,
            candidate.opportunity_id,
            candidate.opportunity_version.value,
        )
        stored_key = (
            EntityId(model.source_item_id),
            model.source_item_version,
            EntityId(model.opportunity_id),
            model.opportunity_version,
        )
        if expected_key != stored_key or case.case_fingerprint != model.case_fingerprint:
            raise PersistenceMappingError(
                "Stored resolution case does not match its current evaluation candidate."
            )
        return case
    except (DomainError, TypeError, ValueError) as error:
        if isinstance(error, PersistenceMappingError):
            raise
        raise PersistenceMappingError(
            "Stored opportunity match resolution case is malformed."
        ) from error


class SqlAlchemyOpportunityMatchResolutionCaseRepository(OpportunityMatchResolutionCaseRepository):
    """Version-scoped case lifecycle with compare-and-swap and immutable revisions."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _find_model(
        self,
        evaluation: OpportunityMatchEvaluation,
        *,
        for_update: bool = False,
    ) -> OpportunityMatchResolutionCaseModel | None:
        candidate = evaluation.candidate
        statement = select(OpportunityMatchResolutionCaseModel).where(
            OpportunityMatchResolutionCaseModel.source_item_id == _uuid(candidate.source_item_id),
            OpportunityMatchResolutionCaseModel.source_item_version
            == candidate.source_item_version,
            OpportunityMatchResolutionCaseModel.opportunity_id == _uuid(candidate.opportunity_id),
            OpportunityMatchResolutionCaseModel.opportunity_version
            == candidate.opportunity_version.value,
        )
        if for_update:
            statement = statement.with_for_update()
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def _load_case(
        self,
        model: OpportunityMatchResolutionCaseModel,
    ) -> OpportunityMatchResolutionCase:
        result = await self._session.execute(
            select(OpportunityMatchEvaluationModel).where(
                OpportunityMatchEvaluationModel.evaluation_id == model.current_evaluation_id
            )
        )
        evaluation_model = result.scalar_one_or_none()
        if evaluation_model is None:
            raise PersistenceMappingError(
                "Resolution case references a missing current evaluation."
            )
        return _resolution_case_from_models(model, evaluation_model)

    async def _append_revision(
        self,
        case: OpportunityMatchResolutionCase,
        *,
        event_type: str,
        occurred_at: datetime,
    ) -> None:
        self._session.add(
            _resolution_case_revision_to_model(
                case,
                event_type=event_type,
                occurred_at=occurred_at,
            )
        )
        await self._session.flush()

    async def _save_transition(
        self,
        previous: OpportunityMatchResolutionCase,
        updated_case: OpportunityMatchResolutionCase,
        *,
        event_type: str,
        occurred_at: datetime,
    ) -> None:
        model = _resolution_case_to_model(updated_case)
        statement = (
            update(OpportunityMatchResolutionCaseModel)
            .where(
                OpportunityMatchResolutionCaseModel.case_id == _uuid(previous.case_id),
                OpportunityMatchResolutionCaseModel.revision == previous.revision,
            )
            .values(
                current_evaluation_id=model.current_evaluation_id,
                trigger_reason=model.trigger_reason,
                status=model.status,
                revision=model.revision,
                resume_condition=model.resume_condition,
                updated_at=model.updated_at,
                closed_at=model.closed_at,
                closure_rationale=model.closure_rationale,
            )
            .returning(OpportunityMatchResolutionCaseModel.case_id)
        )
        result = await self._session.execute(statement)
        if result.scalar_one_or_none() is None:
            raise PersistenceConcurrencyConflict(
                "Match resolution case changed before its lifecycle revision was recorded."
            )
        await self._append_revision(
            updated_case,
            event_type=event_type,
            occurred_at=occurred_at,
        )

    async def _record_unresolved(
        self,
        evaluation: OpportunityMatchEvaluation,
        *,
        occurred_at: datetime,
    ) -> OpportunityMatchResolutionCase:
        model = await self._find_model(evaluation, for_update=True)
        if model is None:
            case = OpportunityMatchResolutionCase.open(evaluation, at=occurred_at)
            case_model = _resolution_case_to_model(case)
            values = {
                column.key: getattr(case_model, column.key)
                for column in OpportunityMatchResolutionCaseModel.__table__.columns
            }
            statement = (
                pg_insert(OpportunityMatchResolutionCaseModel)
                .values(**values)
                .on_conflict_do_nothing(
                    index_elements=[
                        OpportunityMatchResolutionCaseModel.source_item_id,
                        OpportunityMatchResolutionCaseModel.source_item_version,
                        OpportunityMatchResolutionCaseModel.opportunity_id,
                        OpportunityMatchResolutionCaseModel.opportunity_version,
                    ]
                )
                .returning(OpportunityMatchResolutionCaseModel.case_id)
            )
            result = await self._session.execute(statement)
            inserted_id = result.scalar_one_or_none()
            if inserted_id is not None:
                await self._append_revision(case, event_type="opened", occurred_at=occurred_at)
                return case
            model = await self._find_model(evaluation, for_update=True)
            if model is None:
                raise PersistenceConcurrencyConflict(
                    "A concurrent resolution case insert could not be read back."
                )

        if model.status in {
            MatchResolutionCaseStatus.RESOLVED.value,
            MatchResolutionCaseStatus.SUPERSEDED.value,
        }:
            previous_attempt = await self._session.execute(
                select(OpportunityMatchResolutionCaseRevisionModel.revision_id)
                .where(
                    OpportunityMatchResolutionCaseRevisionModel.case_id == model.case_id,
                    OpportunityMatchResolutionCaseRevisionModel.evaluation_id
                    == _uuid(evaluation.evaluation_id),
                )
                .limit(1)
            )
            if previous_attempt.scalar_one_or_none() is not None:
                return await self._load_case(model)

        current = await self._load_case(model)
        updated_case = current.refresh(evaluation, at=occurred_at)
        if updated_case is current:
            return current
        event_type = (
            "reopened"
            if current.status
            in {MatchResolutionCaseStatus.RESOLVED, MatchResolutionCaseStatus.SUPERSEDED}
            else "evidence_refreshed"
        )
        await self._save_transition(
            current,
            updated_case,
            event_type=event_type,
            occurred_at=occurred_at,
        )
        return updated_case

    async def _record_closed(
        self,
        evaluation: OpportunityMatchEvaluation,
        *,
        occurred_at: datetime,
        closure_rationale: str,
        status: MatchResolutionCaseStatus,
    ) -> OpportunityMatchResolutionCase | None:
        model = await self._find_model(evaluation, for_update=True)
        if model is None:
            return None
        current = await self._load_case(model)
        if (
            current.status is status
            and current.current_evaluation.fingerprint == evaluation.fingerprint
        ):
            return current
        if status is MatchResolutionCaseStatus.RESOLVED:
            updated_case = current.resolve(
                evaluation,
                at=occurred_at,
                rationale=closure_rationale,
            )
            event_type = "resolved"
        else:
            updated_case = current.supersede(
                evaluation,
                at=occurred_at,
                rationale=closure_rationale,
            )
            event_type = "superseded"
        await self._save_transition(
            current,
            updated_case,
            event_type=event_type,
            occurred_at=occurred_at,
        )
        return updated_case

    async def synchronize(
        self,
        evaluation: OpportunityMatchEvaluation,
        *,
        occurred_at: datetime,
        closure_rationale: str,
    ) -> OpportunityMatchResolutionCase | None:
        """Coalesce unresolved evidence and close cases only on decisive/stale outcomes."""
        if evaluation.status in {
            OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
            OpportunityMatchEvaluationStatus.UNCERTAIN,
            OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE,
        }:
            return await self._record_unresolved(evaluation, occurred_at=occurred_at)
        if evaluation.status in {
            OpportunityMatchEvaluationStatus.DECISIVE_SAME,
            OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT,
        }:
            return await self._record_closed(
                evaluation,
                occurred_at=occurred_at,
                closure_rationale=closure_rationale,
                status=MatchResolutionCaseStatus.RESOLVED,
            )
        if evaluation.status is OpportunityMatchEvaluationStatus.STALE_CANDIDATE:
            return await self._record_closed(
                evaluation,
                occurred_at=occurred_at,
                closure_rationale=closure_rationale,
                status=MatchResolutionCaseStatus.SUPERSEDED,
            )
        return None

    async def list_waiting_for_evidence(
        self,
        *,
        limit: int,
        offset: int = 0,
    ) -> tuple[OpportunityMatchResolutionCase, ...]:
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Resolution case list limit must be between 1 and 100.")
        if type(offset) is not int or not 0 <= offset <= 10_000:
            raise ValueError("Resolution case list offset must be between 0 and 10000.")
        statement = (
            select(OpportunityMatchResolutionCaseModel, OpportunityMatchEvaluationModel)
            .join(
                OpportunityMatchEvaluationModel,
                OpportunityMatchEvaluationModel.evaluation_id
                == OpportunityMatchResolutionCaseModel.current_evaluation_id,
            )
            .where(
                OpportunityMatchResolutionCaseModel.status
                == MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE.value
            )
            .order_by(
                OpportunityMatchResolutionCaseModel.acquisition_checked_at.asc().nullsfirst(),
                OpportunityMatchResolutionCaseModel.updated_at,
                OpportunityMatchResolutionCaseModel.case_id,
            )
            .limit(limit)
            .offset(offset)
            .with_for_update(skip_locked=True, of=OpportunityMatchResolutionCaseModel)
        )
        result = await self._session.execute(statement)
        return tuple(
            _resolution_case_from_models(case_model, evaluation_model)
            for case_model, evaluation_model in result.all()
        )

    async def list_open_for_review(
        self,
        *,
        limit: int,
        offset: int = 0,
    ) -> tuple[OpportunityMatchResolutionCase, ...]:
        """Read waiting and ready cases without acquiring locks or advancing work."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Open resolution case limit must be between 1 and 100.")
        if type(offset) is not int or not 0 <= offset <= 10_000:
            raise ValueError("Open resolution case offset must be between 0 and 10000.")
        statement = (
            select(OpportunityMatchResolutionCaseModel, OpportunityMatchEvaluationModel)
            .join(
                OpportunityMatchEvaluationModel,
                OpportunityMatchEvaluationModel.evaluation_id
                == OpportunityMatchResolutionCaseModel.current_evaluation_id,
            )
            .where(
                OpportunityMatchResolutionCaseModel.status.in_(
                    [
                        MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE.value,
                        MatchResolutionCaseStatus.READY_FOR_REEVALUATION.value,
                    ]
                )
            )
            .order_by(
                OpportunityMatchResolutionCaseModel.updated_at,
                OpportunityMatchResolutionCaseModel.case_id,
            )
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(statement)
        return tuple(
            _resolution_case_from_models(case_model, evaluation_model)
            for case_model, evaluation_model in result.all()
        )

    async def count_open_for_review(self) -> int:
        """Count both dormant WAITING cases and evidence-ready cases."""
        statement = (
            select(func.count())
            .select_from(OpportunityMatchResolutionCaseModel)
            .where(
                OpportunityMatchResolutionCaseModel.status.in_(
                    [
                        MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE.value,
                        MatchResolutionCaseStatus.READY_FOR_REEVALUATION.value,
                    ]
                )
            )
        )
        result = await self._session.execute(statement)
        return int(result.scalar_one())

    async def get_by_id(self, case_id: EntityId) -> OpportunityMatchResolutionCase | None:
        """Load one current case/evaluation pair by its durable identifier."""
        result = await self._session.execute(
            select(OpportunityMatchResolutionCaseModel).where(
                OpportunityMatchResolutionCaseModel.case_id == _uuid(case_id)
            )
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return await self._load_case(model)

    async def list_revisions(
        self,
        case_id: EntityId,
        *,
        limit: int,
        offset: int = 0,
    ) -> tuple[OpportunityMatchResolutionCaseRevision, ...]:
        """Read a stable oldest-first page of the immutable case audit trail."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Resolution case history limit must be between 1 and 100.")
        if type(offset) is not int or not 0 <= offset <= 10_000:
            raise ValueError("Resolution case history offset must be between 0 and 10000.")
        statement = (
            select(OpportunityMatchResolutionCaseRevisionModel)
            .where(OpportunityMatchResolutionCaseRevisionModel.case_id == _uuid(case_id))
            .order_by(
                OpportunityMatchResolutionCaseRevisionModel.revision,
                OpportunityMatchResolutionCaseRevisionModel.revision_id,
            )
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(statement)
        return tuple(
            _resolution_case_revision_from_model(model) for model in result.scalars().all()
        )

    async def count_revisions(self, case_id: EntityId) -> int:
        """Count lifecycle audit rows for one resolution case."""
        result = await self._session.execute(
            select(func.count())
            .select_from(OpportunityMatchResolutionCaseRevisionModel)
            .where(OpportunityMatchResolutionCaseRevisionModel.case_id == _uuid(case_id))
        )
        return int(result.scalar_one())

    async def mark_acquisition_checked(
        self,
        case_ids: tuple[EntityId, ...],
        *,
        at: datetime,
    ) -> None:
        """Rotate only still-waiting cases without creating a domain revision."""
        if not case_ids:
            return
        await self._session.execute(
            update(OpportunityMatchResolutionCaseModel)
            .where(
                OpportunityMatchResolutionCaseModel.case_id.in_(
                    [_uuid(case_id) for case_id in case_ids]
                ),
                OpportunityMatchResolutionCaseModel.status
                == MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE.value,
            )
            .values(acquisition_checked_at=at)
        )

    async def defer_reevaluation(
        self,
        case_id: EntityId,
        *,
        at: datetime,
    ) -> OpportunityMatchResolutionCase | None:
        """Audit a deferred READY attempt and rotate it behind other ready cases."""
        result = await self._session.execute(
            select(OpportunityMatchResolutionCaseModel)
            .where(OpportunityMatchResolutionCaseModel.case_id == _uuid(case_id))
            .with_for_update()
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        current = await self._load_case(model)
        updated = current.defer_reevaluation(at=at)
        if updated is current:
            return current
        await self._save_transition(
            current,
            updated,
            event_type="reevaluation_deferred",
            occurred_at=at,
        )
        return updated

    async def list_ready_for_reevaluation(
        self,
        *,
        limit: int,
    ) -> tuple[OpportunityMatchResolutionCase, ...]:
        """Return a bounded page of ready cases in deterministic oldest-first order."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Ready resolution case limit must be between 1 and 100.")
        statement = (
            select(OpportunityMatchResolutionCaseModel, OpportunityMatchEvaluationModel)
            .join(
                OpportunityMatchEvaluationModel,
                OpportunityMatchEvaluationModel.evaluation_id
                == OpportunityMatchResolutionCaseModel.current_evaluation_id,
            )
            .where(
                OpportunityMatchResolutionCaseModel.status
                == MatchResolutionCaseStatus.READY_FOR_REEVALUATION.value
            )
            .order_by(
                OpportunityMatchResolutionCaseModel.updated_at,
                OpportunityMatchResolutionCaseModel.case_id,
            )
            .limit(limit)
        )
        result = await self._session.execute(statement)
        return tuple(
            _resolution_case_from_models(case_model, evaluation_model)
            for case_model, evaluation_model in result.all()
        )

    async def count_waiting_for_evidence(self) -> int:
        statement = (
            select(func.count())
            .select_from(OpportunityMatchResolutionCaseModel)
            .where(
                OpportunityMatchResolutionCaseModel.status
                == MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE.value
            )
        )
        result = await self._session.execute(statement)
        return int(result.scalar_one())

    async def wake_for_evidence_change(
        self,
        evidence_change: MatchResolutionEvidenceChange,
        *,
        at: datetime,
    ) -> int:
        """Wake exact source/target cases whose evidence snapshot changed after evaluation."""
        source_side_match = and_(
            OpportunityMatchResolutionCaseModel.source_item_id
            == _uuid(evidence_change.source_item_id),
            OpportunityMatchResolutionCaseModel.source_item_version
            == evidence_change.source_item_version,
        )
        target_side_match = exists(
            select(1)
            .select_from(CanonicalOpportunitySourceLinkModel)
            .where(
                CanonicalOpportunitySourceLinkModel.opportunity_id
                == OpportunityMatchResolutionCaseModel.opportunity_id,
                CanonicalOpportunitySourceLinkModel.attached_in_version
                == OpportunityMatchResolutionCaseModel.opportunity_version,
                CanonicalOpportunitySourceLinkModel.source_item_id
                == _uuid(evidence_change.source_item_id),
                CanonicalOpportunitySourceLinkModel.source_item_version
                == evidence_change.source_item_version,
            )
            .correlate(OpportunityMatchResolutionCaseModel)
        )
        statement = (
            select(OpportunityMatchResolutionCaseModel, OpportunityMatchEvaluationModel)
            .join(
                OpportunityMatchEvaluationModel,
                OpportunityMatchEvaluationModel.evaluation_id
                == OpportunityMatchResolutionCaseModel.current_evaluation_id,
            )
            .where(
                OpportunityMatchResolutionCaseModel.status.in_(
                    [
                        MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE.value,
                        MatchResolutionCaseStatus.READY_FOR_REEVALUATION.value,
                        MatchResolutionCaseStatus.RESOLVED.value,
                    ]
                ),
                or_(source_side_match, target_side_match),
            )
            .order_by(
                OpportunityMatchResolutionCaseModel.updated_at,
                OpportunityMatchResolutionCaseModel.case_id,
            )
            .with_for_update(of=OpportunityMatchResolutionCaseModel)
        )
        result = await self._session.execute(statement)
        woken_count = 0
        for case_model, evaluation_model in result.all():
            current = _resolution_case_from_models(case_model, evaluation_model)
            updated_case = current.wake_for_relevant_evidence(
                evidence_changed_at=evidence_change.occurred_at,
                at=at,
            )
            if updated_case is current:
                continue
            await self._save_transition(
                current,
                updated_case,
                event_type="evidence_changed",
                occurred_at=at,
            )
            woken_count += 1
        return woken_count


class SqlAlchemyMatchResolutionEvidenceChangeRepository:
    """Lock pending assertion-change events and mark them in the caller transaction."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_pending(
        self,
        *,
        limit: int,
        occurred_before: datetime,
    ) -> tuple[MatchResolutionEvidenceChange, ...]:
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Evidence change batch size must be between 1 and 100.")
        statement = (
            select(MatchResolutionEvidenceChangeModel)
            .where(
                MatchResolutionEvidenceChangeModel.processed_at.is_(None),
                MatchResolutionEvidenceChangeModel.occurred_at <= occurred_before,
            )
            .order_by(
                MatchResolutionEvidenceChangeModel.occurred_at,
                MatchResolutionEvidenceChangeModel.event_id,
            )
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        result = await self._session.execute(statement)
        events: list[MatchResolutionEvidenceChange] = []
        for model in result.scalars().all():
            try:
                events.append(
                    MatchResolutionEvidenceChange(
                        event_id=EntityId(model.event_id),
                        source_item_id=EntityId(model.source_item_id),
                        source_item_version=model.source_item_version,
                        analyzer_version=model.analyzer_version,
                        prompt_version=model.prompt_version,
                        schema_version=model.schema_version,
                        occurred_at=model.occurred_at,
                        processed_at=model.processed_at,
                    )
                )
            except (DomainError, TypeError, ValueError) as error:
                raise PersistenceMappingError(
                    "Stored match-resolution evidence-change event is malformed."
                ) from error
        return tuple(events)

    async def mark_processed(
        self,
        event_id: EntityId,
        *,
        at: datetime,
    ) -> None:
        statement = (
            update(MatchResolutionEvidenceChangeModel)
            .where(
                MatchResolutionEvidenceChangeModel.event_id == _uuid(event_id),
                MatchResolutionEvidenceChangeModel.processed_at.is_(None),
            )
            .values(processed_at=at)
            .returning(MatchResolutionEvidenceChangeModel.event_id)
        )
        result = await self._session.execute(statement)
        if result.scalar_one_or_none() is None:
            raise PersistenceConcurrencyConflict(
                "Evidence-change event was already processed or is no longer pending."
            )
