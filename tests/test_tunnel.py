from edge_runner import tunnel

LOG = """INF Starting tunnel
INF |  https://quiet-river-delta.trycloudflare.com  |
INF Registered tunnel connection connIndex=0
"""


def test_requires_a_registered_connection():
    assert tunnel.parse_hostname("https://quiet-river-delta.trycloudflare.com") is None


def test_extracts_the_hostname_once_registered():
    assert tunnel.parse_hostname(LOG) == "quiet-river-delta.trycloudflare.com"


def test_descriptor_carries_no_credentials():
    document = tunnel.descriptor("quiet-river-delta.trycloudflare.com", 60, 1_700_000_000, "77")
    assert document["expires_at"] == 1_700_003_600
    assert set(document) == {"server", "port", "started_at", "expires_at", "duration_minutes", "run_id"}
    assert "uuid" not in document


def test_publish_creates_the_descriptor(tmp_path):
    target = tunnel.publish({"server": "x"}, tmp_path / "endpoint" / "session.json")
    assert target.parent.name == "endpoint"
    assert '"server": "x"' in target.read_text()
