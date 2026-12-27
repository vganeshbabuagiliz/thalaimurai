# Thalaimurai

Every object has a story. A private, mobile-first family museum for the Sarvam Year-End Hackathon's Call Family More track.

## Current development slice — TH-01–07 / TH-13

Working local flow: fixed development sign-in → private museum → object capture and supporting evidence → editable bilingual Sarvam questions → scoped invitation → consent → record or type → review and correct transcript → submit → curator source review. Azure Blob SDK stores the original and a metadata-free display preview. Upload retries use idempotency keys. Cross-family access, viewer restrictions, session revocation and CSRF remain enforced.

**Development sign-in is a deliberately hardcoded local test account, not a live identity integration.** It requires `APP_ENV=development`, `DEV_AUTH_ENABLED=1` and an HTTP loopback PUBLIC_ORIGIN; invalid combinations fail startup. Disabling it rejects previously issued development sessions too. Production OIDC remains implemented but provider configuration/live verification is deferred at the owner's request.

## Start locally on Windows

Prerequisites: Node 22+, Python 3.12, PostgreSQL binaries (default `C:\Program Files\PostgreSQL\18\bin`; override `POSTGRES_BIN`). Existing system PostgreSQL databases are not used or changed.

First install the dependencies:

```powershell
# From the repository root
python -m venv apps/api/.venv
apps/api/.venv/Scripts/python -m pip install -r apps/api/requirements.lock.txt
npm.cmd ci --prefix tools
npm.cmd ci --prefix apps/web
apps/api/.venv/Scripts/python tools/local_services.py
```

The script initializes only `.local/postgres` at `127.0.0.1:55439`, starts the Azure Blob emulator at `127.0.0.1:10039`, and writes an ignored `apps/api/.env` with generated local secrets. It preserves an existing `.env`. Local services/credentials/data are development-only and must not be deployed. No shared/cloud server is modified. Keep synthetic data in this fixed-account environment. Stop project PostgreSQL with `pg_ctl -D .local/postgres -w stop` using the configured binary; the emulator process can be stopped by its exact project command line (do not kill unrelated Node processes).

Start the API from `apps/api`:

```powershell
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --reload --reload-dir app
```

In another terminal, from `apps/web`:

```powershell
npm.cmd run dev
```

Open **http://127.0.0.1:3000** (match PUBLIC_ORIGIN exactly). Fixed development credentials:

- Username: `curator@thalaimurai.local`
- Password: `thalaimurai-dev`

The form pre-fills these values. The signed-in development banner stays visible. An optional synthetic local gallery example can be created with `apps/api/.venv/Scripts/python tools/seed_local.py` from the root.

## Photograph capture and privacy

Use camera requests browser permission only after you press it; close/cancel stops or ignores the stream, including a late permission response. Permission denial or unavailable devices leave file upload available. Choose JPEG, PNG or WebP up to 10 MiB. Invalid, mismatched, animated, oversized or unsafe images are rejected. Form text and selected image are retained for retry where the browser session allows.

Original bytes remain private. Display images are orientation-corrected, resized and re-encoded without EXIF/GPS metadata. The browser receives authorized API image URLs, never permanent Blob URLs. Anonymous, cross-family, revoked and inappropriate viewer access are denied. There is no private service-worker cache.

## Optional installation

The app works without installation. Use **Install on your device** on the welcome or Account screen for guidance. Chrome/Edge on Android or desktop: browser menu → Install app / Add to Home screen when offered. Safari on iPhone/iPad: Share → Add to Home Screen → Add. Browser/version support varies. Real phone installation and live-device camera capture are still verification tasks; a valid manifest alone is not evidence of device testing. Private content needs a connection.

## Verification

```powershell
# apps/api
.venv/Scripts/python -m pytest -q -o tmp_path_retention_count=0 --basetemp=.test-tmp
# apps/web
npm.cmd test
npm.cmd run typecheck
npm.cmd run build
# repository root, after local services + migrations
apps/api/.venv/Scripts/python tools/verify_local.py
```

API unit tests use synthetic SQLite fixtures; UI unit tests simulate camera permissions and storage failures. `verify_local.py` uses real isolated PostgreSQL and the Azure Blob SDK against private Azurite; its temporary exhibits/blobs are cleaned up. Evidence is saved to ignored `.local/integration-verification.json`. This verifies local storage and database integration. Real Sarvam interview verification is described below; live Azure/OIDC/AGE remain separate gates.

## Supporting evidence — TH-03

Open an object → **Supporting evidence** → **Add supporting evidence**. Choose a JPEG/PNG/WebP image (up to 10 MiB) or static, unencrypted PDF (up to 15 MiB and 200 pages), enter a source label, then attach. Attachments are optional. The original object/cover is unchanged if an attachment fails; the selected file and label stay available for retry within the active browser session.

Image attachments receive metadata-free display previews and retain the private original. PDFs are download-only for curator review. Invalid, encrypted and recognized active/form/embedded-file PDFs are rejected. This is format validation, not a guarantee that a file is malware-free. Attachments are curator-review-only until the source publication flow is implemented; viewers cannot retrieve them even if an exhibit is published. No OCR is included.

Schema migration 0004 backfills earlier assets as cover photographs. Run `alembic upgrade head` before using this UI. From the root, `apps/api/.venv/Scripts/python tools/seed_evidence.py` adds clearly synthetic image/PDF examples to the existing synthetic dev exhibit. The integration verifier now exercises both cover capture and supporting sources.

## Questions, invitations and interviews — TH-04–07

Add `SARVAM_API_KEY` to ignored `apps/api/.env`; keep it out of browser configuration, logs and Git. Restart the API after configuration. Run migration `0005` with `alembic upgrade head`. The API starts a bounded PostgreSQL-backed worker; no separate Redis/Celery service is needed. Stop duplicate manually started API processes before changing migrations or configuration.

Open an object and generate questions. Sarvam 105B returns three to five paired Tamil/English questions. Edit both languages and save before creating an invitation. Copy the newly shown private link and share it manually. Invitations last seven days, snapshot the selected question, and can be revoked. Their random tokens contain no names and travel in the URL fragment, which the client exchanges for a scoped signed cookie and removes from the address bar. Once consented, an interview is bound to that browser; another holder cannot retrieve its answer or removal receipt. Losing the browser session requires a new invitation.

Contributors choose Tamil or English and give consent before recording or processing. Bulbul v4 Flash produces question audio; reading remains available. Recording requires a secure browser context and microphone permission; HTTP loopback works for desktop development, but a phone needs a correctly configured HTTPS origin. Stop, preview and replace a recording before upload; permission denial leaves a text alternative. Maximum recording length is five minutes / 25 MiB. Originals remain private and unchanged; a separate mono 16 kHz WAV is sent to Saaras v4. Short recordings use REST; recordings longer than 30 seconds use batch transcription. Batch identifiers and leases persist so work can resume after restart. Expired leases cannot overwrite newer worker results. Failed transcription keeps the saved original for retry (up to three processing attempts).

Review the machine-original transcript, edit the separately labeled reviewed version and explicitly confirm submission. Curators receive only submitted answers and authorized playback. Unsubmitted drafts enter cleanup 24 hours after expiry or immediately upon revocation. Submitted answers survive invitation expiry. Each batch transcription attempt has its own 30-minute deadline. Storage cleanup retries after 1, 5, 30 and 120 minutes, then reports a need for intervention on the receipt and logs the job ID. A private removal receipt is issued only to the contributor; save it privately. It withdraws access immediately and queues application Blob cleanup. Provider/backup retention and future story/graph propagation are separate from application cleanup; this does not complete TH-14.

Real synthetic provider checks (calls incur provider usage):

```powershell
# repository root; configured key, local services and migrations required
apps/api/.venv/Scripts/python tools/verify_sarvam.py
apps/api/.venv/Scripts/python tools/verify_interview.py
```

The first command checks real question generation, Tamil/English TTS + STT and >30-second batch STT; it writes ignored `.local/sarvam-verification.json` and synthetic WAV files. The second uses those WAVs for real provider + PostgreSQL + Blob workflows, correction, submission and receipt cleanup, removing only its own fixtures. Evidence is ignored `.local/interview-verification.json`. Test audio is synthesized speech, not a recorded human interview. Real phone microphone capture, native installation and fluent Tamil copy review remain release checks.

Provider references: [105B chat](https://docs.sarvam.ai/api/token-factory/chat-completions), [Bulbul REST](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api), [Saaras REST](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api), [Saaras batch](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api).

## Remaining P0 work

TH-08–12 provenance-aware stories, conflicts, native AGE graph, quests, authorized viewer enrollment and QR; TH-14 full source-aware deletion propagation and curator removal. AGE remains approved and unprovisioned, with no relational-graph fallback. Consent, private contributor removal and application Blob cleanup are implemented; full story/graph propagation awaits those features. TH-13 real-device microphone lifecycle verification remains open. Managed OIDC, real Azure deployment, native phone capture/install and complete accessibility verification remain release gates.

For deployment, use real private Blob configuration, a dedicated least-privilege PostgreSQL role, controlled migrations, HTTPS PUBLIC_ORIGIN, a random session secret and managed OIDC. Set `DEV_AUTH_ENABLED=0`; do not deploy local-service credentials. Shared server or AGE extension changes require the approvals in ARCHITECTURE.md.

## Competition delivery

See docs/DELIVERY.md for meaningful daily commits, official social tags and evidence-backed drafts. No backdated/empty progress commits, automatic posts or claimed points. The initial foundation was pushed as `2873533` under owner authorization; deployment, posts and submissions remain separate actions.
