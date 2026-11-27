import pytest

from edge_runner import settings


def test_defaults_to_the_standard_lifetime():
    assert settings.parse_duration(None) == settings.DEFAULT_MINUTES
    assert settings.parse_duration("") == settings.DEFAULT_MINUTES


@pytest.mark.parametrize("value", ["29", "351", "0", "-5"])
def test_rejects_lifetimes_outside_the_window(value):
    with pytest.raises(settings.ConfigError):
        settings.parse_duration(value)


@pytest.mark.parametrize("value", ["30", "330", "350"])
def test_accepts_lifetimes_inside_the_window(value):
    assert settings.parse_duration(value) == int(value)


def test_rejects_non_numeric_lifetime():
    with pytest.raises(settings.ConfigError):
        settings.parse_duration("long")


def test_normalises_the_identity():
    assert settings.parse_identity(" 4A1C1E3E-0000-4000-8000-000000000000 ") == "4a1c1e3e-0000-4000-8000-000000000000"


def test_rejects_a_malformed_identity():
    with pytest.raises(settings.ConfigError):
        settings.parse_identity("not-a-uuid")


@pytest.mark.parametrize(
    "value",
    ["/short", "noslash-0123456789abcdefghij", "/bad path 0123456789abcdefghij", "/" + "a" * 101],
)
def test_rejects_unusable_paths(value):
    with pytest.raises(settings.ConfigError):
        settings.parse_ws_path(value)


def test_accepts_a_healthy_path():
    assert settings.parse_ws_path("/" + "a" * 24) == "/" + "a" * 24


def test_load_reports_the_first_missing_field():
    with pytest.raises(settings.ConfigError, match="VLESS_UUID"):
        settings.load({})
    with pytest.raises(settings.ConfigError, match="WS_PATH"):
        settings.load({"VLESS_UUID": "4a1c1e3e-0000-4000-8000-000000000000"})
