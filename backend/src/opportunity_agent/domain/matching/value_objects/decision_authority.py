"""Auditable authority that recorded a match decision."""

from enum import StrEnum


class DecisionAuthority(StrEnum):
    """Only a deterministic rule or a human reviewer may record an outcome."""

    DETERMINISTIC_POLICY = "deterministic_policy"
    HUMAN_REVIEW = "human_review"
