# Thalaimurai — current status

Updated 29 December 2026. Owner: Ganesh Babu V.

## Live application

[thalaimurai.agiliztech.ai](https://thalaimurai.agiliztech.ai) runs Next.js, FastAPI and Caddy on the approved Azure D2als_v6 VM. The API reads secrets from Key Vault through managed identity, uses a dedicated Azure PostgreSQL database/login with preloaded Apache AGE, and stores media in private Blob Storage. Email OTP replaces the original managed OIDC requirement; optional legacy OIDC remains available.

The owner-approved testing window allows any email-verified user to create a private museum until **5 January 2027, 19:30:23 IST** (`2027-01-05T14:00:23Z`). Creation then returns automatically to the private curator allowlist. Existing memberships continue. No email addresses, passwords, private deployment inputs or keys belong in this repository.

## Implemented scope

- **TH-01–03:** email sign-in, private museums, object photographs, original preservation, sanitized previews and supporting photo/PDF evidence.
- **TH-04–07:** Sarvam interview questions and speech, scoped contributor invitations, recording consent, transcription review and submission. Initial languages: Tamil and English.
- **TH-08–11:** source-linked drafts, explicit contradictions and unknowns, curator approval, follow-up questions and genuine Apache AGE traversal with interactive and readable evidence views.
- **TH-12:** authenticated viewer enrollment/revocation and stable private exhibit QR links. A QR code does not grant membership.
- **TH-13:** responsive Next.js PWA, production Docker packaging, same-origin HTTPS and Key Vault startup.
- **TH-14:** contributor/curator removal, derived-story invalidation and durable graph/Blob cleanup retries.
- **TH-20:** separately provisioned, fixed fictional guest museum. Prewritten accounts, generated illustration and two labelled synthetic Sarvam readings; guest browsing makes no model calls and cannot modify family data.

Implementation does not establish completion of every P0 acceptance criterion.

## Verification

- Latest API regression suite: **177 passed**, one upstream Starlette/AnyIO deprecation warning. Includes OTP/session/CSRF behavior, testing-window expiry, privacy/access boundaries, AGE connection modes and Key Vault startup.
- Web suite: **39 passed** in the fresh pre-PR run; TypeScript and production standalone build passed.
- Live Azure: managed-identity secret reads; private Blob upload/read/delete; migrations through **0009** only in the dedicated app database; runtime AGE graph creation/query without `LOAD 'age'`.
- Live HTTPS: valid certificate, HTTP redirect, privacy headers, secure/HttpOnly cookies, anonymous private API denial and CSRF rejection.
- Real owner-authorized OTP email: received code verified, session/CSRF rotated, reused code rejected, sign-out revoked access. Test session signed out.
- Hosted fictional demo: approved story, native AGE graph, private image, two WAV samples and byte ranges, demo start/end and private API boundaries passed. Browser playback/source selection and 390/320px layouts checked.
- Deployed API/real PostgreSQL integration: a non-allowlisted synthetic verified user created a museum; another user was denied access. Email delivery was stubbed for those disposable identities, and their records were cleaned up.

- Pre-PR operational checks: **10 Key Vault uploader tests plus 6 subtests passed**; Compose isolation and actual Caddy routing, cookies/audio ranges, upload limits and failure-log redaction passed.

## Remaining release checks

1. Full hosted private-family flow: curator capture, real relative recording/transcript review, synthesis/approval, viewer access and deletion propagation.
2. Physical phone microphone/camera, PWA installation and second-device private QR enrollment/revocation.
3. Fluent Tamil review, full accessibility review and load/media-processing capacity on the 4 GiB VM.
4. Operator review of provider retention, backup/restore and ongoing costs. A single VM has maintenance/host-failure downtime.

**TH-17 remains gated on P0 checks:** Hindi, Telugu, Malayalam, Bengali and Kannada are requested next; they are not claimed implemented. Semantic retrieval remains deferred.

See [setup](SETUP.md), [architecture](ARCHITECTURE.md), [requirements](PRD.md), [stories](USER_STORIES.md) and the [VM runbook](../deploy/vm/README.md). No hackathon submission or external publication is implied by this status file.
