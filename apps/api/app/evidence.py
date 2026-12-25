"""TH-03 curator-review attachments. No OCR or automatic publication."""
import json
from hashlib import sha256
from uuid import UUID

from fastapi import Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .media import MAX_IMAGE_BYTES, MAX_PDF_BYTES, MediaUnavailable, prepare_image, validate_pdf
from .models import Asset, EvidenceRequest, Exhibit, User, new_id


def register_evidence_routes(app, db, actor, mutation, membership, storage):
    def exhibit_for_curator(session, exhibit_id, user_id):
        item = session.get(Exhibit, exhibit_id)
        if not item:
            raise HTTPException(404, "This private resource is unavailable.")
        membership(session, item.museum_id, user_id, curator=True)
        return item

    def result(asset):
        return {"id": asset.id, "source_label": asset.source_label, "mime": asset.mime, "byte_size": asset.byte_size, "created_at": asset.created_at.isoformat(), "preview_url": f"/api/v1/assets/{asset.id}/content" if asset.preview_blob_key else None, "download_url": f"/api/v1/assets/{asset.id}/download", "review_status": "curator_review"}

    @app.get("/api/v1/exhibits/{exhibit_id}/evidence")
    def evidence_list(exhibit_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        item = exhibit_for_curator(session, exhibit_id, user.id)
        assets = session.scalars(select(Asset).where(Asset.museum_id == item.museum_id, Asset.exhibit_id == item.id, Asset.kind == "support").order_by(Asset.created_at, Asset.id)).all()
        return [result(asset) for asset in assets]

    @app.post("/api/v1/exhibits/{exhibit_id}/evidence", status_code=201, dependencies=[Depends(mutation)])
    def attach_evidence(request: Request, exhibit_id: str, source_label: str = Form(..., min_length=1, max_length=160), file: UploadFile = File(...), user: User = Depends(actor), session: Session = Depends(db)):
        item = exhibit_for_curator(session, exhibit_id, user.id)
        label = source_label.strip()
        if not label or any(ord(char) < 32 for char in label):
            raise HTTPException(422, "Enter a source label in a single line, up to 160 characters.")
        raw = file.file.read(MAX_PDF_BYTES + 1)
        if len(raw) > MAX_PDF_BYTES or (file.content_type in ("image/jpeg", "image/png", "image/webp") and len(raw) > MAX_IMAGE_BYTES):
            raise HTTPException(413, "Choose an image up to 10 MB or a PDF up to 15 MB.")
        try:
            if file.content_type == "application/pdf":
                validate_pdf(raw)
                preview = None
            else:
                preview = prepare_image(raw, file.content_type)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        try:
            request_key = str(UUID(request.headers.get("Idempotency-Key", "")))
        except ValueError:
            raise HTTPException(400, "Refresh the attachment form before trying again.")
        fingerprint = sha256(json.dumps([item.museum_id, item.id, label, file.content_type, sha256(raw).hexdigest()]).encode()).hexdigest()
        prior = session.get(EvidenceRequest, (user.id, request_key))
        if prior:
            if prior.fingerprint != fingerprint or prior.museum_id != item.museum_id or prior.exhibit_id != item.id:
                raise HTTPException(409, "This attachment request was already used. Start a new attachment.")
            return result(session.get(Asset, prior.asset_id))
        asset_id = new_id()
        original_key = f"{item.museum_id}/{item.id}/{asset_id}/original"
        preview_key = f"{item.museum_id}/{item.id}/{asset_id}/preview.jpg" if preview else None
        store = storage()
        stored = []
        try:
            store.put(original_key, raw, file.content_type)
            stored.append(original_key)
            if preview_key:
                store.put(preview_key, preview, "image/jpeg")
                stored.append(preview_key)
            asset = Asset(id=asset_id, museum_id=item.museum_id, exhibit_id=item.id, kind="support", blob_key=original_key, preview_blob_key=preview_key, mime=file.content_type, source_label=label, byte_size=len(raw), checksum=sha256(raw).hexdigest())
            session.add(asset)
            session.flush()
            session.add(EvidenceRequest(user_id=user.id, request_key=request_key, museum_id=item.museum_id, exhibit_id=item.id, asset_id=asset.id, fingerprint=fingerprint))
            session.commit()
        except Exception:
            session.rollback()
            cleanup_failed = False
            for key in stored:
                try:
                    store.delete(key)
                except MediaUnavailable:
                    cleanup_failed = True
            if cleanup_failed:
                raise MediaUnavailable("The attachment was not added. Private storage cleanup needs an administrator retry; the main object is unchanged.")
            raise MediaUnavailable("The attachment could not be saved. The main object is unchanged; please retry.")
        return result(asset)

    @app.get("/api/v1/assets/{asset_id}/download")
    def download_evidence(asset_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        asset = session.get(Asset, asset_id)
        if not asset or asset.kind != "support":
            raise HTTPException(404, "This private resource is unavailable.")
        item = exhibit_for_curator(session, asset.exhibit_id, user.id)
        if item.museum_id != asset.museum_id:
            raise HTTPException(404, "This private resource is unavailable.")
        extension = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[asset.mime]
        return Response(storage().get(asset.blob_key), media_type=asset.mime, headers={"Content-Disposition": f'attachment; filename="supporting-evidence.{extension}"', "Content-Security-Policy": "sandbox; default-src 'none'", "X-Download-Options": "noopen"})
