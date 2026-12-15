"""Administrative API routes protected by verified identity and owner policy."""

from .source_governance import router as source_governance_router

__all__ = ["source_governance_router"]
