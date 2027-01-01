"""Stable contracts exchanged between connector adapters and application workflows."""

import re
from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_items.entities.source_item import SourceItem


@dataclass(frozen=True, slots=True)
class ConnectorDiscoveryRequest:
    """Bounded request to discover source publications from one configured connector."""

    query_id: EntityId | None
    job_id: EntityId | None
    limit: int = 25
    keyword: str | None = None
    start_record_num: int = 0
    previous_page_fingerprint: str | None = None
    cursor_token: str | None = None
    cursor_scope_id: EntityId | None = None

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Connector discovery limit must be between 1 and 100.")
        if type(self.start_record_num) is not int or not 0 <= self.start_record_num <= 1_000_000:
            raise ValueError("Connector start record must be between 0 and 1000000.")
        if self.keyword is not None:
            normalized = self.keyword.strip()
            if not normalized or len(normalized) > 500:
                raise ValueError("Connector keyword must contain between 1 and 500 characters.")
            object.__setattr__(self, "keyword", normalized)
        if self.previous_page_fingerprint is not None and not re.fullmatch(
            r"[0-9a-f]{64}", self.previous_page_fingerprint
        ):
            raise ValueError("Previous page fingerprint must be a lowercase SHA-256 digest.")
        if self.cursor_token is not None and not 1 <= len(self.cursor_token) <= 4096:
            raise ValueError("Opaque cursor token must contain between 1 and 4096 characters.")


@dataclass(frozen=True, slots=True)
class ConnectorHealthResult:
    """A successfully completed, governance-approved connector health check."""

    checked_at: datetime
    content_type: str
    bytes_received: int


@dataclass(frozen=True, slots=True)
class ConnectorPagination:
    """Provider pagination evidence required to advance a durable discovery cursor."""

    query_fingerprint: str
    expected_start_record_num: int
    page_start_record_num: int
    next_start_record_num: int
    total_results: int
    page_size: int
    page_fingerprint: str
    uses_opaque_cursor: bool = False
    expected_cursor_token: str | None = None
    next_cursor_token: str | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("expected_start_record_num", self.expected_start_record_num),
            ("page_start_record_num", self.page_start_record_num),
            ("next_start_record_num", self.next_start_record_num),
            ("total_results", self.total_results),
            ("page_size", self.page_size),
        ):
            if type(value) is not int or value < 0:
                raise ValueError(f"Pagination field {name} must be a non-negative integer.")
        for name, value in (
            ("query_fingerprint", self.query_fingerprint),
            ("page_fingerprint", self.page_fingerprint),
        ):
            if not re.fullmatch(r"[0-9a-f]{64}", value):
                raise ValueError(f"Pagination field {name} must be a lowercase SHA-256 digest.")
        if self.uses_opaque_cursor:
            if (
                self.expected_start_record_num != 0
                or self.page_start_record_num != 0
                or self.next_start_record_num != 0
                or self.total_results != 0
            ):
                raise ValueError("Opaque pagination must not invent numeric offsets or totals.")
            for name, value in (
                ("expected_cursor_token", self.expected_cursor_token),
                ("next_cursor_token", self.next_cursor_token),
            ):
                if value is not None and not 1 <= len(value) <= 4096:
                    raise ValueError(f"{name} must contain between 1 and 4096 characters.")
        else:
            if self.expected_cursor_token is not None or self.next_cursor_token is not None:
                raise ValueError("Opaque cursor tokens require opaque pagination mode.")
            if self.next_start_record_num != 0:
                expected_next_offset = self.page_start_record_num + self.page_size
                if self.next_start_record_num != expected_next_offset:
                    raise ValueError(
                        "A continuing pagination cursor must equal the end of the current page."
                    )
                if self.next_start_record_num > self.total_results:
                    raise ValueError(
                        "A continuing pagination cursor cannot exceed the provider result count."
                    )


@dataclass(frozen=True, slots=True)
class ConnectorDiscoveryResult:
    """Normalized publications and bounded transport metadata from one feed response."""

    source_id: EntityId
    retrieved_at: datetime
    content_type: str
    bytes_received: int
    items: tuple[SourceItem, ...]
    pagination: ConnectorPagination | None = None
