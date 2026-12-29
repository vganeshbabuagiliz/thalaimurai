# Delivery, daily commits and social updates

Owner requested implementation and daily commits on 25 December 2026 IST. Repository: https://github.com/vganeshbabuagiliz/thalaimurai.git . Build work starts under that instruction; official web rules were checked on 25 December 2026: https://www.sarvam.ai/year-end-hackathon . Daily commit cutoff and final submission details still require Discord confirmation. The existing planning gate specifies 25 December kickoff; do not fabricate kickoff evidence.

## Daily routine (25–30 December, subject to official deadline)

1. Implement the next P0 slice and test it. Keep exact TH IDs in commit summaries.
2. Record completed behavior, test evidence, limitations and blockers in STATUS.md.
3. Make a meaningful commit that day using the actual timestamp. Several commits are fine; empty commits, backdating and automatic fabricated progress are not.
4. Prepare a brief social post with a synthetic-data screenshot or demo clip, what actually works, what is next, and the official tags @SarvamAI and @SarvamForDevs and #SarvamYearEndHackathon.
5. Owner publishes or explicitly authorizes publishing. Record the public URL, platform, date/time and associated commit after publication. Never expose real family data, tokens or keys.

Daily commits require active development on each day. No future commits, reminders or automatic social publication are configured by this document. Local commits are not proof of a public contribution; push when the owner instructs, and confirm whether the competition requires public visibility.

## Build sequence

| Date IST | Target (not a completion claim) |
|---|---|
| 25 Dec | TH-01–03/TH-13 foundation; provider and AGE feasibility checks |
| 26 Dec | TH-04–07 invitations and real Tamil/English interview |
| 27 Dec | TH-08–11 provenance, conflict-aware synthesis and native graph |
| 28 Dec | TH-10/12/14 follow-up, private QR and deletion propagation |
| 29 Dec | All-P0 integration, mobile/accessibility and demo evidence |
| 30 Dec | Final verification and owner-authorized submission by confirmed cutoff |

Owner sequencing update, 28 December: TH-17 is approved for Hindi, Telugu, Malayalam, Bengali and Kannada, only after all remaining P0 checks pass. The seven-language target includes existing Tamil/English support. No fixed completion date is committed for TH-17; do not displace Day 5 P0 acceptance or the final submission checks. Infrastructure handoff: [INFRA_CHECKLIST.md](INFRA_CHECKLIST.md).

## Day 4 implementation — 28 December 2026

TH-11 native AGE was unblocked with an isolated loopback PostgreSQL 17 cluster, preserving the older PG18 environment. TH-12 now has separate authenticated viewer enrollment, revocation and a stable credential-free exhibit QR. TH-14 includes curator removal, story/quest withdrawal, native graph purge/retry and separate storage/graph cleanup progress. TH-10 was already implemented on Day 3.

Verification and actual release limits are recorded in STATUS.md. Local integration distinguishes deterministic mocked Sarvam tests from the separate real Sarvam story/AGE regression. Real phone HTTPS scanning/recording/install, fluent Tamil review, production identity/cloud and final demo acceptance remain Day 5 work. Daily commit uses the actual current timestamp. No Day 4 push, social post, leaderboard update or final submission is implied.

## Social draft — day 1 (not published)

Building Thalaimurai: “Every object has a story.” For the Call Family More track, we're creating a private family museum where an heirloom becomes a reason to ask a relative what they remember.

Today's first foundation includes museum creation and private draft object context, with the approved Sepia & Sandstone interface. Automated checks cover family access boundaries and viewer restrictions. Live sign-in, voice interviews and source-linked stories are the next steps; this is an early build, not the finished experience.

@SarvamAI @SarvamForDevs #SarvamYearEndHackathon

[Add a verified screenshot and the repository URL after pushing the reviewed code to the public repository.]

## Publication record

No posts published by this agent. No scoring/points verified. Add real publication links here after posting.

## Verified competition checklist — official site, checked 25 Dec 2026

- Keep the GitHub repo public and commit daily; organizers inspect actual Sarvam usage and distinct commit days.
- Share progress, tag @SarvamAI and @SarvamForDevs, and include #SarvamYearEndHackathon. The form accepts X, LinkedIn, Instagram, Threads, YouTube, Facebook, Bluesky, Reddit, Medium, DEV or Hashnode links.
- Submit each social URL once through “Add a social post” with the registered email. Points follow review, not merely publishing.
- Send project progress through “Send a leaderboard update” with the registration email and public repository. Do not claim Sarvam products before real integration exists.
- The leaderboard contributes 10% of final score; judges review submissions for the other 90%. Product feedback can receive +10 points once for genuine detailed feedback.
- Final submission instructions are separate from leaderboard updates and are shared on Discord before Dec 30. Do not treat a leaderboard update as submission.

Source: https://www.sarvam.ai/year-end-hackathon . No points, form submissions, social publication or public push have been claimed for this build.

## Identity recommendation (pending owner decision)

Recommend Auth0 managed OIDC with Google sign-in for curators/viewers; optional email OTP can be evaluated separately. Contributors remain accountless through scoped invitations. This is a recommendation, not provider approval or an account/configuration change. Official references: https://auth0.com/docs/authenticate/identity-providers/social-identity-providers/google and https://auth0.com/docs/authenticate/passwordless/authentication-methods/email-otp .


## Day 1 follow-up social draft — not published

Thalaimurai now has a working local object-capture flow: create a private museum, save an object photograph with confirmed context, and revisit it in the gallery. Original images stay private; display previews strip photo metadata. Access and retry tests are passing against a separate local PostgreSQL database and Azure Blob emulator.

For development, sign-in currently uses a clearly labeled fixed test account. Live managed login, real Sarvam interviews and the evidence-backed story flow are still ahead.

@SarvamAI @SarvamForDevs #SarvamYearEndHackathon

[Add the reviewed commit link and a synthetic-data screenshot after the follow-up is pushed. No social post or points submission made.]


## TH-03 progress social draft — not published

Today's Thalaimurai milestone: supporting evidence. A family object can now have source-labeled photographs and PDF documents attached, while its original cover stays unchanged.

The local build keeps these sources in a private curator workspace, supports retry without duplicate attachments, and passes 35 API tests plus 9 UI tests. Image and PDF storage were also checked with isolated PostgreSQL and the Azure Blob emulator. Live cloud/phone checks and real Sarvam question generation are still ahead.

@SarvamAI @SarvamForDevs #SarvamYearEndHackathon

[Add the reviewed TH-03 commit link and a synthetic screenshot. Submit a real post URL through the organizer form only after owner-authorized publication. No points claimed.]


## PWA and TH-04–07 progress — 27 December 2026, draft only

Thalaimurai now connects an object to a family answer: editable Tamil/English questions, private invitations, consent, prompt audio, recording or typing, transcript correction and reviewed submission.

The PWA screens now follow our approved Sepia & Sandstone design. Real integration checks passed with Sarvam 105B, Bulbul and Saaras in Tamil and English, including a longer recording through batch transcription. Original recordings stay separate from corrected transcripts, and failed transcription can retry from the saved source.

These checks used synthetic recordings with local PostgreSQL and private Blob emulation. A real phone microphone walkthrough and the source-backed story flow are next.

@SarvamAI @SarvamForDevs #SarvamYearEndHackathon

[Attach a synthetic screenshot without invitation/removal tokens, plus the verified commit/repository link. This is a prepared draft, not a published post. Record the actual public post URL and submit it once to organizers only after publication is authorized.]

Delivery note: original TH-04–07 calendar target was 26 December; actual verification is 27 December. Use genuine current timestamps. Meaningful work on the current day cannot create a missed prior commit day. No backdated commits, posts, leaderboard updates or points claimed.
