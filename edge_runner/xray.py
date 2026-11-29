"""Proxy configuration.

The listener is bound to loopback and only the tunnel can reach it, so the
configuration stays deliberately small: one inbound, a freedom outbound, and a
blackhole for anything that would loop back into the runner network.
"""

from __future__ import annotations

import json
from pathlib import Path

LISTEN_HOST = "127.0.0.1"
LISTEN_PORT = 8080

# Ranges that would be reachable from the job itself rather than from the wider
# internet, plus IPv6 equivalents.
BLOCKED_RANGES = (
    "0.0.0.0/8",
    "10.0.0.0/8",
    "100.64.0.0/10",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "224.0.0.0/4",
    "::1/128",
    "fc00::/7",
    "fe80::/10",
)


def build(identity: str, ws_path: str) -> dict:
    """Render the proxy configuration for one session."""

    return {
        "log": {"loglevel": "warning", "access": "none"},
        "inbounds": [
            {
                "listen": LISTEN_HOST,
                "port": LISTEN_PORT,
                "protocol": "vless",
                "settings": {"clients": [{"id": identity}], "decryption": "none"},
                "streamSettings": {"network": "ws", "wsSettings": {"path": ws_path}},
            }
        ],
        "outbounds": [
            {"protocol": "freedom", "tag": "internet"},
            {"protocol": "blackhole", "tag": "blocked"},
        ],
        "routing": {
            "rules": [
                {"type": "field", "ip": list(BLOCKED_RANGES), "outboundTag": "blocked"},
            ]
        },
    }


def write(config: dict, target: Path) -> Path:
    """Persist the configuration with owner-only permissions."""

    target.write_text(json.dumps(config, indent=2) + "\n")
    target.chmod(0o600)
    return target
