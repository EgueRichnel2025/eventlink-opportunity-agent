"""Re-evaluate durable identity cases using only their exact persisted evidence snapshots."""

from collections.abc import Callable
from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands import (
    EvaluateOpportunityMatchCandidateCommand,
    RecordOpportunityMatchDecisionCommand,
    RecordOpportunityMatchEvaluationCommand,
    ReevaluateReadyMatchResolutionCasesCommand,
    SynchronizeOpportunityMatchResolutionCaseCommand,
)
from opportunity_agent.application.contracts.results import (
    EvaluateOpportunityMatchCandidateResult,
    OpportunityMatchEvaluationStatus,
    ReevaluateReadyMatchResolutionCasesResult,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import CatalogUnitOfWork
from opportunity_agent.application.ports.transactions.matching_unit_of_work import (
    MatchingUnitOfWork,
)
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.match_resolution_case_status import (
    MatchResolutionCaseStatus,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId

from .evaluate_opportunity_match_candidate import EvaluateOpportunityMatchCandidate
from .record_opportunity_match_decision import RecordOpportunityMatchDecision
from .record_opportunity_match_evaluation import RecordOpportunityMatchEvaluation
from .synchronize_opportunity_match_resolution_case import (
    SynchronizeOpportunityMatchResolutionCase,
)

_DECISIVE_OUTCOMES = frozenset({MatchOutcome.SAME_OPPORTUNITY, MatchOutcome.DISTINCT_OPPORTUNITY})
_BLOCKED_BY_CANNOT_LINK = "MATCH_BLOCKED_BY_CANNOT_LINK_CONSTRAINT"
_DECISION_ACTOR = "match-resolution-evidence-worker-v1"


class ReevaluateReadyMatchResolutionCases:
    """Consume ready cases without fetching external evidence or guessing stale identities."""

    def __init__(
        self,
        *,
        matching_unit_of_work_factory: Callable[[], MatchingUnitOfWork],
        catalog_unit_of_work_factory: Callable[[], CatalogUnitOfWork],
        evaluator_factory: Callable[[], EvaluateOpportunityMatchCandidate],
    ) -> None:
        self._matching_unit_of_work_factory = matching_unit_of_work_factory
        self._catalog_unit_of_work_factory = catalog_unit_of_work_factory
        self._evaluator_factory = evaluator_factory

    async def _defer_case(self, case_id: EntityId, *, at: datetime) -> None:
        """Rotate a no-decision case behind its peers to prevent FIFO starvation."""
        async with self._matching_unit_of_work_factory() as transaction:
            await transaction.match_resolution_cases.defer_reevaluation(case_id, at=at)
            await transaction.commit()

    async def execute(
        self,
        command: ReevaluateReadyMatchResolutionCasesCommand,
    ) -> ReevaluateReadyMatchResolutionCasesResult:
        """Evaluate one bounded page; every decision remains backed by stored assertions."""
        async with self._matching_unit_of_work_factory() as transaction:
            cases = await transaction.match_resolution_cases.list_ready_for_reevaluation(
                limit=command.limit
            )

        processed_count = 0
        resolved_count = 0
        superseded_count = 0
        waiting_count = 0
        blocked_count = 0
        ambiguous_count = 0

        for case in cases:
            candidate = case.current_evaluation.candidate
            async with self._catalog_unit_of_work_factory() as transaction:
                source_opportunities = await transaction.opportunities.list_current_for_source_item(
                    candidate.source_item_id
                )

            if len(source_opportunities) > 1:
                # Never select a source-side canonical aggregate arbitrarily.
                ambiguous_count += 1
                await self._defer_case(case.case_id, at=datetime.now(UTC))
                continue
            source_opportunity = source_opportunities[0] if source_opportunities else None

            evaluated_at = datetime.now(UTC)
            if source_opportunity is None:
                evaluation_result = EvaluateOpportunityMatchCandidateResult(
                    candidate=candidate,
                    status=OpportunityMatchEvaluationStatus.STALE_CANDIDATE,
                    suggested_outcome=None,
                    basis=(),
                    rationale=(
                        "The source publication is no longer linked to a current canonical "
                        "opportunity; the prior candidate pair is superseded."
                    ),
                    compared_source_item_count=0,
                )
            elif source_opportunity.opportunity_id == candidate.opportunity_id:
                evaluation_result = EvaluateOpportunityMatchCandidateResult(
                    candidate=candidate,
                    status=OpportunityMatchEvaluationStatus.STALE_CANDIDATE,
                    suggested_outcome=None,
                    basis=(),
                    rationale=(
                        "The source publication and candidate now belong to the same canonical "
                        "opportunity; the former pair is no longer a distinct candidate."
                    ),
                    compared_source_item_count=0,
                )
            else:
                evaluation_result = await self._evaluator_factory().execute(
                    EvaluateOpportunityMatchCandidateCommand(
                        source_opportunity=source_opportunity,
                        candidate=candidate,
                        evaluated_at=evaluated_at,
                    )
                )

            processed_count += 1
            recorded = await RecordOpportunityMatchEvaluation(
                self._matching_unit_of_work_factory()
            ).execute(
                RecordOpportunityMatchEvaluationCommand(
                    evaluation=evaluation_result,
                    evaluated_at=evaluated_at,
                )
            )
            evaluation = recorded.evaluation

            if (
                source_opportunity is not None
                and evaluation.suggested_outcome is not None
                and evaluation.suggested_outcome in _DECISIVE_OUTCOMES
            ):
                try:
                    await RecordOpportunityMatchDecision(
                        self._matching_unit_of_work_factory()
                    ).execute(
                        RecordOpportunityMatchDecisionCommand(
                            opportunity_a_id=source_opportunity.opportunity_id,
                            opportunity_b_id=candidate.opportunity_id,
                            outcome=evaluation.suggested_outcome,
                            basis=evaluation.basis,
                            rationale=evaluation.rationale,
                            requested_by=_DECISION_ACTOR,
                            authority=DecisionAuthority.DETERMINISTIC_POLICY,
                            decided_at=evaluated_at,
                            similarity_score=(
                                float(candidate.retrieval_score)
                                if candidate.retrieval_score is not None
                                else None
                            ),
                        )
                    )
                except InvariantViolation as error:
                    if error.code != _BLOCKED_BY_CANNOT_LINK:
                        raise
                    # Keep the case READY. A later evidence/constraint change may permit
                    # a safe decision; rotate this attempt behind other READY cases.
                    blocked_count += 1
                    await self._defer_case(case.case_id, at=datetime.now(UTC))
                    continue

            synchronized = await SynchronizeOpportunityMatchResolutionCase(
                self._matching_unit_of_work_factory()
            ).execute(
                SynchronizeOpportunityMatchResolutionCaseCommand(
                    evaluation=evaluation,
                    occurred_at=evaluated_at,
                    closure_rationale=evaluation.rationale,
                )
            )
            updated_case = synchronized.case
            if updated_case is None:
                continue
            if updated_case.status is MatchResolutionCaseStatus.RESOLVED:
                resolved_count += 1
            elif updated_case.status is MatchResolutionCaseStatus.SUPERSEDED:
                superseded_count += 1
            elif updated_case.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE:
                waiting_count += 1

        return ReevaluateReadyMatchResolutionCasesResult(
            ready_case_count=len(cases),
            processed_case_count=processed_count,
            resolved_case_count=resolved_count,
            superseded_case_count=superseded_count,
            waiting_case_count=waiting_count,
            blocked_decision_count=blocked_count,
            ambiguous_source_case_count=ambiguous_count,
        )


__all__ = ["ReevaluateReadyMatchResolutionCases"]
