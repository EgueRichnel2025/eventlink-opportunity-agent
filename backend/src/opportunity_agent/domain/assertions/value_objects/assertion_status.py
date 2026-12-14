"""Epistemic state of one asserted opportunity attribute."""

from enum import StrEnum


class AssertionStatus(StrEnum):
    """Describe whether a field is observed, inferred, absent, or disputed."""

    EXPLICIT = "explicit"
    INFERRED = "inferred"
    MISSING = "missing"
    CONFLICTING = "conflicting"
