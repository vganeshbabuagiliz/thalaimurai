"""Load production container secrets before importing the application.

The normal local uvicorn entry point does not use this module. The Docker image
uses only managed identity, never a developer or environment credential chain.
"""
from contextlib import suppress
from datetime import datetime, timezone
import logging
import os
import re
import sys
from urllib.parse import urlsplit
from uuid import UUID


SECRET_SUFFIXES = {
    "DATABASE_URL": "database-url",
    "SESSION_SECRET": "session-secret",
    "AZURE_STORAGE_CONNECTION_STRING": "storage-connection-string",
    "SARVAM_API_KEY": "sarvam-api-key",
}
DEFAULT_COMMAND = [
    "python", "-m", "uvicorn", "app.main:create_app", "--factory",
    "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log",
]


class ContainerStartupError(Exception):
    """Carries a fixed safe code, never provider messages or secret values."""


def _https_url(value, *, vault=False):
    try:
        url = urlsplit(value)
        port = url.port  # Reject malformed or out-of-range port text too.
        valid = (url.scheme == "https" and bool(url.hostname)
                 and not url.username and not url.password and not url.fragment)
        if vault:
            valid = (valid and not url.query and url.path in ("", "/")
                     and port in (None, 443)
                     and re.fullmatch(r"[a-z0-9-]{3,24}\.vault\.azure\.net", url.hostname))
        else:
            # A public origin is not an OIDC metadata URL or an arbitrary path.
            valid = valid and not url.query and url.path in ("", "/")
        if not valid:
            raise ValueError
        return value.rstrip("/")
    except (ValueError, TypeError):
        raise ContainerStartupError("container_configuration_invalid") from None


def _configuration(env):
    if (env.get("APP_ENV") != "production" or env.get("DEV_AUTH_ENABLED") != "0"
            or env.get("AGE_ENABLED") != "1"):
        raise ContainerStartupError("container_configuration_invalid")
    origin = _https_url(env.get("PUBLIC_ORIGIN", ""))
    vault_url = _https_url(env.get("KEY_VAULT_URL", ""), vault=True)
    prefix = env.get("KEY_VAULT_SECRET_PREFIX", "thalaimurai")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,79}", prefix):
        raise ContainerStartupError("container_configuration_invalid")
    client_id = env.get("AZURE_CLIENT_ID") or None
    if client_id:
        try:
            UUID(client_id)
        except ValueError:
            raise ContainerStartupError("container_configuration_invalid") from None
    discovery = env.get("OIDC_DISCOVERY_URL", "")
    if bool(discovery) != bool(env.get("OIDC_CLIENT_ID")):
        raise ContainerStartupError("container_configuration_invalid")
    if discovery:
        try:
            parsed = urlsplit(discovery)
            if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                    or parsed.password or parsed.fragment):
                raise ValueError
        except ValueError:
            raise ContainerStartupError("container_configuration_invalid") from None
    mapping = dict(SECRET_SUFFIXES)
    if env.get("EMAIL_OTP_ENABLED", "0") not in ("0", "1"):
        raise ContainerStartupError("container_configuration_invalid")
    if env.get("EMAIL_OTP_ENABLED") == "1":
        if not env.get("SMTP_HOST") or not env.get("SMTP_FROM"):
            raise ContainerStartupError("container_configuration_invalid")
        mapping.update(SMTP_USERNAME="smtp-username", SMTP_PASSWORD="smtp-password")
    if discovery:
        mapping["OIDC_CLIENT_SECRET"] = "oidc-client-secret"
    return vault_url, prefix, client_id, origin, mapping


def _make_credential(client_id):
    from azure.identity import ManagedIdentityCredential
    return ManagedIdentityCredential(client_id=client_id, connection_timeout=5,
                                     read_timeout=10, retry_total=2)


def _make_secret_client(vault_url, credential):
    from azure.keyvault.secrets import SecretClient
    return SecretClient(vault_url, credential, connection_timeout=5,
                        read_timeout=10, retry_total=2, logging_enable=False)


def _secret_value(secret):
    value = secret.value
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ContainerStartupError("key_vault_secret_invalid")
    properties = getattr(secret, "properties", None)
    if properties:
        if getattr(properties, "enabled", True) is False:
            raise ContainerStartupError("key_vault_secret_invalid")
        now = datetime.now(timezone.utc)
        for name, expired in (("expires_on", True), ("not_before", False)):
            stamp = getattr(properties, name, None)
            if stamp:
                stamp = stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)
                if (expired and stamp <= now) or (not expired and stamp > now):
                    raise ContainerStartupError("key_vault_secret_invalid")
    return value


def load_secrets(env=None):
    """Fetch and validate all secrets, then update the process environment once.

    Existing environment secrets never substitute for missing vault values. A
    failed lookup leaves the environment unchanged and the caller must not start
    the server. No secrets are written to files or passed in command arguments.
    """
    env = os.environ if env is None else env
    vault_url, prefix, client_id, origin, mapping = _configuration(env)
    staged = {}
    credential = client = None
    prior_logging_disable = logging.root.manager.disable
    # Provider exception messages/logs may contain identifiers or HTTP bodies.
    # The entry point emits only the fixed safe error code below.
    logging.disable(logging.CRITICAL)
    try:
        credential = _make_credential(client_id)
        client = _make_secret_client(vault_url, credential)
        for variable, suffix in mapping.items():
            staged[variable] = _secret_value(client.get_secret(f"{prefix}-{suffix}"))
        if len(staged["SESSION_SECRET"]) < 32 or staged["SESSION_SECRET"].startswith("replace-"):
            raise ContainerStartupError("key_vault_secret_invalid")
        database = urlsplit(staged["DATABASE_URL"])
        if (database.scheme != "postgresql+psycopg" or not database.hostname
                or not database.path.strip("/") or database.port == 0):
            raise ContainerStartupError("key_vault_secret_invalid")
    except ContainerStartupError:
        raise
    except Exception:
        raise ContainerStartupError("key_vault_secrets_unavailable") from None
    finally:
        for resource in (client, credential):
            if resource:
                with suppress(Exception):
                    resource.close()
        logging.disable(prior_logging_disable)
    staged["PUBLIC_ORIGIN"] = origin
    env.update(staged)
    if "OIDC_CLIENT_SECRET" not in mapping:
        env.pop("OIDC_CLIENT_SECRET", None)


def main(argv=None):
    try:
        load_secrets()
    except ContainerStartupError as exc:
        print(f"Container startup blocked ({exc}). Check deployment configuration and Key Vault access.", file=sys.stderr)
        return 1
    command = list(sys.argv[1:] if argv is None else argv) or list(DEFAULT_COMMAND)
    try:
        os.execvpe(command[0], command, os.environ)
    except OSError:
        print("Container startup blocked (command_unavailable).", file=sys.stderr)
        return 1
    return 0
