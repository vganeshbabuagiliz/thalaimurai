# Docker VM deployment

The live app is [thalaimurai.agiliztech.ai](https://thalaimurai.agiliztech.ai). This runbook describes the repository's production packaging and maintenance; private resource identifiers and credentials stay in operator configuration. Current acceptance evidence is in [STATUS.md](../../docs/STATUS.md).

## Runtime

- Ubuntu 24.04 x86-64 on the owner-approved Azure D2als_v6 (2 vCPU / 4 GiB); Docker Engine/Compose; persistent disk and Docker enabled on boot. `bootstrap.sh` installs the runtime on a new dedicated VM; it does not provision Azure resources or the database.
- `compose.yaml` runs FastAPI, Next.js standalone and Caddy. Only TCP 80/443 is public. Keep SSH/API/UI ports private; use the authorized management route.
- Static public IP, DNS A record and Caddy-managed HTTPS for `PUBLIC_HOST`. The proxy preserves `/api/*` paths, limits request bodies and disables access logging. Certificate volumes persist.
- External PostgreSQL with a dedicated application database/runtime login and Apache AGE. No database container or automatic migrations. Azure preloads AGE, so `AGE_PRELOADED=1`; local/self-hosted installations may require 0.
- Private production/test Blob accounts and private containers. Runtime uses a connection string fetched from Key Vault. Keep anonymous account access disabled.
- A system-assigned VM identity with vault-scoped **Key Vault Secrets User**; API container access to metadata/Key Vault must work. The UI has no outbound network/cloud credentials. Use a separate role for provisioning.
- Dedicated SMTP login with a verified sender/domain, STARTTLS on port 587. Current deployment uses Azure Communication Services Email; no Auth0 dependency.

The API also needs outbound PostgreSQL, Blob, SMTP and Sarvam connectivity; Caddy needs ACME/DNS. Containers share the VM trust boundary. Default API/UI/proxy limits are 2 GiB/768 MiB/192 MiB; a single VM has downtime and requires workload validation.

## Configuration and secret contract

Copy `deploy/vm/.env.example` to ignored `deploy/vm/.env`. Set the hostname, vault URL, versioned image references, private container and creator controls. Never put secrets in Compose, build arguments, the UI or tracked templates.

Default Key Vault prefix: `thalaimurai`.

| Vault suffix | API variable | Purpose |
|---|---|---|
| `database-url` | `DATABASE_URL` | `postgresql+psycopg://.../<dedicated-db>?sslmode=require` runtime credential |
| `session-secret` | `SESSION_SECRET` | Stable random value, at least 32 characters |
| `storage-connection-string` | `AZURE_STORAGE_CONNECTION_STRING` | Production private Blob configuration |
| `sarvam-api-key` | `SARVAM_API_KEY` | Server-side provider credential |
| `smtp-username` | `SMTP_USERNAME` | Dedicated application SMTP login |
| `smtp-password` | `SMTP_PASSWORD` | Dedicated SMTP credential |
| `oidc-client-secret` | `OIDC_CLIENT_SECRET` | Only when optional legacy OIDC is configured |

The Docker entrypoint loads these through `ManagedIdentityCredential` before running the API or an operator command. Required missing/invalid/disabled/expired secrets fail closed; environment values are not fallbacks. Secret values are not printed. SDK HTTP/debug logging and request access logs must remain disabled. New vault versions are loaded on a fresh API process, so force-recreate the API after rotating a secret.

Copy the blank `keyvault-secrets.example` to `.env.kv` at the repository root. Fill it privately; this file is ignored. PowerShell 7.2+ and an Azure CLI login with appropriate vault permissions are required:

```powershell
pwsh -File tools/sync-keyvault-secrets.ps1 -VaultName <vault-name> -SubscriptionId <subscription-id> -EnvFile .env.kv -CheckOnly
pwsh -File tools/sync-keyvault-secrets.ps1 -VaultName <vault-name> -SubscriptionId <subscription-id> -EnvFile .env.kv
```

The uploader validates literal KEY=VALUE entries, skips blanks, adds new secrets, changes values only when needed and never deletes omitted entries. It does not create the vault or grant access. Run it again whenever values change; protect the filled file and backups.

## Database provisioning

Confirm PostgreSQL/AGE compatibility and the existing shared-server configuration before any change. Preserve every existing extension/preloaded library, obtain maintenance approval for a restart and install AGE **only in the dedicated database**. Use an administrator securely for provisioning, never as the application runtime identity. Azure Flexible Server preloads AGE; do not issue `LOAD 'age'` there.

```sql
-- Connected to the dedicated application database only.
CREATE EXTENSION IF NOT EXISTS age;
```

Run migrations through head (**0009**) using the approved migration identity, then grant the separate runtime login the necessary public-schema data/sequence permissions and AGE schema/graph privileges. The runtime needs CONNECT/CREATE on its database for graph schemas, not server administrator powers. Do not migrate other databases. Verify real graph creation/traversal and rollback as the runtime user. See `app/graph.py` for the connection contract.

For Azure, a normal `docker compose run api ...` reads the runtime URL from Key Vault; migrations that need an administrator must receive a separate controlled provisioning credential. Do not put a shared administrator password in the vault runtime URL, shell history, command arguments or source archive.

## Build, start and update

From the repository/release root on Linux, with the ignored non-secret Compose environment ready:

```bash
docker compose --env-file deploy/vm/.env config --quiet
docker compose --env-file deploy/vm/.env build
# After controlled database provisioning/migration:
docker compose --env-file deploy/vm/.env up -d --no-build
docker compose --env-file deploy/vm/.env ps
```

Build/pin versioned images before updating the live release. The initial deployment built on the dedicated VM; prefer CI or a separate build host for subsequent releases to avoid contention on the 4 GiB VM. The `.dockerignore` files restrict production inputs and exclude private environments. Preserve the previous image and non-secret configuration for rollback.

The deployed VM uses `/opt/thalaimurai/current` as its active-release symlink; its `.env` and private operator deployment scripts are not tracked. Future releases must copy the active environment, preserve creator settings and the testing deadline, and point the symlink to the new release only after successful startup. Do not run obsolete release scripts to change current settings. Database migrations may need a separate rollback plan; reverting an image does not reverse a schema migration.

After a secret rotation, force a new API process:

```bash
docker compose --env-file deploy/vm/.env up -d --no-build --force-recreate api
```

## Sign-in and temporary testing access

Set `EMAIL_OTP_ENABLED=1`, configure SMTP and keep legacy OIDC variables empty unless deliberately using it. `MUSEUM_CREATOR_EMAILS` is a comma-separated creator allowlist; this is distinct from museum membership. No automatic identity/account merging is performed.

Owner-approved `MUSEUM_OPEN_SIGNUP_UNTIL` is an optional timezone-aware UTC ISO deadline. Until then, any email-verified user may create their own private museum. Missing/malformed/timezone-less/expired values deny this exception. Allowlisted creators still work after expiry; existing memberships continue. The current seven-day deadline is **2027-01-05T14:00:23Z**. Clear the value to close testing early, or explicitly change it to extend testing, then run `up -d --no-build` to recreate the API environment. A plain `restart` does not reload environment settings. Expiry itself requires no restart.

OTP codes expire after five minutes, are browser-bound and single-use, and have bounded attempts and durable resend/email/IP/global limits. Successful login rotates the session/CSRF token and preserves a pending viewer invitation. A signed-in stranger cannot access another museum; viewers need explicit enrollment. Deactivate/revoke memberships separately from ending open creation.

## Fictional showcase

With migrations and native AGE ready, provision only the fixed fictional fixture:

```bash
docker compose --env-file deploy/vm/.env run --rm --no-deps api python /app/tools/seed_demo.py --with-audio
```

The first `--with-audio` run makes two real Sarvam synthetic TTS calls. Repeat runs validate/reuse the fixture; omit the flag for text-only seeding. Set `DEMO_ENABLED=1` and recreate the API to show Try the demo. Never publish a family museum by changing demo IDs. Browsing makes no provider calls and permits no edits/invitations/uploads.

## Verification and troubleshooting

Check valid HTTPS and HTTP redirect, `/api/health`, API/UI health, verified-email login/creation, sign-out/replay denial, non-member API/media/graph denial and guest-demo boundaries. Health is liveness, not dependency acceptance. Separately verify private Blob upload/read/delete, runtime AGE, real synthetic provider calls, a full hosted family workflow and physical-device recording/install/QR. Follow [SETUP.md](../../docs/SETUP.md) for test commands.

If startup fails, inspect only safe error codes and configuration; never dump the container environment or print secret-bearing URLs. Key Vault failure requires checking VM identity, scoped RBAC, metadata routing, vault URL/network access and secret validity. A PostgreSQL password error needs credential correction, not an unauthorized shared-server reset. A demo validation error needs the known fixture restored/reseeded, never a family museum repurposed.

Keep originals and private media out of public artifacts. Review provider retention and backup recovery separately from application deletion. Public testing consumes the configured provider/storage budget; load/capacity and full device acceptance remain open in STATUS.
