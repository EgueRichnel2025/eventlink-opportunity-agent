"""Application use cases coordinate matching rules through repository ports."""

from datetime import UTC, datetime, timedelta
from typing import Self

import pytest

from opportunity_agent.application.contracts.commands import (
    RecordOpportunityMatchDecisionCommand,
    ReleaseCannotLinkConstraintCommand,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.application.use_cases.source_item_matching import (
    RecordOpportunityMatchDecision,
    ReleaseCannotLinkConstraint,
)
from opportunity_agent.domain.matching.entities.cannot_link_constraint import (
    CannotLinkConstraint,
    ConstraintStatus,
)
from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id

NOW = datetime(2026, 12, 14, 16, 0, tzinfo=UTC)


def make_basis(criterion: MatchCriterion) -> MatchBasis:
    return MatchBasis(
        criterion=criterion,
        assertion_ids=(new_entity_id(),),
        explanation=f"Source-backed identity criterion: {criterion.value}",
    )


def record_command(
    first: EntityId,
    second: EntityId,
    outcome: MatchOutcome,
    criterion: MatchCriterion,
    *,
    at: datetime = NOW,
    score: float | None = None,
) -> RecordOpportunityMatchDecisionCommand:
    return RecordOpportunityMatchDecisionCommand(
        opportunity_a_id=first,
        opportunity_b_id=second,
        outcome=outcome,
        basis=(make_basis(criterion),),
        rationale="Recorded from reviewed, source-backed identity evidence.",
        requested_by="application-test",
        authority=DecisionAuthority.HUMAN_REVIEW,
        decided_at=at,
        similarity_score=score,
    )


class MemoryMatchDecisionRepository:
    """Append-only fake repository for application boundary tests."""

    def __init__(self) -> None:
        self.decisions: list[OpportunityMatchDecision] = []

    async def find_equivalent(
        self,
        opportunity_a_id: EntityId,
        opportunity_b_id: EntityId,
        outcome: MatchOutcome,
        basis: tuple[MatchBasis, ...],
    ) -> OpportunityMatchDecision | None:
        pair = {opportunity_a_id, opportunity_b_id}
        return next(
            (
                item
                for item in self.decisions
                if {item.opportunity_a_id, item.opportunity_b_id} == pair
                and item.outcome is outcome
                and item.basis == basis
            ),
            None,
        )

    async def add(self, decision: OpportunityMatchDecision) -> None:
        self.decisions.append(decision)


class MemoryMatchCandidateRepository:
    """Append-only fake repository for candidate retrieval observations."""

    def __init__(self) -> None:
        self.candidates: list[MatchCandidate] = []

    async def add(self, candidate: MatchCandidate) -> None:
        self.candidates.append(candidate)

    async def list_for_source_item(
        self, source_item_id: EntityId, source_item_version: int
    ) -> tuple[MatchCandidate, ...]:
        return tuple(
            item
            for item in self.candidates
            if item.source_item_id == source_item_id
            and item.source_item_version == source_item_version
        )


class MemoryCannotLinkConstraintRepository:
    """Revision-aware fake repository with pair uniqueness and compare-and-swap."""

    def __init__(self) -> None:
        self.current: dict[EntityId, CannotLinkConstraint] = {}
        self.revisions: list[CannotLinkConstraint] = []

    async def list_active_for_pair(
        self,
        opportunity_a_id: EntityId,
        opportunity_b_id: EntityId,
    ) -> tuple[CannotLinkConstraint, ...]:
        return tuple(
            constraint
            for constraint in self.current.values()
            if constraint.applies_to(opportunity_a_id, opportunity_b_id)
        )

    async def get_current(self, constraint_id: EntityId) -> CannotLinkConstraint | None:
        return self.current.get(constraint_id)

    async def add_initial(self, constraint: CannotLinkConstraint) -> None:
        existing = await self.list_active_for_pair(
            constraint.opportunity_a_id,
            constraint.opportunity_b_id,
        )
        if existing:
            raise InvariantViolation(
                "DUPLICATE_ACTIVE_CANNOT_LINK_CONSTRAINTS",
                "An active constraint already exists for this pair.",
            )
        self.current[constraint.constraint_id] = constraint
        self.revisions.append(constraint)

    async def add_revision(
        self,
        revision: CannotLinkConstraint,
        *,
        expected_previous_revision_id: EntityId,
    ) -> None:
        current = self.current.get(revision.constraint_id)
        if current is None or current.revision_id != expected_previous_revision_id:
            raise InvariantViolation(
                "CANNOT_LINK_REVISION_COMPARE_AND_SWAP_FAILED",
                "The current constraint revision changed before the update.",
            )
        self.current[revision.constraint_id] = revision
        self.revisions.append(revision)


class MemoryMatchingUnitOfWork:
    """Transaction fake that restores repository snapshots if commit is not reached."""

    def __init__(self) -> None:
        self.match_decisions = MemoryMatchDecisionRepository()
        self.match_candidates = MemoryMatchCandidateRepository()
        self.cannot_link_constraints = MemoryCannotLinkConstraintRepository()
        self.commit_count = 0
        self.rollback_count = 0
        self._committed = False
        self._decision_snapshot: int = 0
        self._constraint_snapshot: dict[EntityId, CannotLinkConstraint] = {}
        self._revision_snapshot: int = 0
        self._candidate_snapshot: int = 0

    async def __aenter__(self) -> Self:
        self._committed = False
        self._decision_snapshot = len(self.match_decisions.decisions)
        self._constraint_snapshot = self.cannot_link_constraints.current.copy()
        self._revision_snapshot = len(self.cannot_link_constraints.revisions)
        self._candidate_snapshot = len(self.match_candidates.candidates)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if exc_type is not None or not self._committed:
            self.rollback_count += 1
            del self.match_decisions.decisions[self._decision_snapshot :]
            self.cannot_link_constraints.current = self._constraint_snapshot
            del self.cannot_link_constraints.revisions[self._revision_snapshot :]
            del self.match_candidates.candidates[self._candidate_snapshot :]

    async def commit(self) -> None:
        self.commit_count += 1
        self._committed = True


@pytest.mark.asyncio
async def test_distinct_decision_and_initial_constraint_commit_atomically() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = RecordOpportunityMatchDecision(unit_of_work)
    first = new_entity_id()
    second = new_entity_id()

    result = await use_case.execute(
        record_command(
            first,
            second,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
        )
    )

    constraint = result.cannot_link_constraint
    assert result.decision.outcome is MatchOutcome.DISTINCT_OPPORTUNITY
    assert constraint is not None
    assert constraint.status is ConstraintStatus.ACTIVE
    assert unit_of_work.match_decisions.decisions == [result.decision]
    assert unit_of_work.cannot_link_constraints.current[constraint.constraint_id] == constraint
    assert unit_of_work.commit_count == 1
    assert unit_of_work.rollback_count == 0


@pytest.mark.asyncio
async def test_same_decision_is_blocked_by_active_pair_constraint_before_persistence() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = RecordOpportunityMatchDecision(unit_of_work)
    first = new_entity_id()
    second = new_entity_id()
    await use_case.execute(
        record_command(
            first,
            second,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.EXPLICITLY_DISTINCT_DECLARATIONS,
        )
    )
    previous_decisions = len(unit_of_work.match_decisions.decisions)

    with pytest.raises(InvariantViolation, match="active pair-specific"):
        await use_case.execute(
            record_command(
                second,
                first,
                MatchOutcome.SAME_OPPORTUNITY,
                MatchCriterion.SAME_CANONICAL_EVENT_URL,
            )
        )

    assert len(unit_of_work.match_decisions.decisions) == previous_decisions
    assert unit_of_work.commit_count == 1
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_temporary_outcomes_do_not_create_durable_constraints() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = RecordOpportunityMatchDecision(unit_of_work)
    first = new_entity_id()
    second = new_entity_id()

    for outcome, criterion in (
        (MatchOutcome.UNCERTAIN_MATCH, MatchCriterion.SAME_ORGANIZER_REFERENCE),
        (MatchOutcome.CANNOT_LINK, MatchCriterion.SOURCE_GOVERNANCE_BLOCKED),
    ):
        result = await use_case.execute(record_command(first, second, outcome, criterion))
        assert result.cannot_link_constraint is None

    assert not unit_of_work.cannot_link_constraints.current
    assert len(unit_of_work.match_decisions.decisions) == 2
    assert unit_of_work.commit_count == 2


@pytest.mark.asyncio
async def test_repeated_distinct_decision_reuses_active_constraint_instead_of_duplicating_it() -> (
    None
):
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = RecordOpportunityMatchDecision(unit_of_work)
    first = new_entity_id()
    second = new_entity_id()

    initial = await use_case.execute(
        record_command(
            first,
            second,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
        )
    )
    repeated = await use_case.execute(
        record_command(
            second,
            first,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.EXPLICITLY_DISTINCT_DECLARATIONS,
        )
    )

    assert repeated.cannot_link_constraint == initial.cannot_link_constraint
    assert len(unit_of_work.cannot_link_constraints.revisions) == 1
    assert len(unit_of_work.match_decisions.decisions) == 2


@pytest.mark.asyncio
async def test_release_use_case_writes_human_reevaluation_and_released_revision_atomically() -> (
    None
):
    unit_of_work = MemoryMatchingUnitOfWork()
    record_use_case = RecordOpportunityMatchDecision(unit_of_work)
    release_use_case = ReleaseCannotLinkConstraint(unit_of_work)
    first = new_entity_id()
    second = new_entity_id()
    initial = await record_use_case.execute(
        record_command(
            first,
            second,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.CONFLICTING_OCCURRENCE_IDENTIFIERS,
        )
    )
    assert initial.cannot_link_constraint is not None
    current = initial.cannot_link_constraint

    result = await release_use_case.execute(
        ReleaseCannotLinkConstraintCommand(
            constraint_id=current.constraint_id,
            basis=(make_basis(MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER),),
            rationale="A newly verified official identifier resolves the old conflict.",
            reviewed_by="human-reviewer-42",
            decided_at=NOW + timedelta(hours=1),
            released_at=NOW + timedelta(hours=1),
        )
    )

    assert result.decision.outcome is MatchOutcome.SAME_OPPORTUNITY
    assert result.decision.authority is DecisionAuthority.HUMAN_REVIEW
    assert result.released_constraint.status is ConstraintStatus.RELEASED
    assert result.released_constraint.version == 2
    assert result.released_constraint.previous_revision_id == current.revision_id
    assert unit_of_work.cannot_link_constraints.current[current.constraint_id] == (
        result.released_constraint
    )
    assert len(unit_of_work.match_decisions.decisions) == 2
    assert unit_of_work.commit_count == 2


@pytest.mark.asyncio
async def test_release_use_case_reports_missing_constraint_and_rolls_back() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = ReleaseCannotLinkConstraint(unit_of_work)

    with pytest.raises(ApplicationResourceNotFound):
        await use_case.execute(
            ReleaseCannotLinkConstraintCommand(
                constraint_id=new_entity_id(),
                basis=(make_basis(MatchCriterion.SAME_CANONICAL_EVENT_URL),),
                rationale="Reviewed evidence.",
                reviewed_by="reviewer",
                decided_at=NOW,
                released_at=NOW,
            )
        )

    assert unit_of_work.commit_count == 0
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_release_use_case_rejects_nonexistent_reviewer_and_weak_identity_basis() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    record_use_case = RecordOpportunityMatchDecision(unit_of_work)
    release_use_case = ReleaseCannotLinkConstraint(unit_of_work)
    initial = await record_use_case.execute(
        record_command(
            new_entity_id(),
            new_entity_id(),
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
        )
    )
    assert initial.cannot_link_constraint is not None
    constraint = initial.cannot_link_constraint
    before_count = len(unit_of_work.match_decisions.decisions)

    invalid_commands = (
        ReleaseCannotLinkConstraintCommand(
            constraint_id=constraint.constraint_id,
            basis=(make_basis(MatchCriterion.SAME_CANONICAL_EVENT_URL),),
            rationale="Reviewer missing.",
            reviewed_by=" ",
            decided_at=NOW + timedelta(hours=1),
            released_at=NOW + timedelta(hours=1),
        ),
        ReleaseCannotLinkConstraintCommand(
            constraint_id=constraint.constraint_id,
            basis=(make_basis(MatchCriterion.SAME_ORGANIZER_REFERENCE),),
            rationale="Evidence too weak.",
            reviewed_by="reviewer-42",
            decided_at=NOW + timedelta(hours=1),
            released_at=NOW + timedelta(hours=1),
        ),
    )
    for command in invalid_commands:
        with pytest.raises(InvariantViolation):
            await release_use_case.execute(command)

    assert len(unit_of_work.match_decisions.decisions) == before_count
    assert unit_of_work.cannot_link_constraints.current[constraint.constraint_id] == constraint
    assert unit_of_work.commit_count == 1
    assert unit_of_work.rollback_count == 2


def create_separate_active_constraint(
    first: EntityId,
    second: EntityId,
) -> CannotLinkConstraint:
    """Create a valid active constraint for testing repository inconsistency paths."""
    decision = OpportunityMatchDecision.create(
        opportunity_a_id=first,
        opportunity_b_id=second,
        outcome=MatchOutcome.DISTINCT_OPPORTUNITY,
        basis=(make_basis(MatchCriterion.CONFLICTING_OCCURRENCE_IDENTIFIERS),),
        rationale="A separately recorded identity contradiction.",
        decided_by="test-fixture",
        authority=DecisionAuthority.HUMAN_REVIEW,
        at=NOW + timedelta(minutes=1),
        cannot_link_constraints=(),
    )
    return CannotLinkConstraint.from_decision(
        decision,
        rationale="The fixture represents duplicate current repository state.",
    )


@pytest.mark.asyncio
async def test_record_use_case_rejects_multiple_active_constraints_for_one_pair() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = RecordOpportunityMatchDecision(unit_of_work)
    first = new_entity_id()
    second = new_entity_id()
    initial = await use_case.execute(
        record_command(
            first,
            second,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
        )
    )
    assert initial.cannot_link_constraint is not None
    duplicate = create_separate_active_constraint(first, second)
    unit_of_work.cannot_link_constraints.current[duplicate.constraint_id] = duplicate

    with pytest.raises(InvariantViolation, match="more than one current active"):
        await use_case.execute(
            record_command(
                first,
                second,
                MatchOutcome.UNCERTAIN_MATCH,
                MatchCriterion.SAME_ORGANIZER_REFERENCE,
            )
        )

    assert len(unit_of_work.match_decisions.decisions) == 1
    assert unit_of_work.commit_count == 1
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_release_use_case_rejects_a_constraint_that_is_already_released() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    record_use_case = RecordOpportunityMatchDecision(unit_of_work)
    release_use_case = ReleaseCannotLinkConstraint(unit_of_work)
    created = await record_use_case.execute(
        record_command(
            new_entity_id(),
            new_entity_id(),
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.EXPLICITLY_DISTINCT_DECLARATIONS,
        )
    )
    assert created.cannot_link_constraint is not None
    command = ReleaseCannotLinkConstraintCommand(
        constraint_id=created.cannot_link_constraint.constraint_id,
        basis=(make_basis(MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER),),
        rationale="Human review verified the matching identity.",
        reviewed_by="reviewer-42",
        decided_at=NOW + timedelta(hours=1),
        released_at=NOW + timedelta(hours=1),
    )
    await release_use_case.execute(command)

    with pytest.raises(InvariantViolation, match="Only the current active"):
        await release_use_case.execute(command)

    assert len(unit_of_work.match_decisions.decisions) == 2
    assert unit_of_work.commit_count == 2
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_release_use_case_rejects_non_unique_current_pair_state() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    record_use_case = RecordOpportunityMatchDecision(unit_of_work)
    release_use_case = ReleaseCannotLinkConstraint(unit_of_work)
    first = new_entity_id()
    second = new_entity_id()
    created = await record_use_case.execute(
        record_command(
            first,
            second,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
        )
    )
    assert created.cannot_link_constraint is not None
    duplicate = create_separate_active_constraint(first, second)
    unit_of_work.cannot_link_constraints.current[duplicate.constraint_id] = duplicate

    with pytest.raises(InvariantViolation, match="single current active revision"):
        await release_use_case.execute(
            ReleaseCannotLinkConstraintCommand(
                constraint_id=created.cannot_link_constraint.constraint_id,
                basis=(make_basis(MatchCriterion.SAME_CANONICAL_EVENT_URL),),
                rationale="This must not release an ambiguous repository state.",
                reviewed_by="reviewer-42",
                decided_at=NOW + timedelta(hours=1),
                released_at=NOW + timedelta(hours=1),
            )
        )

    assert len(unit_of_work.match_decisions.decisions) == 1
    assert unit_of_work.commit_count == 1
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_identical_pair_outcome_and_assertion_basis_are_recorded_only_once() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = RecordOpportunityMatchDecision(unit_of_work)
    first = new_entity_id()
    second = new_entity_id()
    basis = make_basis(MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS)
    command = RecordOpportunityMatchDecisionCommand(
        opportunity_a_id=first,
        opportunity_b_id=second,
        outcome=MatchOutcome.DISTINCT_OPPORTUNITY,
        basis=(basis,),
        rationale="The official identifiers differ.",
        requested_by="grants-gov-identity-policy-v1",
        authority=DecisionAuthority.DETERMINISTIC_POLICY,
        decided_at=NOW,
    )

    first_result = await use_case.execute(command)
    repeated_result = await use_case.execute(command)

    assert repeated_result.decision == first_result.decision
    assert repeated_result.already_recorded is True
    assert repeated_result.cannot_link_constraint == first_result.cannot_link_constraint
    assert len(unit_of_work.match_decisions.decisions) == 1
    assert len(unit_of_work.cannot_link_constraints.revisions) == 1
    assert unit_of_work.commit_count == 1
