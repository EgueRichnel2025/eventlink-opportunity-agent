"""Tests for the deployable API application factory and fail-closed boundary."""

import httpx
import pytest

from opportunity_agent.api.app import create_app
from opportunity_agent.configuration import AccessTokenSettings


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

            unauthenticated_review = await client.post(
                "/api/v1/admin/opportunity-page-reviews",
                json={
                    "rss_source_id": "00000000-0000-7000-8000-000000000101",
                    "source_item_id": "00000000-0000-7000-8000-000000000102",
                    "source_item_version": 1,
                    "provider_page_url": "https://provider.example.test/opportunity",
                },
            )
            assert unauthenticated_review.status_code == 401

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


def test_openapi_exposes_authorization_code_flow_for_swagger_pkce(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Swagger UI uses OAuth2 authorization code rather than manual bearer paste."""
    monkeypatch.setenv(
        "EVENTLINK_DATABASE_URL",
        "postgresql+psycopg://eventlink:test-only@127.0.0.1:1/eventlink",
    )
    app = create_app()
    schema = app.openapi()
    assert "/api/v1/admin/opportunity-page-reviews" in schema["paths"]
    schemes = schema["components"]["securitySchemes"]
    oauth = schemes["OAuth2AuthorizationCodeBearer"]
    assert oauth["type"] == "oauth2"
    assert "authorizationCode" in oauth["flows"]


def test_optional_oidc_authorization_urls_normalize_blank_values() -> None:
    """Empty Compose placeholders remain an unconfigured, fail-closed OIDC state."""
    settings = AccessTokenSettings(
        issuer=None,
        audience=None,
        jwks_url=None,
        authorization_url="",
        token_url="",
        client_id="",
    )

    assert settings.authorization_url is None
    assert settings.token_url is None
    assert settings.client_id is None
    assert settings.is_oauth_ui_configured is False


def test_oauth_ui_requires_complete_provider_and_client_configuration() -> None:
    """Swagger PKCE activates only when issuer, verifier and public client settings exist."""
    settings = AccessTokenSettings(
        issuer="https://identity.example.test",
        audience="eventlink-api",
        jwks_url="https://identity.example.test/oauth/v2/keys",
        authorization_url="https://identity.example.test/oauth/v2/authorize",
        token_url="https://identity.example.test/oauth/v2/token",
        client_id="eventlink-swagger-client",
    )

    assert settings.is_configured is True
    assert settings.is_oauth_ui_configured is True
