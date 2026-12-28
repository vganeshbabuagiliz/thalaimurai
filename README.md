# Thalaimurai

Every object has a story. A private, mobile-first family museum for the Sarvam Year-End Hackathon's Call Family More track.

## Demo video

[Download the 79-second phone-view walkthrough](docs/demo/thalaimurai-demo.mp4?raw=true). Recorded from a local test build with real Sarvam calls. The family data is made up, the object is a drawing and the relative's voice is AI-generated. No sound; captions on screen; AI waiting time shortened.

## Current development slice — TH-01–14, locally verified

Working local flow: fixed development sign-in → private museum → object capture and supporting evidence → editable bilingual Sarvam questions → scoped invitation → consent → record or type → review and correct transcript → submit → curator source review. Azure Blob SDK stores the original and a metadata-free display preview. Upload retries use idempotency keys. Cross-family access, viewer restrictions, session revocation and CSRF remain enforced.

Continue through source-backed story drafting, unresolved accounts, curator approval, the next memory quest, native Apache AGE evidence traversal, separate viewer enrollment, private exhibit QR and source-aware deletion. Local acceptance is distinct from the remaining live OIDC, cloud and physical-device release checks.

**Try the demo (TH-20):** an owner-approved guest showcase is available after explicit provisioning. It contains only fictional, prewritten accounts and synthetic voice samples; family museums retain normal sign-in and membership checks. Guest browsing is read-only and makes no paid model calls.

## Credential-free fictional showcase — TH-20

After local services and native AGE are ready:

```powershell
# apps/api: migrate through 0008
.venv/Scripts/python -m alembic upgrade head
# repository root: provision the fixed fictional fixture and native graph
apps/api/.venv/Scripts/python tools/seed_demo.py --with-audio
```

Initial `--with-audio` provisioning makes **two real Bulbul TTS calls** for the fictional scripts. Repeat runs validate and reuse the existing fixture/audio without new TTS calls. Omit the flag for a text-only showcase. Speech is explicitly labelled synthetic; the narrative/claims are prewritten and are not represented as a live 105B/Saaras result. The cover is a generated illustration, not a family photograph.

Set `DEMO_ENABLED=1` in the API environment and restart the API. The welcome page shows **Try the demo**, and `/demo` works without credentials. Keep `DEV_AUTH_ENABLED=0` on a public deployment and use the correct HTTPS `PUBLIC_ORIGIN`. Guest access itself needs no OIDC setup; private family sign-in still requires the managed provider. Do not expose the local development accounts.

Only one fixed, separately seeded fictional museum is accepted. No museum ID environment switch can publish family data. Seed refuses reserved-ID collisions; it copies no existing family content. Demo sessions last 30 minutes, create no user/membership/job and preserve any existing family sign-in. Session expiry/release changes and inactive/disabled demo block every demo resource. Guest exit clears the current browser's demo scope; deliberate fresh entry is allowed. To withdraw the showcase, set `DEMO_ENABLED=0` and restart; the registry's `active` flag/epoch also provide operator-controlled withdrawal/session invalidation. Private authorization is unchanged.

The API validates fixture content/source links and media seals. If they drift, the showcase becomes unavailable rather than serving changed data. Investigate and restore the known fictional fixture; never repoint it at a family museum. Guest graph traversal reads the projection prepared during seeding; it cannot regenerate missing graphs. Re-run the validated seed command to prepare a missing native projection. Media remains in the private Blob container and is served only through scoped demo endpoints.

Verify with:

```powershell
apps/api/.venv/Scripts/python tools/verify_guest_demo.py
```

This uses real local PostgreSQL/AGE/private Blob storage, forbids provider calls, tests a separate private published sentinel museum and cleans only its own sentinel rows/media. It preserves the fictional showcase and records ignored `.local/guest-demo-verification.json`. Browser and API/unit evidence are recorded in STATUS.md. Hands-on guest recording, invitations and curator editing are intentionally outside this read-only showcase.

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

The script initializes only `.local/postgres` at `127.0.0.1:55439`, starts the Azure Blob emulator at `127.0.0.1:10039`, and writes an ignored `apps/api/.env` with generated local secrets. It preserves an existing `.env`. For the native graph, complete the isolated AGE setup below before starting the API. The older PostgreSQL 18 cluster and its data stay intact; the AGE cluster has a separate database and does not automatically copy those rows. Local services/credentials/data are development-only and must not be deployed. No shared/cloud server is modified. Keep synthetic data in this fixed-account environment.

### Isolated native AGE database — TH-11

This Windows machine has no usable Docker/WSL runtime. The local solution uses the [community Windows AGE build](https://github.com/ShanGor/apache-age-windows/releases/tag/PG17%2Fv1.5.0-rc0), release `PG17/v1.5.0-rc0`, PostgreSQL **17.2**, AGE **1.5.0**, pgvector **0.8.0**. This is not an official Apache Windows binary or an approved production package. It runs only on loopback with synthetic data; production packaging, patching and least-privilege grants need separate validation. Official AGE session setup is documented in the [AGE manual](https://age.apache.org/age-manual/master/intro/setup.html).

Download and extract the two pinned release archives under ignored `.local`:

```powershell
curl.exe -L --fail https://github.com/ShanGor/apache-age-windows/releases/download/PG17/v1.5.0-rc0/pgsql17-mingw64-x86_64-min.7z -o .local/pgsql17-age.7z
curl.exe -L --fail https://github.com/ShanGor/apache-age-windows/releases/download/PG17/v1.5.0-rc0/pgsql17-dependencies.7z -o .local/pgsql17-dependencies.7z
Get-FileHash .local/pgsql17-age.7z -Algorithm SHA256
Get-FileHash .local/pgsql17-dependencies.7z -Algorithm SHA256
tar -xf .local/pgsql17-age.7z -C .local
tar -xf .local/pgsql17-dependencies.7z -C .local
apps/api/.venv/Scripts/python tools/local_age.py
```

Observed archive SHA-256 values (reproducibility pins, not a vendor signature):

- `pgsql17-age.7z`: `1cf685564d3c7b0ae5c6fe55058519175add78050d5509f663c467e8cc138965`
- `pgsql17-dependencies.7z`: `1e47ef11cb3928498a61e3d077c5d9d748bae7bf690595f2d93ca28245c91df9`

`local_age.py` initializes `.local/postgres-age` on **127.0.0.1:55440**, creates the extensions only in its `thalaimurai_db`, checks vector round-trip behavior, and updates only `DATABASE_URL`/`AGE_ENABLED` in the existing ignored API `.env`. Other settings and Sarvam keys are preserved. Generated admin credentials stay in ignored `.local/age-services.json`. The admin role is a local provisioning convenience, not the production runtime identity. Restart the API after switching. Run `alembic upgrade head` (currently **0007**) on the new database.

To stop only this AGE cluster:

```powershell
$env:PATH = "$PWD/.local/pgsql17-mingw/bin;$PWD/.local/pgsql17-dependencies/bin;$env:PATH"
.local/pgsql17-mingw/bin/pg_ctl.exe -D .local/postgres-age -w stop
```

The older PG18 cluster uses its own configured binary and `.local/postgres`. Stop the emulator only by its exact project process; do not kill unrelated Node processes.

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

For separate local viewer testing, use `viewer@thalaimurai.local` with the same development password. It initially has no museum membership and must accept a curator-issued viewer invitation. Both identities use the same default-off loopback-only development guards. Managed OIDC remains required for deployment.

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
apps/api/.venv/Scripts/python tools/verify_day4.py
apps/api/.venv/Scripts/python tools/verify_story.py
```

API unit tests use synthetic SQLite fixtures; UI unit tests simulate permissions and failures. `verify_local.py` exercises real isolated PostgreSQL/private Azurite. `verify_day4.py` exercises real AGE traversal, conflicts, viewer enrollment/revocation, QR and deletion with explicitly **mocked Sarvam**. `verify_story.py` exercises **real Sarvam** drafting/conflicts and native AGE with fictional typed answers; it incurs provider usage. Verifiers remove only their own fixtures and store ignored JSON evidence under `.local`. Live Azure/OIDC and physical-device behavior remain separate gates.

Stop other API workers pointed at the same local database before running integration verifiers, so a live worker cannot take a deterministic mock test's jobs. For optional independent QR decoding, install `zxing-cpp==2.3.0` with `pip install --target .local/verify-deps zxing-cpp==2.3.0`; `verify_day4.py` then records the decoded URL comparison. The decoder is verification tooling, not an application dependency.

## Supporting evidence — TH-03

Open an object → **Supporting evidence** → **Add supporting evidence**. Choose a JPEG/PNG/WebP image (up to 10 MiB) or static, unencrypted PDF (up to 15 MiB and 200 pages), enter a source label, then attach. Attachments are optional. The original object/cover is unchanged if an attachment fails; the selected file and label stay available for retry within the active browser session.

Image attachments receive metadata-free display previews and retain the private original. PDFs are download-only for curator review. Invalid, encrypted and recognized active/form/embedded-file PDFs are rejected. This is format validation, not a guarantee that a file is malware-free. Attachments are curator-review-only until the source publication flow is implemented; viewers cannot retrieve them even if an exhibit is published. No OCR is included.

Schema migration 0004 backfills earlier assets as cover photographs. Run `alembic upgrade head` through 0007 before using this UI. From the root, `apps/api/.venv/Scripts/python tools/seed_evidence.py` adds clearly synthetic image/PDF examples to the existing synthetic dev exhibit. The integration verifier exercises both cover capture and supporting sources.

## Questions, invitations and interviews — TH-04–07

Add `SARVAM_API_KEY` to ignored `apps/api/.env`; keep it out of browser configuration, logs and Git. Restart the API after configuration. Run `alembic upgrade head` through 0007. The API starts a bounded PostgreSQL-backed worker; no separate Redis/Celery service is needed. Stop duplicate manually started API processes before changing migrations or configuration.

Open an object and generate questions. Sarvam 105B returns three to five paired Tamil/English questions. Edit both languages and save before creating an invitation. Copy the newly shown private link and share it manually. Invitations last seven days, snapshot the selected question, and can be revoked. Their random tokens contain no names and travel in the URL fragment, which the client exchanges for a scoped signed cookie and removes from the address bar. Once consented, an interview is bound to that browser; another holder cannot retrieve its answer or removal receipt. Losing the browser session requires a new invitation.

Contributors choose Tamil or English and give consent before recording or processing. Bulbul v4 Flash produces question audio; reading remains available. Recording requires a secure browser context and microphone permission; HTTP loopback works for desktop development, but a phone needs a correctly configured HTTPS origin. Stop, preview and replace a recording before upload; permission denial leaves a text alternative. Maximum recording length is five minutes / 25 MiB. Originals remain private and unchanged; a separate mono 16 kHz WAV is sent to Saaras v4. Short recordings use REST; recordings longer than 30 seconds use batch transcription. Batch identifiers and leases persist so work can resume after restart. Expired leases cannot overwrite newer worker results. Failed transcription keeps the saved original for retry (up to three processing attempts).

Review the machine-original transcript, edit the separately labeled reviewed version and explicitly confirm submission. Curators receive only submitted answers and authorized playback. Unsubmitted drafts enter cleanup 24 hours after expiry or immediately upon revocation. Submitted answers survive invitation expiry. Each batch transcription attempt has its own 30-minute deadline. Storage cleanup retries after 1, 5, 30 and 120 minutes, then reports a need for intervention on the receipt and logs the job ID. A private removal receipt is issued only to the contributor; save it privately. Removal immediately withdraws access and affected stories/claims, purges the AGE projection (or queues durable cleanup during an outage), and queues application Blob cleanup. Provider/backup retention is reported separately.

Real synthetic provider checks (calls incur provider usage):

```powershell
# repository root; configured key, local services and migrations required
apps/api/.venv/Scripts/python tools/verify_sarvam.py
apps/api/.venv/Scripts/python tools/verify_interview.py
```

The first command checks real question generation, Tamil/English TTS + STT and >30-second batch STT; it writes ignored `.local/sarvam-verification.json` and synthetic WAV files. The second uses those WAVs for real provider + PostgreSQL + Blob workflows, correction, submission and receipt cleanup, removing only its own fixtures. Evidence is ignored `.local/interview-verification.json`. Test audio is synthesized speech, not a recorded human interview. Real phone microphone capture, native installation and fluent Tamil copy review remain release checks.

Provider references: [105B chat](https://docs.sarvam.ai/api/token-factory/chat-completions), [Bulbul REST](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api), [Saaras REST](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api), [Saaras batch](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api).

## Stories, native evidence, viewer access and removal — TH-08–14

Create a source-backed story after a reviewed answer under consent v3. Quotes must exist verbatim and the Sarvam support check must accept each claim/sentence. Curator edits are checked too; approval is explicit. Differing accounts stay unresolved. A next quest can generate a separate contributor invitation. Story text is currently English; bilingual story translation remains P1. Model checking can be wrong and curator review remains necessary.

The evidence screen runs bounded prepared openCypher against native AGE. An authorized request locks the exhibit, reconciles a museum-isolated projection and traverses shared entity/claim/source/conflict vertices. Only opaque IDs/hashes enter AGE; labels, quotes and playback URLs resolve from canonical authorized records. Nodes are not automatically identified people or verified facts. The graph and readable list use the same traversal result; stale revisions and unavailable AGE fail closed. No SQL graph substitute is used.

Curators create one-use, seven-day viewer links from Account or an exhibit, then share manually. The token is exchanged and cleared from the fragment, the recipient signs in, and explicit acceptance creates viewer membership. Contributor capabilities cannot enroll viewers. Revoking an unredeemed link blocks enrollment; revoke membership separately after someone joins. Existing sessions recheck membership for each resource. An exhibit QR encodes only the stable opaque URL, grants no access, and is generated locally by the server without a third-party QR service. Unauthenticated users see a generic access prompt. Dev sign-in retains the exhibit URL; OIDC carries a restricted internal return path (live provider callback verification remains open).

Curators can confirm **Remove answer** in reviewed answers; contributors retain their own private removal receipt. Both paths remove transcript versions, original/normalized/prompt audio references, claim excerpts, story blocks and generated quest snapshots. Affected publication is withdrawn. Storage and graph cleanup have explicit progress/retry states; completed storage alone does not claim graph cleanup. New contributions made under independently granted consent remain separate sources. Provider and backup erasure is not claimed.

## Remaining P0 release work

TH-11/12/14 now pass local implementation checks. Physical second-device QR scanning over HTTPS, real phone microphone/camera/native installation, fluent Tamil consent/copy review, full accessibility review, live managed OIDC and real Azure remain release gates. Production AGE packaging and least-privilege provisioning require controlled validation. pgvector is provisioned locally; semantic retrieval stays deferred. No P1 started.

For deployment, use real private Blob configuration, a dedicated least-privilege PostgreSQL role, controlled migrations, HTTPS PUBLIC_ORIGIN, a random session secret and managed OIDC. List the OIDC subject (`sub`) of each account allowed to create a museum in `MUSEUM_CREATOR_SUBJECTS` (comma separated; empty means nobody). The `users` table shows it after first sign-in. Set `DEV_AUTH_ENABLED=0`; do not deploy local-service credentials. Shared server or AGE extension changes require the approvals in ARCHITECTURE.md.

## Competition delivery

See docs/DELIVERY.md for meaningful daily commits, official social tags and evidence-backed drafts. No backdated/empty progress commits, automatic posts or claimed points. The initial foundation was pushed as `2873533` under owner authorization; deployment, posts and submissions remain separate actions.
