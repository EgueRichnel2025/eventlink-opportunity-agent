"""Authenticated HTTP contract tests for the side-effect-free Search Planner."""

import httpx
import pytest
from fastapi import FastAPI

from opportunity_agent.api.v1.search_planner import router as search_planner_router


async def send_plan(
    app: FastAPI,
    *,
    body: dict[str, object] | None = None,
    token: str | None = "valid-token",
) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
        return await client.post(
            "/api/v1/search/plan",
            headers=headers,
            json=(
                body
                if body is not None
                else {
                    "intent": "Bourses IA au Bénin",
                    "categories": ["scholarship"],
                    "topics": ["AI"],
                    "geographic_scope": ["Benin"],
                    "geographic_terms_by_language": {
                        "fr": ["Bénin"],
                        "en": ["Benin"],
                    },
                    "hard_constraints": ["fully funded"],
                    "primary_language": "fr",
                    "languages": ["fr", "en"],
                    "max_queries": 4,
                }
            ),
        )


def make_app() -> FastAPI:
    app = FastAPI()
    app.include_router(search_planner_router)
    app.state.opportunity_catalog_service_token = None
    return app


@pytest.mark.asyncio
async def test_authenticated_plan_route_returns_bounded_queries_without_provider_calls() -> None:
    response = await send_plan(make_app())

    assert response.status_code == 200
    payload = response.json()
    assert payload["plan_version"] == "search-plan-v1"
    assert payload["provider_calls_executed"] == 0
    assert payload["max_provider_calls"] == 4
    assert payload["unexpanded_categories"] == []
    assert payload["unexpanded_category_languages"] == []
    assert payload["languages_without_expansion"] == []
    assert len(payload["queries"]) == 3
    assert payload["queries"][1]["language"] == "fr"
    assert payload["queries"][2]["language"] == "en"
    assert "fully funded" in payload["queries"][1]["query"]
    assert payload["geographic_scope"] == ["Benin"]


@pytest.mark.asyncio
async def test_plan_route_requires_shared_service_token_when_configured() -> None:
    app = make_app()
    app.state.opportunity_catalog_service_token = "test-service-token-which-is-long-enough-32"

    response = await send_plan(app, token=None)

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_plan_route_rejects_invalid_or_unexpected_input() -> None:
    app = make_app()
    response = await send_plan(app, body={"intent": "   "})
    assert response.status_code == 422

    response = await send_plan(app, body={"intent": "Search", "extra": "not accepted"})
    assert response.status_code == 422

    response = await send_plan(app, body={"intent": "Search", "categories": ["made_up"]})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_plan_route_rejects_inconsistent_language_selection_and_oversized_queries() -> None:
    app = make_app()
    response = await send_plan(
        app,
        body={"intent": "Search", "primary_language": "fr", "languages": ["en"]},
    )
    assert response.status_code == 422

    response = await send_plan(
        app,
        body={
            "intent": "Search",
            "categories": ["scholarship"],
            "keywords": ["x" * 160, "y" * 160, "z" * 160],
            "hard_constraints": ["fully funded"],
        },
    )
    assert response.status_code == 422
