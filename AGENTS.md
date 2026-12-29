# AGENTS.md — Thalaimurai

## Start here
Read PRD.md, USER_STORIES.md and STATUS.md (under docs/ once the repo is initialized). Respect PROJECT_INSTRUCTIONS.md. Product owner: Ganesh Babu V. Target track: Call Family More, Sarvam Year-End Hackathon.

## Build gate
Before official kickoff on Dec 25, 2026 IST, planning only unless organizers explicitly permit earlier development. Do not generate application scaffolding, commit, publish, or submit. Never backdate commits. Follow official Discord updates.

## Development after kickoff
- Implement P0 stories in dependency order; use exact story IDs in tasks and commit summaries. Do not start P1 while P0 is broken.
- Approved architecture v1.0: mobile-first Next.js/TypeScript PWA, FastAPI, PostgreSQL with Apache AGE and pgvector provisioning when feasible, private Azure Blob Storage and app-owned email OTP (ADR-12; legacy OIDC optional). Semantic retrieval is deferred. Prefer minimal deployable components; no Redis/Celery initially. Preserve infrastructure approval boundaries in ARCHITECTURE.md.
- Keep model calls server-side, API keys in environment variables, and mock providers in tests. Distinguish real integration from mocks in demos.
- Family data is private. Enforce museum membership on every resource; use expiring scoped invitation tokens and QR access that requires authorization. Consent before recording, allow review, revoke and delete. Avoid PII in logs, public repo and demo. No face identification, voice cloning or invented memories.
- Preserve original audio, transcript and source references. Mark AI-generated summaries, unconfirmed facts and contradictions. Never collapse conflicting testimony into a fabricated certainty.
- Test all changes: unit and integration tests as appropriate, mobile viewport, recording permissions, expired/revoked links, cross-family access, error/retry states, end-to-end core flow. Do not claim tests ran unless verified.
- Keep README setup and .env.example current (no secrets). Make meaningful daily commits during the valid build period; do not push or publish without the user's instructions and do not change unrelated files.
- Update STATUS.md: completed stories, evidence, blockers, decisions, next work. Record scope changes in PRD.md/User stories, with owner approval for material changes.
