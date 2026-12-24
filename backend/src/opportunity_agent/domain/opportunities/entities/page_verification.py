"""Auditable observations and human review decisions for opportunity application pages."""

import ipaddress
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from urllib.parse import urlsplit

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    canonicalize_http_url,
)


class PageInspectionStatus(StrEnum):
    """Result of an automated inspection; no value represents human certification."""

    UNCONFIRMED = "UNCONFIRMED"
    INACCESSIBLE = "INACCESSIBLE"
    AMBIGUOUS = "AMBIGUOUS"
    BLOCKED = "BLOCKED"


class PageReviewDecisionType(StrEnum):
    """A human review outcome for one immutable page inspection observation."""

    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    NEEDS_MORE_EVIDENCE = "NEEDS_MORE_EVIDENCE"


@dataclass(frozen=True, slots=True)
class OpportunityPageVerification:
    """Immutable record of one page-inspection attempt for one opportunity version."""

    verification_id: EntityId
    opportunity_id: EntityId
    opportunity_version: int
    requested_url: str
    destination_host: str
    operator_source_id: EntityId | None
    page_source_item_id: EntityId | None
    page_source_item_version: int | None
    status: PageInspectionStatus
    status_reason: str
    observed_at: datetime

    def __post_init__(self) -> None:
        if type(self.opportunity_version) is not int or self.opportunity_version < 1:
            raise InvalidValueObject("Page verification opportunity version must be positive.")
        canonical_url = canonicalize_http_url(self.requested_url)
        parsed_host = urlsplit(canonical_url).hostname
        if parsed_host is None:
            raise InvalidValueObject("Page verification URL must contain a hostname.")
        normalized_host = self.destination_host.strip().casefold().rstrip(".")
        try:
            parsed_ip = ipaddress.ip_address(parsed_host)
            expected_host = str(parsed_ip)
        except ValueError:
            try:
                expected_host = parsed_host.encode("idna").decode("ascii").casefold().rstrip(".")
            except UnicodeError as error:
                raise InvalidValueObject("Page verification URL hostname is invalid.") from error
        if not normalized_host or normalized_host != expected_host:
            raise InvalidValueObject("Page verification host must match its requested URL exactly.")
        object.__setattr__(self, "requested_url", canonical_url)
        object.__setattr__(self, "destination_host", normalized_host)

        if type(self.status) is not PageInspectionStatus:
            raise InvalidValueObject("Page inspection status must be a PageInspectionStatus.")
        reason = self.status_reason.strip()
        if not reason:
            raise InvalidValueObject("Page inspection status reason must not be blank.")
        object.__setattr__(self, "status_reason", reason)

        has_item_id = self.page_source_item_id is not None
        has_item_version = self.page_source_item_version is not None
        if has_item_id != has_item_version:
            raise InvalidValueObject("Page source item ID and version must be supplied together.")
        if self.page_source_item_version is not None and (
            type(self.page_source_item_version) is not int or self.page_source_item_version < 1
        ):
            raise InvalidValueObject("Page source item version must be positive.")
        if self.status is PageInspectionStatus.UNCONFIRMED and (
            self.operator_source_id is None or self.page_source_item_id is None
        ):
            raise InvalidValueObject(
                "A successful page observation requires its operator and persisted source item."
            )
        if self.status is PageInspectionStatus.AMBIGUOUS and self.operator_source_id is not None:
            raise InvalidValueObject("An ambiguous operator mapping cannot select a source ID.")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise InvalidValueObject("Page verification timestamp must be timezone-aware.")

    @classmethod
    def create(
        cls,
        *,
        opportunity_id: EntityId,
        opportunity_version: int,
        requested_url: str,
        destination_host: str,
        operator_source_id: EntityId | None,
        page_source_item_id: EntityId | None,
        page_source_item_version: int | None,
        status: PageInspectionStatus,
        status_reason: str,
        observed_at: datetime,
    ) -> OpportunityPageVerification:
        """Create an append-only page inspection record."""
        return cls(
            verification_id=new_entity_id(),
            opportunity_id=opportunity_id,
            opportunity_version=opportunity_version,
            requested_url=requested_url,
            destination_host=destination_host,
            operator_source_id=operator_source_id,
            page_source_item_id=page_source_item_id,
            page_source_item_version=page_source_item_version,
            status=status,
            status_reason=status_reason,
            observed_at=observed_at,
        )


@dataclass(frozen=True, slots=True)
class OpportunityPageReviewDecision:
    """Immutable human decision; automated observations never create CONFIRMED."""

    decision_id: EntityId
    verification_id: EntityId
    decision: PageReviewDecisionType
    reviewer_reference: str
    rationale: str
    decided_at: datetime

    def __post_init__(self) -> None:
        if type(self.decision) is not PageReviewDecisionType:
            raise InvalidValueObject("Page review decision must be a PageReviewDecisionType.")
        reviewer = self.reviewer_reference.strip()
        rationale = self.rationale.strip()
        if not reviewer:
            raise InvalidValueObject("Page review actor reference must not be blank.")
        if not rationale:
            raise InvalidValueObject("Page review rationale must not be blank.")
        object.__setattr__(self, "reviewer_reference", reviewer)
        object.__setattr__(self, "rationale", rationale)
        if self.decided_at.tzinfo is None or self.decided_at.utcoffset() is None:
            raise InvalidValueObject("Page review timestamp must be timezone-aware.")

    @classmethod
    def create(
        cls,
        *,
        verification_id: EntityId,
        decision: PageReviewDecisionType,
        reviewer_reference: str,
        rationale: str,
        decided_at: datetime,
    ) -> OpportunityPageReviewDecision:
        """Create an append-only human review decision."""
        return cls(
            decision_id=new_entity_id(),
            verification_id=verification_id,
            decision=decision,
            reviewer_reference=reviewer_reference,
            rationale=rationale,
            decided_at=decided_at,
        )
