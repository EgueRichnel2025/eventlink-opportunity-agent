"""Syntactically validated and normalized BCP 47 language tags."""

import re
from dataclasses import dataclass

from opportunity_agent.domain.shared.errors import InvalidValueObject

_SUBTAG = re.compile(r"^[A-Za-z0-9]{1,8}$")
_LANGUAGE = re.compile(r"^[A-Za-z]{2,8}$")
_SCRIPT = re.compile(r"^[A-Za-z]{4}$")
_REGION = re.compile(r"^(?:[A-Za-z]{2}|[0-9]{3})$")
_VARIANT = re.compile(r"^(?:[A-Za-z0-9]{5,8}|[0-9][A-Za-z0-9]{3})$")


@dataclass(frozen=True, slots=True)
class LanguageCode:
    """A normalized language tag; registry membership is not inferred."""

    value: str

    def __post_init__(self) -> None:
        raw = self.value.strip().replace("_", "-")
        parts = raw.split("-")
        if not parts or not _LANGUAGE.fullmatch(parts[0]):
            raise InvalidValueObject("Language code must start with a 2-8 letter language subtag.")
        if any(not _SUBTAG.fullmatch(part) for part in parts[1:]):
            raise InvalidValueObject("Language code contains an invalid subtag.")

        normalized = [parts[0].lower()]
        index = 1
        if index < len(parts) and _SCRIPT.fullmatch(parts[index]):
            normalized.append(parts[index].title())
            index += 1
        if index < len(parts) and _REGION.fullmatch(parts[index]):
            normalized.append(parts[index].upper())
            index += 1

        seen_variants: set[str] = set()
        while index < len(parts):
            part = parts[index]
            if len(part) == 1:
                singleton = part.lower()
                if singleton == "x":
                    if index == len(parts) - 1:
                        raise InvalidValueObject("Private-use language extension cannot be empty.")
                    normalized.extend(p.lower() for p in parts[index:])
                    index = len(parts)
                    break
                if singleton in seen_variants:
                    raise InvalidValueObject("Language extension singletons must be unique.")
                seen_variants.add(singleton)
                normalized.append(singleton)
                index += 1
                start = index
                while index < len(parts) and len(parts[index]) != 1:
                    normalized.append(parts[index].lower())
                    index += 1
                if index == start:
                    raise InvalidValueObject("Language extension must contain a value subtag.")
                continue
            if not _VARIANT.fullmatch(part):
                raise InvalidValueObject(f"Invalid language variant subtag: {part!r}.")
            variant = part.lower()
            if variant in seen_variants:
                raise InvalidValueObject("Language variant subtags must be unique.")
            seen_variants.add(variant)
            normalized.append(variant)
            index += 1

        object.__setattr__(self, "value", "-".join(normalized))

    def __str__(self) -> str:
        return self.value
