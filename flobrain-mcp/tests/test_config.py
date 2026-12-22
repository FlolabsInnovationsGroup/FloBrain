import pytest
from conftest import make_settings

from flobrain_mcp.config import ConfigError, Settings
from flobrain_mcp.server import build_app


def entries(settings):
    return [(e.token, e.owner, e.read_only) for e in settings.tokens]


def test_defaults():
    settings = Settings.from_env({})
    assert (settings.store, settings.host, settings.port, settings.owner) == ("local", "127.0.0.1", 8765, "test-user")
    assert settings.allow_anonymous is False
    assert settings.tokens == ()
    assert (settings.app_url, settings.api_url) == ("http://localhost:3000", "http://localhost:8000")
    assert settings.data_dir.name == "data"


def test_token_list(tmp_path):
    settings = make_settings(tmp_path, TOKENS=" a=alice , b=bob:read ,abc===carol,")
    assert entries(settings) == [("a", "alice", False), ("b", "bob", True), ("abc==", "carol", False)]


def test_token_shorthand_is_a_read_write_test_user(tmp_path):
    assert entries(make_settings(tmp_path, TOKEN="solo")) == [("solo", "test-user", False)]


@pytest.mark.parametrize(
    "value", ["SECRETTOKEN", "=alice", "SECRETTOKEN=", "SECRETTOKEN=alice:raed", "SECRET TOKEN=alice",
              "SECRETTOKEN=alice,SECRETTOKEN=bob"]
)
def test_bad_token_entries_are_refused_without_echoing_the_token(tmp_path, value):
    with pytest.raises(ConfigError) as error:
        make_settings(tmp_path, TOKENS=value)
    assert "SECRET" not in str(error.value)


@pytest.mark.parametrize(
    "variables",
    [
        {"STORE": "cloud"},
        {"PORT": "abc"},
        {"PORT": "70000"},
        {"ALLOW_ANONYMOUS": "maybe"},
        {"OWNER": "a b"},
        {"APP_URL": "app.example.com"},
        {"APP_URL": "javascript:alert(1)"},
        {"APP_URL": "https://app.example.com/?x=1"},
        {"API_URL": "http://"},
        {"API_URL": "http://localhost:port"},
    ],
)
def test_bad_values_are_refused(tmp_path, variables):
    with pytest.raises(ConfigError):
        make_settings(tmp_path, **variables)


def test_http_refuses_to_start_without_a_token_or_anonymous(tmp_path):
    with pytest.raises(ConfigError) as error:
        build_app(make_settings(tmp_path))
    assert "FLOBRAIN_MCP_TOKENS" in str(error.value)
    assert "FLOBRAIN_MCP_ALLOW_ANONYMOUS" in str(error.value)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("variables", [{"TOKEN": "t"}, {"TOKENS": "t=a"}, {"ALLOW_ANONYMOUS": "true"}])
def test_http_starts_with_a_token_or_anonymous(tmp_path, variables):
    assert build_app(make_settings(tmp_path, **variables))


def test_api_store_refuses_anonymous_and_stdio_without_a_token(tmp_path):
    with pytest.raises(ConfigError):
        make_settings(tmp_path, STORE="api", ALLOW_ANONYMOUS="true").check_http()
    with pytest.raises(ConfigError):
        make_settings(tmp_path, STORE="api").check_stdio()
    make_settings(tmp_path, STORE="api").check_http()


def test_secrets_are_not_in_the_settings_repr(tmp_path):
    settings = make_settings(tmp_path, TOKENS="SECRETONE=alice", TOKEN="SECRETTWO")
    assert "SECRET" not in repr(settings)
