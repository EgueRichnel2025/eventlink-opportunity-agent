"""Immutable audit record for one governed complementary evidence acquisition."""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id


class MatchResolutionAcquisitionOutcome(StrEnum):
    """Terminal result of one acquisition request."""

    COMPLETED = "completed"
    NO_RESULTS = "no_results"
    DENIED = "denied"
    TRANSIENT_FAILURE = "transient_failure"
    PERMANENT_FAILURE = "permanent_failure"


def _require_aware(value: datetime, field: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject(f"Acquisition attempt {field} must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class MatchResolutionAcquisitionAttempt:
    """One source-scoped attempt tied to an immutable case revision and query digest.

    Raw search terms and retrieved content are intentionally not copied into the audit
    record. The stable digest, connector identity and result metadata are sufficient to
    explain what was attempted without duplicating potentially sensitive source text.
    """

    attempt_id: EntityId
    case_id: EntityId
    case_revision: int
    source_id: EntityId
    connector_id: str
    attempt_number: int
    keyword_fingerprint: str
    started_at: datetime
    completed_at: datetime | None = None
    retry_at: datetime | None = None
    outcome: MatchResolutionAcquisitionOutcome | None = None
    result_count: int = 0
    error_code: str | None = None

    def __post_init__(self) -> None:
        for field in ("case_revision", "attempt_number"):
            value = getattr(self, field)
            if type(value) is not int or value < 1:
                raise InvalidValueObject(f"Acquisition attempt {field} must be positive.")
        connector_id = self.connector_id.strip()
        if not connector_id or len(connector_id) > 128:
            raise InvalidValueObject("Acquisition connector ID must contain 1 to 128 characters.")
        object.__setattr__(self, "connector_id", connector_id)
        if len(self.keyword_fingerprint) != 64 or any(
            character not in "0123456789abcdef" for character in self.keyword_fingerprint
        ):
            raise InvalidValueObject("Acquisition keyword fingerprint must be a SHA-256 digest.")
        _require_aware(self.started_at, "started_at")
        if type(self.result_count) is not int or self.result_count < 0:
            raise InvalidValueObject("Acquisition result count must be a non-negative integer.")
        if (self.completed_at is None) != (self.outcome is None):
            raise InvalidValueObject(
                "Acquisition completion time and outcome must be set together."
            )
        if self.completed_at is not None:
            _require_aware(self.completed_at, "completed_at")
            if self.completed_at < self.started_at:
                raise InvalidValueObject("Acquisition completion cannot precede its start.")
        if self.outcome is MatchResolutionAcquisitionOutcome.COMPLETED and self.result_count < 1:
            raise InvalidValueObject("A completed acquisition must contain at least one result.")
        if self.outcome is MatchResolutionAcquisitionOutcome.NO_RESULTS and self.result_count != 0:
            raise InvalidValueObject("A no-results acquisition cannot contain results.")
        if self.outcome in {
            MatchResolutionAcquisitionOutcome.DENIED,
            MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE,
            MatchResolutionAcquisitionOutcome.PERMANENT_FAILURE,
        } and (self.error_code is None or not self.error_code.strip()):
            raise InvalidValueObject("A denied or failed acquisition requires an error code.")
        if self.retry_at is not None:
            _require_aware(self.retry_at, "retry_at")
            if self.outcome is not MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE:
                raise InvalidValueObject("Only a transient failure can schedule another attempt.")
            if self.completed_at is None or self.retry_at <= self.completed_at:
                raise InvalidValueObject("Acquisition retry must follow its terminal failure.")
        if self.error_code is not None:
            normalized_error = self.error_code.strip()
            if not normalized_error or len(normalized_error) > 128:
                raise InvalidValueObject("Acquisition error code must contain 1 to 128 characters.")
            object.__setattr__(self, "error_code", normalized_error)

    @classmethod
    def start(
        cls,
        *,
        case_id: EntityId,
        case_revision: int,
        source_id: EntityId,
        connector_id: str,
        attempt_number: int,
        keyword_fingerprint: str,
        at: datetime,
    ) -> MatchResolutionAcquisitionAttempt:
        """Create an open attempt after the repository has reserved its budget."""
        return cls(
            attempt_id=new_entity_id(),
            case_id=case_id,
            case_revision=case_revision,
            source_id=source_id,
            connector_id=connector_id,
            attempt_number=attempt_number,
            keyword_fingerprint=keyword_fingerprint,
            started_at=at,
        )

    @property
    def is_finished(self) -> bool:
        """Whether the request has a persisted terminal outcome."""
        return self.completed_at is not None

    def finish(
        self,
        *,
        outcome: MatchResolutionAcquisitionOutcome,
        at: datetime,
        result_count: int = 0,
        error_code: str | None = None,
        retry_at: datetime | None = None,
    ) -> MatchResolutionAcquisitionAttempt:
        """Return this attempt with its one immutable terminal outcome."""
        _require_aware(at, "completed_at")
        if self.is_finished:
            raise InvalidValueObject("A completed acquisition attempt cannot be changed.")
        return replace(
            self,
            completed_at=at,
            retry_at=retry_at,
            outcome=outcome,
            result_count=result_count,
            error_code=error_code,
        )


__all__ = ["MatchResolutionAcquisitionAttempt", "MatchResolutionAcquisitionOutcome"]
