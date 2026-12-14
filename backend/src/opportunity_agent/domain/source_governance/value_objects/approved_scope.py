"""Explicit, atomic permissions for one source usage operation."""

import re
from dataclasses import dataclass

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
    SourceOperation,
)

_CONTENT_TYPE = re.compile(r"^[a-z0-9!#$&^_.+-]+/[a-z0-9!#$&^_.+-]+$")


@dataclass(frozen=True, slots=True)
class ApprovedUse:
    """One exact source/method/operation/content/purpose permission tuple."""

    access_method: SourceAccessMethod
    operation: SourceOperation
    content_type: str
    purpose: str

    def __post_init__(self) -> None:
        if type(self.access_method) is not SourceAccessMethod:
            raise InvalidValueObject("Approved use requires a declared source access method.")
        if type(self.operation) is not SourceOperation:
            raise InvalidValueObject("Approved use requires a declared source operation.")
        content_type = self.content_type.strip().lower()
        if not _CONTENT_TYPE.fullmatch(content_type):
            raise InvalidValueObject("Content type must be an explicit MIME media type.")
        purpose = self.purpose.strip().lower()
        if not purpose or purpose == "*":
            raise InvalidValueObject("Approved use requires one explicit purpose.")
        object.__setattr__(self, "content_type", content_type)
        object.__setattr__(self, "purpose", purpose)


@dataclass(frozen=True, slots=True)
class ApprovedScope:
    """A non-empty allow-list of exact permission tuples; wildcards are forbidden."""

    uses: frozenset[ApprovedUse]

    def __post_init__(self) -> None:
        normalized = frozenset(self.uses)
        if not normalized:
            raise InvalidValueObject("Approved scope must contain at least one explicit use.")
        if not all(type(use) is ApprovedUse for use in normalized):
            raise InvalidValueObject("Approved scope accepts only explicit ApprovedUse entries.")
        object.__setattr__(self, "uses", normalized)

    def allows(
        self,
        *,
        method: SourceAccessMethod,
        operation: SourceOperation,
        content_type: str,
        purpose: str,
    ) -> bool:
        """Return true only for a tuple that was explicitly approved."""
        requested = ApprovedUse(
            access_method=method,
            operation=operation,
            content_type=content_type,
            purpose=purpose,
        )
        return requested in self.uses
