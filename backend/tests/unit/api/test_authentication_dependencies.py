"""HTTP-level tests for the fail-closed Bearer authentication boundary."""

from datetime import UTC, datetime
from typing import Annotated, Any

import httpx
import pytest
from fastapi import Depends, FastAPI

from opportunity_agent.api.dependencies import get_authenticated_actor
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    AccessTokenVerificationUnavailable,
    InvalidAccessToken,
)


class StubAccessTokenVerifier:
    """Deterministic verifier used only by this dependency test suite."""

    def __init__(self, result: AuthenticatedActor | Exception) -> None:
        self.result = result
        self.received_tokens: list[str] = []

    async def verify(self, access_token: str) -> AuthenticatedActor:
        self.received_tokens.append(access_token)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def create_app(verifier: Any | None = None) -> FastAPI:
    app = FastAPI()
    if verifier is not None:
        app.state.access_token_verifier = verifier

    @app.get("/protected")
    async def protected(
        actor: Annotated[AuthenticatedActor, Depends(get_authenticated_actor)],
    ) -> dict[str, str]:
        return {"actor": actor.audit_reference}

    return app


def verified_actor() -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer="https://identity.example.test",
        subject="owner-42",
        authenticated_at=datetime.now(UTC),
        authentication_method="test-verifier",
    )


@pytest.mark.asyncio
async def test_missing_bearer_credential_is_rejected_before_verifier_lookup() -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/protected")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["detail"] == "Bearer authentication is required."


@pytest.mark.asyncio
async def test_non_bearer_authorization_scheme_is_rejected() -> None:
    verifier = StubAccessTokenVerifier(verified_actor())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(verifier)),
        base_url="http://testserver",
    ) as client:
        response = await client.get(
            "/protected",
            headers={"Authorization": "Basic dXNlcjpwYXNz"},
        )

    assert response.status_code == 401
    assert verifier.received_tokens == []


@pytest.mark.asyncio
async def test_valid_bearer_is_passed_to_verifier_and_only_actor_is_exposed() -> None:
    actor = verified_actor()
    verifier = StubAccessTokenVerifier(actor)
    token = "opaque-test-token-do-not-log"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(verifier)),
        base_url="http://testserver",
    ) as client:
        response = await client.get(
            "/protected",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 200
    assert verifier.received_tokens == [token]
    assert response.json() == {"actor": actor.audit_reference}
    assert token not in response.text


@pytest.mark.asyncio
async def test_invalid_token_returns_generic_401_without_verifier_details() -> None:
    verifier = StubAccessTokenVerifier(InvalidAccessToken())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(verifier)),
        base_url="http://testserver",
    ) as client:
        response = await client.get(
            "/protected",
            headers={"Authorization": "Bearer invalid-token"},
        )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["detail"] == "The access token is invalid or expired."
    assert "signature" not in response.text.lower()


@pytest.mark.asyncio
async def test_verifier_outage_returns_503_not_false_401() -> None:
    verifier = StubAccessTokenVerifier(AccessTokenVerificationUnavailable())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(verifier)),
        base_url="http://testserver",
    ) as client:
        response = await client.get(
            "/protected",
            headers={"Authorization": "Bearer token"},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == "Authentication service is temporarily unavailable."


@pytest.mark.asyncio
async def test_missing_verifier_fails_closed_with_503() -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()),
        base_url="http://testserver",
    ) as client:
        response = await client.get(
            "/protected",
            headers={"Authorization": "Bearer token"},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == "Authentication service is not configured."
