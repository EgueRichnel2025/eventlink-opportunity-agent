"""Provider-neutral contracts for deterministic, bounded search planning."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

SUPPORTED_LANGUAGES = frozenset({"fr", "en"})
SUPPORTED_CATEGORIES = frozenset(
    {
        "scholarship",
        "internship",
        "training",
        "hackathon",
        "funding",
        "event",
        "professional_opportunity",
        "learning_resource",
    }
)


def _clean_terms(values: tuple[str, ...], *, field_name: str, limit: int) -> tuple[str, ...]:
    if len(values) > limit:
        raise ValueError(f"{field_name} cannot contain more than {limit} entries.")
    normalized: list[str] = []
    seen: set[str] = set()
    for value in values:
        term = " ".join(value.split())
        if not term or len(term) > 160:
            raise ValueError(f"{field_name} entries must contain between 1 and 160 characters.")
        key = term.casefold()
        if key not in seen:
            normalized.append(term)
            seen.add(key)
    return tuple(normalized)


@dataclass(frozen=True, slots=True)
class SearchPlanRequest:
    """Structured search intent supplied by EventLink or an Agent workflow.

    `geographic_scope` describes the intended geography, while
    `geographic_terms_by_language` contains only literal terms to put in queries.
    They are kept separate from eligibility and audience constraints.
    """

    intent: str
    categories: tuple[str, ...] = ()
    topics: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    geographic_scope: tuple[str, ...] = ()
    topics_by_language: Mapping[str, tuple[str, ...]] = field(
        default_factory=lambda: dict[str, tuple[str, ...]]()
    )
    geographic_terms_by_language: Mapping[str, tuple[str, ...]] = field(
        default_factory=lambda: dict[str, tuple[str, ...]]()
    )
    keywords_by_language: Mapping[str, tuple[str, ...]] = field(
        default_factory=lambda: dict[str, tuple[str, ...]]()
    )
    hard_constraints: tuple[str, ...] = ()
    soft_preferences: tuple[str, ...] = ()
    primary_language: str = "fr"
    languages: tuple[str, ...] = ("fr", "en")
    max_queries: int = 8
    max_results_per_query: int = 10

    def __post_init__(self) -> None:
        intent = " ".join(self.intent.split())
        if not intent or len(intent) > 1000:
            raise ValueError("Search intent must contain between 1 and 1000 characters.")
        object.__setattr__(self, "intent", intent)

        categories = tuple(dict.fromkeys(self.categories))
        if len(categories) > 8 or any(
            category not in SUPPORTED_CATEGORIES for category in categories
        ):
            raise ValueError("Search categories must be supported normalized category identifiers.")
        object.__setattr__(self, "categories", categories)

        for name, limit in (
            ("topics", 10),
            ("keywords", 12),
            ("geographic_scope", 10),
            ("hard_constraints", 10),
            ("soft_preferences", 10),
        ):
            object.__setattr__(
                self,
                name,
                _clean_terms(getattr(self, name), field_name=name, limit=limit),
            )

        languages = tuple(dict.fromkeys(self.languages))
        if (
            not languages
            or len(languages) > 2
            or any(language not in SUPPORTED_LANGUAGES for language in languages)
        ):
            raise ValueError("Search languages must contain one or both of 'fr' and 'en'.")
        if self.primary_language not in languages:
            raise ValueError("Primary language must be included in the selected search languages.")
        object.__setattr__(self, "languages", languages)

        if type(self.max_queries) is not int or not 1 <= self.max_queries <= 12:
            raise ValueError("Search plan query budget must be between 1 and 12.")
        if type(self.max_results_per_query) is not int or not 1 <= self.max_results_per_query <= 20:
            raise ValueError("Per-query result limit must be between 1 and 20.")

        for mapping_name in (
            "topics_by_language",
            "geographic_terms_by_language",
            "keywords_by_language",
        ):
            raw_mapping = getattr(self, mapping_name)
            normalized_mapping: dict[str, tuple[str, ...]] = {}
            for language, values in raw_mapping.items():
                if language not in languages:
                    raise ValueError(
                        f"{mapping_name} contains a language not selected for this plan."
                    )
                normalized_mapping[language] = _clean_terms(
                    values,
                    field_name=f"{mapping_name}.{language}",
                    limit=10,
                )
            object.__setattr__(self, mapping_name, MappingProxyType(normalized_mapping))


@dataclass(frozen=True, slots=True)
class PlannedSearchQuery:
    """One deterministic query, with language and criteria provenance."""

    query_id: str
    query: str
    language: str
    family: str
    category: str | None
    rationale: str
    criteria_refs: tuple[str, ...]
    max_results: int


@dataclass(frozen=True, slots=True)
class SearchPlan:
    """Immutable bounded plan; it is not evidence that any source was queried."""

    plan_version: str
    original_intent: str
    primary_language: str
    languages: tuple[str, ...]
    categories: tuple[str, ...]
    geographic_scope: tuple[str, ...]
    hard_constraints: tuple[str, ...]
    soft_preferences: tuple[str, ...]
    unexpanded_categories: tuple[str, ...]
    unexpanded_category_languages: tuple[str, ...]
    languages_without_expansion: tuple[str, ...]
    max_provider_calls: int
    max_results_per_query: int
    queries: tuple[PlannedSearchQuery, ...]


__all__ = [
    "PlannedSearchQuery",
    "SearchPlan",
    "SearchPlanRequest",
    "SUPPORTED_CATEGORIES",
    "SUPPORTED_LANGUAGES",
]
