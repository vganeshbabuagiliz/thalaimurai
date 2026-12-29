# Thalaimurai — Pending infrastructure handoff

29 December Blob update: `stthalaimuraitest5697` and `stthalaimuraiprod5697` now exist in MCPP/Central India, each with private `thalaimurai-private`. Anonymous access is disabled and live anonymous requests were rejected. See [storage handoff](../deploy/vm/BLOB_STORAGE.md); credential installation and authenticated app verification remain pending.

As of 28 December 2026. Owner will work on infrastructure. This checklist is based on the current repository, architecture and configuration code; it does not establish whether resources already exist in Azure. Local PostgreSQL/AGE, Azurite and development sign-in have been exercised. Hosted HTTPS, live Azure and managed OIDC acceptance remain open.

Owner selected **D2als_v6** later on 28 December and authorized Docker UI/API plus Key Vault preparation. Packaging and startup integration are now implemented; see the [VM runbook](../deploy/vm/README.md). Separate test/production Blob accounts and a subdomain under `agiliztech.ai` remain the intended setup. PostgreSQL is pending the owner's check. [VM_HOSTING_PROPOSAL.md](VM_HOSTING_PROPOSAL.md) retains the earlier pricing/quota comparison; its D2as recommendation was superseded by the owner's D2als choice. No resource creation or deployment is authorized by this preparation.

The current approved initial host is a D2als_v6 Linux VM (ADR-11), replacing the earlier Container Apps preference. The precise resources, region, budget, PostgreSQL host, identity provider and rollout remain to be selected or verified. Shared-server configuration/restarts retain the approval boundaries in [ARCHITECTURE.md](ARCHITECTURE.md#21-shared-postgresql-server-approved-deployment-preference-subject-to-safety-checks).

## Owner infrastructure tasks

| Order | Pending item | Concrete handoff / acceptance |
|---|---|---|
| 1 | Azure placement and budget | Confirm subscription, resource group, region, cost ceiling, D2als_v6 VM/OS disk/static IP and which existing resources may be used. Identify the container image registry and VM pull access. |
| 2 | PostgreSQL and native AGE | Confirm server/version/extension compatibility and workload capacity. Create or identify dedicated `thalaimurai_db`, a controlled provisioning/migration identity and a restricted runtime role. Validate native AGE with that runtime role. Provision `vector` if feasible; pgvector alone does not block P0. |
| 3 | Private Blob Storage | Create or identify the storage account and pre-create private container `thalaimurai-private` (or provide its chosen name). Runtime storage access must support container property read plus blob read/write/delete. Verify upload, playback and deletion from the deployed API. |
| 4 | Public HTTPS origin and routing | Select the submitted HTTPS hostname. Configure DNS/certificate if using a custom domain. Route `/api/*` to FastAPI and other requests to Next.js under the same public origin, with private backend connectivity as chosen. Preserve the application's no-store behavior. |
| 5 | Managed OIDC | Select the provider and register a confidential web client. Configure its discovery URL, client ID/secret and exact callback `https://<public-host>/api/v1/auth/callback`. Verify curator/viewer login, callback and return to an invited exhibit. |
| 6 | Runtime secrets and network access | Arrange server-side injection of the configuration below. Establish API access to PostgreSQL, Blob Storage, Sarvam and the OIDC provider. Check selected networking and credentials from the hosted runtime. |
| 7 | Continuous API worker operation | Select hosting/CPU/replica settings that keep the API's in-process PostgreSQL-backed worker running even without incoming web requests. Verify restart recovery, batch transcription, expired-draft cleanup and storage/graph deletion retries. Initial single-replica operation is a proposed simple rollout, not a tested scaling configuration. |
| 8 | Operations and retention | Decide database backup/restore arrangements, Blob soft-delete/version retention and provider retention before real family media use. Set monitoring for API failures, worker failures, `cleanup_intervention_required`, database capacity and spend. Agree who handles alerts and cleanup remediation. |

### PostgreSQL shared-server boundary

Inventory extension availability and existing `azure.extensions` / `shared_preload_libraries` settings before planning a change. Confirm current version-specific requirements and any maintenance window with the server administrator. Preserve existing settings and obtain explicit authorization for server-level changes or restarts affecting other databases. Create extensions only in the dedicated Thalaimurai database. The local Windows community AGE package is development-only; production packaging, patch level and least-privilege graph grants require validation. If the proposed server cannot safely run AGE, select an owner-approved isolated alternative before proceeding; native AGE is required by the current app.

## Configuration handoff

Supply non-secret identifiers/hostnames for coordination and put credentials in the selected secret store/runtime environment.

For the prepared Docker deployment, secret variables in this table are fetched by the API entrypoint from Key Vault rather than placed in the host Compose `.env`. The exact vault names and non-secret Compose settings are in the [runbook](../deploy/vm/README.md).

| Service | Setting | Required value / purpose |
|---|---|---|
| API | `APP_ENV` | `production` |
| API | `DEV_AUTH_ENABLED` | `0` |
| API | `PUBLIC_ORIGIN` | Exact external HTTPS origin, matching DNS/routing and OIDC callback. |
| API | `DATABASE_URL` | `postgresql+psycopg://.../thalaimurai_db` using runtime credentials and the host's required TLS configuration. Secret. |
| API | `AGE_ENABLED` | `1`, with AGE already provisioned and runtime traversal verified. |
| API | `SESSION_SECRET` | Stable random secret of at least 32 characters; consistent across restarts/replicas. Secret. |
| API | `OIDC_DISCOVERY_URL` | Selected provider's metadata endpoint. |
| API | `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` | Registered confidential client; the client secret is server-side only. |
| API | `MUSEUM_CREATOR_SUBJECTS` | Comma-separated approved OIDC `sub` values. Empty means nobody can create a museum. First sign-in can establish the user row; set the approved subjects before attempting museum creation. |
| API | `AZURE_STORAGE_CONNECTION_STRING` | Current storage adapter's credential/configuration input. Secret. |
| API | `AZURE_STORAGE_CONTAINER` | Pre-created private container; default `thalaimurai-private`. |
| API | `SARVAM_API_KEY` | Server-side key with sufficient credits/quota for real P0 acceptance. Secret. |
| API | `SARVAM_TTS_SPEAKER` | Current Tamil/English setting is `simran_en_customer`; further language voices will be validated in TH-17. |
| API | `DEMO_ENABLED` | Keep `0` until migrations and controlled fictional fixture provisioning succeed; then `1` for the guest showcase. |
| Web | `API_ORIGIN` | Backend address used by `apps/web/next.config.ts` rewrites. Supply during web build/deployment when using those rewrites; the current fallback is loopback and does not connect separate services. Alternatively, implement gateway routing for `/api/*` directly. |

The current Blob adapter uses `BlobServiceClient.from_connection_string`; it does not implement managed-identity authentication. The Docker bootstrap now fetches that connection string from Key Vault using managed identity. Direct managed-identity Blob access would still need an adapter change. VM identity attachment, vault role assignments and network access remain infrastructure/hosted verification work.

## Application/deployment work still needed

These items are not completed merely by creating cloud resources:

- Production Dockerfiles, Compose/Caddy and Key Vault startup are now prepared. The GitHub workflow now includes Linux image builds and smoke checks; it must run before claiming image verification. VM creation/registry access/deployment automation is not included. See the runbook for the remaining hosted checks.
- Build the web app with the chosen routing configuration; package FastAPI and its pinned dependencies, including PyAV audio decoding. Verify the deployed image supports the browser audio formats used by actual phones.
- Run Alembic migrations through current head (`0008` at this handoff) on the target database using the migration identity, then verify restricted runtime access.
- Configure health monitoring. `/api/health` currently returns static `status: ok`; it does not verify database, AGE, Blob or worker readiness. Add or run dependency acceptance checks separately.
- Validate gateway request-size/time limits against the app: 25 MiB audio plus multipart overhead, 15 MiB PDFs, and provider-backed processing. The Next.js proxy currently allows `26mb`; confirm the full ingress path permits valid uploads and audio playback/ranges.
- Provision the fixed fictional showcase with `tools/seed_demo.py` after database/storage/AGE readiness. Optional `--with-audio` makes two real Bulbul calls on initial provisioning. Validate guest media, native graph and private-family denial on the hosted environment before enabling the public demo.
- Run live hosted P0 acceptance and physical-phone camera/microphone/install/QR checks. Complete Tamil consent/copy and accessibility review. These checks gate the approved TH-17 language expansion.

## Information needed to start deployment preparation

Public hostname; Azure subscription/resource group/region and hosting choice; database host/major version and AGE availability; storage account/container; OIDC provider/discovery URL/client ID; approved curator subject(s); registry/repository and runtime secret references; budget and shared-server maintenance decisions. Credentials should be installed through the chosen secret mechanism rather than added to this document.

The fictional read-only guest showcase can operate without OIDC; private family access still requires managed sign-in. This allows demo-hosting preparation and identity setup to progress independently, but does not close the full P0 release gates.
