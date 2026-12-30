"""Validated HTTP input for the deterministic Search Planner."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from opportunity_agent.application.contracts.search_plan import (
    SUPPORTED_CATEGORIES,
    SUPPORTED_LANGUAGES,
)


class SearchPlanRequestBody(BaseModel):
    """Structured user intent; no provider operation is performed by this endpoint."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    intent: Annotated[str, Field(min_length=1, max_length=1000)]
    categories: list[str] = Field(default_factory=list, max_length=8)
    topics: list[Annotated[str, Field(min_length=1, max_length=160)]] = Field(
        default_factory=list, max_length=10
    )
    keywords: list[Annotated[str, Field(min_length=1, max_length=160)]] = Field(
        default_factory=list, max_length=12
    )
    geographic_scope: list[Annotated[str, Field(min_length=1, max_length=160)]] = Field(
        default_factory=list, max_length=10
    )
    topics_by_language: dict[str, list[Annotated[str, Field(min_length=1, max_length=160)]]] = (
        Field(default_factory=dict)
    )
    geographic_terms_by_language: dict[
        str, list[Annotated[str, Field(min_length=1, max_length=160)]]
    ] = Field(default_factory=dict)
    keywords_by_language: dict[str, list[Annotated[str, Field(min_length=1, max_length=160)]]] = (
        Field(default_factory=dict)
    )
    hard_constraints: list[Annotated[str, Field(min_length=1, max_length=160)]] = Field(
        default_factory=list, max_length=10
    )
    soft_preferences: list[Annotated[str, Field(min_length=1, max_length=160)]] = Field(
        default_factory=list, max_length=10
    )
    primary_language: str = "fr"
    languages: list[str] = Field(default_factory=lambda: ["fr", "en"], min_length=1, max_length=2)
    max_queries: Annotated[int, Field(ge=1, le=12)] = 8
    max_results_per_query: Annotated[int, Field(ge=1, le=20)] = 10

    @model_validator(mode="after")
    def validate_language_selection(self) -> SearchPlanRequestBody:
        if any(language not in SUPPORTED_LANGUAGES for language in self.languages):
            raise ValueError("Search languages must be French (fr), English (en), or both.")
        if any(category not in SUPPORTED_CATEGORIES for category in self.categories):
            raise ValueError("Search categories must be supported normalized category identifiers.")
        if self.primary_language not in SUPPORTED_LANGUAGES:
            raise ValueError("Primary language must be French (fr) or English (en).")
        if self.primary_language not in self.languages:
            raise ValueError("Primary language must be included in selected languages.")
        if not set(self.topics_by_language).issubset(self.languages):
            raise ValueError("Localized topics use a language not selected for this plan.")
        if not set(self.geographic_terms_by_language).issubset(self.languages):
            raise ValueError("Geographic query terms use a language not selected for this plan.")
        if not set(self.keywords_by_language).issubset(self.languages):
            raise ValueError("Localized keywords use a language not selected for this plan.")
        return self


__all__ = ["SearchPlanRequestBody"]
