"""Canonical opportunity aggregate and its validated lifecycle transitions."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime

from opportunity_agent.domain.opportunities.policies.opportunity_lifecycle_policy import (
    OpportunityLifecyclePolicy,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_classification import (
    OpportunityClassification,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_status import (
    OpportunityStatus,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    canonicalize_http_url,
)


def _require_aware(value: datetime, field: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject(f"{field} must be timezone-aware.")


def _is_opportunity_version(value: object) -> bool:
    return isinstance(value, OpportunityVersion)


def _required_text(value: str, field: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise InvalidValueObject(f"{field} must not be blank.")
    return normalized


@dataclass(frozen=True, slots=True)
class CanonicalOpportunity:
    """A real-world opportunity consolidated from one or more source items."""

    opportunity_id: EntityId
    title: str
    category: str
    source_item_ids: frozenset[EntityId]
    created_at: datetime
    updated_at: datetime
    status: OpportunityStatus = OpportunityStatus.CANDIDATE
    version: OpportunityVersion = OpportunityVersion(1)
    organizer: str | None = None
    description: str | None = None
    application_deadline: date | None = None
    application_url: str | None = None
    status_evidence_reference: str | None = None
    classification: OpportunityClassification | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "title", _required_text(self.title, "Opportunity title"))
        object.__setattr__(self, "category", _required_text(self.category, "Opportunity category"))
        if self.organizer is not None:
            object.__setattr__(self, "organizer", self.organizer.strip() or None)
        if self.description is not None:
            object.__setattr__(self, "description", self.description.strip() or None)
        if self.application_deadline is not None and type(self.application_deadline) is not date:
            raise InvalidValueObject("Application deadline must be a calendar date.")
        if self.application_url is not None:
            object.__setattr__(
                self,
                "application_url",
                canonicalize_http_url(self.application_url),
            )
        source_item_ids = frozenset(self.source_item_ids)
        object.__setattr__(self, "source_item_ids", source_item_ids)
        if not source_item_ids:
            raise InvariantViolation(
                "OPPORTUNITY_REQUIRES_SOURCE_EVIDENCE",
                "A canonical opportunity must be linked to at least one source item.",
            )
        _require_aware(self.created_at, "created_at")
        _require_aware(self.updated_at, "updated_at")
        if self.updated_at < self.created_at:
            raise InvalidValueObject("Opportunity updated_at must not precede created_at.")
        if type(self.status) is not OpportunityStatus:
            raise InvalidValueObject("Opportunity status must be an OpportunityStatus.")
        if not _is_opportunity_version(self.version):
            raise InvalidValueObject("Opportunity version must be an OpportunityVersion.")
        if self.status_evidence_reference is not None:
            reference = self.status_evidence_reference.strip()
            object.__setattr__(self, "status_evidence_reference", reference or None)

    @classmethod
    def create(
        cls,
        *,
        title: str,
        category: str,
        source_item_ids: frozenset[EntityId],
        at: datetime,
        organizer: str | None = None,
        description: str | None = None,
        application_deadline: date | None = None,
        application_url: str | None = None,
        classification: OpportunityClassification | None = None,
    ) -> CanonicalOpportunity:
        """Create an unvalidated candidate; publication is a separate transition."""
        _require_aware(at, "at")
        return cls(
            opportunity_id=new_entity_id(),
            title=title,
            category=category,
            source_item_ids=source_item_ids,
            created_at=at,
            updated_at=at,
            organizer=organizer,
            description=description,
            application_deadline=application_deadline,
            application_url=application_url,
            classification=classification,
        )

    def revise_details(
        self,
        *,
        title: str,
        category: str,
        organizer: str | None,
        description: str | None,
        at: datetime,
        classification: OpportunityClassification | None = None,
        application_deadline: date | None = None,
        application_url: str | None = None,
    ) -> CanonicalOpportunity:
        """Update canonical descriptive fields and increment only on real change."""
        _require_aware(at, "at")
        if at < self.updated_at:
            raise InvariantViolation(
                "OPPORTUNITY_UPDATE_OUT_OF_ORDER",
                "An older update cannot replace a newer canonical opportunity version.",
            )
        normalized_title = _required_text(title, "Opportunity title")
        normalized_category = _required_text(category, "Opportunity category")
        normalized_organizer = organizer.strip() or None if organizer is not None else None
        normalized_description = description.strip() or None if description is not None else None
        effective_classification = classification or self.classification
        effective_application_deadline = application_deadline or self.application_deadline
        effective_application_url = application_url or self.application_url
        if effective_application_url is not None:
            effective_application_url = canonicalize_http_url(effective_application_url)
        values = (
            normalized_title,
            normalized_category,
            normalized_organizer,
            normalized_description,
            effective_application_deadline,
            effective_application_url,
            effective_classification,
        )
        current = (
            self.title,
            self.category,
            self.organizer,
            self.description,
            self.application_deadline,
            self.application_url,
            self.classification,
        )
        if values == current:
            return self
        return replace(
            self,
            title=normalized_title,
            category=normalized_category,
            organizer=normalized_organizer,
            description=normalized_description,
            application_deadline=effective_application_deadline,
            application_url=effective_application_url,
            classification=effective_classification,
            updated_at=at,
            version=self.version.next(),
        )

    def attach_source_item(self, source_item_id: EntityId, *, at: datetime) -> CanonicalOpportunity:
        """Add distinct provenance without duplicating an existing source link."""
        _require_aware(at, "at")
        if at < self.updated_at:
            raise InvariantViolation(
                "OPPORTUNITY_UPDATE_OUT_OF_ORDER",
                "An older source observation cannot replace a newer canonical version.",
            )
        if source_item_id in self.source_item_ids:
            return self
        return replace(
            self,
            source_item_ids=self.source_item_ids | {source_item_id},
            updated_at=at,
            version=self.version.next(),
        )

    def refresh_source_item_revision(
        self,
        source_item_id: EntityId,
        *,
        at: datetime,
    ) -> CanonicalOpportunity:
        """Append a snapshot when an already-linked source item gains a new version."""
        _require_aware(at, "at")
        if source_item_id not in self.source_item_ids:
            raise InvariantViolation(
                "OPPORTUNITY_SOURCE_ITEM_NOT_LINKED",
                "Only an already-linked source item can refresh canonical provenance.",
            )
        if at < self.updated_at:
            raise InvariantViolation(
                "OPPORTUNITY_UPDATE_OUT_OF_ORDER",
                "An older source revision cannot replace a newer canonical version.",
            )
        return replace(
            self,
            updated_at=at,
            version=self.version.next(),
        )

    def transition_to(
        self,
        target: OpportunityStatus,
        *,
        at: datetime,
        evidence_reference: str | None = None,
    ) -> CanonicalOpportunity:
        """Apply only a documented lifecycle transition.

        The application layer must call the ACTIVE transition only after
        EventLink has returned a business confirmation; the required
        confirmation reference is recorded here as domain evidence.
        """
        _require_aware(at, "at")
        if at < self.updated_at:
            raise InvariantViolation(
                "OPPORTUNITY_TRANSITION_OUT_OF_ORDER",
                "An older lifecycle event cannot replace a newer opportunity version.",
            )
        if not OpportunityLifecyclePolicy.can_transition(self.status, target):
            raise InvariantViolation(
                "INVALID_OPPORTUNITY_TRANSITION",
                f"Transition from {self.status.value} to {target.value} is not permitted.",
            )
        normalized_reference = (
            evidence_reference.strip()
            if evidence_reference and evidence_reference.strip()
            else None
        )
        if (
            target
            in {
                OpportunityStatus.ACTIVE,
                OpportunityStatus.EXPIRED,
                OpportunityStatus.CANCELLED,
            }
            and normalized_reference is None
        ):
            raise InvariantViolation(
                "OPPORTUNITY_TRANSITION_REQUIRES_EVIDENCE",
                f"Transition to {target.value} requires an evidence reference.",
            )
        return replace(
            self,
            status=target,
            updated_at=at,
            version=self.version.next(),
            status_evidence_reference=normalized_reference,
        )
