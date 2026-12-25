# Thalaimurai — Project status
As of 25 Dec 2026 (IST) | Phase: P0 implementation — local sign-in and object capture
Owner: Ganesh Babu V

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

## Current milestone — TH-01 / TH-02 / TH-13, 25 December 2026 IST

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

### Next work

1. TH-03 supporting image/PDF evidence; media policy and real-device validation.
2. TH-04–07 real Sarvam questions/TTS/STT, scoped invitations, consent and transcript review.
3. TH-08–12 source-linked claims/conflicts/story approval, native AGE graph/list, quests, separate viewer enrollment and private QR.
4. TH-14 source-aware deletion plus full P0 integration/accessibility/device release checks.
5. Retain real daily commits, current social drafts and official post-link submission records. No posts, leaderboard submissions, points or cloud deployment claimed.

## Open operational decisions

Production OIDC provider, Azure configuration/budget/least-privilege runtime identity, AGE compatibility and controlled provisioning, Sarvam endpoint/credits/retention, media retention/deletion policy, real-device/browser checks, localized consent/copy, organizer final submission details.

## Final verification record — 25 December 2026 IST

- API: `.venv/Scripts/python -m pytest -q -o tmp_path_retention_count=0 --basetemp=.test-tmp` — 20 passed, one upstream deprecation warning.
- UI: `npm.cmd test` — 5 passed on the patched Vitest 5.1.2 test runner.
- Web: `npm.cmd run typecheck` and `npm.cmd run build` — passed.
- Integration: `tools/verify_local.py` — passed using isolated PostgreSQL and the private Azure Blob emulator; temporary integration records/blobs cleaned up.
- Web dependency audit after the test-runner update: zero reported vulnerabilities. Local-only Azurite 3.38.0 tooling still reports seven moderate upstream advisories; it is bound to loopback, uses synthetic data, and is not a deployment dependency. No forced major dependency overrides applied.
- Existing system/shared/cloud databases and services were not changed. Native phone camera/microphone/installation, live managed identity and cloud integrations remain unverified as described above.

## Publication and next selected story

The owner explicitly approved publishing the development credentials and commit 2f75d72. The push succeeded to origin/main; the earlier automatic approval blocker is resolved for those values and this repository. Development guards remain unchanged.

TH-01 and TH-02 are development-functional and locally verified, with release checks still open as listed above. TH-03 supporting evidence is selected for today's next implementation slice; docs/TH03_PLAN.md records the ordered work and acceptance gate. This planning update does not claim TH-03 is implemented.
