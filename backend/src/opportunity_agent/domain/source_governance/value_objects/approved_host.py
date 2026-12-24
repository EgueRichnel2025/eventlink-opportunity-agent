"""Canonicalize exact public DNS hostnames approved for source-page inspection."""

import ipaddress
import re

from opportunity_agent.domain.shared.errors import InvalidValueObject


def normalize_approved_host(value: object) -> str:
    """Return one exact IDNA DNS hostname; reject URLs, IPs and local names."""
    if not isinstance(value, str):
        raise InvalidValueObject("Approved page host must be a DNS hostname.")
    host = value.strip().casefold()
    if host.endswith("."):
        host = host[:-1]
    if (
        not host
        or any(character in host for character in "/\\:@?#")
        or any(character.isspace() for character in host)
    ):
        raise InvalidValueObject("Approved page host must not contain URL components.")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise InvalidValueObject("Local hostnames cannot be approved for page inspection.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise InvalidValueObject("Approved page hosts must be DNS names, not IP literals.")
    try:
        ascii_host = host.encode("idna").decode("ascii")
    except UnicodeError as error:
        raise InvalidValueObject("Approved page hostname is invalid.") from error
    labels = ascii_host.split(".")
    if (
        len(ascii_host) > 253
        or len(labels) < 2
        or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
    ):
        raise InvalidValueObject("Approved page hostname is invalid.")
    return ascii_host
