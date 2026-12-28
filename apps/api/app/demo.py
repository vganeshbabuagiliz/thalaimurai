"""Read-only guest scope for exactly one sealed fictional fixture.

Demo cookies are never accepted by the private actor/membership dependencies.
Neither client IDs nor environment settings can designate a family museum as a demo.
"""
import logging
import os
import re
import time
from hashlib import sha256

from fastapi import Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import demo_fixture as f
from .graph import connection, enabled, failure, graph_name, traverse
from .interviews import audio_response
from .models import AuthSession, Contribution, DemoRelease, Exhibit, Invitation, Membership, ProcessingJob, User

SESSION_SECONDS = 30 * 60
logger = logging.getLogger(__name__)


def configured():
    return os.environ.get("DEMO_ENABLED") == "1"


def unavailable(reason):
    # Reasons are fixed words, never stored content.
    logger.warning("demo_unavailable reason=%s", reason)
    return HTTPException(503, "The fictional demo is temporarily unavailable. Please try again later.")


def validate_release(session, require_enabled=True):
    if require_enabled and not configured():
        raise HTTPException(404, "This demo is unavailable.")
    release = session.get(DemoRelease, f.VERSION)
    if not release or not release.active or release.museum_id != f.MUSEUM_ID:
        raise unavailable("no_active_release")
    media = release.media
    if not isinstance(media, dict) or f.COVER_ID not in media or not set(media) <= {f.COVER_ID, *f.AUDIO_IDS}:
        raise unavailable("media_list")
    for asset_id, parts in media.items():
        if not isinstance(parts, dict) or set(parts) != ({"original", "preview"} if asset_id == f.COVER_ID else {"original"}):
            raise unavailable("media_parts")
        for seal in parts.values():
            if not isinstance(seal, dict) or not re.fullmatch(r"[a-f0-9]{64}", str(seal.get("sha256", ""))) or type(seal.get("bytes")) is not int or not 0 < seal["bytes"] <= 10 * 1024 * 1024:
                raise unavailable("media_seal")
    owner = session.get(User, f.OWNER_ID)
    if not owner or owner.issuer != "urn:thalaimurai:fictional-demo" or owner.subject != f.VERSION:
        raise unavailable("seed_identity")
    for model, expected in f.records(media).items():
        scope = model.id == f.MUSEUM_ID if model.__name__ == "Museum" else model.museum_id == f.MUSEUM_ID
        rows = session.scalars(select(model).where(scope)).all()
        if {r.id for r in rows} != {r["id"] for r in expected}:
            raise unavailable(f"rows_changed_{model.__name__}_new_text_needs_new_VERSION")
        by_id = {r.id: r for r in rows}
        if any(any(getattr(by_id[row["id"]], key) != value for key, value in row.items()) for row in expected):
            raise unavailable(f"rows_changed_{model.__name__}_new_text_needs_new_VERSION")
    # The seed identity cannot sign in or acquire family memberships. Source invitations
    # are deliberately closed; these are scripts, not human consent records.
    if session.scalar(select(Membership).where(Membership.museum_id == f.MUSEUM_ID).limit(1)) or session.scalar(select(AuthSession).where(AuthSession.user_id == f.OWNER_ID).limit(1)) or session.scalar(select(ProcessingJob).where(ProcessingJob.museum_id == f.MUSEUM_ID).limit(1)):
        raise unavailable("membership_session_or_job")
    for c in session.scalars(select(Contribution).where(Contribution.museum_id == f.MUSEUM_ID)):
        if c.deleted_at or not c.submitted_at:
            raise unavailable("source_state")
    if any(not inv.revoked_at for inv in session.scalars(select(Invitation).where(Invitation.museum_id == f.MUSEUM_ID))):
        raise unavailable("open_invitation")
    return release


def story_payload(release):
    """Serve only reviewed fixture fields; never follow an arbitrary family source FK."""
    rows = f.records(release.media)
    from .models import Claim, ClaimSource, Story
    claims = []
    for claim in rows[Claim]:
        sources = []
        for source in rows[ClaimSource]:
            if source["claim_id"] == claim["id"]:
                i = f.SOURCE_IDS.index(source["contribution_id"])
                sources.append({"label": f.LABELS[i], "excerpt": source["excerpt"],
                    "audio_url": f"/api/v1/demo/sources/{f.SOURCE_IDS[i]}/audio" if f.AUDIO_IDS[i] in release.media else None})
        claims.append({key: claim[key] for key in ("id", "subject", "predicate", "value", "status", "conflict_group")} | {"sources": sources})
    story = rows[Story][0]
    return {"id": story["id"], "status": "approved", "revision": story["revision"], "stale": False,
            "blocks": story["blocks"], "quest": None, "claims": claims}


def register_demo_routes(app, db, mutation, storage):
    def scope(request: Request, session: Session = Depends(db)):
        release = validate_release(session)
        access = request.session.get("demo_access")
        if not isinstance(access, dict) or access.get("epoch") != release.epoch or type(access.get("expires")) is not int or access["expires"] <= time.time():
            raise HTTPException(401, "Your demo session has ended. Open the fictional demo again.")
        return release

    def check_exhibit(exhibit_id):
        if exhibit_id != f.EXHIBIT_ID:
            raise HTTPException(404, "This demo resource is unavailable.")

    def media_bytes(release, asset_id, part):
        seal = release.media.get(asset_id, {}).get(part)
        if not seal:
            raise HTTPException(404, "This demo resource is unavailable.")
        raw = storage().get(f.blob_key(asset_id, part))
        if len(raw) != seal["bytes"] or sha256(raw).hexdigest() != seal["sha256"]:
            raise unavailable("blob_changed")
        return raw

    @app.post("/api/v1/demo/start", dependencies=[Depends(mutation)])
    def start(request: Request, session: Session = Depends(db)):
        release = validate_release(session)
        expires = int(time.time()) + SESSION_SECONDS
        request.session["demo_access"] = {"epoch": release.epoch, "expires": expires}
        return {"url": "/demo", "expires_at": expires, "fictional": True}

    @app.post("/api/v1/demo/end", dependencies=[Depends(mutation)])
    def end(request: Request):
        request.session.pop("demo_access", None)
        return {"ended": True}

    @app.get("/api/v1/demo/museum")
    def museum(release=Depends(scope)):
        return {"id": f.MUSEUM_ID, "title": "A fictional family museum", "fictional": True,
                "notice": "Scripted fictional accounts and synthetic voice samples. No real family data. No AI calls are made while browsing.",
                "exhibits": [{"id": f.EXHIBIT_ID, "title": f.TITLE, "context": f.CONTEXT,
                              "image_url": f"/api/v1/demo/assets/{f.COVER_ID}/content"}]}

    @app.get("/api/v1/demo/exhibits/{exhibit_id}/story")
    def story(exhibit_id: str, release=Depends(scope)):
        check_exhibit(exhibit_id)
        return {"story": story_payload(release), "fictional": True}

    @app.get("/api/v1/demo/exhibits/{exhibit_id}/graph")
    def graph(exhibit_id: str, release=Depends(scope), session: Session = Depends(db)):
        check_exhibit(exhibit_id)
        if not enabled(session):
            raise HTTPException(503, "The demo evidence graph is unavailable. Please try again later.")
        try:
            # Provisioning builds the projection. Guest reads never regenerate it.
            ids = traverse(connection(session), graph_name(f.MUSEUM_ID), f.EXHIBIT_ID, f.STORY_ID, 1)
            claims = story_payload(release)["claims"]
            if set(ids) != {c["id"] for c in claims}:
                raise unavailable("graph_mismatch")
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning("demo_graph_failed %s", failure(exc))
            raise HTTPException(503, "The demo evidence graph is unavailable. Please try again later.")
        return {"engine": "apache-age", "story_id": f.STORY_ID, "relations": claims, "fictional": True}

    @app.get("/api/v1/demo/assets/{asset_id}/content")
    def image(asset_id: str, release=Depends(scope)):
        if asset_id != f.COVER_ID:
            raise HTTPException(404, "This demo resource is unavailable.")
        return Response(media_bytes(release, asset_id, "preview"), media_type="image/jpeg")

    @app.get("/api/v1/demo/sources/{contribution_id}/audio")
    def audio(request: Request, contribution_id: str, release=Depends(scope)):
        if contribution_id not in f.SOURCE_IDS:
            raise HTTPException(404, "This demo resource is unavailable.")
        asset_id = f.AUDIO_IDS[f.SOURCE_IDS.index(contribution_id)]
        return audio_response(request, media_bytes(release, asset_id, "original"), "audio/wav")
