"""Configuration for verifying signed access tokens from an OIDC issuer."""

from urllib.parse import urlparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from opportunity_agent.integrations.security.jwks_jwt_access_token_verifier import (
    JwksJwtAccessTokenVerifier,
)


class AccessTokenSettings(BaseSettings):
    """JWT/JWKS verification settings loaded from ACCESS_TOKEN_* variables.

    Issuer, API audience, and JWKS URL are deliberately mandatory when creating
    the verifier. The defaults do not point to a real identity provider.
    """

    model_config = SettingsConfigDict(
        env_prefix="ACCESS_TOKEN_",
        extra="ignore",
    )

    issuer: str | None = None
    audience: str | None = None
    jwks_url: str | None = None
    authorization_url: str | None = None
    token_url: str | None = None
    client_id: str | None = None
    algorithms: tuple[str, ...] = ("RS256",)
    cache_ttl_seconds: int = Field(default=300, ge=1, le=3600)
    unknown_kid_refresh_interval_seconds: int = Field(default=30, ge=1, le=600)
    request_timeout_seconds: float = Field(default=3.0, gt=0, le=30)
    leeway_seconds: int = Field(default=30, ge=0, le=120)
    token_type_claim: str = Field(default="typ", min_length=1, max_length=80)
    expected_token_type: str = Field(default="Bearer", min_length=1, max_length=80)
    required_scopes: tuple[str, ...] = ()

    @field_validator("issuer", "audience", "jwks_url", "authorization_url", "token_url")
    @classmethod
    def normalize_optional_string(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("issuer", "jwks_url", "authorization_url", "token_url")
    @classmethod
    def validate_trusted_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlparse(value)
        local_hosts = {"localhost", "127.0.0.1", "::1"}
        is_secure = parsed.scheme == "https"
        is_local_http = parsed.scheme == "http" and parsed.hostname in local_hosts
        if not (is_secure or is_local_http):
            raise ValueError("Identity issuer and JWKS URLs must use HTTPS.")
        if (
            not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.fragment
            or (parsed.path == "" and bool(parsed.query))
        ):
            raise ValueError("Identity URLs must have a host and no credentials or fragment.")
        if parsed.scheme == "http" and parsed.hostname not in local_hosts:
            raise ValueError("Identity issuer and JWKS URLs must use HTTPS.")
        return value

    @field_validator("client_id")
    @classmethod
    def normalize_client_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("algorithms")
    @classmethod
    def validate_algorithm_allowlist(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        supported = {"RS256", "ES256"}
        normalized = tuple(dict.fromkeys(item.strip() for item in value))
        if not normalized or any(item not in supported for item in normalized):
            raise ValueError("Only RS256 and ES256 are supported by the configured allow-list.")
        return normalized

    @field_validator("required_scopes")
    @classmethod
    def validate_required_scopes(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(dict.fromkeys(scope.strip() for scope in value))
        if any(
            not scope or any(character.isspace() for character in scope) for scope in normalized
        ):
            raise ValueError("Required OAuth scopes must be non-empty individual scope tokens.")
        return normalized

    @model_validator(mode="after")
    def validate_jwks_issuer_separation(self) -> AccessTokenSettings:
        if self.issuer is not None and self.jwks_url is not None and self.issuer == self.jwks_url:
            raise ValueError("The JWKS URL must identify a key-set endpoint, not the issuer.")
        return self

    @property
    def is_configured(self) -> bool:
        """Whether all identity-provider coordinates required for verification exist."""
        return bool(self.issuer and self.audience and self.jwks_url)

    @property
    def is_oauth_ui_configured(self) -> bool:
        """Whether Swagger UI can initiate a PKCE authorization-code login."""
        return bool(
            self.is_configured and self.authorization_url and self.token_url and self.client_id
        )

    def create_verifier(self) -> JwksJwtAccessTokenVerifier:
        """Create the concrete verifier or fail when provider identity is incomplete."""
        if not self.is_configured:
            raise ValueError(
                "ACCESS_TOKEN_ISSUER, ACCESS_TOKEN_AUDIENCE, and ACCESS_TOKEN_JWKS_URL "
                "must all be configured before authentication can be enabled."
            )
        assert self.issuer is not None
        assert self.audience is not None
        assert self.jwks_url is not None
        return JwksJwtAccessTokenVerifier(
            issuer=self.issuer,
            audience=self.audience,
            jwks_url=self.jwks_url,
            algorithms=self.algorithms,
            cache_ttl_seconds=self.cache_ttl_seconds,
            unknown_kid_refresh_interval_seconds=self.unknown_kid_refresh_interval_seconds,
            request_timeout_seconds=self.request_timeout_seconds,
            leeway_seconds=self.leeway_seconds,
            token_type_claim=self.token_type_claim,
            expected_token_type=self.expected_token_type,
            required_scopes=self.required_scopes,
        )


__all__ = ["AccessTokenSettings"]
