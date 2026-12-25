# Thalaimurai

Every object has a story. A private, mobile-first family museum for the Sarvam Year-End Hackathon's Call Family More track.

## Current build

First P0 foundation: Next.js museum UI, managed OIDC login integration, private museum creation, curator-confirmed exhibit context, tenant/role filtering, CSRF checks, database migration and PWA manifest. This is **partial TH-01/TH-02/TH-13**, not a finished P0 release. No fake login, sample family history or simulated AI is presented as real.

Photo/media upload, viewer enrollment, contributor invitations, recording, Sarvam adapters, provenance/story approval, native AGE traversal, QR, deletion and full browser verification remain to build. AGE stays the approved graph engine; there is no relational graph fallback.

## Local setup

Use Node 22+ and Python 3.12. Copy `.env.example` to `apps/api/.env`, fill a random session secret and your dedicated development PostgreSQL URL. Keep secrets out of Git. Choose/configure a managed OIDC provider with callback `http://localhost:3000/api/v1/auth/callback`; set its discovery URL/client credentials in the API env file. No production/shared infrastructure changes are included.

From `apps/api`:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock.txt
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python -m uvicorn app.main:create_app --factory --reload --port 8000
```

From `apps/web`:

```powershell
npm ci
npm run dev
```

Open `http://localhost:3000`. Next.js proxies `/api` to FastAPI. API_ORIGIN optionally overrides `http://127.0.0.1:8000`. For deployment, PUBLIC_ORIGIN must be the browser's HTTPS origin; secure cookies are automatic outside loopback. Database tables are created by Alembic, never at API startup. Do not run migrations against a shared server without authorization. Extension provisioning is a separate controlled step, still pending.

## Verification

```powershell
# apps/api, with dependencies installed
python -m pytest -q
# apps/web
npm run typecheck
npm run build
```

Tests use synthetic records and SQLite only for fast access-control checks. They do not establish PostgreSQL/AGE compatibility, live OIDC behavior, Sarvam integration or real-device accessibility. No private data is stored in a service worker; none is installed in this foundation.

## Delivery and competition

Follow `docs/DELIVERY.md` for genuine daily commits and evidence-backed social drafts. Never backdate commits or claim unverified competition points. Push/publication requires the owner's instruction. Requirements and approved decisions are in `docs/`; work order is TH-01–TH-14 before optional P1.
