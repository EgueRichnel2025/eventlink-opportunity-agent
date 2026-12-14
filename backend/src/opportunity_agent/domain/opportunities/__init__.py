"""Canonical opportunity entities, lifecycle, and domain events."""

from .entities.canonical_opportunity import CanonicalOpportunity
from .events.opportunity_events import OpportunityCreated, OpportunityStatusChanged
from .value_objects.opportunity_status import OpportunityStatus
from .value_objects.opportunity_version import OpportunityVersion

__all__ = [
    "CanonicalOpportunity",
    "OpportunityCreated",
    "OpportunityStatus",
    "OpportunityStatusChanged",
    "OpportunityVersion",
]
