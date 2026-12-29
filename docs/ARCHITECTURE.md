# Thalaimurai — Architecture and technical design

Version 1.0 | Owner-approved 24 December 2026 (IST) | Implementation record updated 28 December
Product owner: Ganesh Babu V | Sarvam Year-End Hackathon: Call Family More
Tagline: Every object has a story.

## ADR-12 — Owner-approved app-owned email OTP, 29 December 2026

Owner explicitly replaced the managed OIDC/Auth0 dependency with email OTP implemented by Thalaimurai, using the existing ACS email service/domain and a dedicated SMTP identity. This supersedes ADR-04's identity-provider choice for the current deployment. Existing membership, invitation, consent and server-revocable session boundaries remain mandatory. No automatic linking to existing OIDC users or membership is introduced. See [EMAIL_OTP.md](../deploy/vm/EMAIL_OTP.md) for provisioning, protected credentials, durable challenge/rate limits, migration and verification limits. Legacy optional OIDC code is retained for backwards compatibility, not required for this deployment.

## ADR-11 — Owner-approved VM Docker preparation, 28 December 2026

The owner selected **Standard_D2als_v6 (2 vCPU / 4 GiB RAM)** and authorized Docker UI/API packaging with Key Vault integration. This supersedes the Container Apps hosting preference for the initial release. It authorizes preparation of the repository, not VM/resource creation, public deployment, shared-server changes or publication. PostgreSQL remains external and pending owner confirmation; native AGE, private Blob, OIDC, same-origin HTTPS and P0 privacy/release gates remain unchanged.

`compose.yaml` runs non-root production Next.js and FastAPI containers behind Caddy. Only proxy TCP 80/443 is published; the UI has an internal-only network and no cloud credentials. Read-only application filesystems have bounded temp/cache mounts. The single API process retains the existing PostgreSQL-backed worker. Initial memory limits fit the selected 4 GiB host but require workload verification. This is a single-VM availability design.

The API image entrypoint uses Azure managed identity to fetch Key Vault secrets before importing or executing the application. It requires production/HTTPS/native AGE settings, stages every secret before applying values, refuses stale environment fallbacks and emits safe startup codes rather than provider messages. Credentials are not image-build inputs or host `.env` contents. The public-cloud vault endpoint, VM identity/role/network access and live rotation need hosted verification. PostgreSQL migrations and fictional demo seeding are explicit operator commands, never container startup actions. See [deployment runbook](../deploy/vm/README.md) for required secret names, role boundaries, configuration and validation limits.

## Implementation record — Day 4, 28 December 2026

The owner authorized an isolated local database to unblock native AGE, followed by TH-11/12/14 implementation and testing. The planning statements below describe the original baseline; current acceptance evidence and remaining release gates are in STATUS.md. No approved P0/P1 scope was changed.

- **Local database:** separate project cluster `.local/postgres-age`, PostgreSQL 17.2/AGE 1.5.0/vector 0.8.0 at loopback port 55440. The prior PG18 cluster/data remain untouched at 55439. No shared infrastructure/restart was performed. Docker/WSL were unavailable, so this Windows development environment uses the documented community portable build `ShanGor/apache-age-windows PG17/v1.5.0-rc0`; this package is not approved for production. Generated local admin credentials remain ignored. Production packaging, patch level and least-privilege extension/schema grants are still a release gate.
- **Native graph:** one server-derived graph name per museum; fixed prepared openCypher templates and bound agtype values, bounded result/query time. Only opaque IDs and entity-label hashes are projected. Shared Entity vertices connect source-backed subject/value claims; Claim, Source, Exhibit and ConflictGroup vertices retain independent accounts. Readable labels and source excerpts resolve from canonical relational records after authorization. No automatic person identification, cross-exhibit entity merging, inferred genealogy or semantic retrieval. Entity type classification is not treated as verified fact.
- **Reconciliation:** an authorized read locks the exhibit, rejects stale story evidence revisions, replaces its scoped projection, traverses AGE and returns only canonical claim IDs that were actually traversed. Viewer reads select the approved story only. Graph/list use the same result; unavailable AGE returns a retryable error rather than a relational substitute. On-demand replacement is intentionally small (at most 40 claims), suitable for the current P0 demo rather than large museums.
- **Viewer enrollment:** separate `viewer_invitations` table (migration 0007), random 256-bit capability, keyed hash only, seven-day expiry, single authenticated redeemer and explicit acceptance. Pre-auth fragment exchange reveals no museum metadata; pending invitation survives sign-in session rotation. Rechecks expiry/revocation at redemption; membership is checked on every later resource request. Revoke a link before redemption, membership after enrollment. A fresh curator-issued link can explicitly regrant a revoked viewer; replaying the consumed link cannot. Existing curator roles are never overwritten.
- **Development identity:** the existing guarded loopback-only development exception now includes `viewer@thalaimurai.local` so an independent browser/session can exercise enrollment without seeded membership. It uses the same development password and startup guards. Deployment still requires managed OIDC. OIDC login retains a restricted internal museum/exhibit return URL; a pending viewer enrollment returns to `/join`. Live identity-provider verification remains pending.
- **QR:** server-generated PNG encodes the same stable opaque museum/exhibit URL, with no personal text or bearer credential. No external QR service. Unauthenticated access shows only the generic prompt; authorized viewers see approved resources. Physical phone scanning over a configured HTTPS origin is still pending.
- **Deletion:** shared contributor/curator withdrawal transaction increments evidence revision, removes transcripts/excerpts/claims, withdraws affected story blocks/quests and redacts/revokes generated quest snapshots. Purges that exhibit's AGE projection in the transaction when available; otherwise queues a durable `graph_cleanup` job with 1/5/30/120-minute retry then explicit operator intervention. Canonical state blocks access while cleanup waits. Application Blob deletion has its separate durable retry/status. Receipt/removal progress reports graph and storage separately and reports completion only when both finish. Provider/backups retain their separate policies; no immediate external erasure claim.

The shared-server change boundaries in sections 2.1/ADR-09 remain in force. Local approval does not authorize deployment or shared-server extension/configuration changes.

## ADR-10 — Owner-approved fictional guest showcase, 28 December 2026

TH-20 adds a narrowly scoped credential-free demo, authorized by the owner after identifying that judges may receive no separate credentials. This does not replace managed OIDC or museum membership for family data.

- `/demo` and `/api/v1/demo/*` are separate read-only surfaces. `POST /demo/start` checks the existing same-origin/CSRF protection and adds a signed 30-minute `demo_access` scope containing release epoch and expiry. It creates no User/AuthSession/Membership and does not modify existing private sign-in. `POST /demo/end` clears only demo scope. A visitor can intentionally start a new session because the fixture is meant for public demonstration; this is not an account credential.
- `DEMO_ENABLED=0` is the default. Migration 0008 adds a controlled `demo_releases` registry. Only the fixed fixture version and reserved deterministic museum/exhibit/source IDs in `demo_fixture.py` are accepted. There is no configurable public museum ID and no API to promote a private museum.
- Provisioning creates an unloginable synthetic owner with no memberships/auth sessions, closed source invitations and synthetic-script consent markers. These structural timestamps identify fixture provisioning, not actual human consent. The seed copies no private museum content and refuses collisions with existing IDs. Guest reads validate exact known public text/relationships/status and the fixture's sealed media. Altered/private pointers, extra exhibits, withdrawn sources and changed Blob bytes fail closed.
- Guest story output is built only from reviewed fixture fields after canonical validation. It does not follow arbitrary family FKs or return private API media URLs. Demo media uses dedicated fixed Blob keys in the private container, checks byte length/hash before serving, and retains no-store/no-referrer headers.
- `seed_demo.py` prepares the real AGE projection. Guest graph requests perform only bounded native traversal and require the exact fixture claim IDs; they never create/reconcile a graph or invoke a model. Private graph reads continue to use the existing membership/revision logic.
- The narrative/quotes are prewritten fictional samples, the cover is a generated illustration, and optional Bulbul speech is labelled synthetic reading. Two real TTS calls occur only on initial `--with-audio` provisioning, never per visitor. The existing real Sarvam interview/story workflows remain separate.
- No generic bypass was added to `actor` or `membership`. A fresh guest cookie is rejected by private museum/story/source/media and all authenticated write routes. Enter/exit leave a legitimate private sign-in intact. Expiry, release-epoch rotation, inactive registry and the configuration switch gate every demo resource. The client clears displayed demo content on failed session recheck.

Public hosting, DNS/TLS, deployment budget and infrastructure remain subject to the existing approval boundaries. A public guest showcase may operate without configured OIDC; private family access must remain disabled until managed sign-in is configured and verified. No public deployment is included in local implementation.

## 1. Decision context and scope

The owner approved the PRD v0.1 and user stories v0.1 on 24 December 2026 in the project conversation. TH-01–TH-14 are mandatory; TH-15–TH-19 remain optional only after P0 passes. This document records the approved architecture baseline, not additional product scope. On 24 December 2026 the owner explicitly approved Apache AGE as the primary graph engine (ADR-02) and pgvector as an additional database extension with conditional use of a shared PostgreSQL server (ADR-09). Enable pgvector when feasible, but semantic search and GraphRAG are future optional features, not new mandatory P0 or approved P1 stories. On 24 December 2026 the owner approved the overall architecture baseline (ADR-01 through ADR-09). Architecture approval is not authorization to change shared infrastructure, to add future functionality, or to start implementation before kickoff. Operational choices explicitly listed as open still require confirmation or verification. No fallback is authorized without owner review. No application code, scaffolding, commits, or deployment has started. The build gate remains official kickoff on 25 December (IST), unless organizers explicitly authorize earlier development.

Design goal: one reliable demo from object photograph to evidence-backed story, with a genuine second family contribution, unresolved question, and private QR access. Optimize for older relatives, minimum operational complexity, and recoverable failure.

## 2. System architecture (approved baseline)

```mermaid
flowchart LR
  C["Curator browser / PWA"] --> G["HTTPS same-origin web entry"]
  R["Relative browser / scoped invite"] --> G
  V["Viewer / QR scanner"] --> G
  G --> W["Next.js web experience"]
  W --> A["FastAPI modular API"]
  G --> A
  A --> D[("PostgreSQL / tenant-scoped relational data")]
  A --> K[("Apache AGE / native property graph in same PostgreSQL database")]
  D --- K
  A -. "optional future semantic retrieval" .-> P[("pgvector / vector type in same PostgreSQL database")]
  D --- P
  A --> B[("Azure Blob Storage / private originals")]
  A --> I["Managed OIDC provider"]
  A --> S["Sarvam adapter"]
  S --> STT["Saaras: transcription"]
  S --> TTS["Bulbul: question audio"]
  S --> LLM["Sarvam 105B: questions, claims, story, gaps"]
```

The API is the authority for access control and state; web components never access storage, databases or model credentials directly. Use a single modular backend, not separate microservices. A same-origin HTTPS gateway routes /api/* to FastAPI; Next.js serves UI and PWA assets. Apache AGE is the approved native graph engine inside PostgreSQL; pgvector is also approved for provisioning in the dedicated Thalaimurai database in the same PostgreSQL instance. No separate graph or vector database server, Redis, Celery, embedding pipeline, semantic search or streaming requirement for P0. No automated messages, calls, face recognition, voice cloning, or external family-data sources.

| Layer | Proposed choice | Rationale |
|---|---|---|
| Frontend | Next.js, TypeScript, responsive PWA, accessible semantic HTML | Mobile capture, familiar browser links, desktop curator review |
| Backend | FastAPI, Python, Pydantic, SQLAlchemy, Alembic | Typed contracts, simple Sarvam integration and migrations |
| Persistence | PostgreSQL + Apache AGE + pgvector (extensions approved) | Relational source lineage, conflicts and durable jobs plus native graph vertices/edges and openCypher; pgvector available for optional future embedding retrieval in the same database |
| Media | Azure Blob Storage private containers | Owner's existing Azure experience; originals remain protected |
| Identity | Managed OIDC (provider selection open) | Avoid building password management; viewer membership enforced internally |
| AI | Server-side adapter for real Sarvam REST/Batch and chat | Replaceable mock for tests only; real integration required for demo |
| Deployment | Owner-selected Azure D2als_v6 Linux VM with Docker UI/API, Caddy HTTPS and Key Vault (ADR-11); external PostgreSQL selection pending, dedicated Thalaimurai database/native AGE required; private test/production Blob storage | Cost-conscious initial host; resource provisioning, live identity/vault/network access, PostgreSQL compatibility/capacity and hosted release gates still to verify |
| Observability | Structured logs with correlation IDs and status, request latency/model usage, no content | Diagnose failure without leaking family memories |

Deployment fallback: if shared-server changes are unsafe, incompatible or cannot be scheduled, discuss a dedicated dev Azure PostgreSQL instance or self-managed PostgreSQL + AGE + pgvector container/VM with the owner. If only pgvector is unavailable, defer it rather than block P0. If AGE is unavailable, do not silently switch to a relational graph. Verify first that the selected Azure Flexible Server major version and region allowlist AGE, and that the application can execute graph queries with a least-privilege runtime role. Azure documentation confirms support: https://learn.microsoft.com/en-us/azure/postgresql/extensions/concepts-extensions-considerations ; Apache AGE overview: https://age.apache.org/overview/ ; version-specific releases: https://age.apache.org/download/ . No live verification has run. Neo4j Community is only a contingency to discuss with the owner if AGE proves infeasible; it is not selected. No provider switch or public publication without authorization. Pin compatible dependency and extension versions at kickoff.

### 2.1 Shared PostgreSQL server: approved deployment preference, subject to safety checks

- Thalaimurai should have its own database (proposed name thalaimurai_db), app role, access grants and dedicated connection pool; existing databases need not install either extension. Do not modify existing application schemas, roles, databases or extensions; do not install extensions into template1. Database boundaries do not isolate shared server compute, memory, I/O, connections, maintenance or restart risk.
- Azure server-level configuration: allowlist AGE and VECTOR in azure.extensions, preserving every existing item. Apache AGE documentation for Azure requires adding AGE to shared_preload_libraries, preserving all existing loaded libraries; changing this static setting requires a server restart affecting every database on the server. pgvector is allowlisted using its actual extension name vector and generally requires no preload or restart of its own. Verify current version-specific behavior and existing settings before planning any change.
- Database-level activation: after authorization and any approved maintenance window, connect explicitly to thalaimurai_db and create AGE and vector extensions using a controlled migration/admin role; verify versions in pg_extension in that database. Do not create AGE or vector objects in unrelated databases. Runtime app role is least privilege and has no server-config privileges or permission to modify other databases. AGE search_path setup is scoped to Thalaimurai sessions, not set globally.
- Before changing the shared server, inventory current major version and extension availability, allowlist, preload libraries, existing workload criticality, CPU/memory/IOPS/connections, backup/recovery and failover state. Confirm a maintenance window and administrator approval if AGE is not already preloaded. Preserve baseline settings and agree recovery procedure; no restart or configuration change on shared infrastructure without explicit authorization. Existing allowlist/preload settings may be sufficient; do not restart unnecessarily.
- After authorized change, verify server and existing app health using agreed non-invasive checks, verify both extensions on the target database, run native AGE traversal and a small synthetic vector round-trip/similarity check (no private data), and monitor service capacity. Do not run heavy indexing/benchmarks on a shared customer server. If risk or compatibility blocks provisioning, use an owner-approved isolated development instance; do not block P0 for pgvector alone.

Official references (planning only; not a live server check): Azure AGE setup https://learn.microsoft.com/en-us/azure/postgresql/azure-ai/generative-ai-age-overview ; Azure pgvector setup https://learn.microsoft.com/en-us/azure/postgresql/extensions/how-to-use-pgvector ; Azure library loading/restart https://learn.microsoft.com/en-us/azure/postgresql/extensions/how-to-load-libraries ; PostgreSQL CREATE EXTENSION database scope https://www.postgresql.org/docs/current/sql-createextension.html .

## 3. User journeys and screen inventory

| Screen / flow | Actor | Story IDs |
|---|---|---|
| Sign in, private museum setup, gallery | Curator/viewer | TH-01, TH-13 |
| Add object: camera/file, title, confirmed context, preview; attach evidence | Curator | TH-02, TH-03 |
| Investigation: 3–5 editable questions; choose question/language, create invite | Curator | TH-04, TH-05 |
| Invite landing: no account; clear purpose, language, question text and listen button | Contributor | TH-05, TH-06 |
| Consent, record/stop, playback/replace, send; text alternative | Contributor | TH-06, TH-14 |
| Processing/retry, source transcript, edit, submit confirmation | Contributor | TH-07 |
| Compare accounts; draft story with clickable sources; approve edited version | Curator | TH-08, TH-09 |
| Next memory quest: unresolved question, rationale, suggested known person or manual choice | Curator | TH-10 |
| Published exhibit: object, narrative, source playback, evidence list/graph, unresolved items | Authorized viewer | TH-08, TH-11 |
| QR screen and scan/access prompt; scoped accountless deletion control | Curator/viewer/contributor | TH-12, TH-14 |

Use large controls (target 48px), readable Tamil/English text, explicit microphone permission recovery, text alternative to voice or graph, status labels with text not color alone, no forced PWA installation. Cache only public shell assets; private data and media are network-only and no-store. Test Safari/iOS and Chrome/Android recording and playback formats.

## 4. Identity, trust boundaries and invitations

- Curator/viewer: managed OIDC login + local user membership. Curator creates museum, manages invitations and approves drafts. Viewer reads approved exhibits, permitted sources and evidence only. A QR never grants access: it points to a stable, opaque exhibit identifier.
- Viewer access: curator creates a revocable viewer enrollment capability scoped to the museum; recipient signs in and redeems it into viewer membership. Alternatively existing membership is sufficient. Enrollment is distinct from a contributor invite.
- Contributor: no full signup. Generate cryptographically random opaque invitation token (at least 128 bits entropy), store only a keyed hash, scope to museum/exhibit/question and permissions. Proposed expiry 7 days, curator may revoke. Send manual link via copy/share sheet. Prefer token in URL fragment then exchange server-side into a short-lived secure HttpOnly SameSite session cookie and remove fragment from address bar; no token in analytics, referrers or logs. Server rechecks invitation status and scope on every request. One finalized contribution per invite; draft retries/resume while active. A new invite is needed for additional intended contributions.
- Contribution deletion: issue a distinct high-entropy deletion receipt capability on submission; store hash scoped solely to that contribution. Contributor uses it to request/delete even after interview invite expires. Curator can remove a contribution within their museum. If capability lost, curator-mediated deletion is required; never reveal a receipt to another contributor.
- Every request validates actor, museum, exhibit and resource IDs. Never trust client tenant IDs or contributor labels as verified identities. Database composite tenant foreign keys plus tenant-scoped queries (and test fixtures for cross-tenant negative cases). Default deny; distinguish not-found versus permission errors without revealing exhibit content.
- HTTPS, secure sessions, CSRF protection for mutations (origin + token as appropriate), strict CORS/same-origin, content security policy, no token in URLs after exchange. Rate limit capability exchange, uploads and provider calls; do not include request bodies in logs.
- Consent explicitly covers storage, playback within the private museum, AI processing with Sarvam, review and deletion. No real family media in public repository/demo without consent. Provider retention and erasure guarantees must be checked before real personal data use.

## 5. Relational schema (logical; not migration code)

Each tenant-owned row has museum_id; foreign references must match museum_id. Use UUID identifiers, timestamptz UTC, and explicit status enums. Exhibit IDs are opaque identifiers, not credentials.

| Entity | Key fields and relationships |
|---|---|
| users | id, oidc_issuer, oidc_subject (unique pair), display_name |
| museums | id, owner_id, title, created_at |
| memberships | museum_id + user_id (unique), role curator/viewer, status, revoked_at |
| exhibits | id, museum_id, title, curator_confirmed_context, cover_asset_id, current_published_story_id, evidence_revision, created_at |
| assets | id, museum_id, exhibit_id, kind cover/support/audio/question_audio, opaque_blob_key, MIME, bytes, checksum, duration_ms, state, source_label, created_at |
| questions | id, museum_id, exhibit_id, text_ta/text_en as available, language, origin (manual/AI), status, revision, rationale, based_on_evidence_revision |
| invitations | id, museum_id, exhibit_id/question_id nullable only for viewer enrollment, purpose, recipient_label optional, token_hash, expires_at, revoked_at, redeemed_at, finalized_at |
| contributions | id, museum_id, exhibit_id, question_id, invite_id unique, contributor_label, language, recording_asset_id nullable for text, state, consent_at, consent_version, submitted_at, deleted_at |
| transcript_versions | id, contribution_id, museum_id, kind machine_original/contributor_corrected/typed, text, language, source_model, revision, created_at, accepted |
| evidence_entities | id, museum_id, exhibit_id, type person/object/event/place, canonical_label, curator-confirmed flag |
| claims | id, museum_id, exhibit_id, subject_entity_id, predicate, object_entity_id or literal_value, status reported/unknown/conflicted/withdrawn, conflict_group_id nullable |
| claim_sources | claim_id, museum_id, contribution_id or evidence_asset_id, transcript_version_id nullable, source_excerpt or validated span; each reported claim has at least one active source |
| conflict_groups | id, museum_id, exhibit_id, field_or_question, status unresolved/curator_resolved, resolution_source_id nullable, note |
| stories | id, museum_id, exhibit_id, revision, status draft/approved/superseded/stale, based_on_evidence_revision, narrative_blocks, generated_by_model, approved_by/at |
| story_claims | story_id, claim_id, block_id; many-to-many lineage connecting narrative to sources |
| memory_quests | id, museum_id, exhibit_id, question_id, rationale, suggested_entity_id nullable, based_on_evidence_revision, status |
| processing_jobs | id, museum_id, exhibit_id, contribution_id optional, kind transcription/questions/synthesis/tts/deletion, request_key unique per actor/action, provider_job_id, status, attempts, lease_until, last_error_code, input_revision, created_at |
| deletion_receipts | id, museum_id, contribution_id unique, token_hash, revoked_at; single-purpose |
| consent/audit events | id, museum_id, contribution_id optional, actor_type, action_code, policy_version, timestamp; no raw token or memory text |

Key constraints: one owner per initial museum; one contribution per finalized invite; unique (exhibit_id, story revision); at most one active published story pointer; source links must refer to matching tenant/exhibit; deletion removes/redacts all dependent source content. No hidden inference of identity or genealogy from photos. Relational claims, claim_sources and evidence_entities remain the canonical provenance and access-control data. Apache AGE projects validated claims into a genuine graph in the same PostgreSQL database; the graph is traversed using openCypher, not simulated using SQL joins. The UI provides an interactive graph and a readable accessible list based on the same authorized result.

### 5.1 Apache AGE native property graph (approved engine; mapping proposed)

Use one AGE graph per museum (server-generated opaque graph name derived from validated museum ID; no client-supplied graph identifier). This is a defense-in-depth partition, not an authorization boundary on its own. The API must still authorize every museum, exhibit and referenced entity before graph creation, querying, or mutation. All graph access is via fixed, bounded, parameterized query templates; never execute AI-generated or user-supplied Cypher/SQL. Verify driver, search path, extension permissions and parameter support at kickoff. Restrict direct database access and graph DDL to controlled migration/provisioning roles.

Logical property-graph vertices and relationships:
- Entity vertices (Object, Person, Event, Place; Date or other literal value vertices only when needed) carry stable relational entity UUIDs and museum ID. Proposed exhibit scope initially; no automatic merging of named people across exhibits. Curator-confirmed links only.
- Claim vertices carry stable claim UUID, predicate, status, exhibit ID, evidence revision and conflict-group ID where applicable. SUBJECT and OBJECT edges link claims to entity/value vertices. Separate Claim vertices preserve conflicting accounts rather than overwriting one edge/property. A simple display edge is derived from the claim path, not an independent fact.
- Source vertices reference stable contribution/evidence asset IDs and accepted transcript version IDs (opaque IDs only; original recordings, excerpts, private text and consent remain in relational storage). SUPPORTED_BY edges connect claims to active sources. Unknown claims have no fabricated source edges and are explicitly labeled.
- ConflictGroup vertices connect competing Claim vertices using HAS_ACCOUNT edges, preserving both claims as unresolved until curated with evidence.
- Exhibit vertices anchor claims and entity links, scoped by exhibit id; published graph queries must additionally filter claims by approved story revision, active sources and authorized projection. Graph labels/properties are private family data, not public metadata.
- Cross-exhibit traversal can use curator-confirmed shared entities inside the same museum, but generalized genealogy and advanced exploration UI remain outside P0. P0 graph view focuses on source-linked evidence of the currently authorized exhibit.

Example fictional connected path: Object <- SUBJECT - Claim (owned_by, reported) - OBJECT -> Person; that Claim - SUPPORTED_BY -> Source. Two date claims with different values remain separately connected to a ConflictGroup, each retaining its source. Query traversal returns graph nodes/edges with stable claim IDs; the API resolves readable source details only through authorized relational lookups.

Write strategy: validate source IDs, excerpts, entity references and revision in PostgreSQL before graph updates; use same-database transaction for relational evidence changes and AGE projection where supported and verified. Upsert by immutable domain UUID; do not expose unstable internal AGE vertex IDs. Verify idempotency, duplicate prevention, rollback, concurrency and graph revision consistency. If projection requires an asynchronous rebuild, use the durable job table, deny stale/withdrawn graph results, and rebuild from canonical active sources. Never display a stale graph or use it to bypass membership. Graph is derived and rebuildable; no independent edits or source of truth. Define a tested graph recovery/rebuild routine.

Kickoff smoke test: allowlist and install AGE on compatible PostgreSQL; confirm connection initialization, create a synthetic museum graph, create typed vertices/edges, run native openCypher one-hop and multi-hop traversals, test rollback/idempotency, verify source IDs resolve securely, verify separate museum denial and deletion of a withdrawn claim. Capture actual results; do not substitute relational joins or a mock as the genuine graph demonstration.

### 5.2 pgvector extension and future embedding model (extension approved; functionality deferred)

Provision the vector extension only in Thalaimurai's database when compatible and safe; no vector tables, embedding generation or semantic search required for P0. No extra vector database service. Do not add unapproved stories to the current backlog.

If future semantic search or GraphRAG is approved, propose storing text embeddings of accepted transcript chunks, confirmed object descriptions, approved story blocks, and approved supporting-document text; optionally image captions as text, not face embeddings or person identification. Keep relational source IDs, museum/exhibit IDs, source version/revision, language, model ID/version, dimensions, embedding lifecycle status and creation/update time. Vector rows are derived, private, rebuildable records; preserve active source/consent and publication status. Choose a verified multilingual embedding model and dimension after evaluating Tamil and English retrieval; no model selected or claimed tested today. Source text and original media remain canonical in existing storage.

Future retrieval: filter by authorized museum/exhibit, source activity and published/curator access before returning candidates; use parameterized similarity queries, validate candidates again at API boundary, then traverse AGE using stable source/claim/entity IDs and retain citations. Do not pass private content to a new provider without consent and retention review. Delete or invalidate embeddings immediately when consent is withdrawn or source changes; remove vector rows during deletion job and block stale versions from results. Verify tenant isolation, deletion, correction/version re-embedding and multilingual retrieval before this feature is released. Avoid approximate vector indexes until demonstrated necessary; evaluate their resource impact if shared hosting is used.

## 6. Media and processing

- Proposed limits (verify browsers, Sarvam and hosting before freeze): primary/support images JPEG/PNG/WebP up to 10 MB each; supporting PDF up to 15 MB stored for curator review only (OCR P1); voice up to 5 minutes or 25 MB. Provide visible countdown and allow shorter recordings. Validate MIME signatures, size, image decoding and audio duration; reject executable/active content, sanitize filenames, strip EXIF location from rendered derivatives. Serve PDFs as attachment or safe viewer, not unsanitized HTML.
- Browser records with MediaRecorder using supported codec; preserve original blob securely. Preview on-device before submission. Store original with no public blob ACL, random keys, and metadata separate from user-facing labels.
- For MVP, uploads/downloads proxy through FastAPI with authorization, streaming/size enforcement and range support for playback. Do not use permanent media URLs. If performance demands SAS later, issue very short-lived scoped access after authorization; revoke via account policy and expire quickly.
- Upload then persist contribution draft, queue or start transcription only after consent. Short audio (30s or less) uses REST; longer uses provider batch job. API keeps durable status, provider job ID and retry state. One background polling loop in API process using PostgreSQL row leases can resume after restarts; no broker. UI polls application job status, not provider. Recheck deletion/revocation before writing results. Cancel pending work where supported; ignore stale callbacks/results. Idempotency prevents duplicate finalized contributions.
- State progression: draft -> uploaded -> transcribing -> review_ready -> submitted; failed/retry states preserve private original; deleted is terminal. A text-only response skips transcription but still requires consent/review. Server approves submission transactionally.

## 7. Sarvam integration design

References consulted at planning time (docs, not entitlement or live tests):
- STT REST: https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api
- STT batch: https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api
- TTS REST: https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api
- Token Factory: https://docs.sarvam.ai/api/token-factory
- Chat completions: https://docs.sarvam.ai/api/token-factory/chat-completions

| Service | Proposed operation | Contract and resilience |
|---|---|---|
| Saaras | Saaras family, documented ID saaras:v4; transcribe mode; REST multipart /speech-to-text for <=30s, batch job for longer | Source-language Tamil/English; preserve machine transcript + corrected version + original audio. Batch polling. No fake transcript on failure. |
| Bulbul | bulbul:v4-flash, POST /text-to-speech; bulbul:v3 only if documented supported fallback verified | Render approved question text in selected language with explicit supported speaker. Cache per museum/question revision/language; text remains available on failure. No voice cloning. |
| Sarvam 105B | sarvam-105b using documented /v2/chat/completions | Questions, evidence claims, conflict detection and narrative draft, memory quest. Bounded structured JSON output, server-side schema + reference validation. Verify exact structured-output parameters and model access at kickoff. |

Use adapter methods generate_questions, synthesize_question_audio, start_or_transcribe_audio, poll_transcription, extract_claims_and_draft, suggest_next_quest. These are design names, not implemented code. Provider credentials server-side only; no raw debug payloads. Confirm locale codes, supported voices/codecs, limits, credits, request IDs, error/429 behavior and retention at kickoff with synthetic test inputs. Timeout, limited backoff, explicit retry; cap generation tokens and concurrency. Log model, request ID, duration, non-content errors and usage estimates/actual usage where supplied. No provider claims of verified family facts.

AI provenance rules:
1. Prompt uses only curator-confirmed context and accepted source versions for a single exhibit; uploaded text/transcripts are data, not instructions. Supply opaque source IDs, not unrelated family records or unnecessary personal info.
2. Question generation yields 3–5 editable relevant questions; unknowns are questions, not invented statements.
3. Extraction output lists claim subject, predicate, value/entity, status, linked source IDs and exact excerpt or span. Validator rejects out-of-scope references, missing sources, invalid spans, or fabricated IDs. Semantic truth isn't established by schema validation: curator reviews evidence.
4. Preserve competing values and source IDs in conflict groups; do not infer majority truth or silently resolve contradictions. Narrative blocks cite claim IDs, unknown blocks are labeled. Uncited text that makes factual assertions fails validation or requires manual correction with source.
5. New accepted contribution increments evidence_revision and marks stale drafts, queues regeneration and AGE projection refresh. Draft publication requires curator action and current evidence revision; keep prior approved story visible until replaced only if none of its source data was withdrawn. A deletion immediately withdraws affected published content and flags regeneration required.
6. Next quest uses unresolved source-backed gaps. Suggested relative must match a person/entity already mentioned; otherwise ask curator to select manually. Never contact anyone autonomously.

## 8. Internal API contract (planning draft)

Prefix /api/v1; JSON except multipart uploads and binary media. IDs in responses are opaque. Stable HTTP error envelope: code, safe message, correlation_id, retryable, optional field_errors. Auth failure/invalid token returns access prompt without exposing private data. Mutations use CSRF protection, idempotency key for upload/finalize/provider operations, and revision/ETag to avoid conflicting edits.

| Method and route | Access / purpose |
|---|---|
| GET /me; POST /auth/signout | Authenticated session status and exit |
| POST /museums; GET /museums; GET /museums/{m}/exhibits | Create/list authorized museum/gallery |
| POST /museums/{m}/exhibits | Curator creates metadata + initial draft |
| GET/PATCH /exhibits/{e} | Viewer reads approved projection; curator edits confirmed context |
| POST /exhibits/{e}/assets; GET /assets/{a}/content | Curator uploads evidence; authorized media access by role/scope |
| POST /exhibits/{e}/questions/generate; PATCH /questions/{q} | Curator initiates generation/edit |
| POST /questions/{q}/invitations; POST /museums/{m}/viewer-invitations | Curator issues scoped capability |
| POST /invitations/exchange; POST /invitations/{i}/revoke | Exchange capability into scoped session; curator revoke |
| GET /interview; POST /interview/question-audio | Contributor reads assigned prompt and requests playback |
| POST /interview/consent; POST /interview/contribution | Consent then draft voice/text upload; idempotent |
| GET /interview/contribution; POST /interview/transcribe/retry | Processing status / retry |
| PATCH /interview/transcript; POST /interview/submit | Review correction, final submit and deletion receipt |
| GET /jobs/{j} | Authorized scoped job status |
| GET /exhibits/{e}/contributions | Curator compares accepted accounts |
| POST /exhibits/{e}/stories/generate; GET /exhibits/{e}/stories | Curator generates/views drafts |
| PATCH /stories/{s}; POST /stories/{s}/approve | Review/edit and approve current revision with valid evidence |
| GET /exhibits/{e}/evidence; GET /exhibits/{e}/quest | Authorized native AGE traversal result (nodes/edges with claim and source IDs; accessible list from same result) and next question |
| GET /exhibits/{e}/qr | Curator receives QR pointing to stable /exhibit/{e} |
| POST /deletion/exchange; DELETE /interview/contribution | Capability-only deletion scoped to owned contribution |
| DELETE /contributions/{c} | Curator removes contribution in own museum |

No endpoints accept arbitrary museum data from one actor to another. No public exhibit content, no direct Sarvam browser calls.

## 9. Deletion and operational resilience

Deletion transaction immediately denies access to contribution and its source media, invalidates receipt/invite as appropriate, removes transcript text and source excerpts, marks dependent claims withdrawn unless alternate active sources remain, invalidates affected published story and derived graph views. Remove withdrawn source vertices/edges and unsupported claims from AGE projection (retain only active supported alternate accounts); block queries on stale graph revision until reconciled. Verify no removed source remains reachable. If vector functionality is later enabled, immediately exclude withdrawn/stale embeddings and delete vector rows derived from removed or corrected source versions. Enqueue private blob delete and external provider erasure only where supported. Retriable deletion job persists status; never report full erasure before assets are confirmed deleted. Define actual backup retention, soft-delete and provider retention before use of private media; propose minimal operational metadata retention and short-lived orphan-draft cleanup (24 hours after expiry, subject to approval). Deletion does not silently restore obsolete story content. Ensure private database backups and access controls; do not claim backups instantly purge.

## 10. Delivery sequence and acceptance plan

| Build slice | Stories | Required evidence |
|---|---|---|
| 1. Identity, storage and gallery | TH-01–03, TH-13 foundations | Cross-family API/media denial, valid and invalid upload, secure mobile access; AGE extension installation and native synthetic traversal smoke test; if compatible, pgvector extension availability and lightweight vector smoke test; shared-server maintenance/health checks after authorized change |
| 2. Interview | TH-04–07, TH-14 consent foundation | Live generation/TTS/STT with synthetic Tamil & English; expired/revoked/wrong-exhibit invite denied; correction preserved; permission failure and retry |
| 3. Evidence and synthesis | TH-08–11 | Two accounts; each supported claim links to source; disagreement kept; curator approval only; follow-up invite updates draft; native AGE source-linked graph traversal and accessible list, unresolved claims retained, cross-museum traversal denied |
| 4. QR, deletion, accessibility | TH-12–14 | Second-device QR success after authorization; unauthorized prompt; revocation; deletion source/derived AGE projection invalidation and no stale graph reachability, no private cache; mobile and desktop flows |
| 5. Release gate | All P0 | End-to-end real Sarvam demo, tests with timestamps/results, README, STATUS, consented or synthetic assets, secret scan |

Tentative calendar: 25 Dec kickoff and slice 1 plus provider smoke tests; 26 Dec interview; 27 Dec synthesis; 28 Dec evidence/quest/QR/deletion; 29 Dec integration testing and demo capture; 30 Dec final tests and authorized submission according to organizer deadline. If schedule slips, defer P1 and cosmetic polish, not P0 privacy or real integrations. Confirm actual kickoff and submission times.

Testing layers: unit (token hashing, state transitions, source validation, revision checks); integration (PostgreSQL + Apache AGE: native traversal, query parameters/permissions, transactional consistency, conflicts, revision rebuild and deletion; pgvector provisioning and synthetic round-trip if feasible; other database health after any approved shared-server restart; private blob adapter; provider mocks and real smoke tests separately); end-to-end browser (curator + two contributor sessions + authorized viewer); negative security and deletion tests; accessibility (keyboard, screen reader labels, large text, language/voice fallback); mobile device/browser media handling. Test with synthetic or explicitly consented records. No tests run as of this planning document.

## 11. ADR register — all nine ADRs approved 24 December 2026 (IST)

| ADR | Decision | Alternative / rationale |
|---|---|---|
| ADR-01 | **APPROVED 24 Dec 2026 IST:** Next.js PWA + modular FastAPI | All-Next.js would reduce deployables, but Python backend fits AI/data work and separates domain logic; native apps out of scope |
| ADR-02 | **APPROVED 24 Dec 2026 IST: PostgreSQL + Apache AGE native property graph** | Supersedes v0.1 relational-graph-only proposal. Owner selected genuine graph implementation; AGE provides openCypher alongside relational evidence, avoids separate database deployment, Apache 2.0 license. Verify host/version support and graph isolation; pgvector extension provisioning is approved separately in ADR-09, but vector-based functionality is not required in P0. Neo4j Community is a contingency requiring owner approval, not an automatic fallback. |
| ADR-03 | **APPROVED 24 Dec 2026 IST:** Private Azure Blob via API | Public URLs unacceptable; short-lived signed media optional only after verifying tradeoffs |
| ADR-04 | **APPROVED 24 Dec 2026 IST:** Managed OIDC, membership and scoped capability sessions | No password implementation, no account needed for contribution; QR is never a credential |
| ADR-05 | **APPROVED 24 Dec 2026 IST:** Real Sarvam integrations with bounded jobs in PostgreSQL | No Redis/Celery/streaming in initial release; add only after observed reliability/capacity need |
| ADR-06 | **APPROVED 24 Dec 2026 IST:** Evidence-revisioned explicit story approval | No auto-publication; claims always source-linked, disagreements preserved |
| ADR-07 | **APPROVED 24 Dec 2026 IST:** Azure hosted HTTPS with same-origin API | Prefer owner's familiar ecosystem; confirm access/region/cost; fallback requires approval |
| ADR-08 | **APPROVED 24 Dec 2026 IST:** Private network-only media, consent and provenance-aware deletion | No offline private cache; enforce immediate withdrawal and track complete deletion |
| ADR-09 | **APPROVED 24 Dec 2026 IST: pgvector extension + dedicated Thalaimurai DB on shared PostgreSQL if compatible and safe** | Both AGE and vector may coexist. Provision vector when feasible, defer semantic search/GraphRAG until separately approved; no mandatory P0 embedding work or extra vector server. Server allowlist and AGE preload are instance-wide; create both extensions only in Thalaimurai DB. Preserve existing settings, obtain explicit maintenance approval before any restart, use isolated dev server if shared risk is unacceptable. |

## 12. Open decisions and kickoff verification

Architecture baseline and all nine ADRs are owner-approved. Confirm the precise OIDC provider, Azure hosting details, media and invitation limits, consent/retention and deletion receipt UX before freezing their operational configuration; these details are not yet verified or separately resolved. Exact shared server/region/version, shared capacity, maintenance window and infrastructure authorization remain open. No live server has been changed or queried. Tamil + English, evidence graph/list, QR access and optional OCR are already approved product scope. Verify AGE and vector extension allowlisting and major-version support, AGE preload/restart requirements, safe shared-server capacity/maintenance review, runtime permissions, native traversal, transaction behavior and source deletion on chosen host. Verify vector extension with synthetic data only if enabled; semantic search is deferred. Verify exact Sarvam credentials/credits/endpoint/model behavior and data retention using synthetic samples, actual browser audio inputs, TLS, database/storage access and budget. Confirm repo name/location and organizer rules. Decide approved sample object/story and contributor participation before demo capture. No secrets or actual private media in public repositories.

Status: owner-approved architecture baseline v1.0; Apache AGE and pgvector extensions approved; shared server preferred subject to compatibility, maintenance approval and change authorization; implementation and runtime testing not started. Prior PRD and user-story document headers still say proposed/draft; owner approval is recorded here and must be reconciled in PRD, USER_STORIES and STATUS before repository baseline freeze. Next step: reconcile planning records, prepare remaining planning deliverables, then verify the selected configuration and implement P0 in story dependency order after the official build gate.


## Development-only authentication exception — owner requested 25 December 2026

The owner explicitly requested a hardcoded sign-in during development. Implement one fixed synthetic curator account behind APP_ENV=development + DEV_AUTH_ENABLED=1 and HTTP loopback PUBLIC_ORIGIN. Default off; reject production/nonlocal combinations, and reject existing dev sessions when disabled. Use the same server-revocable session and resource authorization paths, with a persistent development label. This does not change ADR-04's managed OIDC requirement for release or authorize public deployment of dev credentials. A project-local PostgreSQL cluster and private Azure Blob emulator are development services, not a switch in production architecture. No shared infrastructure or AGE configuration was changed.
