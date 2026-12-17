"""Tests for the deployable API application factory and fail-closed boundary."""

import httpx
import pytest

from opportunity_agent.api.app import create_app


@pytest.mark.asyncio
async def test_api_liveness_and_unconfigured_oidc_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The API can report liveness without accepting unverified bearer identities."""
    monkeypatch.setenv(
        "EVENTLINK_DATABASE_URL",
        "postgresql+psycopg://eventlink:test-only@127.0.0.1:1/eventlink",
    )
    for name in (
        "ACCESS_TOKEN_ISSUER",
        "ACCESS_TOKEN_AUDIENCE",
        "ACCESS_TOKEN_JWKS_URL",
        "SOURCE_GOVERNANCE_OWNER_ISSUER",
        "SOURCE_GOVERNANCE_OWNER_SUBJECT",
    ):
        monkeypatch.delenv(name, raising=False)

    app = create_app()
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            live = await client.get("/health/live")
            assert live.status_code == 200
            assert live.json() == {"status": "ok"}

            unauthenticated = await client.post(
                "/api/v1/admin/sources",
                json={
                    "source_name": "Unconfigured source",
                    "change_reason": "Authentication boundary test.",
                },
            )
            assert unauthenticated.status_code == 401

            unverified = await client.post(
                "/api/v1/admin/sources",
                headers={"Authorization": "Bearer not-a-real-token"},
                json={
                    "source_name": "Unconfigured source",
                    "change_reason": "Authentication boundary test.",
                },
            )
            assert unverified.status_code == 503
            assert unverified.json()["detail"] == "Authentication service is not configured."
    finally:
        await app.state.database_engine.dispose()
