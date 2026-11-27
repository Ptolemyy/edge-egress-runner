"""Pinned runtime binaries.

Releases are fetched from their upstream project and checked against a digest
recorded here, so a moved tag or a compromised release redirect cannot silently
change what runs inside the job. Bump the version and the digest together.
"""

from __future__ import annotations

import hashlib
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

USER_AGENT = "edge-egress-runner/1"
TIMEOUT_SECONDS = 90


class AssetError(RuntimeError):
    """Raised when a pinned asset cannot be fetched or does not match."""


@dataclass(frozen=True)
class Asset:
    url: str
    filename: str
    sha256: str
    member: str = ""


ASSETS = (
    Asset(
        url="https://github.com/XTLS/Xray-core/releases/download/v26.3.27/Xray-linux-64.zip",
        filename="xray.zip",
        sha256="23cd9af937744d97776ee35ecad4972cf4b2109d1e0fe6be9930467608f7c8ae",
        member="xray",
    ),
    Asset(
        url="https://github.com/cloudflare/cloudflared/releases/download/2026.9.3/cloudflared-linux-amd64",
        filename="cloudflared",
        sha256="77e26d8d900e0b8469f416239d14b5f296525fdf79fee6f511ef55609e3fbac2",
    ),
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch(asset: Asset, directory: Path, opener=urllib.request.urlopen) -> Path:
    """Download one asset and return the executable path it produced."""

    request = urllib.request.Request(asset.url, headers={"User-Agent": USER_AGENT})
    with opener(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - fixed https URLs
        data = response.read()
    if digest(data) != asset.sha256:
        raise AssetError(f"checksum mismatch for {asset.filename}")

    staged = directory / asset.filename
    staged.write_bytes(data)
    if not asset.member:
        staged.chmod(0o700)
        return staged

    with zipfile.ZipFile(staged) as archive:
        target = directory / asset.member
        target.write_bytes(archive.read(asset.member))
    target.chmod(0o700)
    staged.unlink()
    return target


def provision(directory: Path, assets=ASSETS, opener=urllib.request.urlopen) -> dict[str, Path]:
    """Fetch every pinned asset, keyed by executable name."""

    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return {asset.member or asset.filename: fetch(asset, directory, opener) for asset in assets}
