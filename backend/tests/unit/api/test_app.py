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


@pytest.mark.asyncio
async def test_owner_supervision_page_and_assets_are_served_by_the_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "EVENTLINK_DATABASE_URL",
        "postgresql+psycopg://eventlink:test-only@127.0.0.1:1/eventlink",
    )
    app = create_app()
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            page = await client.get("/admin/match-resolution-cases/")
            script = await client.get("/admin/match-resolution-cases/app.js")
            stylesheet = await client.get("/admin/match-resolution-cases/styles.css")
            auth_config = await client.get("/api/v1/auth/owner-console-config")

        assert page.status_code == 200
        assert "Rapprochements" in page.text
        assert 'id="metricTotal"' in page.text
        assert 'id="queueError"' in page.text
        assert 'class="sidebar"' in page.text
        assert script.status_code == 200
        assert "Authorization" in script.text
        assert "localStorage" not in script.text
        assert "code_challenge_method" in script.text
        assert "code_verifier" in script.text
        assert "sessionStorage.setItem(OIDC_VERIFIER_KEY" in script.text
        assert "state.token = payload.access_token" in script.text
        assert "Authentification valide, mais file indisponible" in script.text
        assert "state.queueError.status === 500" in script.text
        assert "Données non disponibles" in script.text
        assert "Le schéma de la base doit être vérifié" in script.text
        assert 'name="referrer" content="no-referrer"' in page.text
        assert stylesheet.status_code == 200
        assert auth_config.status_code == 200
        assert auth_config.json() == {
            "enabled": False,
            "authorization_url": None,
            "token_url": None,
            "client_id": None,
            "scopes": [],
        }
        assert auth_config.headers["cache-control"] == "no-store"
        assert ".assessment-card.is-conflicting" in stylesheet.text
        assert ".assessment-card.is-missing" in stylesheet.text
        assert ".sidebar" in stylesheet.text
        assert ".metrics-grid" in stylesheet.text
        assert ".queue-error" in stylesheet.text
    finally:
        await app.state.database_engine.dispose()


@pytest.mark.asyncio
async def test_owner_console_auth_config_exposes_only_public_oidc_client_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "EVENTLINK_DATABASE_URL",
        "postgresql+psycopg://eventlink:test-only@127.0.0.1:1/eventlink",
    )
    monkeypatch.setenv("ACCESS_TOKEN_ISSUER", "https://identity.example.test")
    monkeypatch.setenv("ACCESS_TOKEN_AUDIENCE", "eventlink-api")
    monkeypatch.setenv("ACCESS_TOKEN_JWKS_URL", "https://identity.example.test/oauth/v2/keys")
    monkeypatch.setenv(
        "ACCESS_TOKEN_AUTHORIZATION_URL",
        "https://identity.example.test/oauth/v2/authorize",
    )
    monkeypatch.setenv("ACCESS_TOKEN_TOKEN_URL", "https://identity.example.test/oauth/v2/token")
    monkeypatch.setenv("ACCESS_TOKEN_CLIENT_ID", "public-client-id")
    monkeypatch.setenv("ACCESS_TOKEN_REQUIRED_SCOPES", '["eventlink:api"]')

    app = create_app()
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            response = await client.get("/api/v1/auth/owner-console-config")

        assert response.status_code == 200
        assert response.json() == {
            "enabled": True,
            "authorization_url": "https://identity.example.test/oauth/v2/authorize",
            "token_url": "https://identity.example.test/oauth/v2/token",
            "client_id": "public-client-id",
            "scopes": ["openid", "profile", "email", "eventlink:api"],
        }
        assert "issuer" not in response.json()
        assert "audience" not in response.json()
        assert "jwks_url" not in response.json()
        assert "client_secret" not in response.json()
        assert response.headers["cache-control"] == "no-store"
    finally:
        await app.state.database_engine.dispose()


@pytest.mark.asyncio
async def test_prometheus_endpoint_exposes_low_cardinality_http_metrics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The scrape endpoint exports route templates, not request-specific values."""
    monkeypatch.setenv(
        "EVENTLINK_DATABASE_URL",
        "postgresql+psycopg://eventlink:test-only@127.0.0.1:1/eventlink",
    )
    app = create_app()
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            live = await client.get("/health/live")
            private_path = await client.get("/api/v1/auth/owner-console-config?token=do-not-export")
            metrics = await client.get("/metrics")

        assert live.status_code == 200
        assert private_path.status_code == 200
        assert metrics.status_code == 200
        assert metrics.headers["cache-control"] == "no-store"
        assert "opportunity_agent_api_http_requests_total" in metrics.text
        assert "opportunity_agent_job_history_database_available 0.0" in metrics.text
        assert 'method="GET",route="/health/live",status_class="2xx"' in metrics.text
        assert 'route="/api/v1/auth/owner-console-config"' in metrics.text
        assert "do-not-export" not in metrics.text
        assert "token=" not in metrics.text
    finally:
        await app.state.database_engine.dispose()
