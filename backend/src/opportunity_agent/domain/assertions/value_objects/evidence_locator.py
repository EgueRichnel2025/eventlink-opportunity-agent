"""Stable locator types for tracing an assertion back to a source item."""

from dataclasses import dataclass
from enum import StrEnum

from opportunity_agent.domain.shared.errors import InvalidValueObject


class EvidenceLocatorKind(StrEnum):
    """Supported ways to point to the part of a source that was inspected."""

    TEXT_QUOTE = "text_quote"
    DOM_SELECTOR = "dom_selector"
    JSON_POINTER = "json_pointer"
    DOCUMENT_PAGE = "document_page"
    URL_FRAGMENT = "url_fragment"
    STRUCTURED_FIELD = "structured_field"


@dataclass(frozen=True, slots=True)
class EvidenceLocator:
    """A source-local location, optionally including the exact supporting quote."""

    kind: EvidenceLocatorKind
    locator: str
    quote: str | None = None

    def __post_init__(self) -> None:
        if type(self.kind) is not EvidenceLocatorKind:
            raise InvalidValueObject("Evidence locator kind must be an EvidenceLocatorKind.")
        normalized_locator = self.locator.strip()
        if not normalized_locator:
            raise InvalidValueObject("Evidence locator must not be blank.")
        object.__setattr__(self, "locator", normalized_locator)

        if self.quote is not None:
            normalized_quote = self.quote.strip()
            object.__setattr__(self, "quote", normalized_quote or None)
        if self.kind is EvidenceLocatorKind.TEXT_QUOTE and self.quote is None:
            raise InvalidValueObject("Text-quote evidence requires the quoted source text.")
