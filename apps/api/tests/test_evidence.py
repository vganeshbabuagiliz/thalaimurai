from io import BytesIO
from uuid import uuid4

import pytest
from pypdf import PdfWriter
from pypdf.generic import NameObject, DictionaryObject, TextStringObject
from sqlalchemy import func, select

from app.media import MAX_IMAGE_BYTES, MAX_PDF_BYTES
from app.models import Asset, Exhibit, Membership
from test_access import setup, signin, ORIGIN
from test_capture import MemoryStore, photo, upload


def pdf(active=False, encrypted=False):
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.add_metadata({"/Title": "Synthetic TH-03 fixture, not a family document"})
    if active:
        writer.root_object[NameObject("/OpenAction")] = DictionaryObject({NameObject("/S"): NameObject("/JavaScript"), NameObject("/JS"): TextStringObject("synthetic rejected fixture")})
    if encrypted:
        writer.encrypt("synthetic-test-only")
    writer.write(output)
    return output.getvalue()


@pytest.fixture
def prepared(setup):
    app, client = setup
    store = app.state.image_store = MemoryStore()
    signin(client, "owner")
    cover = upload(client).json()
    return app, client, store, cover


def attach(client, exhibit, raw=None, mime="image/jpeg", label="Synthetic source label", key=None, headers=None):
    return client.post(f"/api/v1/exhibits/{exhibit}/evidence", data={"source_label": label}, files={"file": ("untrusted-original-name", photo() if raw is None else raw, mime)}, headers=headers if headers is not None else {"Origin": ORIGIN, "X-CSRF-Token": "test-csrf", "Idempotency-Key": key or str(uuid4())})


@pytest.mark.parametrize("mime", ["image/jpeg", "application/pdf"])
def test_attachment_is_source_labeled_private_and_does_not_replace_cover(prepared, mime):
    app, client, store, cover = prepared
    original = photo() if mime == "image/jpeg" else pdf()
    response = attach(client, cover["id"], original, mime, label="  Synthetic invitation source  ")
    assert response.status_code == 201, response.text
    evidence = response.json()
    assert evidence["source_label"] == "Synthetic invitation source"
    assert evidence["review_status"] == "curator_review"
    assert (evidence["preview_url"] is None) == (mime == "application/pdf")
    listed = client.get(f"/api/v1/exhibits/{cover['id']}/evidence").json()
    assert len(listed) == 1 and listed[0]["id"] == evidence["id"]
    assert client.get(f"/api/v1/exhibits/{cover['id']}").json()["cover_asset_id"] == cover["cover_asset_id"]
    assert client.get(f"/api/v1/museums/museum/exhibits").json()[0]["cover_asset_id"] == cover["cover_asset_id"]
    download = client.get(evidence["download_url"])
    assert download.status_code == 200 and download.content == original
    assert download.headers["content-disposition"].startswith("attachment;")
    assert download.headers["cache-control"] == "no-store"
    assert download.headers["x-content-type-options"] == "nosniff"
    if evidence["preview_url"]:
        assert client.get(evidence["preview_url"]).status_code == 200
    with app.state.sessions() as db:
        asset = db.get(Asset, evidence["id"])
        assert asset.kind == "support" and store.objects[asset.blob_key] == original


def test_cross_family_viewer_anonymous_and_revoked_access_denied(prepared):
    app, client, _, cover = prepared
    image = attach(client, cover["id"]).json()
    document = attach(client, cover["id"], pdf(), "application/pdf").json()
    with app.state.sessions() as db:
        db.get(Exhibit, cover["id"]).status = "published"
        db.commit()
    for user in ("outsider", "viewer"):
        signin(client, user)
        assert client.get(f"/api/v1/exhibits/{cover['id']}/evidence").status_code == 404
        assert attach(client, cover["id"]).status_code == 404
        assert client.get(image["preview_url"]).status_code == 404
        assert client.get(image["download_url"]).status_code == 404
        assert client.get(document["download_url"]).status_code == 404
    signin(client, "owner")
    with app.state.sessions() as db:
        db.get(Membership, ("museum", "owner")).status = "revoked"
        db.commit()
    assert client.get(image["download_url"]).status_code == 404
    assert client.get(f"/api/v1/exhibits/{cover['id']}/evidence").status_code == 404
    client.cookies.clear()
    assert client.get(document["download_url"]).status_code == 401
    assert attach(client, cover["id"]).status_code == 403  # No session means CSRF rejects before actor lookup.


@pytest.mark.parametrize("raw,mime", [(b"not an image", "image/jpeg"), (b"<svg/>", "image/svg+xml"), (b"not a PDF", "application/pdf"), (b"%PDF-1.7\njunk\n%%EOF", "application/pdf"), (None, "application/pdf")])
def test_invalid_file_does_not_mutate_main_exhibit(prepared, raw, mime):
    app, client, store, cover = prepared
    before = dict(store.objects)
    response = attach(client, cover["id"], raw, mime)
    assert response.status_code == 422
    assert store.objects == before
    assert client.get(f"/api/v1/exhibits/{cover['id']}").json() == cover
    assert client.get(f"/api/v1/exhibits/{cover['id']}/evidence").json() == []


@pytest.mark.parametrize("active,encrypted", [(True, False), (False, True)])
def test_active_or_encrypted_pdf_rejected(prepared, active, encrypted):
    _, client, _, cover = prepared
    assert attach(client, cover["id"], pdf(active, encrypted), "application/pdf").status_code == 422


@pytest.mark.parametrize("raw,mime", [(b"x" * (MAX_IMAGE_BYTES + 1), "image/jpeg"), (b"x" * (MAX_PDF_BYTES + 1), "application/pdf")], ids=["oversized-image", "oversized-pdf"])
def test_oversized_supporting_file_rejected(prepared, raw, mime):
    _, client, _, cover = prepared
    assert attach(client, cover["id"], raw, mime).status_code == 413
    assert client.get(f"/api/v1/exhibits/{cover['id']}/evidence").json() == []


def test_upload_failure_and_retry_keep_main_object(prepared):
    _, client, store, cover = prepared
    before = dict(store.objects)
    key = str(uuid4())
    store.fail_preview = True
    assert attach(client, cover["id"], key=key).status_code == 503
    assert store.objects == before
    assert client.get(f"/api/v1/exhibits/{cover['id']}").json() == cover
    store.fail_preview = False
    first = attach(client, cover["id"], key=key)
    retry = attach(client, cover["id"], key=key)
    assert first.status_code == retry.status_code == 201
    assert first.json()["id"] == retry.json()["id"]
    assert len(store.objects) == len(before) + 2
    assert attach(client, cover["id"], key=key, label="Changed source").status_code == 409
    assert len(client.get(f"/api/v1/exhibits/{cover['id']}/evidence").json()) == 1


def test_labels_csrf_and_cover_download_are_restricted(prepared):
    _, client, _, cover = prepared
    assert attach(client, cover["id"], label="   ").status_code == 422
    assert attach(client, cover["id"], label="bad\nlabel").status_code == 422
    assert attach(client, cover["id"], headers={}).status_code == 403
    assert client.get(f"/api/v1/assets/{cover['cover_asset_id']}/download").status_code == 404
    assert attach(client, "missing-exhibit").status_code == 404
