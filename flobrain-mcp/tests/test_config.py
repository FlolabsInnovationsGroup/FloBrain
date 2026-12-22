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


def test_production_defaults():
    settings = Settings.from_env({})
    assert (settings.public_url, settings.trust_proxy, settings.rate_limit, settings.api_timeout) == (
        None, False, 120, 15.0,
    )


@pytest.mark.parametrize(
    ("value", "expected", "public"),
    [
        ("https://Memory.Example.com/", "https://memory.example.com", True),
        ("https://memory.example.com:443", "https://memory.example.com", True),
        ("https://memory.example.com:8443", "https://memory.example.com:8443", True),
        ("http://localhost:8765", "http://localhost:8765", False),
        ("http://127.0.0.1", "http://127.0.0.1", False),
    ],
)
def test_public_url_is_normalised(tmp_path, value, expected, public):
    settings = make_settings(tmp_path, PUBLIC_URL=value)
    assert (settings.public_url, settings.is_public) == (expected, public)


@pytest.mark.parametrize(
    "variables",
    [
        *({"PUBLIC_URL": value} for value in (
            "memory.example.com", "http://memory.example.com", "http://localhost.example.com", "ftp://localhost",
            "https://memory.example.com/mcp", "https://memory.example.com?x=1", "https://memory.example.com/#",
            "https://user:pw@memory.example.com", "https://*", "https://*.example.com", "https://", "https://a:0",
            "https://a:port", "https://a b", "http://[::1]:8765",
        )),
        *({name: value} for name in ("RATE_LIMIT", "REGISTER_LIMIT", "TOKEN_LIMIT") for value in ("0", "-1", "1.5", "many")),
        *({"API_TIMEOUT": value} for value in ("0", "-1", "nan", "inf", "601", "soon")),
        {"TRUST_PROXY": "maybe"},
    ],
)
def test_bad_production_values_are_refused(tmp_path, variables):
    with pytest.raises(ConfigError, match=next(iter(variables))):
        make_settings(tmp_path, **variables)


@pytest.mark.parametrize(
    ("url", "warned"),
    [("http://api.example.com", True), ("http://8.8.8.8", True),
     ("https://api.example.com", False), ("http://backend:8000", False), ("http://127.0.0.1:8000", False),
     ("http://10.1.2.3", False), ("http://api.svc.internal", False)],
)
def test_warns_when_passwords_would_cross_the_internet_unencrypted(tmp_path, caplog, url, warned):
    build_app(make_settings(tmp_path, STORE="api", API_URL=url))
    assert ("unencrypted" in caplog.text) is warned


def test_production_values_are_read(tmp_path):
    settings = make_settings(tmp_path, TRUST_PROXY="true", RATE_LIMIT="7", API_TIMEOUT="2.5")
    assert (settings.trust_proxy, settings.rate_limit, settings.api_timeout) == (True, 7, 2.5)
