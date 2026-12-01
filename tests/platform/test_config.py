import pytest

from backend.config import load_settings


def test_settings_defaults_and_base_path(monkeypatch):
    for name in ("BASE_URL", "SESSION_TOKEN_TTL", "WEB_SESSION_TTL", "OTP_TTL_SECONDS", "CONVERSATION_ALLOWED_ORIGINS"):
        monkeypatch.delenv(name, raising=False)
    settings = load_settings()
    assert settings.public_base_url == "http://127.0.0.1:8020"
    assert (settings.session_token_ttl_seconds, settings.web_session_ttl_seconds, settings.otp_ttl_seconds) == (900, 43200, 60)
    assert settings.conversation_allowed_origins == ()
    monkeypatch.setenv("BASE_URL", "https://example.com/zaban/")
    monkeypatch.setenv("CONVERSATION_ALLOWED_ORIGINS", " https://one.example/,http://localhost:8010 ")
    settings = load_settings()
    assert settings.base_path == "/zaban"
    assert settings.conversation_allowed_origins == ("https://one.example", "http://localhost:8010")


@pytest.mark.parametrize("name", ["SESSION_TOKEN_TTL", "WEB_SESSION_TTL", "OTP_TTL_SECONDS"])
@pytest.mark.parametrize("value", ["0", "-1", "invalid"])
def test_lifetimes_must_be_positive_integers(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name):
        load_settings()


@pytest.mark.parametrize("name,value", [
    ("ENVIRONMENT", "staging"),
    ("BASE_URL", "example.com"),
    ("BASE_URL", "https://example.com/?token=secret"),
    ("CONVERSATION_ALLOWED_ORIGINS", "https://example.com/path"),
    ("CONVERSATION_ALLOWED_ORIGINS", "*"),
])
def test_invalid_configuration_is_rejected_without_exposing_values(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError) as error:
        load_settings()
    assert name in str(error.value)
    assert value not in str(error.value)


def test_secret_key_presence_and_legacy_demo_configuration(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setenv("ZABAN_DEMO_API_KEY", "demo-key")
    monkeypatch.setenv("ZABAN_DEMO_PARENT_PHONE", "09120000001")
    monkeypatch.setenv("ZABAN_DEMO_PARENT_PASSWORD", "demo-password")
    settings = load_settings()
    assert not settings.secret_key_configured
    assert settings.secret_key
    assert (settings.demo_api_key, settings.demo_parent_phone, settings.demo_parent_password) == (
        "demo-key", "09120000001", "demo-password"
    )
    monkeypatch.setenv("SECRET_KEY", "configured-key")
    assert load_settings().secret_key_configured
