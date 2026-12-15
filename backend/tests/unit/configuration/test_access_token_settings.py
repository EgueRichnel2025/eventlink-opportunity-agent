"""Configuration tests for external JWT/JWKS verification."""

import pytest
from pydantic import ValidationError

from opportunity_agent.configuration import AccessTokenSettings


def clear_access_token_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "ACCESS_TOKEN_ISSUER",
        "ACCESS_TOKEN_AUDIENCE",
        "ACCESS_TOKEN_JWKS_URL",
        "ACCESS_TOKEN_ALGORITHMS",
        "ACCESS_TOKEN_CACHE_TTL_SECONDS",
        "ACCESS_TOKEN_UNKNOWN_KID_REFRESH_INTERVAL_SECONDS",
        "ACCESS_TOKEN_REQUEST_TIMEOUT_SECONDS",
        "ACCESS_TOKEN_LEEWAY_SECONDS",
        "ACCESS_TOKEN_TOKEN_TYPE_CLAIM",
        "ACCESS_TOKEN_EXPECTED_TOKEN_TYPE",
    ):
        monkeypatch.delenv(name, raising=False)


def test_identity_provider_coordinates_are_unconfigured_by_default() -> None:
    settings = AccessTokenSettings()

    assert settings.is_configured is False
    with pytest.raises(ValueError, match="ACCESS_TOKEN_ISSUER"):
        settings.create_verifier()


def test_complete_keycloak_compatible_coordinates_create_a_verifier(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_access_token_environment(monkeypatch)
    monkeypatch.setenv("ACCESS_TOKEN_ISSUER", "https://sso.example.test/realms/eventlink")
    monkeypatch.setenv("ACCESS_TOKEN_AUDIENCE", "eventlink-opportunity-api")
    monkeypatch.setenv(
        "ACCESS_TOKEN_JWKS_URL",
        "https://sso.example.test/realms/eventlink/protocol/openid-connect/certs",
    )

    settings = AccessTokenSettings()
    verifier = settings.create_verifier()

    assert settings.is_configured is True
    assert settings.algorithms == ("RS256",)
    assert verifier is not None


def test_local_http_is_allowed_only_for_loopback_development() -> None:
    settings = AccessTokenSettings(
        issuer="http://localhost:8080/realms/eventlink",
        audience="eventlink-opportunity-api",
        jwks_url="http://localhost:8080/realms/eventlink/protocol/openid-connect/certs",
    )

    assert settings.is_configured is True


def test_non_loopback_http_issuer_is_rejected() -> None:
    with pytest.raises(ValidationError, match="must use HTTPS"):
        AccessTokenSettings(
            issuer="http://sso.example.test/realms/eventlink",
            audience="eventlink-opportunity-api",
            jwks_url="https://sso.example.test/realms/eventlink/certs",
        )


def test_non_loopback_http_jwks_is_rejected() -> None:
    with pytest.raises(ValidationError, match="must use HTTPS"):
        AccessTokenSettings(
            issuer="https://sso.example.test/realms/eventlink",
            audience="eventlink-opportunity-api",
            jwks_url="http://sso.example.test/realms/eventlink/certs",
        )


@pytest.mark.parametrize("algorithm", ["HS256", "none", "RS512"])
def test_unapproved_jwt_algorithms_are_rejected(algorithm: str) -> None:
    with pytest.raises(ValidationError, match="Only RS256 and ES256"):
        AccessTokenSettings(algorithms=(algorithm,))


def test_keycloak_rs256_allowlist_is_supported() -> None:
    settings = AccessTokenSettings(algorithms=("RS256",))

    assert settings.algorithms == ("RS256",)


def test_invalid_cache_and_timeout_bounds_are_rejected() -> None:
    with pytest.raises(ValidationError):
        AccessTokenSettings(cache_ttl_seconds=0)
    with pytest.raises(ValidationError):
        AccessTokenSettings(request_timeout_seconds=0)
    with pytest.raises(ValidationError):
        AccessTokenSettings(leeway_seconds=121)


def test_required_scopes_are_normalized_and_deduplicated() -> None:
    settings = AccessTokenSettings(
        required_scopes=("source:governance:write", " source:governance:write ", "openid")
    )

    assert settings.required_scopes == ("source:governance:write", "openid")


def test_required_scopes_reject_empty_or_whitespace_containing_values() -> None:
    with pytest.raises(ValidationError):
        AccessTokenSettings(required_scopes=("",))
    with pytest.raises(ValidationError):
        AccessTokenSettings(required_scopes=("scope with spaces",))
