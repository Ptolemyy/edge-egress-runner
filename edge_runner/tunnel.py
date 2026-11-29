"""Ephemeral tunnel handling.

The tunnel prints its public hostname to a log file. Scraping that file is the
only supported way to learn the address of a quick tunnel, so this module keeps
the scraping in one place and exposes it as a wait-for-ready primitive.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

HOSTNAME_PATTERN = re.compile(r"https://([a-z0-9-]+\.trycloudflare\.com)")
READY_MARKER = "Registered tunnel connection"
POLL_SECONDS = 2
READY_TIMEOUT_SECONDS = 180


class TunnelError(RuntimeError):
    """Raised when the tunnel never becomes reachable."""


def parse_hostname(log_text: str) -> str | None:
    """Return the tunnel hostname once the log shows a registered connection."""

    if READY_MARKER not in log_text:
        return None
    match = HOSTNAME_PATTERN.search(log_text)
    return match.group(1) if match else None


def descriptor(hostname: str, duration_minutes: int, started_at: int, run_id: str | None) -> dict:
    """Build the public descriptor for one session.

    Deliberately credential-free: a caller may log or forward this document.
    """

    return {
        "server": hostname,
        "port": 443,
        "started_at": started_at,
        "expires_at": started_at + duration_minutes * 60,
        "duration_minutes": duration_minutes,
        "run_id": run_id,
    }


def wait_for_hostname(log_path: Path, alive, timeout: int = READY_TIMEOUT_SECONDS) -> str:
    """Block until the log advertises a hostname.

    `alive` is called each round and must raise (or return false) if one of the
    supervised processes died, which turns a stalled tunnel into a fast failure.
    """

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        alive()
        hostname = parse_hostname(log_path.read_text(errors="replace"))
        if hostname:
            return hostname
        time.sleep(POLL_SECONDS)
    raise TunnelError(f"tunnel did not become ready within {timeout} seconds")


def publish(document: dict, target: Path) -> Path:
    """Write the descriptor artifact payload."""

    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(document, indent=2) + "\n")
    return target
