"""Framework-independent domain events for canonical opportunity changes."""

from .opportunity_events import OpportunityCreated, OpportunityStatusChanged

__all__ = ["OpportunityCreated", "OpportunityStatusChanged"]
