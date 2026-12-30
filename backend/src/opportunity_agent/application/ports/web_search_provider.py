"""Application port for vendor-neutral, non-persistent Web search providers."""

from typing import Protocol

from opportunity_agent.application.contracts.web_search import (
    WebSearchRequest,
    WebSearchResponse,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
)


class WebSearchProvider(Protocol):
    """One configured external index whose results are returned only in memory."""

    @property
    def source_id(self) -> EntityId:
        """Registered source identity bound to the provider's governance record."""
        ...

    @property
    def provider_id(self) -> str:
        """Stable provider adapter identifier."""
        ...

    @property
    def access_method(self) -> SourceAccessMethod:
        """Exact access method required by the source authorization."""
        ...

    @property
    def content_type(self) -> str:
        """Provider response MIME type used for governance preflight."""
        ...

    async def search(self, request: WebSearchRequest) -> WebSearchResponse:
        """Execute one bounded query and return transient, normalized search leads."""
        ...

    async def aclose(self) -> None:
        """Release any transport resources owned by this provider."""
        ...


__all__ = ["WebSearchProvider"]
