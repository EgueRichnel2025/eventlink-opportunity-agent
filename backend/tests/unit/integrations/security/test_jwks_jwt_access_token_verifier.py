"""Cryptographic and JWKS lifecycle tests for the JWT access-token adapter."""

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    AccessTokenVerificationUnavailable,
    InvalidAccessToken,
)
from opportunity_agent.integrations.security import JwksJwtAccessTokenVerifier

ISSUER = "https://identity.example.test/realms/eventlink"
AUDIENCE = "eventlink-opportunity-api"
JWKS_URL = "https://identity.example.test/realms/eventlink/protocol/openid-connect/certs"
NOW = int(datetime.now(UTC).timestamp())


def make_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def public_jwk(private_key: rsa.RSAPrivateKey, kid: str) -> dict[str, str]:
    value = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
    value.update({"kid": kid, "alg": "RS256", "use": "sig", "key_ops": ["verify"]})
    return value


def make_token(
    private_key: rsa.RSAPrivateKey,
    *,
    kid: str = "key-1",
    issuer: str = ISSUER,
    audience: str | list[str] = AUDIENCE,
    expires_at: int = NOW + 300,
    not_before: int | None = NOW - 10,
    subject: str = "project-owner-42",
    headers: dict[str, Any] | None = None,
) -> str:
    payload: dict[str, Any] = {
        "iss": issuer,
        "aud": audience,
        "sub": subject,
        "exp": expires_at,
        "iat": NOW,
    }
    if not_before is not None:
        payload["nbf"] = not_before
    token_headers = {"kid": kid, "typ": "JWT"}
    if headers:
        token_headers.update(headers)
    return jwt.encode(payload, private_key, algorithm="RS256", headers=token_headers)


def create_verifier(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    cache_ttl_seconds: int = 300,
    unknown_kid_refresh_interval_seconds: int = 30,
    required_scopes: tuple[str, ...] = (),
) -> tuple[JwksJwtAccessTokenVerifier, httpx.AsyncClient]:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    verifier = JwksJwtAccessTokenVerifier(
        issuer=ISSUER,
        audience=AUDIENCE,
        jwks_url=JWKS_URL,
        algorithms=("RS256",),
        cache_ttl_seconds=cache_ttl_seconds,
        unknown_kid_refresh_interval_seconds=unknown_kid_refresh_interval_seconds,
        leeway_seconds=0,
        required_scopes=required_scopes,
        http_client=client,
    )
    return verifier, client


def jwks_response(*keys: dict[str, str]) -> httpx.Response:
    return httpx.Response(200, json={"keys": list(keys)})


@pytest.mark.asyncio
async def test_valid_token_returns_only_verified_issuer_and_subject() -> None:
    private_key = make_key()
    key = public_jwk(private_key, "key-1")
    verifier, client = create_verifier(lambda _request: jwks_response(key))
    try:
        actor = await verifier.verify(make_token(private_key))
    finally:
        await client.aclose()

    assert isinstance(actor, AuthenticatedActor)
    assert actor.issuer == ISSUER
    assert actor.subject == "project-owner-42"
    assert actor.authentication_method == "jwt-jwks:RS256"
    assert actor.authenticated_at.tzinfo is UTC


@pytest.mark.asyncio
async def test_es256_token_is_supported_when_explicitly_allowlisted() -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(private_key.public_key()))
    public_key.update({"kid": "ec-key", "alg": "ES256", "use": "sig", "key_ops": ["verify"]})
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _request: jwks_response(public_key))
    )
    verifier = JwksJwtAccessTokenVerifier(
        issuer=ISSUER,
        audience=AUDIENCE,
        jwks_url=JWKS_URL,
        algorithms=("ES256",),
        leeway_seconds=0,
        http_client=client,
    )
    token = jwt.encode(
        {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": "ec-subject",
            "exp": NOW + 300,
            "iat": NOW,
        },
        private_key,
        algorithm="ES256",
        headers={"kid": "ec-key", "typ": "JWT"},
    )
    try:
        actor = await verifier.verify(token)
    finally:
        await client.aclose()

    assert actor.subject == "ec-subject"
    assert actor.authentication_method == "jwt-jwks:ES256"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "token_kwargs",
    [
        {"issuer": "https://attacker.example.test"},
        {"audience": "another-api"},
        {"expires_at": NOW - 120},
        {"not_before": NOW + 120},
        {"subject": " "},
    ],
)
async def test_invalid_registered_claims_are_rejected(token_kwargs: dict[str, Any]) -> None:
    private_key = make_key()
    key = public_jwk(private_key, "key-1")
    verifier, client = create_verifier(lambda _request: jwks_response(key))
    try:
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(make_token(private_key, **token_kwargs))
    finally:
        await client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("missing_claim", ["exp", "iss", "aud", "sub"])
async def test_required_registered_claims_cannot_be_omitted(missing_claim: str) -> None:
    private_key = make_key()
    key = public_jwk(private_key, "key-1")
    verifier, client = create_verifier(lambda _request: jwks_response(key))
    payload: dict[str, Any] = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "project-owner-42",
        "exp": NOW + 300,
        "iat": NOW,
    }
    payload.pop(missing_claim)
    token = jwt.encode(
        payload, private_key, algorithm="RS256", headers={"kid": "key-1", "typ": "JWT"}
    )
    try:
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(token)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_not_before_is_checked_when_present_and_with_zero_leeway() -> None:
    private_key = make_key()
    key = public_jwk(private_key, "key-1")
    verifier, client = create_verifier(lambda _request: jwks_response(key))
    token = make_token(private_key, not_before=NOW + 60)
    try:
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(token)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_non_jwt_jose_type_is_rejected() -> None:
    private_key = make_key()
    key = public_jwk(private_key, "key-1")
    verifier, client = create_verifier(lambda _request: jwks_response(key))
    token = jwt.encode(
        {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": "project-owner-42",
            "exp": NOW + 300,
            "iat": NOW,
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "key-1", "typ": "ID"},
    )
    try:
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(token)
    finally:
        await client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "scope_claim",
    [
        {"scope": "openid source:governance:write profile"},
        {"scp": ["openid", "source:governance:write"]},
    ],
)
async def test_configured_scopes_accept_standard_scope_claim_shapes(
    scope_claim: dict[str, Any],
) -> None:
    private_key = make_key()
    key = public_jwk(private_key, "key-1")
    verifier, client = create_verifier(
        lambda _request: jwks_response(key),
        required_scopes=("source:governance:write",),
    )
    payload: dict[str, Any] = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "project-owner-42",
        "exp": NOW + 300,
        "iat": NOW,
        **scope_claim,
    }
    token = jwt.encode(
        payload, private_key, algorithm="RS256", headers={"kid": "key-1", "typ": "JWT"}
    )
    try:
        actor = await verifier.verify(token)
    finally:
        await client.aclose()

    assert actor.subject == "project-owner-42"


@pytest.mark.asyncio
async def test_zitadel_project_audience_scope_is_verified_through_aud() -> None:
    private_key = make_key()
    key = public_jwk(private_key, "key-1")
    audience_scope = f"urn:zitadel:iam:org:project:id:{AUDIENCE}:aud"
    verifier, client = create_verifier(
        lambda _request: jwks_response(key), required_scopes=(audience_scope,)
    )
    token = make_token(private_key, audience=[AUDIENCE, "eventlink-backend-client"])
    try:
        actor = await verifier.verify(token)
    finally:
        await client.aclose()
    assert actor.subject == "project-owner-42"


@pytest.mark.asyncio
async def test_zitadel_audience_scope_for_another_project_is_rejected() -> None:
    private_key = make_key()
    key = public_jwk(private_key, "key-1")
    wrong_project_scope = "urn:zitadel:iam:org:project:id:another-project:aud"
    verifier, client = create_verifier(
        lambda _request: jwks_response(key), required_scopes=(wrong_project_scope,)
    )
    try:
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(make_token(private_key))
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_missing_required_scope_is_rejected() -> None:
    private_key = make_key()
    key = public_jwk(private_key, "key-1")
    verifier, client = create_verifier(
        lambda _request: jwks_response(key),
        required_scopes=("source:governance:write",),
    )
    token = make_token(private_key)
    try:
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(token)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_wrong_signature_is_rejected_even_with_a_known_key_id() -> None:
    trusted_key = make_key()
    attacker_key = make_key()
    key = public_jwk(trusted_key, "key-1")
    verifier, client = create_verifier(lambda _request: jwks_response(key))
    try:
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(make_token(attacker_key, kid="key-1"))
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_unapproved_algorithm_and_remote_key_headers_are_rejected_before_fetch() -> None:
    private_key = make_key()
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return jwks_response(public_jwk(private_key, "key-1"))

    verifier, client = create_verifier(handler)
    try:
        hs_token = jwt.encode(
            {"iss": ISSUER, "aud": AUDIENCE, "sub": "x", "exp": NOW + 300},
            "x" * 32,
            algorithm="HS256",
            headers={"kid": "key-1"},
        )
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(hs_token)
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(
                make_token(private_key, headers={"jku": "https://evil.test/jwks"})
            )
    finally:
        await client.aclose()

    assert requests == []


@pytest.mark.asyncio
async def test_key_rotation_refreshes_jwks_for_an_unknown_kid() -> None:
    first_key = make_key()
    second_key = make_key()
    active_keys = [public_jwk(first_key, "key-1")]
    request_count = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        return jwks_response(*active_keys)

    verifier, client = create_verifier(handler)
    try:
        first_actor = await verifier.verify(make_token(first_key, kid="key-1"))
        active_keys[:] = [public_jwk(second_key, "key-2")]
        second_actor = await verifier.verify(make_token(second_key, kid="key-2"))
    finally:
        await client.aclose()

    assert first_actor.subject == second_actor.subject == "project-owner-42"
    assert request_count == 2


@pytest.mark.asyncio
async def test_unknown_kid_refresh_is_throttled_to_prevent_fetch_amplification() -> None:
    trusted_key = make_key()
    request_count = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        return jwks_response(public_jwk(trusted_key, "key-1"))

    verifier, client = create_verifier(handler)
    try:
        await verifier.verify(make_token(trusted_key, kid="key-1"))
        unknown_token = make_token(trusted_key, kid="unknown-kid")
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(unknown_token)
        with pytest.raises(InvalidAccessToken):
            await verifier.verify(unknown_token)
    finally:
        await client.aclose()

    assert request_count == 2


@pytest.mark.asyncio
async def test_jwks_outage_returns_verification_unavailable() -> None:
    private_key = make_key()
    verifier, client = create_verifier(
        lambda _request: httpx.Response(503, json={"error": "temporarily unavailable"})
    )
    try:
        with pytest.raises(AccessTokenVerificationUnavailable):
            await verifier.verify(make_token(private_key))
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_jwks_redirect_is_not_followed() -> None:
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        return httpx.Response(302, headers={"Location": "https://other.example.test/jwks"})

    private_key = make_key()
    verifier, client = create_verifier(handler)
    try:
        with pytest.raises(AccessTokenVerificationUnavailable):
            await verifier.verify(make_token(private_key))
    finally:
        await client.aclose()

    assert requests == [JWKS_URL]


@pytest.mark.asyncio
async def test_malformed_or_ambiguous_jwks_fails_closed() -> None:
    private_key = make_key()
    duplicated = public_jwk(private_key, "duplicate")
    verifier, client = create_verifier(
        lambda _request: jwks_response(duplicated, duplicated.copy())
    )
    try:
        with pytest.raises(AccessTokenVerificationUnavailable):
            await verifier.verify(make_token(private_key, kid="duplicate"))
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_expired_cache_does_not_use_stale_keys_when_jwks_is_unreachable() -> None:
    private_key = make_key()
    key = public_jwk(private_key, "key-1")
    request_count = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        if request_count == 1:
            return jwks_response(key)
        return httpx.Response(503)

    verifier, client = create_verifier(handler, cache_ttl_seconds=1)
    try:
        token = make_token(private_key)
        await verifier.verify(token)
        verifier._fetched_at = time.monotonic() - 2
        with pytest.raises(AccessTokenVerificationUnavailable):
            await verifier.verify(token)
    finally:
        await client.aclose()

    assert request_count == 2


@pytest.mark.asyncio
async def test_oversized_jwks_document_is_rejected_while_streaming() -> None:
    private_key = make_key()
    oversized_body = b'{"keys":[]}' + b" " * 1_048_577
    verifier, client = create_verifier(lambda _request: httpx.Response(200, content=oversized_body))
    try:
        with pytest.raises(AccessTokenVerificationUnavailable):
            await verifier.verify(make_token(private_key))
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_oversized_token_is_rejected_without_network_call() -> None:
    requests: list[httpx.Request] = []
    verifier, client = create_verifier(
        lambda request: requests.append(request) or httpx.Response(200, json={"keys": []})
    )
    try:
        with pytest.raises(InvalidAccessToken):
            await verifier.verify("x" * 16_385)
    finally:
        await client.aclose()

    assert requests == []
