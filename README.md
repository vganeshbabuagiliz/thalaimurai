# Thalaimurai

Every object has a story. A private, mobile-first family museum for the Sarvam Year-End Hackathon's Call Family More track.

## Current development slice — TH-01 / TH-02 / TH-13

Working local flow: fixed development sign-in → create private museum → choose/capture an object photograph → confirm context → save → private image gallery/detail → sign out. Azure Blob SDK stores the original and a metadata-free display preview. Upload retries use idempotency keys. Cross-family access, viewer restrictions, session revocation and CSRF remain enforced.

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

The app works without installation. Use **Install help** in the header for guidance. Chrome/Edge on Android or desktop: browser menu → Install app / Add to Home screen when offered. Safari on iPhone/iPad: Share → Add to Home Screen → Add. Browser/version support varies. Real phone installation and live-device camera capture are still verification tasks; a valid manifest alone is not evidence of device testing. Private content needs a connection.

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

API unit tests use synthetic SQLite fixtures; UI unit tests simulate camera permissions and storage failures. `verify_local.py` uses real isolated PostgreSQL and the Azure Blob SDK against private Azurite; its temporary exhibits/blobs are cleaned up. Evidence is saved to ignored `.local/integration-verification.json`. This is not live Azure/OIDC/AGE/Sarvam verification.

## Supporting evidence — TH-03

Open an object → **Supporting evidence** → **Add supporting evidence**. Choose a JPEG/PNG/WebP image (up to 10 MiB) or static, unencrypted PDF (up to 15 MiB and 200 pages), enter a source label, then attach. Attachments are optional. The original object/cover is unchanged if an attachment fails; the selected file and label stay available for retry within the active browser session.

Image attachments receive metadata-free display previews and retain the private original. PDFs are download-only for curator review. Invalid, encrypted and recognized active/form/embedded-file PDFs are rejected. This is format validation, not a guarantee that a file is malware-free. Attachments are curator-review-only until the source publication flow is implemented; viewers cannot retrieve them even if an exhibit is published. No OCR is included.

Schema migration 0004 backfills earlier assets as cover photographs. Run `alembic upgrade head` before using this UI. From the root, `apps/api/.venv/Scripts/python tools/seed_evidence.py` adds clearly synthetic image/PDF examples to the existing synthetic dev exhibit. The integration verifier now exercises both cover capture and supporting sources.

## Remaining P0 work

TH-04–07 invitations and real Sarvam interview; TH-08–12 provenance-aware stories, conflicts, native AGE graph, quests, authorized viewer enrollment and QR; TH-14 consent and source-aware deletion. AGE remains approved and unprovisioned, with no relational-graph fallback. TH-13 microphone lifecycle verification follows the TH-06 interview implementation. Managed OIDC, real Azure deployment, native phone capture/install and complete accessibility verification remain release gates.

For deployment, use real private Blob configuration, a dedicated least-privilege PostgreSQL role, controlled migrations, HTTPS PUBLIC_ORIGIN, a random session secret and managed OIDC. Set `DEV_AUTH_ENABLED=0`; do not deploy local-service credentials. Shared server or AGE extension changes require the approvals in ARCHITECTURE.md.

## Competition delivery

See docs/DELIVERY.md for meaningful daily commits, official social tags and evidence-backed drafts. No backdated/empty progress commits, automatic posts or claimed points. The initial foundation was pushed as `2873533` under owner authorization; deployment, posts and submissions remain separate actions.
