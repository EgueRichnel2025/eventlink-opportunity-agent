"""Administrative API routes protected by verified identity and owner policy."""

from .page_verification import router as opportunity_page_verification_router
from .source_governance import router as source_governance_router

__all__ = ["opportunity_page_verification_router", "source_governance_router"]
