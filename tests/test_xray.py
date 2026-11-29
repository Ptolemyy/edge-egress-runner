from edge_runner import xray

IDENTITY = "4a1c1e3e-0000-4000-8000-000000000000"
PATH = "/" + "b" * 32


def test_listener_stays_on_loopback():
    inbound = xray.build(IDENTITY, PATH)["inbounds"][0]
    assert inbound["listen"] == "127.0.0.1"
    assert inbound["streamSettings"] == {"network": "ws", "wsSettings": {"path": PATH}}
    assert inbound["settings"]["clients"] == [{"id": IDENTITY}]


def test_private_ranges_are_blackholed():
    config = xray.build(IDENTITY, PATH)
    rule = config["routing"]["rules"][0]
    assert "192.168.0.0/16" in rule["ip"]
    assert rule["outboundTag"] == "blocked"
    assert {outbound["tag"] for outbound in config["outbounds"]} == {"internet", "blocked"}


def test_write_restricts_permissions(tmp_path):
    target = xray.write(xray.build(IDENTITY, PATH), tmp_path / "xray.json")
    assert target.stat().st_mode & 0o777 == 0o600
    assert PATH in target.read_text()
