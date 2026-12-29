# Thalaimurai — UI/UX Design & Screenflow Specification

Design baseline approved 24 December 2026; historical planning notes below are not current implementation status. See [STATUS.md](STATUS.md) for deployed behavior and remaining acceptance.
Version 1.0 | 24 December 2026 (IST) | Owner-approved UI/UX baseline
Tagline: Every object has a story.
Companion: Thalaimurai_Wireframes.pdf (static design-review boards; synthetic example, no application implementation).

## 1. Design brief and boundaries
Based on owner-approved PRD v0.1, user stories TH-01–TH-14 (P0), and architecture v1.0 (ADR-01–09). P1 TH-15–TH-19 not included in the primary navigation or wireframe scope. No pre-kickoff implementation, code scaffolding, publication, deployment or real family media. All mock memories, names and dates are fictional placeholders, explicitly not historical claims. The PDF is a nonfunctional, static planning artifact; no live buttons, recording, authentication, QR, or graph queries. Owner selected Sepia & Sandstone (option 5) on 24 December 2026 IST. Owner subsequently approved the complete UI/UX planning baseline (colour direction, typography, layout, information architecture and screen flows) on 24 December 2026 IST. Implementation and localized copy remain to be tested.

Design intention: **a private museum, not a dashboard or chatbot**. Object is the hero, an unanswered question is the reason to contact someone, and an original voice is the evidence. Don't make the AI the protagonist. Distinguish reported memory, draft, published story, unresolved, unknown, withdrawn and processing in plain language.

UI/UX Pro Max search evidence:
- Design system query "family heritage museum app accessible mobile" returned Minimalism & Swiss Style and Scroll-Triggered Storytelling; black/white gallery palette, generous whitespace, Inter/Playfair Display. Adapt to a Sepia & Sandstone museum palette; use short, static chapters rather than scroll-trigger animation; use readable sans-serif for all controls and body, editorial serif for English display only. No serif on instructional or Tamil text. This is a deliberate design adaptation.
- UX queries "large touch targets older adults" and "form error recovery recording" returned touch spacing/target sizing and persistent input, recovery, announcements and submit feedback. Follow quick-reference §§1–3 and responsive/forms/navigation sections. Review at 320, 375, 390, 768, 1024 and 1440 CSS px; this document is not a tested frontend.

## 2. Visual language and tokens
| Token | Value / use (approved design baseline; validate tokens in implementation) |
|---|---|
| Canvas | #F4EBDB sandstone canvas |
| Surface | #FFFFFF |
| Ink | #3B2C23 |
| Muted text | #6D5C4E |
| Primary / on-primary | #805538 / #FFFFFF |
| Accent (heritage detail only) | #C5A47E (not body text on paper) |
| Border | #D9CBB8 (decorative), #856F5B (interactive outline) |
| Success (semantic only, not branding) | #175C43 on #E5F1E8, label "Submitted" or "Published" |
| Unknown/Unresolved | #76501D on #FFF1D8, include text label + dashed relation |
| Error/destructive | #9C2F2F on #FCE9E7 or white; strong confirmation |
| Focus ring | #805538 3px outer ring, verify 3:1 against adjacent colors |
| Typography | Inter or system sans for English UI; Noto Sans Tamil / reliable Tamil system fallback for all Tamil copy; optional Playfair Display hero in English only; fonts self-hosted or use approved reliable fallback |
| Type scale (CSS px) | display 32/1.2; H1 28/1.25; H2 22/1.35; body 17–18/1.55; labels 16/1.45; caption 14/1.45; interview body 20/1.6 |
| Spacing | 4, 8, 12, 16, 24, 32, 48; mobile gutters 20px, desktop 32–48px |
| Touch | minimum target 48×48 CSS px, >=8px between targets; primary microphone/stop 72px target; no swipe-only action |
| Radius | 12px controls, 16px cards, 24px large media |
| Motion | subtle focus/press state, no layout shift, no parallax; respect reduced motion, no autoplay audio |
| Icons | consistent Lucide outline set with text for all essential actions; standalone icons have accessible name |

Contrast check desired: normal text >=4.5:1; large text / non-text 3:1. P0 light theme with no separate dark toggle; respect native browser accessibility settings and maintain readable contrast. Test actual rendered color and focus pair before delivery. Never use color alone for statuses; "Unresolved", "Unknown", "Reported account" or "Removed" labels. No artificial progress percentages. Do not force installation.

## 3. Roles and navigation
- Curator (signed in): Museum gallery is the starting point. Primary navigation: Museum, Account (membership/access settings); "Add object" is a prominent action, not a separate nav destination. Inside an exhibit: overview with context + status, questions, accounts, story/evidence, quest and QR as contextual actions. Mobile uses back navigation with preserved state; desktop uses sidebar and split review pane.
- Contributor (scoped invitation link, no sign-up): linear task: language -> purpose & consent -> listen/read -> record or type -> preview and send for transcription -> correct transcript -> final submit -> saved receipt. No museum gallery or access to other contributions. Explicit back/cancel; saved source not published until final submit and curator approval. Expired/revoked/invalid links show generic prompt, no private content.
- Viewer (authenticated, authorized membership only): gallery -> published exhibit -> sources and evidence graph/list. QR opens stable exhibit link; signed-out or unauthorized view only shows access prompt. Membership via separate viewer enrollment invitation + OIDC; contributor link never grants viewer access.
- A separate secure deletion receipt lets the original contributor erase their own contribution without needing a full account. Never expose receipt to curator or another contributor. If lost, curator-mediated removal according to architecture. No QR secret and no PII encoded in QR/link.

## 4. Screen inventory and interaction contracts
| ID | Screen | Actor | Primary user action / destination | Key states | Stories |
|---|---|---|---|---|---|
| S01 | Welcome / sign-in | Curator/viewer | Continue to account -> S02/S03 or authorized deep link | OIDC pending/cancel/fail; no private preview; existing valid session bypass | TH-01, TH-13 |
| S02 | Create private museum | Curator | Create museum -> S03 | Required name, created/loading, error retains input | TH-01 |
| S03 | Museum gallery | Curator/viewer | Add object -> S04 (curator); select exhibit -> S06/S17 by role | Empty, loading, error; viewer sees only published; no other museums' items | TH-01, TH-13 |
| S04 | Capture object | Curator | Save object -> S05 or S06 | Camera denied/file select; invalid MIME/size, preview, title/context, confirm identity manually | TH-02 |
| S05 | Add supporting evidence | Curator | Attach selected file or skip -> S06 | Optional JPEG/PNG/WebP/PDF per policy; source label, failed evidence doesn't delete exhibit; no OCR P0 | TH-03 |
| S06 | Exhibit workbench | Curator | Generate questions -> S07 | Draft vs published status, progress, action changes as evidence arrives; edit confirmed object context | TH-02, TH-04, TH-08 |
| S07 | Investigation questions | Curator | Select one question and create invite -> S08 | 3–5 editable questions, language, retry; unknown phrased as question | TH-04, TH-05 |
| S08 | Invitation & access management | Curator | Copy/share scoped question link manually; revoke active link | Draft, active, submitted, expired/revoked; no autonomous messaging; expiry proposed 7d | TH-05 |
| S09 | Relative welcome & consent | Contributor | Select Tamil or English, read consent, agree -> S10 | No account, clear intended use, unchecked opt-in, decline/exit; cannot record before consent | TH-05, TH-06, TH-14 |
| S10 | Voice interview | Contributor | Hear/read prompt, record, stop -> S11; type alternative -> S12 | Idle, mic permission pending/denied, recording timer, stop/limit; no automatic recording | TH-06 |
| S11 | Review original audio | Contributor | Send for transcription -> S12 | Play/pause, duration, replace/record again, upload progress/retry; retain original if upload fails where session permits | TH-06, TH-07 |
| S12 | Transcript review | Contributor | Correct text and submit contribution -> S13 | Processing/poll, retry STT while original secure, machine-original vs edited, read/confirm; text-only variant | TH-07 |
| S13 | Contribution submitted | Contributor | Copy/save private removal link; done | Final confirmation, separate deletion capability; no gallery link; duplicate submit returns same safe result | TH-06, TH-07, TH-14 |
| S14 | Compare memories | Curator | Compare sources -> S15; open source playback | Distinct accounts, conflict group, missing/withdrawn, playback; no automatic truth selection | TH-08, TH-09 |
| S15 | Review draft story | Curator | Approve story -> S17; edit or explore sources | AI label, source chips/unknown, current revision check, stale draft regeneration; publication never automatic | TH-08, TH-09 |
| S16 | Next memory quest | Curator | Invite next relative -> S08 | One unanswered question + reason, evidence-linked proposed person or manual choose; no autonomous contact | TH-10 |
| S17 | Published exhibit | Authorized viewer/curator | Explore evidence -> S18; play approved sources | Story title/photo, published revision, uncertainty text, private access, removed content unavailable; curator-only QR link | TH-08, TH-12 |
| S18 | Evidence graph / list | Authorized viewer/curator | Select relationship -> evidence source details; switch list/graph | Visible graph labels, relationship details + sources, unknown/dashed conflicting; text alternative; loading/retry/withdrawn | TH-11 |
| S19 | QR & viewer access | Curator | Download/copy stable exhibit URL/QR; separately create viewer invite -> S22 | QR is not credential, share with authorized viewers; no secret in QR; revoke viewer access | TH-12 |
| S20 | Restricted QR entry | Unauthorized viewer | Sign in -> S17 only if entitled; obtain viewer invite otherwise | Blank of museum/object metadata, expired enrollment, denied; no preview | TH-01, TH-12 |
| S21 | Delete own contribution | Contributor/curator (different authorization) | Confirm remove -> deletion progress/receipt | Receipt-only scope or curator's authorized remove; clear consequence, confirm, immediate access withdrawal, pending cleanup/completed | TH-14 |
| S22 | Viewer enrollment | Viewer | Approve invitation after sign-in -> S17/S03 | Distinct viewer capability, revoked/expired denied; no content before valid authorization | TH-01, TH-12 |
| S23 | Desktop curator workspace | Curator | Compare sources adjacent to draft, approve -> S17 | Sidebar + evidence pane; keyboard navigation and accessible single-column alternative | TH-08, TH-09, TH-13 |
| S24 | Account & privacy | Signed-in curator/viewer | Manage viewer membership / sign out | Role-aware access, invite management, consent/deletion info, no private cache; install guidance optional | TH-01, TH-13, TH-14 |

All screen IDs are approved baseline UX identifiers, not changes to TH user story IDs. The wireframes show main states; exception behavior is specified below.

## 5. Primary screenflows (planning diagrams)
### A. Curator creates exhibit and starts investigation
S01 -> S02 (first visit) -> S03 -> S04 -> S05 (optional) -> S06 -> S07 -> S08 -> manual share.
If already signed in and museum exists: S03; if capture invalid: remain S04 with preview/context retained. If optional upload fails: S05 retry or skip, main exhibit remains safe. Question API timeout: remain S07, edit existing questions or retry. If link expires: S08 revoke/reissue a distinct scoped link.

### B. Relative contributes without account
S08 link -> scoped capability exchange -> S09 -> explicit consent and language -> S10 -> S11 preview -> S12 transcription/review -> S13 submit and deletion receipt.
Mic denied: S10 explanation, retry/browser setting or type answer (S12). Audio upload fails: S11 retry using source if possible; after securely persisted audio, transcription failure -> S12 retry with no rerecord required. Reject invalid invite before content: generic state S20 without sign-in for contributor; request new link from family. Declining consent exits without recording. Do not promise offline persistence or public sharing.

### C. Evidence-driven family conversation
S13 triggers accepted contribution -> S06 update -> S14 compare sources -> S15 editable draft -> S16 unanswered question -> select known person or choose manually -> S08 new invite -> repeat B -> evidence revision update -> S14/S15 -> curator approve current draft -> S17 published.
Existing draft stale: regenerate/review; cannot approve stale evidence revision. Conflicting dates remain separate, not majority vote. If curator approves while a gap remains, published display labels unknown/unresolved. Demo example: fictional lamp; one relative reports 1978, another remembers 1982. Next quest asks which family ceremony it was acquired for; no answer invented. Curator selects next contributor if no named person supported.

### D. Physical object to private exhibit
S17 curator -> S19 generate QR (stable opaque exhibit URL) -> second phone scan -> authorized existing member S17; unauthenticated S20 sign in -> authorization check -> S17 only if authorized; no membership -> generic access prompt. Curator can separately issue viewer enrollment link S19/S22 -> OIDC -> redeem -> viewer membership -> exhibit. Revoke membership -> access denied including media.
S17 -> S18 -> graph relationship details -> source playback or text -> back preserves scroll. Graph list default or easy toggle; controls do not require dragging. No clickable source if withdrawn.

### E. Consent, deletion, PWA
S13 saved deletion receipt -> secure exchange -> S21 confirmation -> immediate withdrawal from exhibit + graph/source display, retriable cleanup tracked. Curator can remove from S14/S24 if authorized. Display "Access removed; cleanup pending" until complete, then "Removal complete"; don't promise backup/provider erasure before confirmation. Affected story remains unavailable or explicitly stale pending regeneration. Source-specific identity cannot be exposed in generic errors.
S01/S03/S24 install guidance is optional browser support; same URL works without install; no cached private images/audio/transcripts. QR opens browser even when PWA not installed.

## 6. Failure and empty states
| Context | User-facing message / action | Security or recovery |
|---|---|---|
| Unauthorized QR | "This is a private family exhibit. Sign in with an authorized account or ask your family curator for access." | No title, photo, name, memory, existence confirmation before authorization |
| Unavailable invite | "This invitation is unavailable. Ask the person who shared it for a new link." | Same public error for invalid/revoked/expired; don't reveal target |
| Empty gallery | "Add the first object your family remembers." | CTA Add object, viewer sees no unpublished items |
| File too large/unsupported | Name allowed formats and current limit, keep title/context; choose another file | Confirm exact limit at kickoff |
| Mic denied | "Microphone access was not allowed. Try again or type your answer." | No audio capture; visible alternative, guide settings |
| Recording error | "We couldn't save this recording. Preview if available, or record again." | Don't imply saved if not persisted |
| Audio uploaded, STT delayed/error | "Your recording is saved privately. We couldn't transcribe it yet. Try again." | Durable job retry; no invented transcript |
| TTS error | "Audio unavailable. You can read the question or retry." | Text always visible, no auto-play |
| AI generation failure | "Questions/story couldn't be generated. Retry or review the existing version." | Never present synthetic AI output as live |
| Conflicting evidence | "Two different memories. This detail remains unresolved." | Source-specific cards, no ranking or false verification |
| Stale draft or graph | "New evidence is available. Review the updated draft." or "Evidence is being refreshed." | Withdrawn data never displayed, publish current revision only |
| Failed submit | Inline error + retry; preserve entered text/audio as permitted | Idempotency; no duplicate submission |
| Offline | "Reconnect to view your private museum." | Public shell only; no private data persisted in service worker |
| Removal pending/complete | "Access removed; cleanup pending." / "Removal complete." | Track confirmed erasure, no overclaim |

## 7. Responsive and accessibility plan
Mobile 390 CSS px reference; 320/375 reflow; content naturally wraps; all types and controls readable after 200% text zoom, no horizontal scroll except optional bounded graph viewport with explicit zoom and list alternative. Mobile actions at bottom only when safe-area and keyboard allow; use in-flow CTA fallback so focused fields are never obscured. Tablet 768: two-column gallery on sufficient width, interview remains centered; desktop >=1024: sidebar plus main content, review split pane, no expanded body beyond 70ch. Landscape reflows without locking orientation. Use text labels on every navigation/action, buttons 48px+, 8px spacing, larger microphone. Screen reader logical heading order, live announcements for recording, pending/completed/errors, real button labels and role, focus first error on failed submit, return focus to dialog opener, visible back/cancel. Each question is available as text in chosen language; do not depend on audio; avoid forced timers. Tamil language test using Noto Sans Tamil or approved fallback, long copy, input method correction and numeral formatting. No proof of actual WCAG compliance until implementation tested. Static English boards are not localized final UI; Tamil/English selection is shown, verified translation and real-device render are kickoff tasks.

## 8. Verification checklist and implementation handoff
- Cover TH-01–TH-14, no P1 scope expansions; UI mockup and screenflow IDs mapped above.
- Synthetic data only; PDF QR placeholder is deliberately not scannable and is not a real QR or secret.
- Story must link each reported claim to at least one currently active source or explicitly unknown; graph/list shares same approved evidence, conflict labels distinguish memory from fact.
- Run after kickoff: real mobile browser photo capture, recording permission/retry, native audio preview, real Tamil and English Bulbul/Saaras/105B calls with synthetic samples, upload size/error, link scope expiry/revoke, unauthorized QR, separate viewer enrollment, graph/list accessible keyboard and screen reader navigation, source deletion propagation, stale version/duplicate submit, PWA manifest install and private cache inspection.
- Verify color contrast and target spacing, visible focus, no hidden content with zoom and keyboard, reduced-motion preference, no autoplay or gestures-only operation, 320/375/390 phones plus tablet and desktop, portrait and landscape.
- Implementation validation: approved Sepia & Sandstone information architecture and wireframes; confirm final Tamil copy/locale with fluent reviewer, actual consent/retention wording, auth provider, media limits, QR access experience. No actual UI behaviors implemented or runtime tests conducted.
- Decision UX-01: owner selected option 5 (Sepia & Sandstone), superseding the teal proposal. Screen IDs and flows are unchanged; supporting semantic colours and accessibility contrast checks are design defaults. Repository synchronization remains pending; this document references the owner's explicit approvals in chat and architecture v1.0. No code/build started. Decision UX-02: owner approved the complete UI/UX baseline on 24 December 2026 IST. Next step: remaining acceptance-test and demo planning, then development at/after official kickoff on 25 December IST.


### Palette contrast checks (static token pairs)
Primary button / white: 6.41:1; Ink / sandstone: 11.30:1; Muted / sandstone: 5.39:1; Primary link / sandstone: 5.42:1; Outline / white: 4.75:1; Success: 6.83:1; Warning: 6.41:1; Error: 6.27:1. These checks are not a substitute for rendered application accessibility testing. Sandstone accent is decorative only.
