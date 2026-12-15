"""Command for one governance-controlled connector discovery run."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class DiscoverSourceItemsCommand:
    """Bounded discovery request tied to a registered source and execution identifiers."""

    source_id: EntityId
    purpose: str
    query_id: EntityId | None = None
    job_id: EntityId | None = None
    limit: int = 25

    def __post_init__(self) -> None:
        normalized = self.purpose.strip()
        if not normalized or normalized == "*":
            raise ValueError("Discovery purpose must be explicit.")
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Discovery limit must be between 1 and 100.")
        object.__setattr__(self, "purpose", normalized)
