"""Input contract for evaluating one source operation before it is executed."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)


@dataclass(frozen=True, slots=True)
class EvaluateSourceUsageCommand:
    """Requested source operation and the governance/operational evidence available."""

    source_id: EntityId
    authorization: SourceAuthorization | None
    operational_status: OperationalStatus | None
    access_method: SourceAccessMethod
    operation: SourceOperation
    content_type: str | None
    purpose: str
