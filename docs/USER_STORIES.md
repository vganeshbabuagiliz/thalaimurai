# Thalaimurai — User stories and acceptance criteria
Version 0.1 | 23 December 2026 | Owner-approved 24 December 2026 | P0 mandatory, P1 optional

Each story has a stable ID. Acceptance criteria are testable. Implementation started 25 December 2026 under owner instruction. STATUS.md records current partial progress; no story is complete until all acceptance criteria pass.

## Local implementation checkpoint — 28 December 2026

TH-01–10 are implemented locally, with production identity and device/cloud release checks retained. Day 4 completed TH-11 native AGE traversal and interactive/accessible evidence views, TH-12 viewer enrollment/revocation and stable private QR, and TH-14 curator/receipt removal with story/graph/Blob propagation. TH-13 has responsive browser/PWA behavior; physical phone microphone/camera/install checks remain pending. See STATUS.md for exact automated, integration and browser evidence. Physical second-device HTTPS QR scanning, live OIDC/Azure, fluent Tamil review and full accessibility acceptance are still release gates. P0 acceptance is local development acceptance where specified; no P1 started and no product scope changed.

## Epic A — Museum and exhibits

Owner-approved testing exception, 29 December: for a seven-day configured window, any verified email user may create their own private museum. After the deadline, creation returns to the curator allowlist; existing memberships continue. Authentication and cross-museum access controls remain mandatory. See `MUSEUM_OPEN_SIGNUP_UNTIL` in the email OTP runbook.

Owner-approved TH-01/TH-12 identity update, 29 December: email OTP replaces the managed OIDC dependency for current deployment. Codes must be browser-bound, expiring, single-use and rate-limited; successful sign-in must rotate the session, preserve viewer enrollment and grant no automatic museum membership. Curator creation is restricted by verified-email allowlist. See ADR-12 and the deployment runbook.
### TH-01 [P0] Private museum
As a curator, I want to create a private museum so my family can safely preserve memories.
- Given authenticated curator, creating a museum shows its gallery and stable ID.
- An unauthenticated or different-family user cannot access its API, media or detail.
### TH-02 [P0] Capture object
As a curator, I want to photograph/upload an object with its title and optional context.
- Valid image upload produces an exhibit and preview; invalid/oversized upload provides actionable error.
- Object identity is curator-confirmed; no invented people or facts.
### TH-03 [P0] Supporting evidence
As a curator, I can attach a supporting image or permitted document to an exhibit.
- Evidence appears with its source label; separate museum access enforced.
- Failed attachment does not lose the main exhibit.
- Implementation status: TH-03 acceptance criteria verified locally on 25 December 2026; see STATUS.md for evidence and remaining project release checks.

## Epic B — Investigation and invitations
### TH-04 [P0] Generate relevant questions
As a curator, I want AI-generated questions based on the object to uncover its story.
- Real Sarvam generation returns 3–5 relevant editable questions from available context.
- Unknown dates/identities are framed as questions; timeout allows retry.
### TH-05 [P0] Invite relative
As a curator, I want a scoped shareable link for a specific exhibit/question.
- Link opens a mobile-friendly contributor screen without requiring full sign-up.
- Expired, revoked, altered or wrong-exhibit tokens cannot access or submit; invitation can be copied.
- No personal information is encoded in the URL.
### TH-06 [P0] Accessible voice interview
As a contributor, I want to hear and answer a question in Tamil or English.
- Language can be selected; question audio produced with Bulbul; text equivalent remains available.
- Consent is required before recording; permission denial allows clear retry or text response.
- Recording can be stopped, previewed, replaced and submitted, with upload error feedback.
### TH-07 [P0] Transcribe and review
As a contributor, I want to review what I said before it becomes a family story.
- Saaras returns transcript for a real test recording; user can correct it before approval.
- Original audio and corrected transcript remain separately labeled and associated with contributor.
- API failure preserves the recording securely and allows retry.

## Epic C — Memory synthesis
### TH-08 [P0] Evidence-backed story
As a curator, I want a draft narrative connected to contributions.
- Sarvam-generated draft links each factual claim to at least one source or marks it unknown.
- Curator can review/edit/approve; no automatically published draft.
- Approved exhibit supports source playback; claims absent from evidence are removed or flagged.
### TH-09 [P0] Multiple perspectives
As a relative, I want different recollections to remain visible.
- Two accounts can attach to one object; contradictory dates stay separate and are flagged unresolved.
- No automatic selection of one account as true.
### TH-10 [P0] Next memory quest
As a curator, I want one unanswered question that motivates another family conversation.
- An unresolved question and rationale are shown from existing contributions.
- Suggested person must be named in available evidence or selected manually by curator.
- Curator can create a new invitation; submitting next contribution refreshes related draft and gaps.
### TH-11 [P0] Explore evidence graph
As a viewer, I want to see object/person/place/event links.
- Relationships reflect source-linked claims; unresolved relations visually differentiated.
- Selecting a relation shows evidence and a readable non-graph representation; private access enforced.

## Epic D — Exhibit access
### TH-12 [P0] QR exhibit
As a curator, I want a QR for a physical object.
- QR encodes a stable exhibit URL without PII or permanent secret.
- Scanning on another device resolves correct exhibit for authorized viewers; unauthorized users see access prompt only.
### TH-13 [P0] PWA experience
As a family user, I want to access the museum from mobile and desktop without app store installation.
- Core flows work at mobile viewport and desktop; secure camera/mic permission states handled.
- App has valid manifest, icons and documented install steps for supported browsers; no required installation.
### TH-14 [P0] Consent and deletion
As a contributor, I want control over my story.
- Consent recorded before recording; user can request/delete their own contribution via authorized flow.
- Original and derived artifacts/graph claims are removed or marked pending regeneration as appropriate; no lingering private public access.
- Tests cover cross-family access and revoked contribution links.

## Optional stories
- TH-15 [P1] OCR supporting document with review and source reference.
- TH-16 [P1] Translated story and synthetic narration clearly labeled; original retained.
- TH-17 [P1] Add Hindi, Telugu, Malayalam, Bengali and Kannada after the P0 checks are completed (owner-approved 28 December 2026); retain Tamil and English for seven contributor/interview languages total. Implementation has not started.
- TH-18 [P1] Filterable family timeline and printable QR labels.
- TH-19 [P1] Offline capture queue only with explicit privacy safeguards.

### TH-17 — Approved language expansion, 28 December 2026

As a contributor, I want to hear questions and contribute in Hindi, Telugu, Malayalam, Bengali or Kannada, alongside the existing Tamil and English options.

- Start only after the remaining P0 checks pass, including hosted identity/storage/database, physical-device and Tamil/accessibility acceptance recorded in STATUS.md. Approval is for the subsequent TH-17 work, not to bypass these gates.
- Validate the selected Sarvam models, locale codes and voices for each language before enabling it. Unsupported or unverified combinations must not be presented as working options.
- Provide matching question text/audio, consent and interview instructions, transcript review, submission, removal and error/retry copy for each enabled language, with fluent copy review.
- Preserve original recordings and machine-original/reviewed transcripts and their source language. Recheck invitation, consent, access and deletion behavior across languages.
- Verify real prompt audio/transcription with synthetic or consented samples, automated provider-mocked regressions, script/font rendering and mobile recording/review behavior. Record evidence per language; additional options alone do not establish support.
- This expands the contributor/interview flow. Translated published stories and their synthetic narration remain separate TH-16 work.

## Owner-approved demo release scope — 28 December 2026

### TH-20 [Demo release] Explore a fictional museum without credentials
As a judge, I want to select **Try the demo** from the submitted URL without receiving a password.
- No account is required to view the fixed fictional showcase, its illustration, scripted sources, optional synthetic voice readings, unresolved accounts and native AGE graph/readable list.
- A visible fictional/synthetic label distinguishes the prewritten showcase from real family testimony and live AI operations. Browsing makes no model calls.
- Demo scope grants no family identity or membership. Normal private API routes and media still require normal authentication/authorization.
- Client IDs, URL parameters and request bodies cannot select another museum, exhibit, source or media. Changed/unpublished fixture text, source links or media fail closed.
- Guests cannot upload, record, generate AI output, invite, approve, edit or delete. These private workflows retain their existing authorization.
- Demo is default-off and requires controlled provisioning. Expiry, changed release epoch, inactive/disabled demo, invalid cookies and explicit exit deny further reads in that browser until a fresh entry.
- Entering/exiting the demo preserves any separate authenticated family session. No per-guest family user, membership or processing job is created.
- Test positive guest reads and negative cross-museum/media/source access, write denial, CSRF, session expiry/tampering, fixture drift, retry and mobile/browser behavior. No hands-on guest sandbox or P1 feature is introduced.

## Definition of done
Acceptance criteria tested with evidence; real Sarvam integrations distinguished from mocks; access control, consent and error paths tested; mobile UI checked; README and STATUS.md updated; no secrets/private data in repo. P0 first. Public repo and actual daily commits after official kickoff, with user authorization.
