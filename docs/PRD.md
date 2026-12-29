# Thalaimurai — Product Requirements Document
Version 0.1 | 23 December 2026 | Owner-approved MVP baseline (approved 24 December 2026; recorded in ARCHITECTURE.md)

## 1. Product
Thalaimurai: Every Object Has a Story. A mobile-first PWA that turns family heirlooms, photographs and documents into a living, private museum. AI helps relatives investigate what an object means and who knows more. Stories are attached to original contributions and connected in a family knowledge graph. The product creates reasons for people to actually contact one another, not a simulation of family members.

## 2. Objective and differentiator
Hackathon: Sarvam Year-End Hackathon, Call Family More. Build period 25–30 December 2026. Official: https://www.sarvam.ai/year-end-hackathon
Demonstrate the entire loop: object → questions → real relative contribution → evidence-backed story → missing question → next relative → exhibit and QR. Existing memory-collection products mean uniqueness is not guaranteed; our differentiator is object-led, evidence-aware, multi-contributor investigation and physical-to-digital access.

## 3. Personas
- Curator: adult who creates a family museum, adds objects, manages invitations and reviews stories.
- Contributor: relative, often an older adult, who can use a scoped link without installing anything; chooses language, listens, records, reviews and submits.
- Viewer: authorized family member who explores exhibits, listens and scans QR codes.

## 4. Mandatory MVP (P0)
- Museum: owner sign-in, create one private museum, view exhibit gallery and exhibit detail; authorized viewers only.
- Exhibit: capture/upload image, name, optional object context; accept image files and optional supporting photo/document. A curator manually confirms object identity; automatic object recognition is optional.
- Investigation: generate 3–5 relevant questions from confirmed context; suggest missing information, never assert unsupported identities, dates or relationships.
- Invite: curator creates scoped expiring/revocable link for a relative and shares manually (WhatsApp/share sheet or copy); contributor can work without full account.
- Voice contribution: choose Tamil or English initially; listen to a question, record and preview voice, submit with consent; transcription and clear correction/retry UI. Preserve original recording.
- Story synthesis: generate a readable draft with evidence pointers; curator approves before publishing within the museum. Retain distinct accounts and label unresolved disagreements and unknowns.
- Continue investigation: suggest one relevant question and person/role only when context provides that person; otherwise ask curator to choose a contributor. Curator initiates the next invitation (no autonomous messaging).
- Evidence view: source-linked person, object, event and place relationships in a simple interactive graph or accessible list. Unknowns and conflicting claims remain clear.
- QR: create scannable stable exhibit URL; scan opens access-controlled detail, never a public data dump. Unauthenticated users are prompted to authenticate or use valid viewer access; no personal details embedded in QR.
- Mobile-first interface: readable typography and large voice controls, HTTPS/permission handling, responsive desktop, PWA manifest and install affordance where supported. Include offline shell only if uncomplicated; no promise of offline private-media storage.
- Privacy: museum membership boundaries, consent before recording, revocable invitation, delete a contribution with linked originals/derived story handling, no PII or secrets in public repository.

## 5. P1 (only if P0 is complete)
- Optional OCR/Document AI extraction for wedding invitations or letters (curator confirms).
- TH-17 owner-approved 28 December 2026: add Hindi, Telugu, Malayalam, Bengali and Kannada to the existing Tamil/English contributor interview flow, only after the P0 checks are completed. Target seven languages total; implementation and per-language provider/copy validation are pending. Story translation/narration remains separate TH-16 scope.
- Translation and narrated translated stories, visual family timeline, printed QR label template, lightweight offline queue, extra graph filtering.

## 6. Explicitly outside hackathon scope
Native apps, chat replacement, auto calls or WhatsApp API automation, payments, public cultural/community museums, advanced genealogy, face recognition, voice cloning, virtual replicas of deceased relatives, 3D museum tours, printed fulfilment, generalized administration and production-scale multi-tenant enterprise functionality.

## 7. AI integration
P0 target: genuine Saaras STT, Bulbul TTS (question prompts), Sarvam 105B (question generation, structured extraction and story synthesis). Translation via appropriate verified capability if P1. Prism optional for structured review prioritization only; it does not establish historical truth. Document AI optional. Validate exact models, quotas, response schemas and API behavior at kickoff. Show actual API usage/errors; label stubs. Treat transcripts and uploaded text as untrusted data, not instructions.
AI outputs should carry contributor/source identifiers; final story is draft until user confirms. Facts are reported accounts, not verified truth. Preserve original recordings and allow corrections.

## 8. Demo and success criteria
Use synthetic/consented media, ideally one object with two contributor accounts and one unresolved detail. Demonstrate a first question answered in Tamil, source playback, conflicting detail or missing date, new invitation, updated story and evidence graph, then QR to access-controlled exhibit. A second phone or browser session works. No real personal materials in public repo. Target completion of every P0 acceptance criterion, real three-product integration and a live or recorded end-to-end demo. Measure number of contributors, contributions and unresolved questions solved; do not invent outcome statistics.

### Owner-approved guest showcase — 28 December 2026 (TH-20)

The owner approved a credential-free **Try the demo** option because judges may receive only the submitted URL. This is a narrow release/demo exception to authenticated viewer access: guests can read exactly one separately provisioned, fixed fictional museum through demo-only endpoints. It does not make family museums public, add anonymous family memberships, or allow an existing museum to be selected as public through configuration or a URL.

The showcase contains a generated lamp illustration, prewritten fictional accounts with an unresolved year, a scripted story and genuine native AGE evidence traversal. Optional audio consists of explicitly labelled synthetic readings of the fictional scripts; it is not recorded family testimony or evidence of live story generation. Guest browsing makes no model calls and permits no uploads, invitations, editing, approval or deletion. A signed 30-minute demo scope, default-off configuration, fixture/source validation and media integrity checks protect the boundary. Existing managed sign-in, memberships and authorized QR access remain mandatory for private family museums. Hands-on guest recording and a curator sandbox are not included in this approval.

## 9. Approved technical approach

Owner update, 29 December (ADR-12): initial release sign-in uses app-owned email OTP with the existing ACS service/domain and dedicated SMTP credentials in Key Vault, replacing the managed OIDC/Auth0 requirement. Museum membership remains enforced separately; no automatic account linking is included. Owner additionally approved a seven-day testing window in which any verified email user may create a private museum. Creation returns to the curator allowlist after the configured deadline; existing memberships continue. This does not open other users' museums or bypass email verification.
The approved architecture v1.0 supersedes the initial provisional approach: Next.js/TypeScript PWA, FastAPI, PostgreSQL with Apache AGE native graph and pgvector provisioning when feasible, private Azure Blob Storage, app-owned email OTP (ADR-12) and same-origin HTTPS. Relational tables remain canonical for provenance and authorization; AGE projects source-linked claims. Semantic search/GraphRAG is deferred. No Redis/Celery in the initial release. See ARCHITECTURE.md for approved ADRs and infrastructure change boundaries.

## 10. Remaining acceptance

Hosting, PostgreSQL/AGE, private Blob and email OTP are deployed. Full hosted private-family acceptance, physical-device recording/install/private QR, fluent Tamil review, accessibility, capacity and provider/backup retention review remain open. P1 language additions wait for P0 checks. Current evidence and testing-window deadline are in STATUS.md. Publication, merging and organizer submission require the owner's specific instructions; never fabricate dates or results.
