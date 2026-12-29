# Docker deployment on the approved D2als_v6 VM

Owner selected `Standard_D2als_v6` (2 vCPU / 4 GiB RAM) on 28 December 2026. This setup prepares UI/API containers, same-origin HTTPS and Key Vault startup integration. PostgreSQL is external and **pending owner confirmation**. No VM, vault, storage, DNS or registry resource is created by these files.

## Layout

- `compose.yaml` in the repository root runs `api`, `web` and `proxy`. API/UI ports are not published; only the Caddy proxy exposes TCP 80/443. No PostgreSQL container or automatic database migration is included.
- UI: production Next.js standalone image, Node 22, non-root user. `API_ORIGIN=http://api:8000` is baked into server rewrites during the build. The UI receives no application keys and has only an internal Compose network.
- API: Python 3.12 with a non-root user. Its entrypoint retrieves secrets from Key Vault using managed identity, then executes Uvicorn with one worker. The existing PostgreSQL-backed background worker stays inside that process.
- Proxy: Caddy 2.11.9, automatic HTTPS, `/api/*` forwarded without stripping `/api`, 26 MiB ingress body limit, no request access log and redacted request/response-header fields on error logs. Certificate/config volumes persist across container recreation.
- API/UI root filesystems are read-only. Bounded tmpfs mounts permit audio normalization and Next cache/temp writes. Defaults cap API at 2 GiB, UI at 768 MiB and proxy at 192 MiB, leaving about 1 GiB for Linux/Docker. These are initial limits, not a successful concurrency/load-test claim.

The deployment is one VM, with host failure/maintenance downtime. Build images on a development machine or CI rather than during production use of the 4 GiB VM.

## Prerequisites and pending infrastructure

1. Linux x86-64 VM, Docker Engine and Compose plugin; persistent OS disk and outbound access. Enable the Docker daemon on boot so the configured `unless-stopped` restart policies can restore services after a VM restart. Runtime needs PostgreSQL, Azure identity metadata, Key Vault, Blob, Sarvam and the OIDC provider. The proxy needs ACME and DNS connectivity. The UI does not need direct external access.
2. The VM system-assigned managed identity enabled, or a selected user-assigned identity attached to it. Grant that identity `Key Vault Secrets User` (or equivalent narrowly scoped secret-read permissions) on the application's production vault. The person provisioning roles needs separate permission to assign them; read access to the subscription does not establish that permission.
3. Key Vault network rules permitting the API's chosen route and managed identity metadata reachable from its container. Production bootstrap uses only `ManagedIdentityCredential`, with no Azure CLI, service-principal environment or developer-identity fallback. Azure public-cloud `https://<name>.vault.azure.net` endpoints are supported by this entrypoint.
4. Separate private production/test Blob accounts as agreed. Pre-create the production container; the app checks its privacy and will not create it. Store the production connection string in the production vault. Local test credentials remain separate in the existing local setup.
5. Confirm the public hostname (example `thalaimurai.agiliztech.ai`), DNS pointing to the static VM IP and inbound TCP 80/443 for HTTPS issuance/renewal and application access. Keep API/UI ports unexposed. Administration/network policy is configured separately.
6. **External PostgreSQL with native AGE is not selected yet.** Confirm host/version/TLS, database, runtime/provisioning roles and extension permissions before running migrations or starting the application. pgvector remains optional for P0. Shared-server changes retain the architecture approval boundaries.
7. Select/configure managed OIDC for private-family sign-in. The fictional read-only guest showcase can operate without OIDC; the full private-family acceptance gate remains open.

Docker containers share the VM trust boundary; managed identity is not a per-container identity system. The UI's internal-only network and lack of credentials reduce exposure, but trusted VM administration and images remain necessary. Secrets loaded by the API are kept in the process environment, not written to the host `.env`, image layers or build arguments. Do not enable SDK HTTP/debug or request access logging.

## Key Vault secret contract

Current authentication is app-owned email OTP, not Auth0 (ADR-12). The dedicated SMTP credentials are already in Key Vault. Read [EMAIL_OTP.md](EMAIL_OTP.md) for migration 0009, curator email allowlist, SMTP identity and end-to-end acceptance; earlier OIDC instructions below apply only to the retained optional legacy mode.

Separate cloud test/production storage accounts and private containers are now provisioned; names, verification and credential handoff are recorded in [BLOB_STORAGE.md](BLOB_STORAGE.md). Authenticated application checks remain pending.

Azure PostgreSQL Flexible Server uses `AGE_PRELOADED=1` in the deployment configuration. Graph sessions skip `LOAD 'age'` while retaining transaction-local search path and query timeout. Local/self-hosted installations retain the default `AGE_PRELOADED=0` connection loading. Set 0 explicitly only for a host that requires session loading; there is no automatic retry/fallback to LOAD after an Azure failure.

Azure PostgreSQL Flexible Server uses `AGE_PRELOADED=1` in the deployment configuration. Graph sessions skip `LOAD 'age'` while retaining transaction-local search path and query timeout. Local/self-hosted installations retain the default `AGE_PRELOADED=0` connection loading. Set 0 explicitly only for a host that requires session loading; there is no automatic retry/fallback to LOAD after an Azure failure.

The production vault was created on 29 December 2026: `kv-thalaimurai-prod` in `rg-thalaimurai-prod-ci`, Central India/MCPP. The blank ignored `.env.kv`, repeatable uploader commands and exact provisioning record are in [KEY_VAULT.md](KEY_VAULT.md). Fill and run the uploader as values become available; the vault is currently empty. VM identity access and PostgreSQL remain pending.

Default prefix is `thalaimurai`, configurable through `KEY_VAULT_SECRET_PREFIX`:

| Secret name | API variable | Value |
|---|---|---|
| `thalaimurai-database-url` | `DATABASE_URL` | Confirmed external `postgresql+psycopg://.../thalaimurai_db` with required TLS/credentials. **Pending PostgreSQL decision.** |
| `thalaimurai-session-secret` | `SESSION_SECRET` | Stable random secret of at least 32 characters; keep it consistent across restarts. |
| `thalaimurai-storage-connection-string` | `AZURE_STORAGE_CONNECTION_STRING` | Production private Blob credential/configuration. |
| `thalaimurai-sarvam-api-key` | `SARVAM_API_KEY` | Server-side Sarvam key. |
| `thalaimurai-oidc-client-secret` | `OIDC_CLIENT_SECRET` | Required only when OIDC discovery URL and client ID are configured. |

Create the four required secrets before startup. Missing, unreadable, blank, disabled, expired or not-yet-valid secrets block startup. Existing environment secret values are not fallbacks; all lookups and validation must succeed before any values are applied or the application/maintenance command executes. Startup failure emits a fixed safe code, without provider exception text or values. The existing local `uvicorn app.main:create_app --factory` flow does not run this Docker-only bootstrap.

For user-assigned identity, set `AZURE_CLIENT_ID` to its client ID; empty selects the VM's system-assigned identity. Grant only production vault access needed by this deployment. The current Blob adapter still uses the fetched connection string; direct Blob managed-identity authentication is not implemented.

## Prepare non-secret configuration

From the repository root on Linux:

```bash
cp deploy/vm/.env.example deploy/vm/.env
```

Edit `deploy/vm/.env` with the real vault URL, confirmed `PUBLIC_HOST`, image references, production container and optional OIDC settings. This file is ignored by Git. It contains no database/storage/Sarvam/session secrets. `PUBLIC_ORIGIN` is derived as `https://<PUBLIC_HOST>` so UI, API cookies and callbacks share an origin. The example hostname is not proof of an existing DNS record.

OIDC requires both `OIDC_DISCOVERY_URL` and `OIDC_CLIENT_ID`, plus the vault client secret. Register the exact callback `https://<PUBLIC_HOST>/api/v1/auth/callback`. Set approved creator `sub` values in `MUSEUM_CREATOR_SUBJECTS`; empty permits no museum creation. Production Compose fixes `APP_ENV=production`, `DEV_AUTH_ENABLED=0` and `AGE_ENABLED=1`.

## Build and validate images

Image builds do not contact Key Vault or require database/provider secrets. On a development/CI machine with Docker:

```bash
docker compose --env-file deploy/vm/.env.example config --quiet
docker compose --env-file deploy/vm/.env.example build api web
```

API build context is the repository root; the root `.dockerignore` and explicit Dockerfile COPY inputs exclude local `.env`, databases, media, dependencies and Git history. Web has a separate allowlisted context under `apps/web`. Use versioned application image references in the chosen registry for deployment/rollback, and arrange VM pull access separately. The repository's `test.yml` now builds both Linux images, checks dependency imports/non-root execution, validates the proxy and smoke-tests the read-only UI; this CI job must actually run before claiming image verification.

Optional reusable configuration/proxy verification, with native Caddy installed:

```bash
python tools/verify_vm_config.py --caddy-executable /path/to/caddy
```

It uses real Compose rendering and loopback-only synthetic HTTP upstreams. It checks internal service ports, host-secret exclusion, API path/cookie/range forwarding, upload rejection and request-data redaction on a failed upstream. It makes no Azure/model calls or certificate requests. `--compose-executable` accepts a standalone Compose binary if needed.

## After PostgreSQL is confirmed

First confirm the target database, native AGE and restricted runtime grants. Then run migrations explicitly with the approved provisioning identity. The following command works **only when the vault/identity supplies a DB role authorized for migrations**:

```bash
docker compose --env-file deploy/vm/.env run --rm --no-deps api python -m alembic upgrade head
```

Do not grant the long-running API administrator rights to make that command pass. If migration credentials differ (recommended), use a separately scoped maintenance vault/prefix/identity or an approved DBA migration procedure. The bootstrap's required secret contract also applies to maintenance commands; it does not bypass Key Vault. Never install extensions or change shared-server settings as an automatic container startup step.

After migrations and real database/storage/AGE checks, optionally provision the fixed fictional guest fixture:

```bash
docker compose --env-file deploy/vm/.env run --rm --no-deps api python /app/tools/seed_demo.py
```

Add `--with-audio` only for the explicitly synthetic voice samples; initial provisioning makes two real Bulbul calls. Set `DEMO_ENABLED=1` only after validated provisioning. Guest browsing itself makes no model calls.

Start the prepared deployment on the VM after identity, network, DNS and dependency acceptance:

```bash
docker compose --env-file deploy/vm/.env pull
docker compose --env-file deploy/vm/.env up -d --no-build
docker compose --env-file deploy/vm/.env ps
```

`pull` assumes the configured API/UI images have been made available in the chosen registry. Do not run these public-hosting steps until the remaining infrastructure is ready. Caddy obtains a certificate when the real hostname becomes reachable; its persisted data volume must survive image updates.

## Verification, restart and rollback

- `/api/health` is **liveness only**, not database/AGE/Blob/worker readiness. Compose ordering prevents the proxy from starting before the app processes respond, but does not close dependency acceptance gates. Verify real hosted login/invitations, private media, native AGE, worker processing, cleanup/restart recovery and cross-family denial separately, with synthetic/consented data.
- Recheck phone recording/camera/install, authorized second-device QR, Tamil copy and accessibility. Do not start TH-17 language implementation before the P0 checks pass.
- API fetches current vault secret versions at every process start. For secret-value rotation, restart the API (`docker compose --env-file deploy/vm/.env restart api`). Coordinate `SESSION_SECRET` rotation: signed sessions and token hashes depend on it, so rotating it affects existing access/removal links.
- For non-secret Compose setting changes or image updates, use `up -d --no-build --force-recreate` after selecting/pulling the desired version; `restart` alone does not re-read Compose environment settings. Roll back by selecting/pulling the previous image references and recreating containers. Never automatically downgrade database migrations.
- Review safe worker/cleanup failure codes and operator intervention records. Container log files rotate at 10 MiB × 3 per service; backup/retention, disk capacity and alert ownership still need live configuration. Avoid concurrent large photo processing until the 4 GiB host limits have been exercised.

## Validation evidence for this preparation

On 28 December: API regression 156 passed (42 focused Key Vault bootstrap tests), web 36 passed, TypeScript and optimized standalone build passed; standalone `/` and manifest served successfully with privacy headers. Linux CPython 3.12 x86-64 wheel resolution and dependency consistency passed. Official standalone Compose 5.8.1 and Caddy 2.11.9 validated configuration; actual loopback proxy route/cookie/range/upload/error-log tests passed. No Docker engine is installed on the preparation machine, so container builds/runs and the new CI job are **not yet verified**. Live Azure VM identity/Key Vault, Blob, PostgreSQL/AGE and HTTPS/device acceptance remain open. No cloud provisioning or deployment occurred.

References: [Compose production](https://docs.docker.com/compose/how-tos/production/), [VM managed identity](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/tutorial-linux-managed-identities-vm-access), [ManagedIdentityCredential](https://learn.microsoft.com/en-us/python/api/azure-identity/azure.identity.managedidentitycredential?view=azure-python), [Caddy HTTPS](https://caddyserver.com/docs/automatic-https).
