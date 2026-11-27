"""Validated environment input for a session.

Everything the runner needs comes from the environment so that the proxy
configuration never has to be templated in YAML. Bad input is rejected here,
before any binary is downloaded, so a typo costs seconds instead of a job.
"""

from __future__ import annotations

import os
import re
import uuid
from dataclasses import dataclass

MIN_MINUTES = 30
MAX_MINUTES = 350
DEFAULT_MINUTES = 330

WS_PATH_PATTERN = re.compile(r"/[A-Za-z0-9_-]{24,100}")


class ConfigError(ValueError):
    """Raised when the environment cannot describe a usable session."""


@dataclass(frozen=True)
class SessionSettings:
    """Immutable, already-validated session inputs."""

    identity: str
    ws_path: str
    duration_minutes: int


def parse_duration(raw: str | int | None) -> int:
    """Return a lifetime in whole minutes inside the supported window."""

    if raw is None or raw == "":
        return DEFAULT_MINUTES
    try:
        minutes = int(raw)
    except (TypeError, ValueError) as error:
        raise ConfigError("duration must be an integer number of minutes") from error
    if not MIN_MINUTES <= minutes <= MAX_MINUTES:
        raise ConfigError(f"duration must be between {MIN_MINUTES} and {MAX_MINUTES} minutes")
    return minutes


def parse_identity(raw: str | None) -> str:
    """Normalise the client UUID, keeping the canonical hyphenated form."""

    if not raw:
        raise ConfigError("VLESS_UUID is not set")
    try:
        return str(uuid.UUID(raw.strip()))
    except ValueError as error:
        raise ConfigError("VLESS_UUID is not a UUID") from error


def parse_ws_path(raw: str | None) -> str:
    """Validate the WebSocket path.

    The path is the only thing separating the endpoint from a public proxy, so a
    short or guessable value is treated as an error rather than a warning.
    """

    if not raw:
        raise ConfigError("WS_PATH is not set")
    path = raw.strip()
    if not WS_PATH_PATTERN.fullmatch(path):
        raise ConfigError("WS_PATH must start with / and be 24-100 characters of [A-Za-z0-9_-]")
    return path


def load(environ: dict[str, str] | None = None) -> SessionSettings:
    """Build settings from the environment, raising `ConfigError` on misuse."""

    source = os.environ if environ is None else environ
    return SessionSettings(
        identity=parse_identity(source.get("VLESS_UUID")),
        ws_path=parse_ws_path(source.get("WS_PATH")),
        duration_minutes=parse_duration(source.get("DURATION_MINUTES")),
    )
