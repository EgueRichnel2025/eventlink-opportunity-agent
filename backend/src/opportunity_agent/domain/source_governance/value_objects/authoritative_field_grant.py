"""Explicit, reviewed authority to support one category-specific fact field."""

import re
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlsplit

from opportunity_agent.domain.shared.errors import InvalidValueObject


class FieldAuthorityBasis(StrEnum):
    """Direct relationship that lets a source authoritatively publish a field."""

    OFFICIAL_ORGANIZER_OR_PROGRAM = "OFFICIAL_ORGANIZER_OR_PROGRAM"
    RESPONSIBLE_INSTITUTION = "RESPONSIBLE_INSTITUTION"


_CATEGORY = re.compile(r"^[a-z][a-z0-9_]*$")
_FIELD_PATH = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*$")


@dataclass(frozen=True, slots=True)
class AuthoritativeFieldGrant:
    """One source/category/field authority declaration with its documentary basis."""

    category: str
    field_path: str
    basis: FieldAuthorityBasis
    basis_reference: str

    def __post_init__(self) -> None:
        category = self.category.strip().casefold()
        field_path = self.field_path.strip()
        reference = self.basis_reference.strip()
        if not _CATEGORY.fullmatch(category):
            raise InvalidValueObject("Authority category must be one normalized category key.")
        if not _FIELD_PATH.fullmatch(field_path):
            raise InvalidValueObject("Authority field path must be a normalized dotted path.")
        if type(self.basis) is not FieldAuthorityBasis:
            raise InvalidValueObject("Authority grant requires a declared direct-authority basis.")
        parsed = urlsplit(reference)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise InvalidValueObject("Authority basis reference must be an absolute HTTPS URL.")
        object.__setattr__(self, "category", category)
        object.__setattr__(self, "field_path", field_path)
        object.__setattr__(self, "basis_reference", reference)


__all__ = ["AuthoritativeFieldGrant", "FieldAuthorityBasis"]
