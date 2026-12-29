# Thalaimurai — Project status
As of 29 Dec 2026 (IST) | Phase: Azure deployment live; hosted smoke checks passed, full device/P0 acceptance pending
Owner: Ganesh Babu V

## TH-01 seven-day verified-email testing window — 29 December 2026

Owner authorized a second creator account and temporary open museum creation for a week. Preserved both owner accounts in the private allowlist; deployed API/Compose `c55f196f9f33` with `MUSEUM_OPEN_SIGNUP_UNTIL=2027-01-05T14:00:23Z` (5 January, 19:30:23 IST). Any user who completes email OTP can create a private museum until that deadline. After expiry, the allowlist resumes; existing memberships continue. Email verification, CSRF and cross-family controls are unchanged. Missing/malformed/timezone-less/expired deadlines deny the exception. No database migration or new email was needed.

Verification: **177 API tests passed**; hosted API/UI healthy and HTTPS/demo/AGE/media/access-boundary checks passed after deployment. Deployed-container/real-PostgreSQL integration passed non-allowlisted museum creation and second-user denial using synthetic identities and stubbed email delivery; temporary records cleaned. Scope recorded in PRD/USER_STORIES and the email OTP/deployment runbooks. No push/submission performed.

## TH-01 / TH-11 / TH-13 Azure VM deployment checkpoint — 29 December 2026

Owner authorized creating the selected VM and deploying/testing the app. Created `vm-thalaimurai-prod-ci` (D2als_v6, Ubuntu 24.04, 64 GiB Standard SSD, Central India/MCPP), static IP `20.204.83.250`, web-only inbound rules and DNS `thalaimurai.agiliztech.ai`. Installed Docker/Compose and built both committed-source Linux images successfully. Scoped VM managed identity to Key Vault secret reads and private deployment-artifact reads. Populated required app secrets without placing values in source or image builds.

**Live:** [thalaimurai.agiliztech.ai](https://thalaimurai.agiliztech.ai). Owner corrected the local credential; migration 0009 and dedicated `thalaimurai_app_prod` setup completed only in `thalaimurai_db`. Runtime AGE graph creation/query passed without LOAD. No other database migration/server restart performed. API/UI healthy, proxy running; TLS and HTTP redirect passed. Real managed-identity Key Vault reads and private Blob upload/read/delete passed.

Owner authorized one OTP email and supplied the received code: hosted sign-in, session/CSRF rotation, authenticated museum list, replay denial and sign-out revocation passed. Fictional guest demo enabled with two real Sarvam synthetic voice samples. Hosted story/AGE graph/private Blob image/audio ranges/demo session boundaries and private API denial passed. Browser demo, source selection, playback and mobile 390/320px layouts passed. Remaining: full hosted private-family contribution/review/deletion flow, physical device recording/install/private QR, Tamil review and load testing. TH-17 remains gated on full P0 checks. See [deployment record](../deploy/vm/DEPLOYMENT.md). No push/submission performed.

## TH-01 / TH-12 / TH-13 email OTP — 29 December 2026

Owner authorized direct email OTP without Auth0 and dedicated SMTP on the existing email service/domain. Provisioned MCPP-tenant Entra SMTP identity, service-scoped role, SMTP login `thalaimurai-smtp`, sender `thalaimurai@mail.feedback.agiliz.tech`, and username/password secrets in Thalaimurai Key Vault. Initial wrong-tenant new identity/role were removed after correction. Real Entra and TLS SMTP authentication passed; no email sent and no existing SMTP identities altered.

Implemented browser-bound single-use five-minute codes, durable send/verification limits, keyed hashes, safe SMTP failure handling, session/CSRF rotation, viewer-invitation preservation and curator email allowlist. Added welcome/join forms, migration 0009, Compose/Key Vault settings and ADR-12. No cloud database migration/deployment performed. Full API **172 passed**, web **39 passed**, TypeScript/production build and Compose validation passed. Hosted concurrency, mailbox delivery and actual device acceptance remain open. Runbook: [EMAIL_OTP.md](../deploy/vm/EMAIL_OTP.md). Operator must configure MUSEUM_CREATOR_EMAILS before creating a museum.

## TH-02 / TH-06 / TH-14 private cloud Blob provisioning — 29 December 2026

Owner authorized separate local-testing and production accounts in MCPP. Created `stthalaimuraitest5697` in new `rg-thalaimurai-test-ci`, and `stthalaimuraiprod5697` in existing `rg-thalaimurai-prod-ci`, both Central India/StorageV2/Standard_LRS/Hot. HTTPS required, TLS1.2 minimum, anonymous Blob access disabled at account level. Each has a private `thalaimurai-private` container. Live anonymous requests to both returned 409 PublicAccessNotPermitted. No account keys read, secret values stored or blobs uploaded; authenticated app acceptance remains pending. Existing local Azurite/configuration and other resources were unchanged. Details: [BLOB_STORAGE.md](../deploy/vm/BLOB_STORAGE.md).

## TH-11 Azure preloaded AGE compatibility — 29 December 2026

Verification: full API suite **161 passed**, one upstream deprecation warning; production Compose configuration validation passed. No live Azure database connection or deployment claimed.

Owner reported AGE installed in thalaimurai_db and requested skipping LOAD for Azure Flexible Server. Added AGE_PRELOADED=1 for Azure Compose deployment; local/self-hosted defaults remain 0. Graph sessions retain transaction-local search_path and statement timeout in either mode, reject invalid flags and never retry a failed Azure session with LOAD. Added focused connection-mode regressions. Live Azure app-role traversal remains unverified because the earlier SQL network connection timed out; owner-reported extension installation is distinguished from application verification.

## SQL AGE install attempt after credential handoff — 29 December 2026

Owner supplied the ignored local administrator credential and authorized installing AGE only in thalaimurai_db. The scoped TLS connection timed out before authentication, so CREATE EXTENSION and the synthetic graph probe were not executed. Shared server remains Ready with public networking enabled; existing firewall rules were inspected without change. No password reset, firewall change or other database modification occurred. SQL network reachability is the remaining prerequisite for installation; credential correctness has not been established by this timeout.

## Approved shared AGE enablement — 29 December 2026

Owner explicitly approved adding AGE and restarting `stepout2play-db`, preserving existing settings and installing only in `thalaimurai_db`. Dedicated database creation succeeded. azure.extensions changed from empty to `age`; shared_preload_libraries changed from `pg_cron,pg_stat_statements` to `pg_cron,pg_stat_statements,age`. Restart completed and server returned Ready. SQL CREATE EXTENSION is still pending an authorized administrator connection; no database administrator password was available in the configured project inputs, and local TCP connectivity to port 5432 timed out. Blank ignored `.local/postgres-admin.env` prepared for the owner; no password reset or firewall change made.

## Shared PostgreSQL provisioning checkpoint — 29 December 2026

Owner requested a dedicated database and AGE on the existing MCPP server. Identified `stepout2play-db` in `mcpp-purchase`, PostgreSQL 18. AGE is available in both parameter allowlists, but azure.extensions is empty and shared_preload_libraries is `pg_cron,pg_stat_statements`; no restart is pending. Database creation requested for `thalaimurai_db`. AGE server parameter changes/restart await explicit shared-server maintenance approval. Existing databases and server settings were not changed by the inspection.

## Key Vault and AGE instructions — 29 December 2026

Created dedicated `rg-thalaimurai-prod-ci` and Standard RBAC `kv-thalaimurai-prod` in MCPP/Central India under owner authorization. Vault-scoped Secrets Officer granted to current operator; live metadata listing succeeded with zero secrets. Repeatable uploader and blank ignored `.env.kv` prepared; ten fake-CLI tests passed and blank-file offline validation passed. See [Key Vault instructions](../deploy/vm/KEY_VAULT.md). Azure Flexible Server AGE commands are in [AZURE_POSTGRES_AGE.md](AZURE_POSTGRES_AGE.md); not executed. Current graph connection LOAD behavior requires Azure compatibility adjustment before hosted acceptance. PostgreSQL, VM, storage and DNS remain unchanged.

## TH-13 / P0 deployment preparation — Docker VM and Key Vault, 28 December 2026

- Owner selected D2als_v6 (2 vCPU / 4 GiB) and authorized UI/API Docker plus Key Vault integration; ADR-11 supersedes the Container Apps preference. PostgreSQL is external and pending the owner's confirmation. No VM/vault/storage/DNS/registry was provisioned and no deployment/push was performed.
- Added production API/web Dockerfiles, restricted build contexts, standalone Next.js output, `compose.yaml`, Caddy same-origin HTTPS routing and non-secret `deploy/vm/.env.example`. API/UI run non-root with read-only roots and temp/cache mounts; only TCP 80/443 is published. API is limited to 2 GiB, UI 768 MiB and proxy 192 MiB; concurrent large image workload remains unverified on this 4 GiB host.
- API Docker startup loads required database/session/Blob/Sarvam secrets and optional OIDC client secret through managed identity before app import/exec. Missing/invalid/unavailable secrets fail closed with safe errors, no stale-env fallback or partial update. Standard local uvicorn/dev behavior is unchanged. Migrations and guest seeding are explicit operator commands after the database/roles are confirmed.
- Verification: **156 API tests passed**, including **42 Key Vault bootstrap tests**; one upstream warning. **36 web tests**, TypeScript and production standalone build passed. Standalone welcome/manifest and privacy headers worked. Dependency consistency and full pinned Linux CPython 3.12 x86-64 wheel resolution passed.
- Official standalone Compose 5.8.1 and Caddy 2.11.9 passed configuration validation. `tools/verify_vm_config.py` passed real loopback UI/API path, cookie, audio-range, oversized-upload and failed-proxy log-redaction checks with synthetic stubs and no Azure/provider calls. Windows sandbox sockets required escalation for proxy/full API tests. The Linux image build/non-root/dependency/UI smoke job was added to GitHub Actions but has not run.
- Remaining: actual Docker image builds/runs (no engine installed here), VM managed identity/Key Vault network/RBAC, PostgreSQL/AGE, real Blob, OIDC, DNS/TLS, physical device and full P0 acceptance. Runbook and exact secret contract: [deploy/vm/README.md](../deploy/vm/README.md). TH-17 remains gated on P0 completion.

## Proposed VM hosting evaluation — 28 December 2026

- Owner is considering a Linux VM running Docker UI/API, Key Vault for secrets, separate cloud test/production Blob storage and DNS under `agiliztech.ai`; PostgreSQL choice is pending the owner's check. This remains a proposal rather than a provisioned deployment or an approved replacement of the Container Apps preference.
- [VM_HOSTING_PROPOSAL.md](VM_HOSTING_PROPOSAL.md) records feasibility, required code/deployment integration, live MCPP Central India quota and Microsoft retail prices. Recommended worked example: `Standard_D2as_v6` (2 vCPU / 8 GiB), about INR 3,974/month compute and a provisional INR 5,000–5,500/month light-use allowance excluding PostgreSQL, Sarvam, tax and listed variable services.
- Quota read succeeded: regional 30/52, Dasv6 8/10, Dalsv6 10/20 and Bsv2 6/10 vCPUs. Per-SKU restrictions/allocation were not established; the prolonged full catalog queries were stopped. No cloud resources, permissions, DNS records or deployments were changed.

## TH-17 approved next scope and infrastructure handoff — 28 December 2026

- Owner approved adding Hindi, Telugu, Malayalam, Bengali and Kannada **after the P0 checks are completed**. Together with Tamil and English, the target is seven contributor/interview languages. This records future scope only; no additional language is implemented or verified yet.
- Remaining P0 hosted/cloud, physical-device, Tamil and accessibility checks still take precedence. Per-language provider, voice, consent/copy, script rendering and real-flow verification are required before enabling TH-17 options. Story translation/narration remains TH-16.
- Infrastructure tasks and exact configuration handoff are recorded in [INFRA_CHECKLIST.md](INFRA_CHECKLIST.md). This is a repository-based pending/unverified list, not a live Azure inventory. The owner will work on infrastructure; no cloud resources, identity registrations or deployments were changed in this documentation update.

## Completed (owner confirmed)
- Hackathon registration
- Sarvam Discord joined
- API key obtained (never store key in docs)
- MVP scope and P0 user stories approved
- Architecture v1.0 approved, including Apache AGE and pgvector in PostgreSQL
- UX colour decision UX-01: Sepia & Sandstone (option 5), approved on 24 December IST; supersedes teal proposal

- UX decision UX-02: complete UI/UX baseline, layouts, screen flows and design system owner-approved on 24 December IST.

## Planning deliverables
- PRD v0.1 and user-story backlog v0.1
- ChatGPT project instructions and Codex AGENTS.md
- Mobile-first PWA / Call Family More track
- ARCHITECTURE.md v1.0 (owner-approved)
- UI_UX_DESIGN.md v1.0 and Thalaimurai_Wireframes.pdf: 24 screen specifications, all 14 P0 user stories mapped, 12 PDF pages; full baseline owner-approved. Static planning only.
- Static token-pair contrast checks passed; real application accessibility and runtime testing remain pending.

## Demo video, false disagreement and phone graph, 28 December

- A suspected disagreement now needs a second Sarvam check that reads the quotes. Real Sarvam, fictional text, 5 runs each: room vs festival place flagged 0 (was 4), fair vs gift 5, 1978 vs 1982 5, two uses 0.
- The evidence graph is one column per connection and no longer scrolls sideways on a phone.
- Added `docs/demo/thalaimurai-demo.mp4`: phone-sized browser, not a physical phone.
- API 88 passed, web 31 passed, typecheck and build passed.

## Whole-repo audit fixes, 28 December

- Phone photos up to 50 MP are accepted (was 20 MP, which rejected 24 MP iPhone stills).
- "1978" and "around 1978" are no longer shown as a disagreement.
- After a viewer accepts an invitation, a later OIDC sign-in no longer returns to `/join`.
- With OIDC configured, only subjects in `MUSEUM_CREATOR_SUBJECTS` can create a museum (empty: nobody). Set it before the first production sign-in.
- Graph, job and worker failures log error class, database code and call path, without messages.
- Story jobs are reserved for 15 minutes, and Generate returns the pending draft job instead of paying for a second one.
- Story replies may use 8192 tokens. Real Sarvam, five long fictional Tamil answers: 4096 failed 2/2, 8192 drafted 4/4; the support check handled 60 items.
- Added `.github/workflows/test.yml` (not yet run: needs a push). Removed a duplicated README paragraph.
- Local: API 87 passed. Web code unchanged; 31 tests and typecheck passed earlier the same day. OIDC behavior is tested with a mocked provider only.

## TH-20 — Try the demo, 28 December 2026

Owner approved a credential-free fictional showcase with private family museums protected. PR #2 was verified merged at `fdc4860` (including audit commit `ef804d9`); work started from that main revision on separate branch `feat/guest-fictional-demo`. This is the explicit demo-only exception recorded in PRD/USER_STORIES/ADR-10, not a general anonymous family viewer or P1 sandbox.

- Welcome **Try the demo** opens `/demo` without credentials. A generated brass lamp, two scripted fictional accounts, unresolved 1978/1982 dates, unknown shop and source-linked person/place/event claims form the showcase. Narrative/claims are prewritten. Two real Bulbul synthetic voice readings were generated at provisioning and labelled; no human recording/consent or live story/STT generation is implied.
- Separate default-off `/api/v1/demo/*` scope with signed 30-minute expiry/release epoch. No guest user, AuthSession, membership, processing job or paid browse call. Existing private sign-in survives demo entry/exit. Normal private API actor/membership requirements are unchanged.
- Migration **0008** adds the controlled fictional release registry. Reserved fixture IDs, exact public fields/source links/status and Blob hashes are validated. Arbitrary museum selection, private pointer/media swaps, extra exhibits, altered/unpublished fixture data and cookie tampering fail closed. Demo seeding copies no family data and refuses ID collisions.
- `tools/seed_demo.py --with-audio` provisions once and prepares genuine AGE relationships; repeat runs reuse the fixture/audio. Guest graph reads only traverse; no guest-triggered reconciliation/model calls. `DEMO_ENABLED=1` is enabled only in ignored local configuration for the preview; example defaults remain off. No public deployment/push is implied.

Verification:

- Full API regression **111 passed**, one upstream Starlette/AnyIO warning. Includes all merged audit tests plus default-off/missing fixture, guest reads, ID/query/body scope tampering, private published and draft read/write denial, media/source integrity, CSRF, signed-cookie expiry/epoch/forgery, disable/inactive release, and preservation of private login.
- Web **36 passed**, TypeScript and optimized Next.js build passed. Covers welcome entry, demo-only requests/media URLs, hidden write controls even with conflicting props, startup retry, clearing expired content and gallery/story navigation.
- `tools/verify_guest_demo.py` passed on real isolated PostgreSQL/AGE/private Azurite with provider calls forbidden. Verifies Secure/HttpOnly guest cookie, canonical fictional image and synthetic WAV/ranges, six native relations without graph regeneration, separate private published sentinel museum/media denial, no memberships/jobs and exit/kill switch. Sentinel fixtures cleaned; showcase retained. Ignored `.local/guest-demo-verification.json`.
- Browser: signed out first; welcome CTA → fictional gallery → exhibit/conflicts → source playback (real synthetic WAV progressed, readyState 4) → graph selection with Enter → gallery → Leave demo. A private exhibit URL still showed only generic sign-in and no exhibit metadata. 375px/320px layouts had no page overflow; graph scroll stays contained. Mobile screenshot inspected, viewport reset.
- Local production preview: `http://127.0.0.1:3015/demo`, API loopback `8015`; ignored local PID/log files. Replaced this session's older preview processes only. Existing PostgreSQL clusters and private family rows were preserved.

Remaining: live hosted HTTPS/OIDC/Azure acceptance, physical-device checks and fluent Tamil/accessibility review as recorded below. No hands-on guest recorder or curator sandbox, P1 features, cloud provisioning, publication or submission added.

## Day 4 — TH-11 / TH-12 / TH-14, 28 December

Owner requested completing native AGE first in an isolated local database, then viewer access, QR and deletion, with docs and tests. This milestone supersedes the earlier open/partial notes below; those remain as dated history. No P1 started.

| Story | Implemented and verified locally | Release limits |
|---|---|---|
| TH-11 | Genuine AGE projection and prepared openCypher traversal of shared entities, claims, sources and unresolved conflict groups. Museum-isolated graph names; canonical membership/source/revision checks; bounded queries; interactive keyboard-operable graph plus readable list and source quotes/playback. No SQL graph fallback. | Local runtime uses the community Windows AGE build; production packaging/least-privilege grants remain open. Entity labels reflect reported claims, not identified people or verified history. |
| TH-12 | Separate seven-day, single-use viewer enrollment links, hash-only token persistence, fragment exchange, sign-in and explicit acceptance, viewer/member revocation. Stable server-generated exhibit QR contains no credential or personal details. Generic unauthenticated prompt; viewer reads approved content only. | Browser viewer path checked with the guarded local synthetic identity; live OIDC and physical second-device HTTPS scanning remain open. |
| TH-14 | Curator-confirmed removal and contributor receipt share the withdrawal path. Transcript versions, claim excerpts, affected stories and generated quest snapshots removed/redacted; original/normalized/prompt Blob cleanup; AGE purge or durable retry, with reads blocked from stale/withdrawn evidence. Progress distinguishes storage and graph completion. | Provider/backup retention remains separate. No claim of immediate backup/provider erasure. |

### Isolated database resolution

- Existing project-local PG18 cluster at `127.0.0.1:55439` was preserved. No shared database/server configuration changed.
- New `.local/postgres-age` cluster at **127.0.0.1:55440**, PostgreSQL **17.2**, AGE **1.5.0**, vector **0.8.0**. Both extensions and vector distance round-trip checked. Migration head **0007** applied.
- No Docker or working WSL runtime was available. Portable community bundle: `ShanGor/apache-age-windows`, release `PG17/v1.5.0-rc0`; source and observed archive hashes are recorded in README. This resolves local native AGE testing; it does not approve that old community binary for production.
- `tools/local_age.py` provisions only project-local files/services and points the existing ignored API `.env` at the new cluster, preserving other settings and keys. Old PG18 rows are not automatically migrated. Generated credentials and evidence remain ignored under `.local`.
- Local admin role is a provisioning convenience, not a deployment runtime role. No semantic retrieval/embedding features added.

### Verification evidence

- Full API regression: **83 passed**, one upstream Starlette/AnyIO deprecation warning. Includes viewer token scope/expiry/revocation/replay, CSRF, role/cross-family denial, source-aware curator removal, derived quest redaction and graph-outage cleanup recovery. SQLite unit tests are not claimed as native AGE evidence.
- Web tests: **31 passed**; TypeScript and Next.js production build passed. Includes keyboard relation selection/source disclosure, revision-change clearing/error retry, separate viewer/QR controls, removal confirmation/retry, enrollment expiry and network-exchange retry.
- `tools/verify_day4.py`: real isolated PostgreSQL/AGE and private Azurite with **mocked Sarvam**, synthetic WAV/typed fixtures. Native SUBJECT/OBJECT/SUPPORTED_BY/HAS_ACCOUNT traversal, shared entity vertices, two conflicting accounts, separate viewer enrollment/session, approved audio, membership revocation, cross-family denial and native graph/Blob deletion passed. Own fixtures cleaned up. Ignored `.local/day4-verification.json`.
- QR PNG independently decoded with ZXing-C++ 2.3.0 and matched the exact stable URL. Decoder installed only in ignored local verification tooling, not an application dependency.
- Capture/supporting-evidence regression against the new PostgreSQL cluster/private Azurite passed via `tools/verify_local.py`: original preservation, image/PDF sources, retry deduplication, unchanged object/cover and sign-out media denial. Ignored `.local/integration-verification.json`.
- `tools/verify_story.py`: **real Sarvam 105B** source-backed drafting, follow-up, conflicts, approval and withdrawal passed with fictional text on the new PostgreSQL cluster. The verifier also traverses native AGE; see latest `.local/story-verification.json`.
- Browser: production preview, curator graph selection with Enter, source evidence and QR image loading; viewer fragment removal, local sign-in, explicit enrollment, gallery and approved exhibit without curator controls. 375px and 320px page reflow checked without page overflow; graph has its own horizontal scroll panel. Desktop layout also inspected. Fictional browser fixture is explicitly marked as prewritten test data, not live AI output.
- Local preview for this review: `http://127.0.0.1:3014`, API on loopback `8014`; temporary PID/log records are ignored under `.local`. Restart old API processes before using the newly selected DB. Normal README startup remains web 3000/API 8000.

### Next work / remaining release gates

Day 5: all-P0 demo integration and physical-device acceptance. Verify real HTTPS phone camera/microphone/installation and QR scanning, live managed OIDC/callback, real Azure configuration and production AGE packaging/least-privilege identity. Fluent Tamil consent v3/copy and full accessibility review remain open. English consent v3 is owner-approved. Keep original/derived retention claims accurate. No deployment, push, social publication, points submission or final hackathon submission is included in this milestone.

## Code review fixes (TH-08/TH-09), 27 December

- A verbatim quote is no longer enough: a second Sarvam 105B check must agree that the quotes state each claim and each story sentence, or it is dropped. Unsupported claims can no longer reach a draft unless the model check itself is wrong.
- A curator's reworded sentence is checked against its own quotes before saving. If the check is unavailable, nothing is saved.
- A separate pass looks for disagreements worded differently (bought at a fair / received as a gift), alongside the existing label and number rules.
- Sarvam JSON mode sometimes returned incomplete output, including on the TH-08 drafting call; a missing last brace is repaired and other invalid output retried.
- Verified: API 64 passed; `tools/verify_evidence_check.py` (planted errors) and `tools/verify_story.py` each passed 6 of 6 real runs. Fictional text only, small sample.
- Limits: the check is the same model judging itself, it sometimes rejects a true statement, and it can miss disagreements. Curator review is still required. Drafts created before this change were not re-checked; create them again.
- Owner approved the English consent `interview-2026-12-v3` wording on 27 December. The Tamil version still needs fluent review.

## TH-08 to TH-11, 27 December

| Story | State |
|---|---|
| TH-08 | Done locally. AI draft from reviewed answers and curator context; claims kept only with a verbatim quote; curator edit/remove and approval; source quotes and playback; removal withdraws affected stories. |
| TH-09 | Done locally. Differing accounts shown side by side as unresolved; the server words the disagreement and it cannot be edited out. Detection depends on the model labelling it, plus a check for differing numbers. |
| TH-10 | Done locally. One question with reason; suggested person only if named in a source; curator creates the invitation; a new submission queues a refreshed draft. |
| TH-11 | Historical Day 3 state: readable source-linked list only. Native AGE and interactive view completed locally in the Day 4 milestone above. |

Verification: API 60 passed, web 24 passed, typecheck and build passed. `tools/verify_story.py` passed with real Sarvam 105B, local PostgreSQL and the Blob emulator (fictional typed answers). Curator story panel checked in a browser at 375px. Not checked: viewer account in a browser, a real phone, real Azure.

Decisions needing owner review:
- Consent is now `interview-2026-12-v3`: it adds story drafting by Sarvam and playback/quotes for invited members after approval. Only v3 answers are used in stories. Owner approved the English wording on 27 December; Tamil still needs fluent review.
- Story text is English only (translation is TH-16, P1).
- Historical Day 3 gap: viewer invitation flow was absent. Day 4 adds real enrollment into viewer membership; seeded membership is no longer required for that flow.

Restart any running API after pulling, and run `alembic upgrade head` (migration 0006).

## Contributor lockout fixes (TH-05/TH-07), 27 December

- The contributor's browser identity now has its own 7-day cookie, so reopening the invitation works after the 1-hour session expires or a curator signs in on the same browser.
- After a failed transcription the contributor can type the answer; the original recording is kept. The retry button is hidden once attempts are used up.
- Verified: API 55 passed, web 20 passed, typecheck and production build passed. New Tamil copy needs fluent review. Not checked in a real browser or on a phone.
- Resolved by TH-08: withdrawal increments `evidence_revision`; Day 4 verifies derived story and native graph propagation.

## Interview fixes before TH-08

The owner approved the 24-hour grace period. TH-14 schedules unsubmitted drafts for deletion 24 hours after invitation expiry and queues cleanup immediately on revocation. The API worker checks up to 20 eligible drafts per minute. Submitted answers survive invitation expiry. Withdrawal removes transcript access and queues original, normalized and prompt audio deletion. Providers and backups have separate retention policies. Story and graph propagation were open at this historical milestone and are covered by Day 4 above.

Storage deletion retries after 1, 5, 30 and 120 minutes. After five unsuccessful attempts, check the cleanup_intervention_required log for the job ID. Investigate storage access and confirm remaining objects before operator remediation. The receipt distinguishes retrying, failed and completed cleanup. Batch transcription has a persistent 30-minute deadline per attempt, including across restarts.

TH-06/07/13 now release tracks after recorder startup failures and support Tamil consent, recording instructions, review, confirmation and removal. Consent version v2 includes the approved draft policy. Physical phone microphone checks and fluent Tamil review remain open.

## Earlier milestone — PWA correction and TH-04–07, 27 December 2026 IST

Owner requested PWA corrections first, then TH-04–07. Implemented in that order. The original plan targeted these stories for 26 December; this milestone records actual verification on 27 December. No commit dates are altered. This is local development acceptance, not production or native-phone acceptance.

- **TH-13 PWA correction:** approved Sepia & Sandstone tokens, self-hosted English/Tamil fonts, Lucide icons, proper welcome, gallery, object, capture and Account layouts; desktop sidebar and mobile Museum/Account navigation; URL-backed object/screen state survives refresh and back navigation. Private content remains online-only with no service-worker cache.
- **TH-04:** real Sarvam 105B generates validated 3–5 paired Tamil/English editable questions from confirmed object context. Question revisions prevent stale edits. Durable jobs, safe error codes and retry; older generation results do not replace newer sets.
- **TH-05:** seven-day question/exhibit-scoped random invitations, hash-only token storage, fragment exchange and manual copy, revoke and expiry checks on each contributor request. Question wording is snapshotted. Accountless interviews are browser-bound after consent; another browser holding the invite cannot read the recording or obtain its private removal receipt.
- **TH-06:** language selection, explicit versioned consent, real Bulbul prompt audio with readable equivalent, large microphone/stop controls, timer, five-minute/25 MiB limit, preview/discard/replace before upload, microphone cancellation, permission-denial retry/text alternative and retained preview on upload failure.
- **TH-07:** private unchanged original plus normalized WAV, real Saaras short/batch transcription, persisted provider batch ID, recoverable leases and stale-worker fencing. Source survives provider failure. Machine-original and corrected versions remain distinct, latest-version confirmation required, idempotent final submit, curator-only submitted source review and playback.
- **TH-14 foundation only:** separate contributor-only removal receipt, immediate withdrawal, transcript removal and durable Blob cleanup. Full story/graph invalidation and curator removal remain pending; no claim of provider/backup erasure.

Verification evidence:

- API: **48 passed** (one upstream deprecation warning). Client: **15 passed**, including saved-preview upload failure and late microphone permission cancellation. TypeScript and production build passed.
- Real provider smoke: 3 bilingual questions; Tamil and English Bulbul audio and Saaras transcripts; 37.52-second batch completed. Ignored `.local/sarvam-verification.json`.
- Real isolated PostgreSQL/private Azurite + real Sarvam integration passed both languages from questions through prompt audio, recording storage, transcription, correction, submission, scoped receipt and cleanup. Original bytes verified. Ignored `.local/interview-verification.json`. Fixtures cleaned up; no human voice or family data used.
- Earlier capture/supporting image/PDF integration rechecked and passed; ignored `.local/integration-verification.json`.
- Browser verified question generation, invitation, Tamil/English consent, real prompt audio availability, text answer, correction, confirmation, receipt and final curator display. Narrow interview overflow found and corrected; 320px and 390px contributor/receipt reflow checked. Earlier PWA welcome/gallery/account/detail/back/refresh checked. Desktop sidebar checked.

Open release gates: real HTTPS phone microphone recording and native installation; fluent Tamil UI/question review; real managed OIDC and Azure deployment; AGE/pgvector provisioning. Synthetic API audio and simulated permission tests do not establish native-device microphone behavior. No social publication or points submission performed.

Historical next dependency at this milestone was TH-08, then conflicts/native AGE, quest/QR/deletion. Those local implementation slices are now covered above; current next work is the Day 5 release/demo acceptance list. No P1 started.

## Earlier milestone — TH-03 supporting evidence, 25 December 2026 IST

Status: implemented and acceptance criteria verified in the local development environment. Production cloud/native-device gates remain open for the project; this is not a production release claim.

- Curators can attach optional JPEG/PNG/WebP images up to 10 MiB or static, unencrypted PDFs up to 15 MiB / 200 pages to an existing exhibit. Source labels persist and appear with image previews or download-only PDF entries. No OCR or fact extraction added.
- Originals remain in private Blob storage. Image previews strip metadata; PDFs are checked for structure and rejected when encrypted, malformed, overly complex, or containing recognized action/script/form/embedded-file structures. These format checks are not an antivirus or malware-free guarantee. Downloads use attachment/no-store/nosniff/sandbox headers and fixed filenames.
- Evidence remains curator-review-only in this slice, including on published exhibits. Anonymous, cross-family, revoked membership and viewer reads/writes are denied. Publication/source selection belongs to TH-08. No public media URLs.
- Assets explicitly distinguish cover/support; migration backfills previous photographs as covers. Attachment creation/retry never updates the main exhibit or its cover. Idempotency, bounded multipart requests, validation, partial-upload cleanup and retained form state support recovery.
- UI offers optional attachment, source label, file limits, cancel/skip by continuing without attachments, status/error/retry and list recovery. Mobile styling follows the approved baseline. The web proxy body buffer permits the configured PDF size while the API enforces tighter per-file limits.

### TH-03 verification

- API: **35 passed** (one upstream deprecation warning). Includes the prior regression suite plus image/PDF success, source labels, private access, invalid/mismatched/active/encrypted/oversized files, unchanged cover/context on failures, idempotent retry and populated-schema cover backfill.
- UI: **9 passed** across capture and evidence components. Evidence cases cover saved PDF/download-only display, failed upload retaining label/file with retry, invalid files/cancel, and list failure/recovery.
- Final verification after display/focus refinements: npm.cmd test (9 passed), npm.cmd run typecheck and npm.cmd run build all passed.
- Real isolated PostgreSQL + private Azure Blob emulator integration passed supporting image/PDF upload, source persistence, original downloads, retry deduplication, unchanged main exhibit/cover, and sign-out denial. Temporary integration files/rows are cleaned up; timestamped evidence remains in ignored .local/integration-verification.json.
- Browser: synthetic image/PDF source labels, loaded 320×240 supporting preview, PDF download link, missing-file error preserving source label, cancel, and 390/320px reflow without horizontal overflow verified. Full native file-picker/phone and real Azure verification remain pending; do not describe this as native-device end-to-end evidence.

### Next selected dependency

At this earlier milestone, TH-04 real Sarvam question generation was next; it is now covered above. Do not start optional OCR or other P1 work. Local synthetic examples and dev authentication remain clearly labeled. No social publication, points submission or cloud deployment performed.

## Earlier foundation milestone — TH-01 / TH-02 / TH-13, 25 December 2026 IST

Owner requested fixed development sign-in and completion of pending work in these three stories. This explicitly authorizes a local development authentication exception; managed OIDC remains the production architecture. Initial commit `2873533` was pushed to origin/main under the owner's earlier “Push to git” instruction.

| Story | Implemented and verified locally | Remaining release verification |
|---|---|---|
| TH-01 | Fixed local curator sign-in, private museum creation/gallery, server-revocable sessions, CSRF/origin protection, membership and viewer boundaries | Real managed OIDC provider/configuration/live callback deferred by owner; no production authentication completion claim |
| TH-02 | Camera/file controls, required photograph + context confirmation, private original and metadata-free preview, gallery/detail images, size/type/content validation, upload rollback/retry and deduplication | Native real-phone camera capture and live Azure validation remain pending |
| TH-13 | Mobile/desktop museum/capture UI, camera denied/pending/cancel recovery, manifest/icons/Apple metadata, install help and no private offline cache | Native phone installation, actual-device camera, full accessibility/Tamil review; microphone lifecycle accompanies TH-06 |

### Verification evidence

- API automated tests: **20 passed** (one upstream Starlette/AnyIO deprecation warning). Covers default-off/production-rejected dev auth, CSRF/origin/credentials, old dev sessions rejected after disabling the feature, expired/revoked sessions, cross-family and viewer API/media denial, original preservation and preview metadata stripping, invalid/oversized images, upload rollback/retry and idempotency, migrations.
- UI unit tests: **5 passed** for denied camera, cancelled pending permissions/late-stream cleanup, missing-photo text preservation, upload failure/retry and unsupported files. Dependency update prompted a final rerun; see final command record below.
- Real local integration: separate PostgreSQL cluster on 127.0.0.1:55439 plus Azure Blob SDK/private Azurite on 127.0.0.1:10039 passed sign-in → museum → multipart photo → original preservation → private preview → gallery/detail → sign-out denial. Synthetic integration records/blobs removed; evidence `.local/integration-verification.json` ignored by Git.
- Browser: fixed-account sign-in, museum creation, required-photo error retains input, install help, 390/320px signed-in layouts without horizontal overflow, persisted synthetic gallery/detail and loaded private 800×600 image verified. Camera permission cancellation also observed. In-app file-chooser automation stalled; do not claim complete browser camera/upload E2E or real hardware verification. Unit tests and API/Blob integration cover the upload path separately.
- TypeScript and production Next.js build passed before final recovery refinements; final checks recorded below. No live OIDC, Azure cloud, AGE, Sarvam or native-device installation verification.

### Development configuration

Fixed local credentials: curator@thalaimurai.local / thalaimurai-dev. Dev login requires APP_ENV=development, DEV_AUTH_ENABLED=1 and an HTTP loopback PUBLIC_ORIGIN. Default is disabled; production/nonlocal combinations fail startup and disabling it rejects existing development sessions. The UI displays a development banner. Use only synthetic objects. Generated local secrets, database and emulator files are ignored.

No existing shared/system database was modified or restarted. Isolated local PostgreSQL uses its own project data directory and credentials. AGE/pgvector provisioning remains pending for the approved graph slice; no graph fallback added. The Blob emulator exercises Azure APIs locally and is not a live Azure deployment.

### Earlier foundation plan (superseded by the Day 4 checkpoint)

1. TH-03 supporting image/PDF evidence implemented locally; retain media-policy and real-device/cloud release checks.
2. TH-04–07 real Sarvam questions/TTS/STT, scoped invitations, consent and transcript review.
3. TH-08–12 source-linked claims/conflicts/story approval, native AGE graph/list, quests, separate viewer enrollment and private QR.
4. TH-14 source-aware deletion plus full P0 integration/accessibility/device release checks.
5. Retain real daily commits, current social drafts and official post-link submission records. No posts, leaderboard submissions, points or cloud deployment claimed.

## Open operational decisions

Production OIDC provider, Azure configuration/budget/least-privilege runtime identity, AGE compatibility and controlled provisioning, Sarvam endpoint/credits/retention, media retention/deletion policy, real-device/browser checks, localized consent/copy, organizer final submission details.

## Earlier foundation verification record — 25 December 2026 IST

- API: `.venv/Scripts/python -m pytest -q -o tmp_path_retention_count=0 --basetemp=.test-tmp` — 20 passed, one upstream deprecation warning.
- UI: `npm.cmd test` — 5 passed on the patched Vitest 5.1.2 test runner.
- Web: `npm.cmd run typecheck` and `npm.cmd run build` — passed.
- Integration: `tools/verify_local.py` — passed using isolated PostgreSQL and the private Azure Blob emulator; temporary integration records/blobs cleaned up.
- Web dependency audit after the test-runner update: zero reported vulnerabilities. Local-only Azurite 3.38.0 tooling still reports seven moderate upstream advisories; it is bound to loopback, uses synthetic data, and is not a deployment dependency. No forced major dependency overrides applied.
- Existing system/shared/cloud databases and services were not changed. Native phone camera/microphone/installation, live managed identity and cloud integrations remain unverified as described above.

## Publication and next selected story

The owner explicitly approved publishing the development credentials and commit 2f75d72. The push succeeded to origin/main; the earlier automatic approval blocker is resolved for those values and this repository. Development guards remain unchanged.

TH-01 and TH-02 are development-functional and locally verified, with release checks still open as listed above. TH-03 was selected for this slice and is now implemented/locally verified as recorded in the latest milestone above. docs/TH03_PLAN.md retains the ordered work and acceptance gate.

## Demo setup fixes and README, 28 December

- An interrupted `tools/seed_demo.py` run can be run again. The API now logs why the guest demo is unavailable.
- README now describes the project. Setup, operation and verification moved to `docs/SETUP.md`.
