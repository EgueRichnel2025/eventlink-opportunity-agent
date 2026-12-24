"""Record an opportunity-pair decision and create durable separation when proven."""

from opportunity_agent.application.contracts.commands.record_opportunity_match_decision import (
    RecordOpportunityMatchDecisionCommand,
)
from opportunity_agent.application.contracts.results.match_decision_results import (
    RecordOpportunityMatchDecisionResult,
)
from opportunity_agent.application.ports.transactions.matching_unit_of_work import (
    MatchingUnitOfWork,
)
from opportunity_agent.domain.matching.entities.cannot_link_constraint import (
    CannotLinkConstraint,
)
from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.shared.errors import InvariantViolation


class RecordOpportunityMatchDecision:
    """Coordinate pair constraints, decision policy and append-only persistence."""

    def __init__(self, unit_of_work: MatchingUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: RecordOpportunityMatchDecisionCommand,
    ) -> RecordOpportunityMatchDecisionResult:
        """Record a decision atomically with a new constraint when distinctness is proven."""
        async with self._unit_of_work as transaction:
            existing = await transaction.match_decisions.find_equivalent(
                command.opportunity_a_id,
                command.opportunity_b_id,
                command.outcome,
                command.basis,
            )
            if existing is not None:
                constraints = (
                    await transaction.cannot_link_constraints.list_active_for_pair(
                        command.opportunity_a_id,
                        command.opportunity_b_id,
                    )
                    if command.outcome is MatchOutcome.DISTINCT_OPPORTUNITY
                    else ()
                )
                return RecordOpportunityMatchDecisionResult(
                    decision=existing,
                    cannot_link_constraint=constraints[0] if constraints else None,
                    already_recorded=True,
                )

            active_constraints = await transaction.cannot_link_constraints.list_active_for_pair(
                command.opportunity_a_id,
                command.opportunity_b_id,
            )
            if len(active_constraints) > 1:
                raise InvariantViolation(
                    "DUPLICATE_ACTIVE_CANNOT_LINK_CONSTRAINTS",
                    "A pair cannot have more than one current active cannot-link constraint.",
                )

            decision = OpportunityMatchDecision.create(
                opportunity_a_id=command.opportunity_a_id,
                opportunity_b_id=command.opportunity_b_id,
                outcome=command.outcome,
                basis=command.basis,
                rationale=command.rationale,
                decided_by=command.requested_by,
                authority=command.authority,
                at=command.decided_at,
                similarity_score=command.similarity_score,
                cannot_link_constraints=active_constraints,
            )
            await transaction.match_decisions.add(decision)

            constraint: CannotLinkConstraint | None = None
            if command.outcome is MatchOutcome.DISTINCT_OPPORTUNITY:
                if active_constraints:
                    constraint = active_constraints[0]
                else:
                    constraint = CannotLinkConstraint.from_decision(
                        decision,
                        rationale=command.rationale,
                    )
                    await transaction.cannot_link_constraints.add_initial(constraint)

            await transaction.commit()

        return RecordOpportunityMatchDecisionResult(
            decision=decision,
            cannot_link_constraint=constraint,
        )
