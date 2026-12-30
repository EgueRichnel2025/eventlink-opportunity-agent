"""HTTP response schemas for reproducible search plans."""

from pydantic import BaseModel, ConfigDict


class PlannedSearchQueryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query_id: str
    query: str
    language: str
    family: str
    category: str | None
    rationale: str
    criteria_refs: list[str]
    max_results: int


class SearchPlanResponseBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_version: str
    original_intent: str
    primary_language: str
    languages: list[str]
    categories: list[str]
    geographic_scope: list[str]
    hard_constraints: list[str]
    soft_preferences: list[str]
    unexpanded_categories: list[str]
    unexpanded_category_languages: list[str]
    languages_without_expansion: list[str]
    max_provider_calls: int
    max_results_per_query: int
    provider_calls_executed: int = 0
    queries: list[PlannedSearchQueryResponse]


__all__ = ["PlannedSearchQueryResponse", "SearchPlanResponseBody"]
