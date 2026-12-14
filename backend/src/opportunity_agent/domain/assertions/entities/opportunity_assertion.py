"""Typed assertion about one attribute of a canonical opportunity."""

from __future__ import annotations

import re
from dataclasses import dataclass

from opportunity_agent.domain.assertions.entities.evidence import Evidence
from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id

_PREDICATE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


@dataclass(frozen=True, slots=True)
class OpportunityAssertion:
    """An opportunity field with an explicit epistemic status and traceable evidence."""

    assertion_id: EntityId
    subject_id: EntityId
    predicate: str
    status: AssertionStatus
    value: str | None
    evidence: tuple[Evidence, ...] = ()
    inference_rule: str | None = None

    def __post_init__(self) -> None:
        predicate = self.predicate.strip()
        if not _PREDICATE.fullmatch(predicate):
            raise InvalidValueObject(
                "Assertion predicate must be a lowercase snake_case identifier."
            )
        object.__setattr__(self, "predicate", predicate)
        if type(self.status) is not AssertionStatus:
            raise InvalidValueObject("Assertion status must be an AssertionStatus.")

        normalized_value = self.value.strip() if self.value is not None else None
        object.__setattr__(self, "value", normalized_value or None)
        normalized_rule = self.inference_rule.strip() if self.inference_rule else None
        object.__setattr__(self, "inference_rule", normalized_rule)

        evidence = tuple(self.evidence)
        evidence_ids = [item.evidence_id for item in evidence]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise InvalidValueObject("An assertion cannot repeat the same evidence record.")
        object.__setattr__(self, "evidence", evidence)

        if self.status is AssertionStatus.EXPLICIT:
            if self.value is None or not evidence:
                raise InvalidValueObject("An explicit assertion requires a value and evidence.")
            if any(item.observed_value != self.value for item in evidence):
                raise InvalidValueObject(
                    "Explicit assertion evidence must agree with the asserted value."
                )
            if self.inference_rule is not None:
                raise InvalidValueObject("An explicit assertion cannot declare an inference rule.")
        elif self.status is AssertionStatus.INFERRED:
            if self.value is None or not evidence or self.inference_rule is None:
                raise InvalidValueObject(
                    "An inferred assertion requires a value, evidence, and an inference rule."
                )
        elif self.status is AssertionStatus.MISSING:
            if self.value is not None or evidence or self.inference_rule is not None:
                raise InvalidValueObject(
                    "A missing assertion cannot contain a value, evidence, or inference rule."
                )
        elif self.status is AssertionStatus.CONFLICTING:
            distinct_values = {item.observed_value for item in evidence}
            if self.value is not None or len(evidence) < 2 or len(distinct_values) < 2:
                raise InvalidValueObject(
                    "A conflicting assertion requires at least two different observed values."
                )
            if self.inference_rule is not None:
                raise InvalidValueObject(
                    "A conflicting assertion cannot declare a single inference rule."
                )

    @classmethod
    def create(
        cls,
        *,
        subject_id: EntityId,
        predicate: str,
        status: AssertionStatus,
        value: str | None = None,
        evidence: tuple[Evidence, ...] = (),
        inference_rule: str | None = None,
    ) -> OpportunityAssertion:
        """Create an assertion with a new stable identifier."""
        return cls(
            assertion_id=new_entity_id(),
            subject_id=subject_id,
            predicate=predicate,
            status=status,
            value=value,
            evidence=evidence,
            inference_rule=inference_rule,
        )
