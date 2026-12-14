"""Result contract for source usage preflight evaluation."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.policies.source_usage_policy import UsageDecision


@dataclass(frozen=True, slots=True)
class EvaluateSourceUsageResult:
    """Policy decision for one exact source operation."""

    source_id: EntityId
    decision: UsageDecision
