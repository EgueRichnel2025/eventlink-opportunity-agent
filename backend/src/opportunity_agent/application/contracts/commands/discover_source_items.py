"""Command for one governance-controlled connector discovery run."""

import re
from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class DiscoverSourceItemsCommand:
    """Bounded discovery request tied to a registered source and execution identifiers."""

    source_id: EntityId
    purpose: str
    query_id: EntityId | None = None
    job_id: EntityId | None = None
    limit: int = 25
    keyword: str | None = None
    start_record_num: int = 0
    previous_page_fingerprint: str | None = None
    cursor_token: str | None = None
    cursor_scope_id: EntityId | None = None

    def __post_init__(self) -> None:
        normalized = self.purpose.strip()
        if not normalized or normalized == "*":
            raise ValueError("Discovery purpose must be explicit.")
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Discovery limit must be between 1 and 100.")
        if self.keyword is not None:
            keyword = self.keyword.strip()
            if not keyword or len(keyword) > 500:
                raise ValueError("Discovery keyword must contain between 1 and 500 characters.")
            object.__setattr__(self, "keyword", keyword)
        if type(self.start_record_num) is not int or not 0 <= self.start_record_num <= 1_000_000:
            raise ValueError("Discovery start record must be between 0 and 1000000.")
        if self.previous_page_fingerprint is not None and not re.fullmatch(
            r"[0-9a-f]{64}", self.previous_page_fingerprint
        ):
            raise ValueError("Previous page fingerprint must be a lowercase SHA-256 digest.")
        if self.cursor_token is not None and not 1 <= len(self.cursor_token) <= 4096:
            raise ValueError("Opaque cursor token must contain between 1 and 4096 characters.")
        object.__setattr__(self, "purpose", normalized)
