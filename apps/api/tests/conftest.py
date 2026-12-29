import pytest


@pytest.fixture(autouse=True)
def explicit_test_auth_mode(monkeypatch):
    # A developer's ignored .env must never silently enable mock auth in tests.
    monkeypatch.setenv("DEV_AUTH_ENABLED", "0")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DEMO_ENABLED", "0")
    monkeypatch.setenv("EMAIL_OTP_ENABLED", "0")
    monkeypatch.delenv("OIDC_DISCOVERY_URL", raising=False)
