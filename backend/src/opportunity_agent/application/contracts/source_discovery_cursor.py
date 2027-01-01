"""Application state transferred to and from durable source discovery cursors."""

import re
from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class SourceDiscoveryCursor:
    """Progress and last-page evidence for one source-specific query fingerprint."""

    source_id: EntityId
    query_fingerprint: str
    next_start_record_num: int
    total_results: int
    last_page_start_record_num: int
    last_page_size: int
    last_page_fingerprint: str
    updated_at: datetime
    next_cursor_token: str | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("next_start_record_num", self.next_start_record_num),
            ("total_results", self.total_results),
            ("last_page_start_record_num", self.last_page_start_record_num),
            ("last_page_size", self.last_page_size),
        ):
            if type(value) is not int or value < 0:
                raise ValueError(f"Cursor field {name} must be a non-negative integer.")
        for name, value in (
            ("query_fingerprint", self.query_fingerprint),
            ("last_page_fingerprint", self.last_page_fingerprint),
        ):
            if not re.fullmatch(r"[0-9a-f]{64}", value):
                raise ValueError(f"Cursor field {name} must be a lowercase SHA-256 digest.")
        if self.next_cursor_token is not None and not 1 <= len(self.next_cursor_token) <= 4096:
            raise ValueError("Opaque cursor token must contain between 1 and 4096 characters.")
        if self.updated_at.tzinfo is None or self.updated_at.utcoffset() is None:
            raise ValueError("Cursor updated_at must be timezone-aware.")


__all__ = ["SourceDiscoveryCursor"]
