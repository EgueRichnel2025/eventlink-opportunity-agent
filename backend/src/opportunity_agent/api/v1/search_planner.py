"""Authenticated, side-effect-free search planning endpoint."""

from fastapi import APIRouter, Depends, HTTPException, status

from opportunity_agent.api.dependencies.opportunity_catalog import (
    require_opportunity_catalog_service_token,
)
from opportunity_agent.api.schemas.requests.search_plan import SearchPlanRequestBody
from opportunity_agent.api.schemas.responses.search_plan import (
    PlannedSearchQueryResponse,
    SearchPlanResponseBody,
)
from opportunity_agent.application.contracts.search_plan import SearchPlanRequest
from opportunity_agent.application.use_cases.discovery.plan_search import SearchPlanner

router = APIRouter(prefix="/api/v1/search", tags=["search-planner"])


@router.post(
    "/plan",
    response_model=SearchPlanResponseBody,
    dependencies=[Depends(require_opportunity_catalog_service_token)],
)
async def plan_search(request: SearchPlanRequestBody) -> SearchPlanResponseBody:
    """Return a bounded query plan; no search provider or external network is called."""
    try:
        plan = SearchPlanner().plan(
            SearchPlanRequest(
                intent=request.intent,
                categories=tuple(request.categories),
                topics=tuple(request.topics),
                keywords=tuple(request.keywords),
                geographic_scope=tuple(request.geographic_scope),
                topics_by_language={
                    language: tuple(terms) for language, terms in request.topics_by_language.items()
                },
                geographic_terms_by_language={
                    language: tuple(terms)
                    for language, terms in request.geographic_terms_by_language.items()
                },
                keywords_by_language={
                    language: tuple(terms)
                    for language, terms in request.keywords_by_language.items()
                },
                hard_constraints=tuple(request.hard_constraints),
                soft_preferences=tuple(request.soft_preferences),
                primary_language=request.primary_language,
                languages=tuple(request.languages),
                max_queries=request.max_queries,
                max_results_per_query=request.max_results_per_query,
            )
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error
    return SearchPlanResponseBody(
        plan_version=plan.plan_version,
        original_intent=plan.original_intent,
        primary_language=plan.primary_language,
        languages=list(plan.languages),
        categories=list(plan.categories),
        geographic_scope=list(plan.geographic_scope),
        hard_constraints=list(plan.hard_constraints),
        soft_preferences=list(plan.soft_preferences),
        unexpanded_categories=list(plan.unexpanded_categories),
        unexpanded_category_languages=list(plan.unexpanded_category_languages),
        languages_without_expansion=list(plan.languages_without_expansion),
        max_provider_calls=plan.max_provider_calls,
        max_results_per_query=plan.max_results_per_query,
        queries=[
            PlannedSearchQueryResponse(
                query_id=query.query_id,
                query=query.query,
                language=query.language,
                family=query.family,
                category=query.category,
                rationale=query.rationale,
                criteria_refs=list(query.criteria_refs),
                max_results=query.max_results,
            )
            for query in plan.queries
        ],
    )


__all__ = ["router"]
