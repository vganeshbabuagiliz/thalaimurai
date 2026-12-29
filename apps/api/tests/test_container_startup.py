"""Production bootstrap must never start with partial, stale or logged secrets."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import logging

import pytest

from app import container_startup as startup


def configuration(**overrides):
    return {
        "APP_ENV": "production", "DEV_AUTH_ENABLED": "0", "AGE_ENABLED": "1",
        "PUBLIC_ORIGIN": "https://thalaimurai.example.test/",
        "KEY_VAULT_URL": "https://thalaimurai-test.vault.azure.net/",
        **overrides,
    }


def vault_values(prefix="thalaimurai"):
    return {
        f"{prefix}-database-url": "postgresql+psycopg://runtime:fictional@db.example.test/thalaimurai_db?sslmode=require",
        f"{prefix}-session-secret": "fictional-session-value-only-for-testing-123",
        f"{prefix}-storage-connection-string": "fictional-private-storage-connection",
        f"{prefix}-sarvam-api-key": "fictional-provider-key",
        f"{prefix}-oidc-client-secret": "fictional-oidc-value",
    }


@pytest.fixture
def vault(monkeypatch):
    state = SimpleNamespace(values=vault_values(), calls=[], closed=[], clients=[])

    class Credential:
        def close(self):
            state.closed.append("credential")

    class Client:
        def get_secret(self, name):
            state.calls.append(name)
            value = state.values[name]
            if isinstance(value, Exception):
                logging.getLogger("azure.identity").warning("provider-body-private-sentinel")
                raise value
            return value if not isinstance(value, str) else SimpleNamespace(value=value)

        def close(self):
            state.closed.append("client")

    def credential(client_id):
        state.clients.append(client_id)
        return Credential()

    monkeypatch.setattr(startup, "_make_credential", credential)
    monkeypatch.setattr(startup, "_make_secret_client", lambda url, cred: Client())
    return state


def test_required_secrets_replace_stale_environment_atomically(vault):
    env = configuration(**{key: "stale-do-not-use" for key in startup.SECRET_SUFFIXES},
                        OIDC_CLIENT_SECRET="stale-oidc")
    startup.load_secrets(env)
    for name, suffix in startup.SECRET_SUFFIXES.items():
        assert env[name] == vault.values[f"thalaimurai-{suffix}"]
    assert env["PUBLIC_ORIGIN"] == "https://thalaimurai.example.test"
    assert "OIDC_CLIENT_SECRET" not in env
    assert len(vault.calls) == 4
    assert vault.clients == [None]
    assert vault.closed == ["client", "credential"]


def test_oidc_is_loaded_only_when_configured_and_prefix_identity_are_used(vault):
    vault.values = vault_values("family-prod")
    identity = "d416f6aa-516e-4b9a-b76b-11f98fc7e20a"
    env = configuration(KEY_VAULT_SECRET_PREFIX="family-prod", AZURE_CLIENT_ID=identity,
                        OIDC_DISCOVERY_URL="https://identity.example.test/.well-known/openid-configuration",
                        OIDC_CLIENT_ID="fictional-client", OIDC_CLIENT_SECRET="stale")
    startup.load_secrets(env)
    assert env["OIDC_CLIENT_SECRET"] == "fictional-oidc-value"
    assert vault.calls[-1] == "family-prod-oidc-client-secret"
    assert vault.clients == [identity]


def test_email_smtp_credentials_are_required_from_vault(vault):
    env = configuration(EMAIL_OTP_ENABLED="1", SMTP_HOST="smtp.azurecomm.net",
                        SMTP_FROM="login@example.test", SMTP_PASSWORD="stale")
    before = dict(env)
    with pytest.raises(startup.ContainerStartupError):
        startup.load_secrets(env)
    assert env == before
    vault.values.update({"thalaimurai-smtp-username": "smtp-user",
                         "thalaimurai-smtp-password": "smtp-password"})
    startup.load_secrets(env)
    assert env["SMTP_USERNAME"] == "smtp-user" and env["SMTP_PASSWORD"] == "smtp-password"


@pytest.mark.parametrize("missing", list(startup.SECRET_SUFFIXES.values()) + ["oidc-client-secret"])
def test_missing_secret_never_falls_back_or_updates_any_environment(vault, missing):
    env = configuration(OIDC_DISCOVERY_URL="https://identity.example.test/metadata",
                        OIDC_CLIENT_ID="fictional-client",
                        **{key: "stale-do-not-use" for key in (*startup.SECRET_SUFFIXES, "OIDC_CLIENT_SECRET")})
    before = dict(env)
    del vault.values[f"thalaimurai-{missing}"]
    with pytest.raises(startup.ContainerStartupError, match="^key_vault_secrets_unavailable$"):
        startup.load_secrets(env)
    assert env == before
    assert vault.closed == ["client", "credential"]


@pytest.mark.parametrize("overrides", [
    {"APP_ENV": "development"}, {"DEV_AUTH_ENABLED": "1"}, {"AGE_ENABLED": "0"},
    {"PUBLIC_ORIGIN": "http://thalaimurai.example.test"},
    {"PUBLIC_ORIGIN": "https://private@thalaimurai.example.test"},
    {"PUBLIC_ORIGIN": "https://thalaimurai.example.test/path"},
    {"KEY_VAULT_URL": ""}, {"KEY_VAULT_URL": "http://thalaimurai-test.vault.azure.net"},
    {"KEY_VAULT_URL": "https://thalaimurai-test.vault.azure.net.evil.test"},
    {"KEY_VAULT_URL": "https://thalaimurai-test.vault.azure.net:8443"},
    {"KEY_VAULT_URL": "https://thalaimurai-test.vault.azure.net/secrets"},
    {"KEY_VAULT_URL": "https://thalaimurai-test.vault.azure.net?unexpected=yes"},
    {"KEY_VAULT_SECRET_PREFIX": "invalid/name"}, {"KEY_VAULT_SECRET_PREFIX": ""},
    {"AZURE_CLIENT_ID": "not-an-identity-client-id"},
    {"OIDC_DISCOVERY_URL": "https://identity.example.test/metadata"},
    {"OIDC_CLIENT_ID": "client-without-provider"},
    {"OIDC_DISCOVERY_URL": "http://identity.example.test/metadata", "OIDC_CLIENT_ID": "client"},
])
def test_invalid_production_configuration_fails_before_any_identity_access(vault, overrides):
    with pytest.raises(startup.ContainerStartupError, match="^container_configuration_invalid$"):
        startup.load_secrets(configuration(**overrides))
    assert not vault.clients
    assert not vault.calls


@pytest.mark.parametrize("replacement", ["", " ", "has\0nul", "too-short", "replace-with-at-least-32-characters"])
def test_invalid_session_secret_blocks_startup(vault, replacement):
    vault.values["thalaimurai-session-secret"] = replacement
    env = configuration()
    before = dict(env)
    with pytest.raises(startup.ContainerStartupError, match="^key_vault_secret_invalid$"):
        startup.load_secrets(env)
    assert env == before


@pytest.mark.parametrize("replacement", ["sqlite:///private.db", "postgresql://runtime@db/app", "postgresql+psycopg:///app", "postgresql+psycopg://db/"])
def test_docker_database_must_be_explicit_postgresql_psycopg(vault, replacement):
    vault.values["thalaimurai-database-url"] = replacement
    with pytest.raises(startup.ContainerStartupError, match="^key_vault_secret_invalid$"):
        startup.load_secrets(configuration())


@pytest.mark.parametrize("properties", [
    SimpleNamespace(enabled=False),
    SimpleNamespace(expires_on=datetime.now(timezone.utc) - timedelta(days=1)),
    SimpleNamespace(not_before=datetime.now(timezone.utc) + timedelta(days=1)),
])
def test_disabled_expired_or_not_yet_valid_secret_blocks_startup(vault, properties):
    vault.values["thalaimurai-sarvam-api-key"] = SimpleNamespace(value="fictional-provider", properties=properties)
    with pytest.raises(startup.ContainerStartupError, match="^key_vault_secret_invalid$"):
        startup.load_secrets(configuration())


def test_main_does_not_start_or_leak_provider_errors_or_logs(vault, monkeypatch, capsys, caplog):
    for name, value in configuration().items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("OIDC_DISCOVERY_URL", raising=False)
    monkeypatch.delenv("OIDC_CLIENT_ID", raising=False)
    monkeypatch.delenv("AZURE_CLIENT_ID", raising=False)
    monkeypatch.delenv("KEY_VAULT_SECRET_PREFIX", raising=False)
    vault.values["thalaimurai-session-secret"] = RuntimeError("secret-value-private-sentinel")
    monkeypatch.setattr(startup.os, "execvpe", lambda *args: pytest.fail("server must not start"))
    prior_logging = logging.root.manager.disable
    assert startup.main([]) == 1
    captured = capsys.readouterr()
    assert "key_vault_secrets_unavailable" in captured.err
    assert captured.out == ""
    assert "private-sentinel" not in captured.err + caplog.text
    assert logging.root.manager.disable == prior_logging


@pytest.mark.parametrize("command", [[], ["alembic", "upgrade", "head"], ["python", "/app/tools/seed_demo.py", "--with-audio"]])
def test_main_loads_vault_before_exec_for_server_and_explicit_maintenance(monkeypatch, command):
    calls = []
    monkeypatch.setattr(startup, "load_secrets", lambda: calls.append("vault"))

    def execute(executable, arguments, env):
        assert calls == ["vault"]
        expected = command or startup.DEFAULT_COMMAND
        assert executable == expected[0] and arguments == expected
        calls.append("exec")

    monkeypatch.setattr(startup.os, "execvpe", execute)
    assert startup.main(command) == 0
    assert calls == ["vault", "exec"]


def test_sdk_uses_managed_identity_without_developer_fallback(monkeypatch):
    from azure import identity
    calls = []
    monkeypatch.setattr(identity, "ManagedIdentityCredential", lambda **kw: calls.append(kw) or "managed")
    monkeypatch.setattr(identity, "DefaultAzureCredential", lambda **kw: pytest.fail("no developer fallback"))
    assert startup._make_credential(None) == "managed"
    assert calls[0]["client_id"] is None
