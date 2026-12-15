"""Minimal identity context emitted by a trusted authentication adapter."""

import json
from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.shared.errors import InvalidValueObject


@dataclass(frozen=True, slots=True)
class AuthenticatedActor:
    """Verified issuer/subject identity; never contains a bearer token or session secret.

    Instances must be created only after an upstream adapter has verified token
    signature, issuer, audience, expiry, and not-before claims. This value object
    deliberately does not implement or pretend to implement token verification.
    """

    issuer: str
    subject: str
    authenticated_at: datetime
    authentication_method: str

    def __post_init__(self) -> None:
        issuer = self.issuer.strip()
        subject = self.subject.strip()
        method = self.authentication_method.strip()
        if not issuer or not subject or not method:
            raise InvalidValueObject(
                "Authenticated actor issuer, subject, and method must not be blank."
            )
        if self.authenticated_at.tzinfo is None or self.authenticated_at.utcoffset() is None:
            raise InvalidValueObject("Actor authentication time must be timezone-aware.")
        object.__setattr__(self, "issuer", issuer)
        object.__setattr__(self, "subject", subject)
        object.__setattr__(self, "authentication_method", method)

    @property
    def audit_reference(self) -> str:
        """Stable, non-email actor reference suitable for minimized audit records."""
        return json.dumps(
            [self.issuer, self.subject],
            ensure_ascii=False,
            separators=(",", ":"),
        )
