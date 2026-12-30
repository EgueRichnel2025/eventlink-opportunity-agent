"""Persistence-independent repository contracts for opportunity matching."""

from datetime import datetime
from decimal import Decimal
from typing import Protocol

from opportunity_agent.domain.matching.entities.cannot_link_constraint import CannotLinkConstraint
from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.match_resolution_acquisition_attempt import (
    MatchResolutionAcquisitionAttempt,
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
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.shared.identifiers import EntityId


class OpportunityMatchDecisionRepository(Protocol):
    """Append-only storage for reviewed or policy-produced match decisions."""

    async def find_equivalent(
        self,
        opportunity_a_id: EntityId,
        opportunity_b_id: EntityId,
        outcome: MatchOutcome,
        basis: tuple[MatchBasis, ...],
    ) -> OpportunityMatchDecision | None:
        """Find an identical decision basis, serializing concurrent pair evaluations."""
        ...

    async def add(self, decision: OpportunityMatchDecision) -> None:
        """Append a decision without overwriting earlier audit records."""


class CannotLinkConstraintRepository(Protocol):
    """Version-aware storage for pair-specific identity-separation constraints."""

    async def list_active_for_pair(
        self,
        opportunity_a_id: EntityId,
        opportunity_b_id: EntityId,
    ) -> tuple[CannotLinkConstraint, ...]:
        """Return the current active constraints for an unordered opportunity pair."""
        ...

    async def get_current(self, constraint_id: EntityId) -> CannotLinkConstraint | None:
        """Return the latest revision, including a released revision, for one constraint."""
        ...

    async def add_initial(self, constraint: CannotLinkConstraint) -> None:
        """Append a new version-one constraint, enforcing one active constraint per pair."""

    async def add_revision(
        self,
        revision: CannotLinkConstraint,
        *,
        expected_previous_revision_id: EntityId,
    ) -> None:
        """Append a revision only if the expected previous revision is still current."""


class OpportunityMatchEvaluationRepository(Protocol):
    """Append-only storage for version-bound candidate evidence evaluations."""

    async def find_by_fingerprint(self, fingerprint: str) -> OpportunityMatchEvaluation | None:
        """Return an evaluation already recorded for the stable evidence fingerprint."""
        ...

    async def add_if_absent(self, evaluation: OpportunityMatchEvaluation) -> bool:
        """Insert only when the fingerprint is new; return whether this call inserted it."""
        ...

    async def get_many_by_ids(
        self,
        evaluation_ids: tuple[EntityId, ...],
    ) -> tuple[OpportunityMatchEvaluation, ...]:
        """Load immutable evaluations in requested ID order, preserving repeated IDs."""
        ...


class OpportunityMatchResolutionCaseRepository(Protocol):
    """Transactional lifecycle storage for unresolved identity questions."""

    async def synchronize(
        self,
        evaluation: OpportunityMatchEvaluation,
        *,
        occurred_at: datetime,
        closure_rationale: str,
    ) -> OpportunityMatchResolutionCase | None:
        """Open/refresh, resolve or supersede the case for this exact candidate pair."""
        ...

    async def list_waiting_for_evidence(
        self,
        *,
        limit: int,
        offset: int = 0,
    ) -> tuple[OpportunityMatchResolutionCase, ...]:
        """Return dormant cases waiting for relevant evidence to change."""
        ...

    async def list_open_for_review(
        self,
        *,
        limit: int,
        offset: int = 0,
    ) -> tuple[OpportunityMatchResolutionCase, ...]:
        """Return read-only WAITING and READY cases for the owner review queue."""
        ...

    async def count_open_for_review(self) -> int:
        """Return the total number of waiting and ready cases."""
        ...

    async def get_by_id(self, case_id: EntityId) -> OpportunityMatchResolutionCase | None:
        """Return one case by ID with its current evaluation, including closed cases."""
        ...

    async def list_revisions(
        self,
        case_id: EntityId,
        *,
        limit: int,
        offset: int = 0,
    ) -> tuple[OpportunityMatchResolutionCaseRevision, ...]:
        """Return immutable audit revisions oldest-first for one case."""
        ...

    async def count_revisions(self, case_id: EntityId) -> int:
        """Count immutable lifecycle revisions belonging to one case."""
        ...

    async def mark_acquisition_checked(
        self,
        case_ids: tuple[EntityId, ...],
        *,
        at: datetime,
    ) -> None:
        """Update scheduler-only rotation timestamps for the selected waiting cases."""
        ...

    async def defer_reevaluation(
        self,
        case_id: EntityId,
        *,
        at: datetime,
    ) -> OpportunityMatchResolutionCase | None:
        """Record a deferred READY attempt and move the case behind its peers."""
        ...

    async def list_ready_for_reevaluation(
        self,
        *,
        limit: int,
    ) -> tuple[OpportunityMatchResolutionCase, ...]:
        """Return one bounded, oldest-first page of cases ready for fresh evaluation."""
        ...

    async def count_waiting_for_evidence(self) -> int:
        """Return the total number of cases currently waiting for evidence."""
        ...

    async def wake_for_evidence_change(
        self,
        evidence_change: MatchResolutionEvidenceChange,
        *,
        at: datetime,
    ) -> int:
        """Wake cases whose exact source/canonical snapshot contains the new evidence."""
        ...


class MatchResolutionAcquisitionAttemptRepository(Protocol):
    """Durable audit and budget reservation for complementary evidence fetches."""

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
        """Atomically reserve one attempt only while the case and every budget allow it."""
        ...

    async def finish_attempt(self, attempt: MatchResolutionAcquisitionAttempt) -> None:
        """Persist the one terminal outcome for a reserved attempt."""
        ...

    async def list_for_case(
        self,
        case_id: EntityId,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[MatchResolutionAcquisitionAttempt, ...]:
        """Return one bounded page of attempts for one case, oldest first."""
        ...

    async def count_for_case(self, case_id: EntityId) -> int:
        """Count every acquisition attempt for one case."""
        ...


class MatchResolutionEvidenceChangeRepository(Protocol):
    """Transactional outbox for newly persisted source assertion batches."""

    async def list_pending(
        self,
        *,
        limit: int,
        occurred_before: datetime,
    ) -> tuple[MatchResolutionEvidenceChange, ...]:
        """Lock and return pending evidence-change events without claiming by side effect."""
        ...

    async def mark_processed(
        self,
        event_id: EntityId,
        *,
        at: datetime,
    ) -> None:
        """Mark one locked event processed in the same transaction as case wakeups."""
        ...


class MatchCandidateRepository(Protocol):
    """Append-only storage and retrieval for source/version-scoped observations."""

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
        """Find current canonical counterparts without requiring a projected source opportunity."""
        ...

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
        """Retrieve possible counterparts; scores are ordering signals, never decisions."""
        ...

    async def add(self, candidate: MatchCandidate) -> None:
        """Record one retrieval observation without turning it into an identity decision."""
        ...

    async def list_for_source_item(
        self,
        source_item_id: EntityId,
        source_item_version: int,
    ) -> tuple[MatchCandidate, ...]:
        """Return candidate observations tied to one exact source item version."""
        ...

    async def list_page_after(
        self,
        cursor: EntityId | None,
        *,
        limit: int,
        newest_first: bool = False,
    ) -> tuple[tuple[EntityId, MatchCandidate], ...]:
        """Return a stable candidate-ID page for bounded maintenance jobs."""
        ...
