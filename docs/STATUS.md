# Thalaimurai — Project status
As of 25 Dec 2026 (IST) | Phase: P0 implementation — first foundation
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

## Implementation milestone — 25 December 2026 IST

Owner authorized P0 development in C:\dev\personal\thalaimurai and supplied https://github.com/vganeshbabuagiliz/thalaimurai.git . Remote was empty when inspected; local main was initialized and origin configured. Daily local commits are authorized. Public push, deployment, posts and submissions have not been authorized/executed.

### Implemented, partially complete stories

- TH-01: managed OIDC integration (provider configuration pending), private museum creation/listing, tenant membership checks, viewer/curator visibility and server-revocable one-hour sessions. CSRF/origin checks for mutations; no-store API headers.
- TH-02: curator-confirmed draft object title/context and private detail/gallery. Image upload/capture/validation is not implemented, so TH-02 is not complete.
- TH-13: Next.js/TypeScript Sepia & Sandstone welcome, gallery, create-museum and object-context forms; responsive layout; PWA manifest/icons and keyboard focus styles. No service worker or private offline cache. Real-device PWA installation, full accessibility, recording and camera tests remain pending.
- PostgreSQL-targeted SQLAlchemy model and Alembic migration for identities, revocable sessions, museums, memberships, exhibits and asset metadata. No automatic schema creation at startup. AGE remains approved but unprovisioned; no graph fallback implemented.
- README, secret-free environment template, dependency lockfiles and docs/DELIVERY.md. Superseded proposal headers and AGENTS architecture note reconciled with existing owner approvals.

### Verification evidence

- Automated API tests use only synthetic SQLite records. Final command/results recorded below after verification; they cover anonymous/cross-family denial, viewer draft/write restrictions, CSRF, manual identity confirmation, immediate membership revocation, sign-out and old-cookie replay denial.
- TypeScript check and production Next.js build passed on 25 December. Final post-refinement results recorded below.
- Browser inspected welcome at default desktop size and 390/320 CSS px. No horizontal overflow observed on those welcome views; this does not verify signed-in flows or full WCAG compliance.
- npm install reported zero known vulnerabilities at install time. This is not a complete security review.

### Still pending / next work

1. Owner identity-provider choice; recommendation Auth0 + Google in DELIVERY.md. Configure and test real OIDC callback before claiming TH-01 done.
2. Dedicated development PostgreSQL and private Blob configuration; verify Apache AGE compatibility/native traversal and pgvector feasibility with the approved infrastructure process. No shared-server changes or restart performed.
3. Complete TH-02/03 media capture, MIME/size validation and private authorized media access; then TH-04–07 real Sarvam generation/TTS/STT and scoped invitations.
4. Implement TH-08–12 source-linked synthesis, conflicts, current-revision approval, native AGE graph/list, follow-up quest, viewer enrollment and access-controlled QR.
5. Complete TH-14 consent and provenance-aware deletion; verify all P0 acceptance criteria end-to-end on mobile/desktop before optional work.
6. Make actual daily commits during active work, prepare truthful social updates, and record published URLs. Official public-repo/tagging/form rules verified and recorded in DELIVERY.md; no competition points or future commit automation claimed.

## Open operational decisions

OIDC provider/tenant, Azure accounts/region/budget and safe development database, Sarvam endpoint/credits/retention verification, media/retention policy, final localized copy, signed-in usability/accessibility and organizer final deadline details. This milestone does not imply production readiness or completed P0 stories.

## Verified commands — 25 December 2026 IST

- API: `.venv\Scripts\python -m pytest -q -o tmp_path_retention_count=0 --basetemp=.test-tmp` — **7 passed**, one upstream Starlette/AnyIO deprecation warning.
- Web: `npm run typecheck` — passed.
- Web: `npm run build` — passed (Next.js 16.5.3); welcome, not-found and manifest routes generated.
- Browser: welcome at desktop/default, 390px and 320px; no horizontal overflow on tested views. Development-only React eval requirement was accommodated in development CSP; production does not enable unsafe-eval.
- No live OIDC, PostgreSQL, AGE, Blob, Sarvam or authenticated browser end-to-end verification performed.
