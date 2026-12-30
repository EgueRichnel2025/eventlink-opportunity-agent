"""Transactional boundary for atomic opportunity matching operations."""

from types import TracebackType
from typing import Protocol, Self

from opportunity_agent.application.ports.repositories.catalog_repositories import (
    SourceItemRepository,
)
from opportunity_agent.application.ports.repositories.matching_repositories import (
    CannotLinkConstraintRepository,
    MatchCandidateRepository,
    MatchResolutionAcquisitionAttemptRepository,
    MatchResolutionEvidenceChangeRepository,
    OpportunityMatchDecisionRepository,
    OpportunityMatchEvaluationRepository,
    OpportunityMatchResolutionCaseRepository,
)
from opportunity_agent.application.ports.repositories.source_assertion_repository import (
    SourceAssertionRepository,
)


class MatchingUnitOfWork(Protocol):
    """Expose matching repositories inside one transaction.

    Implementations must roll back on exceptions or when commit was not called.
    The decision and any associated constraint revision must become durable
    together. Repository revision writes must enforce their compare-and-swap
    preconditions within the same transaction.
    """

    @property
    def match_decisions(self) -> OpportunityMatchDecisionRepository:
        """Repository for append-only decision records."""
        ...

    @property
    def cannot_link_constraints(self) -> CannotLinkConstraintRepository:
        """Repository for active constraints and immutable revision history."""
        ...

    @property
    def match_resolution_cases(self) -> OpportunityMatchResolutionCaseRepository:
        """Repository for durable autonomous identity-resolution cases."""
        ...

    @property
    def match_resolution_acquisition_attempts(self) -> MatchResolutionAcquisitionAttemptRepository:
        """Repository for governed external acquisition attempts and retry budgets."""
        ...

    @property
    def match_resolution_evidence_changes(self) -> MatchResolutionEvidenceChangeRepository:
        """Repository for transactionally recorded source-evidence change events."""
        ...

    @property
    def match_candidates(self) -> MatchCandidateRepository:
        """Repository for append-only, source/version-scoped retrieval observations."""
        ...

    @property
    def source_assertions(self) -> SourceAssertionRepository:
        """Read immutable extracted assertions and exact source evidence."""
        ...

    @property
    def source_items(self) -> SourceItemRepository:
        """Read exact immutable publication versions referenced by assertions."""
        ...

    @property
    def match_evaluations(self) -> OpportunityMatchEvaluationRepository:
        """Repository for append-only, evidence-backed candidate evaluations."""
        ...

    async def __aenter__(self) -> Self:
        """Begin the transaction and expose this unit of work."""
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the transaction, rolling back unless it was committed."""

    async def commit(self) -> None:
        """Commit all writes in the current matching transaction."""
