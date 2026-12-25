"""SQLAlchemy async repositories implementing the matching application ports."""

from datetime import datetime
from decimal import Decimal
from typing import cast
from uuid import UUID

from sqlalchemy import and_, exists, func, literal, or_, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.application.ports.repositories.matching_repositories import (
    CannotLinkConstraintRepository,
    MatchCandidateRepository,
    OpportunityMatchDecisionRepository,
    OpportunityMatchEvaluationRepository,
)
from opportunity_agent.domain.matching.entities.cannot_link_constraint import (
    CannotLinkConstraint,
    ConstraintStatus,
)
from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)
from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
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
from opportunity_agent.persistence.models.catalog import (
    CanonicalOpportunityModel,
    CanonicalOpportunitySourceLinkModel,
    CanonicalOpportunityVersionModel,
)
from opportunity_agent.persistence.models.matching import (
    CannotLinkConstraintModel,
    CannotLinkConstraintRevisionModel,
    MatchCandidateModel,
    OpportunityMatchDecisionModel,
    OpportunityMatchEvaluationModel,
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
