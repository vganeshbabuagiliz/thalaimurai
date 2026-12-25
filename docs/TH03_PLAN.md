# TH-03 — Today's implementation plan

Status: implemented and locally verified on 25 December 2026 IST. See STATUS.md for evidence and release limitations.
Scope: existing P0 story TH-03 only, using approved S05 optional evidence and exhibit workbench flows. TH-01/TH-02 are development-functional with recorded release verification still open; production OIDC is deferred by owner.

## Deliverable

A curator can attach a supporting JPEG/PNG/WebP image (up to the existing 10 MiB limit) or permitted PDF (up to 15 MiB) to an existing exhibit, enter a source label, and revisit that evidence. Attaching evidence remains optional. A failed upload or retry must never remove or replace the main object photograph or its context. No OCR, extraction or inferred family facts in this slice.

## Implementation order

1. **TH-03 storage/schema:** distinguish cover assets from supporting evidence, retain original bytes and explicit source labels, migrate existing image assets as covers. Update cover selection so evidence images cannot accidentally become the gallery cover. Reuse private Blob storage and tenant-scoped foreign references.
2. **TH-03 API:** curator-authorized attachment upload and list/read endpoints, strict file/content/size validation, bounded multipart requests, CSRF and idempotency. Preserve the current exhibit on errors and compensate partial Blob writes. PDFs are curator-review downloads with safe attachment headers, not inline active browser documents; image previews remain metadata-free. No public Blob URLs.
3. **TH-03 UX:** optional evidence section after object capture and within exhibit detail, required source label, selected-file preview/name, clear limits, skip/cancel, upload status and actionable retry. Preserve entered label/file where the session permits. Accessible touch targets and mobile reflow follow the approved baseline.
4. **TH-03 tests:** image and PDF success, source-label persistence, invalid/oversized/mismatched files, anonymous/cross-family/revoked/viewer-write denial, duplicate retries, partial-storage failure, and unchanged main photograph/context. Run migrations and a synthetic PostgreSQL + private Blob emulator integration.
5. **TH-03 delivery:** run UI tests/typecheck/build and mobile checks, update STATUS/README with evidence, make a real TH-03 commit, and prepare a truthful synthetic-data social draft. Public posting/leaderboard submission remain separate owner-authorized actions.

## Acceptance gate

- A valid supporting image/PDF appears under the intended exhibit with its source label after refresh.
- Access remains limited to the correct museum and role; PDF review stays curator-only in this slice.
- Failed or retried attachments do not lose the main exhibit or change its cover.
- Tests and local integration pass; mocks/emulator verification are distinguished from real cloud use.

After TH-03 passes, proceed to TH-04 real Sarvam question generation. Keep native phone camera/install, production OIDC and live Azure checks on the release checklist rather than marking them verified.
