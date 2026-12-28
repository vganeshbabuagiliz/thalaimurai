"""Controlled provisioning of the fixed fictional fixture, never a private museum."""
from datetime import timedelta
from hashlib import sha256
from io import BytesIO
import secrets

from PIL import Image, ImageDraw
from sqlalchemy import select

from . import demo_fixture as f
from .demo import validate_release
from .graph import enabled, reconcile
from .interviews import now
from .media import prepare_image
from .models import DemoRelease, Museum, User, Invitation, Contribution, Exhibit, Story


def seed_fixture(session, store, voices=(), build_graph=True):
    prior = session.get(DemoRelease, f.VERSION)
    if prior:
        validate_release(session, require_enabled=False)
        if build_graph:
            if not enabled(session):
                raise RuntimeError("Enable/provision native AGE before preparing the demo graph.")
            reconcile(session, session.get(Exhibit, f.EXHIBIT_ID), session.get(Story, f.STORY_ID))
            session.commit()
        return prior
    if session.get(Museum, f.MUSEUM_ID) or session.get(User, f.OWNER_ID):
        raise RuntimeError("Reserved demo IDs already exist without a release. Refusing to repurpose or overwrite existing data.")
    if len(voices) not in (0, 2) or any(not raw.startswith(b"RIFF") or raw[8:12] != b"WAVE" for raw in voices):
        raise ValueError("Provide two synthetic WAV readings, or no audio.")
    # Original illustration, never a photograph borrowed from an existing museum.
    image = Image.new("RGB", (800, 600), "#f0e5d4")
    draw = ImageDraw.Draw(image)
    draw.ellipse((210, 440, 590, 500), fill="#b18a53")
    draw.polygon([(300, 445), (360, 355), (440, 355), (500, 445)], fill="#9f763e")
    draw.rounded_rectangle((373, 190, 427, 395), radius=18, fill="#b18a53")
    draw.ellipse((240, 145, 560, 230), fill="#bb9255")
    draw.arc((260, 130, 540, 210), 0, 180, fill="#704c2f", width=6)
    draw.ellipse((385, 105, 415, 160), fill="#d39b34")
    raw_image = BytesIO()
    image.save(raw_image, "PNG")
    original = raw_image.getvalue()
    blobs = {f.COVER_ID: {"original": original, "preview": prepare_image(original, "image/png")}}
    for asset_id, raw in zip(f.AUDIO_IDS, voices):
        blobs[asset_id] = {"original": raw}
    media = {asset_id: {part: {"sha256": sha256(raw).hexdigest(), "bytes": len(raw)} for part, raw in parts.items()} for asset_id, parts in blobs.items()}
    written = []
    try:
        for asset_id, parts in blobs.items():
            for part, raw in parts.items():
                key = f.blob_key(asset_id, part)
                mime = "image/jpeg" if part == "preview" else "image/png" if asset_id == f.COVER_ID else "audio/wav"
                # No release and no reserved rows exist, so anything here is from an interrupted run.
                store.delete(key)
                store.put(key, raw, mime)
                written.append(key)
        session.add(User(id=f.OWNER_ID, issuer="urn:thalaimurai:fictional-demo", subject=f.VERSION, display_name="Fictional demo fixture"))
        session.flush()
        rows = f.records(media)
        # FK dependency order; no Membership, AuthSession, live Invitation or job.
        from .models import Asset, Claim, ClaimSource, InterviewQuestion, TranscriptVersion
        for model in (Museum, Exhibit, Asset, InterviewQuestion, Invitation, Contribution, TranscriptVersion, Story, Claim, ClaimSource):
            for fields in rows[model]:
                extra = {}
                if model is Invitation:
                    extra = {"token_hash": secrets.token_hex(32), "expires_at": now() - timedelta(days=1), "revoked_at": now()}
                elif model is Contribution:
                    extra = {"claim_hash": secrets.token_hex(32), "consent_at": now(), "submitted_at": now()}
                session.add(model(**fields, **extra))
            session.flush()
        release = DemoRelease(id=f.VERSION, museum_id=f.MUSEUM_ID, epoch=secrets.token_urlsafe(32), active=True, media=media)
        session.add(release)
        session.flush()
        validate_release(session, require_enabled=False)
        if build_graph:
            if not enabled(session):
                raise RuntimeError("Enable/provision native AGE before preparing the demo graph.")
            reconcile(session, session.get(Exhibit, f.EXHIBIT_ID), session.get(Story, f.STORY_ID))
        session.commit()
        return release
    except Exception:
        session.rollback()
        for key in written:
            store.delete(key)
        raise
