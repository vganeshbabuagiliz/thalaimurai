# Thalaimurai — architecture

Current owner-approved design, updated 29 December 2026. Product owner: Ganesh Babu V. Track: Sarvam Year-End Hackathon, Call Family More.

## Components and data flow

The mobile-first Next.js/TypeScript PWA and FastAPI modular API run as Docker containers behind Caddy on a single Azure Standard_D2als_v6 VM (2 vCPU, 4 GiB). Only TCP 80/443 is published. UI/API use one HTTPS origin; `/api/*` retains its prefix. No Redis/Celery, separate graph service or semantic retrieval is required for P0.

The UI runs non-root on an internal-only network with no cloud credentials. API and proxy have separate outbound networks. Application roots are read-only with bounded temporary mounts. Initial memory limits are API 2 GiB, UI 768 MiB, proxy 192 MiB. Workload/concurrency acceptance is still pending; this single-host design has maintenance/failure downtime.

The API uses Azure PostgreSQL for canonical records and durable jobs, Apache AGE for a genuine source-backed graph projection, private Azure Blob for original/derived media, and server-side Sarvam APIs for questions, speech, transcription and evidence-aware drafts. API startup uses only managed identity to read Key Vault secrets before importing the application; incomplete or invalid configuration fails closed. Secrets remain outside image layers and tracked files. Container isolation does not create separate managed identities on the same VM.

## Identity and authorization

Current sign-in is app-owned email OTP (ADR-12), superseding managed OIDC for this deployment. Codes are browser-bound, single-use, valid five minutes and stored as keyed hashes. Durable rate limits and a PostgreSQL advisory lock bound delivery/verification attempts. SMTP uses STARTTLS and dedicated credentials from Key Vault. Successful verification rotates the session/CSRF token; server-side session revocation makes sign-out effective. OTP codes, tokens, cookies, addresses and family content must not be logged. Optional legacy OIDC is retained; identities are not automatically merged.

Authenticated users receive no automatic membership in another museum. Museum creation normally requires an operator email allowlist. The owner approved a seven-day exception: `MUSEUM_OPEN_SIGNUP_UNTIL` permits any verified email identity to create its own private museum until a timezone-aware deadline. Empty, malformed, timezone-less or expired values deny this exception. Expiry restores the allowlist without removing existing memberships. The current deadline is in [STATUS.md](STATUS.md).

Every museum, exhibit, media and evidence read/mutation checks membership and role; viewers receive approved material only. Curators create/edit/approve/invite, relatives contribute through scoped interview capabilities, and viewers accept explicit authenticated enrollment. Mutation routes require the configured Origin and session CSRF token. Public development credentials are accepted only behind default-off development flags on HTTP loopback; production rejects that mode.

Contributor invitations use high-entropy expiring scoped tokens, stored as keyed hashes. Viewer invitations use a separate single-use enrollment flow with expiry, revocation and explicit acceptance; pending invitations survive sign-in. Revoking a link and revoking membership are separate operations. QR images encode stable opaque exhibit URLs, never credentials or private text, and require authorization on arrival.

## Records, evidence and graph

Relational models/migrations in `apps/api` are authoritative: users, memberships, museums, exhibits/assets, contributor/viewer invitations, contributions/transcript versions, questions, claims/source references, stories, sessions, OTP/rate records, durable processing/cleanup jobs and the fictional demo registry. Schema changes use explicit Alembic migrations; production startup never migrates automatically. Current head: **0009**.

Original audio, transcript versions and source references are retained. Claims resolve to original source excerpts. Conflicting testimony remains separate and visibly unresolved; unknown information is not invented. AI drafts are labelled, reviewed and explicitly approved. New evidence invalidates stale drafts/derived views. No face recognition, voice cloning, inferred identity or invented family memories.

AGE projects opaque identifiers/entity-label hashes into Exhibit, Entity, Claim, Source and ConflictGroup vertices with source-backed relationships. Canonical relational records supply readable labels only after authorization. Every authorized graph read reconciles the scoped projection under a transaction lock, traverses native openCypher and validates returned claim IDs/revisions. Viewer traversal uses approved material only. Queries are bounded, with transaction-local search path and timeout; unavailable AGE produces a retryable error, not a relational graph substitute. No automatic cross-exhibit person merging or inferred genealogy.

Azure Flexible Server preloads AGE: set `AGE_PRELOADED=1` to skip `LOAD 'age'`. Local/self-hosted hosts default to per-session loading with `AGE_PRELOADED=0`. The app never retries an Azure failure by issuing LOAD. A dedicated runtime login has only the app database/schema privileges needed for relational data and graph creation/traversal. Administrator credentials are used only for controlled provisioning/migrations.

## Media, providers and deletion

Blob containers stay private and anonymous account access is disabled. Authorized API routes stream media; no permanent public Blob URLs or private service-worker cache. Originals are preserved, while display images are re-encoded without metadata. Uploads have byte/type/dimension limits, generated opaque names and server-side validation. Proxy body limit is 26 MiB. Audio playback supports byte ranges.

Sarvam calls stay server-side. The PostgreSQL-backed worker processes bounded jobs with retries/idempotency. Unit tests mock providers; live synthetic checks are separate evidence. Question TTS/transcription/story generation do not imply factual correctness, and every family story still needs human review. Provider retention and backups require their own operator policy.

Removal invalidates relational/derived access immediately, withdraws affected story/quest evidence and purges the scoped AGE projection in the transaction where possible. Failed graph and Blob deletions are durable retry jobs with explicit operator intervention after exhaustion; receipts distinguish storage/graph progress. Access remains blocked while cleanup waits. This is not a claim of immediate provider/backup erasure.

## Fictional guest showcase

ADR-10 permits exactly one fixed, separately seeded fictional museum through demo-only endpoints. Guests cannot select a family museum, acquire family membership, upload, edit, approve or invite. A signed 30-minute demo scope, registry/epoch validation, fixed record checks and media integrity seals enforce the boundary. Seeding refuses reserved-ID collisions and prepares native AGE explicitly. Accounts/narrative are prewritten, artwork generated, optional Sarvam voice readings labelled synthetic. Guest browsing makes no AI calls. Disabling/revoking the release blocks its resources.

## Approved decisions and operational boundaries

The initial architecture was approved 24 December 2026. ADR-01: Next.js/FastAPI; ADR-02: native AGE; ADR-03: private Blob; ADR-04: managed OIDC (superseded for current sign-in by ADR-12); ADR-05: real Sarvam with bounded PostgreSQL jobs; ADR-06: evidence-revisioned explicit story approval; ADR-07: Azure HTTPS with same-origin API; ADR-08: authorized private media, consent and provenance-aware deletion; ADR-09: dedicated database on shared PostgreSQL with AGE and optional pgvector when compatible. Vector/semantic functionality remains deferred. ADR-10: fixed fictional showcase. ADR-11: D2als_v6 Docker/Key Vault host, superseding Container Apps. ADR-12: dedicated SMTP plus app-owned email OTP. The owner separately authorized provisioning/deployment and the seven-day testing exception.

Shared PostgreSQL allowlists/preload settings are server-wide. Inventory compatibility, existing workloads, backups, settings and pending restarts before any future shared-server change. Preserve existing extensions/libraries; get explicit maintenance authorization before restarting. Create extensions/migrations only in the dedicated app database. Do not reset the shared administrator password, change other databases or infer deployment/publication permission from this document.

P0 gates require private-family end-to-end acceptance, native graph/source deletion, live providers, device permissions/install/QR, accessibility and language review. Current evidence/remaining checks are in [STATUS.md](STATUS.md). [PRD](PRD.md), [stories](USER_STORIES.md), [UI design](UI_UX_DESIGN.md), [setup](SETUP.md) and the [deployment runbook](../deploy/vm/README.md) retain the project specification and operational detail.
