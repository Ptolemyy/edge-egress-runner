import pytest

from edge_runner import assets

PAYLOAD = b"pinned-binary"


def _asset(sha: str) -> assets.Asset:
    return assets.Asset(url="https://example.invalid/x", filename="x", sha256=sha)


class _Response:
    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def test_rejects_a_digest_mismatch(tmp_path):
    with pytest.raises(assets.AssetError):
        assets.fetch(_asset("0" * 64), tmp_path, opener=lambda *_, **__: _Response(PAYLOAD))
    assert not (tmp_path / "x").exists()


def test_verified_payload_becomes_executable(tmp_path):
    target = assets.fetch(_asset(assets.digest(PAYLOAD)), tmp_path, opener=lambda *_, **__: _Response(PAYLOAD))
    assert target.read_bytes() == PAYLOAD
    assert target.stat().st_mode & 0o111


def test_every_pinned_asset_has_a_full_digest():
    for asset in assets.ASSETS:
        assert len(asset.sha256) == 64
        assert asset.url.startswith("https://github.com/")
