"""Retrieval signals that may surface a comparison candidate."""

from enum import StrEnum


class CandidateRetrievalMethod(StrEnum):
    """How a source item and canonical opportunity entered the candidate set."""

    EXACT_EXTERNAL_IDENTIFIER = "exact_external_identifier"
    CANONICAL_URL = "canonical_url"
    STRUCTURED_FILTER = "structured_filter"
    FULL_TEXT_SEARCH = "full_text_search"
    TRIGRAM_SIMILARITY = "trigram_similarity"
