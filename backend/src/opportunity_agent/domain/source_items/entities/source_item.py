"""Versioned normalized publication that remains distinct from an opportunity."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, datetime

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.shared.value_objects.language_code import LanguageCode
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance

_SHA256 = re.compile(r"^[a-fA-F0-9]{64}$")
_MEDIA_TYPE = re.compile(r"^[a-z0-9!#$&^_.+-]+/[a-z0-9!#$&^_.+-]+$")
TemporalPoint = date | datetime


@dataclass(frozen=True, slots=True)
class CompletenessAssessment:
    """Explicitly recorded missing fields, truncation, and parsing limitations."""

    missing_fields: frozenset[str] = frozenset()
    is_truncated: bool = False
    limitations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        missing = frozenset(value.strip() for value in self.missing_fields)
        limitations = tuple(value.strip() for value in self.limitations)
        if any(not value for value in missing) or any(not value for value in limitations):
            raise InvalidValueObject("Completeness fields and limitations must not be blank.")
        object.__setattr__(self, "missing_fields", missing)
        object.__setattr__(self, "limitations", limitations)


@dataclass(frozen=True, slots=True)
class SourceItem:
    """One source publication with stable identity and explicit content version."""

    source_item_id: EntityId
    identity: SourceIdentity
    provenance: SourceProvenance
    content_fingerprint: str | None
    retrieved_at: datetime
    version: int = 1
    title: str | None = None
    snippet: str | None = None
    normalized_text: str | None = None
    author_label: str | None = None
    raw_content_ref: str | None = None
    content_type: str | None = None
    language: LanguageCode | None = None
    published_at: TemporalPoint | None = None
    source_updated_at: TemporalPoint | None = None
    completeness: CompletenessAssessment = CompletenessAssessment()

    def __post_init__(self) -> None:
        if self.identity.source_id != self.provenance.source_id:
            raise InvariantViolation(
                "SOURCE_PROVENANCE_MISMATCH",
                "Source item identity and provenance must refer to the same source.",
            )
        if self.retrieved_at.tzinfo is None or self.retrieved_at.utcoffset() is None:
            raise InvalidValueObject("Source item retrieval timestamp must be timezone-aware.")
        if type(self.version) is not int or self.version < 1:
            raise InvalidValueObject("Source item version must be a positive integer.")
        if self.content_fingerprint is not None:
            fingerprint = self.content_fingerprint.lower()
            if not _SHA256.fullmatch(fingerprint):
                raise InvalidValueObject(
                    "Content fingerprint must be a SHA-256 hexadecimal digest."
                )
            object.__setattr__(self, "content_fingerprint", fingerprint)
        for field in ("title", "snippet", "normalized_text", "author_label", "raw_content_ref"):
            value = getattr(self, field)
            if value is not None:
                normalized = value.strip()
                object.__setattr__(self, field, normalized or None)
        if self.content_type is not None:
            media_type = self.content_type.strip().lower()
            if not _MEDIA_TYPE.fullmatch(media_type):
                raise InvalidValueObject("Content type must be an explicit MIME media type.")
            object.__setattr__(self, "content_type", media_type)
        for field in ("published_at", "source_updated_at"):
            value = getattr(self, field)
            if isinstance(value, datetime) and (value.tzinfo is None or value.utcoffset() is None):
                raise InvalidValueObject(f"{field} must be timezone-aware when it is a datetime.")

    @classmethod
    def create(
        cls,
        *,
        identity: SourceIdentity,
        provenance: SourceProvenance,
        content_fingerprint: str | None,
        title: str | None = None,
        snippet: str | None = None,
        normalized_text: str | None = None,
        author_label: str | None = None,
        raw_content_ref: str | None = None,
        content_type: str | None = None,
        language: LanguageCode | None = None,
        published_at: TemporalPoint | None = None,
        source_updated_at: TemporalPoint | None = None,
        completeness: CompletenessAssessment | None = None,
    ) -> SourceItem:
        """Create a new publication identity with its first content version."""
        return cls(
            source_item_id=new_entity_id(),
            identity=identity,
            provenance=provenance,
            content_fingerprint=content_fingerprint,
            retrieved_at=provenance.retrieved_at,
            title=title,
            snippet=snippet,
            normalized_text=normalized_text,
            author_label=author_label,
            raw_content_ref=raw_content_ref,
            content_type=content_type,
            language=language,
            published_at=published_at,
            source_updated_at=source_updated_at,
            completeness=completeness or CompletenessAssessment(),
        )

    def revise(
        self,
        *,
        identity: SourceIdentity,
        provenance: SourceProvenance,
        content_fingerprint: str,
        title: str | None,
        snippet: str | None,
        normalized_text: str | None,
        author_label: str | None,
        raw_content_ref: str | None,
        content_type: str | None,
        language: LanguageCode | None,
        published_at: TemporalPoint | None,
        source_updated_at: TemporalPoint | None,
        completeness: CompletenessAssessment,
    ) -> SourceItem:
        """Create a new version only when continuity and a changed fingerprint are proven.

        An identical fingerprint returns this object. The caller should persist
        the new fetch as a separate observation instead of inventing a version.
        """
        if not self.identity.identifies_same_publication(identity):
            raise InvariantViolation(
                "SOURCE_ITEM_IDENTITY_CHANGED",
                "A source item revision must preserve its source-scoped identity.",
            )
        if provenance.source_id != self.identity.source_id:
            raise InvariantViolation(
                "SOURCE_PROVENANCE_MISMATCH",
                "Source item revision provenance must refer to the original source.",
            )
        if provenance.source_id != self.identity.source_id:
            raise InvariantViolation(
                "SOURCE_PROVENANCE_MISMATCH",
                "Source item revision provenance must refer to the original source.",
            )
        if self.content_fingerprint is None:
            raise InvariantViolation(
                "SOURCE_ITEM_FINGERPRINT_MISSING",
                "A source item without a prior fingerprint cannot be version-compared safely.",
            )
        if not _SHA256.fullmatch(content_fingerprint):
            raise InvalidValueObject("Content fingerprint must be a SHA-256 hexadecimal digest.")
        normalized_fingerprint = content_fingerprint.lower()
        if normalized_fingerprint == self.content_fingerprint:
            return self
        return replace(
            self,
            provenance=provenance,
            retrieved_at=provenance.retrieved_at,
            content_fingerprint=normalized_fingerprint,
            version=self.version + 1,
            title=title,
            snippet=snippet,
            normalized_text=normalized_text,
            author_label=author_label,
            raw_content_ref=raw_content_ref,
            content_type=content_type,
            language=language,
            published_at=published_at,
            source_updated_at=source_updated_at,
            completeness=completeness,
        )
