"""One structured reason supporting a match decision."""

from dataclasses import dataclass

from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class MatchBasis:
    """A criterion plus assertion identifiers from which it was established."""

    criterion: MatchCriterion
    assertion_ids: tuple[EntityId, ...]
    explanation: str

    def __post_init__(self) -> None:
        if type(self.criterion) is not MatchCriterion:
            raise InvalidValueObject("Match basis criterion must be a MatchCriterion.")
        assertion_ids = tuple(self.assertion_ids)
        if not assertion_ids:
            raise InvalidValueObject("A match basis must reference at least one assertion.")
        if len(assertion_ids) != len(set(assertion_ids)):
            raise InvalidValueObject("A match basis cannot repeat an assertion reference.")
        object.__setattr__(self, "assertion_ids", assertion_ids)
        explanation = self.explanation.strip()
        if not explanation:
            raise InvalidValueObject("Match basis explanation must not be blank.")
        object.__setattr__(self, "explanation", explanation)
