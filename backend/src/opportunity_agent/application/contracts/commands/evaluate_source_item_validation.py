"""Command to evaluate one exact Source Item against the approved validation registry."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class EvaluateSourceItemValidationCommand:
    """Address one source content version and one immutable extraction batch."""

    source_item_id: EntityId
    source_item_version: int
    candidate_category: str
    context_key: str
    analyzer_version: str
    prompt_version: str
    schema_version: str

    def __post_init__(self) -> None:
        if type(self.source_item_version) is not int or self.source_item_version < 1:
            raise ValueError("Source-item validation version must be positive.")
        for name in (
            "candidate_category",
            "context_key",
            "analyzer_version",
            "prompt_version",
            "schema_version",
        ):
            value = getattr(self, name)
            if type(value) is not str or not value.strip():
                raise ValueError(f"{name} must not be blank.")
            object.__setattr__(self, name, value.strip())


__all__ = ["EvaluateSourceItemValidationCommand"]
