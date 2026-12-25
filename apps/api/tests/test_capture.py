from io import BytesIO
from uuid import uuid4
from datetime import datetime, timedelta, timezone
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select

from app.main import create_app
from app.media import MediaUnavailable, MAX_IMAGE_BYTES
from app.models import Asset, AuthSession, Base, Exhibit
from test_access import setup, signin, SECRET, ORIGIN


class MemoryStore:
    def __init__(self):
        self.objects = {}
        self.fail_preview = False

    def put(self, key, data, mime):
        if self.fail_preview and key.endswith("preview.jpg"):
            raise MediaUnavailable("Synthetic storage failure")
        self.objects[key] = data

    def get(self, key):
        return self.objects[key]

    def delete(self, key):
        self.objects.pop(key, None)


def photo():
    data = BytesIO()
    image = Image.new("RGB", (48, 64), "#805538")
    exif = Image.Exif()
    exif[270] = "Synthetic metadata that must not appear in preview"
    image.save(data, "JPEG", exif=exif)
    return data.getvalue()


def upload(client, raw=None, mime="image/jpeg", key=None, **fields):
    return client.post("/api/v1/museums/museum/exhibits/capture", data={"title": "Synthetic photograph", "context": "Test only", "identity_confirmed": "true", **fields}, files={"image": ("object.jpg", photo() if raw is None else raw, mime)}, headers={"Origin": ORIGIN, "X-CSRF-Token": "test-csrf", "Idempotency-Key": key or str(uuid4())})


def test_image_original_preserved_preview_sanitized_and_access_control(setup):
    app, client = setup
    store = app.state.image_store = MemoryStore()
    signin(client, "owner")
    raw = photo()
    response = upload(client, raw)
    assert response.status_code == 201
    asset_id = response.json()["cover_asset_id"]
    with app.state.sessions() as db:
        asset = db.get(Asset, asset_id)
        assert store.objects[asset.blob_key] == raw
        assert asset.checksum == sha256(raw).hexdigest()
        assert asset.byte_size == len(raw)
    preview = client.get(f"/api/v1/assets/{asset_id}/content")
    assert preview.status_code == 200
    assert preview.headers["cache-control"] == "no-store"
    with Image.open(BytesIO(preview.content)) as image:
        assert image.format == "JPEG"
        assert len(image.getexif()) == 0
    signin(client, "outsider")
    assert client.get(f"/api/v1/assets/{asset_id}/content").status_code == 404
    assert upload(client).status_code == 404
    signin(client, "viewer")
    assert client.get(f"/api/v1/assets/{asset_id}/content").status_code == 404
    assert upload(client).status_code == 404
    with app.state.sessions() as db:
        db.get(Exhibit, response.json()["id"]).status = "published"
        db.commit()
    assert client.get(f"/api/v1/assets/{asset_id}/content").status_code == 200
    client.cookies.clear()
    assert client.get(f"/api/v1/assets/{asset_id}/content").status_code == 401


@pytest.mark.parametrize("raw,mime", [(b"not an image", "image/jpeg"), (b"<svg/>", "image/svg+xml"), (None, "image/png")])
def test_invalid_images_never_create_exhibit(setup, raw, mime):
    app, client = setup
    store = app.state.image_store = MemoryStore()
    signin(client, "owner")
    assert upload(client, raw, mime).status_code == 422
    assert store.objects == {}
    with app.state.sessions() as db:
        assert db.scalar(select(func.count()).select_from(Exhibit)) == 2


def test_size_limit_and_confirmation(setup):
    app, client = setup
    app.state.image_store = MemoryStore()
    signin(client, "owner")
    assert upload(client, b"x" * (MAX_IMAGE_BYTES + 1)).status_code == 413
    assert upload(client, identity_confirmed="false").status_code == 422
    response = client.post("/api/v1/museums/museum/exhibits/capture", content=b"x", headers={"Content-Length": str(MAX_IMAGE_BYTES + 100000), "Content-Type": "multipart/form-data"})
    assert response.status_code == 413


def test_storage_failure_rolls_back_and_retry_succeeds(setup):
    app, client = setup
    store = app.state.image_store = MemoryStore()
    signin(client, "owner")
    store.fail_preview = True
    assert upload(client).status_code == 503
    assert store.objects == {}
    with app.state.sessions() as db:
        assert db.scalar(select(func.count()).select_from(Exhibit)) == 2
    store.fail_preview = False
    assert upload(client).status_code == 201


def test_expired_session_cannot_read_private_exhibit(setup):
    app, client = setup
    signin(client, "owner")
    with app.state.sessions() as db:
        db.get(AuthSession, sha256(b"session-owner").hexdigest()).expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    assert client.get("/api/v1/exhibits/draft").status_code == 401


@pytest.mark.parametrize("env,origin", [("production", "http://localhost:3000"), ("development", "https://example.com"), ("development", "https://localhost:3000")])
def test_dev_login_rejected_in_production_or_nonlocal_configuration(monkeypatch, tmp_path, env, origin):
    monkeypatch.setenv("DEV_AUTH_ENABLED", "1")
    monkeypatch.setenv("APP_ENV", env)
    with pytest.raises(RuntimeError, match="Development sign-in"):
        create_app("sqlite:///" + str(tmp_path / "guard.db"), SECRET, origin)


def test_fixed_dev_login_requires_flags_origin_csrf_and_credentials(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "1")
    app = create_app("sqlite:///" + str(tmp_path / "dev.db"), SECRET, ORIGIN)
    Base.metadata.create_all(app.state.engine)
    with TestClient(app) as client:
        options = client.get("/api/v1/auth/options").json()
        assert options["development_login"] is True
        body = {"username": "curator@thalaimurai.local", "password": "thalaimurai-dev"}
        assert client.post("/api/v1/auth/dev", json=body).status_code == 403
        headers = {"Origin": ORIGIN, "X-CSRF-Token": options["csrf_token"]}
        assert client.post("/api/v1/auth/dev", json={**body, "password": "wrong"}, headers=headers).status_code == 401
        assert client.post("/api/v1/auth/dev", json=body, headers={**headers, "Origin": "https://elsewhere.invalid"}).status_code == 403
        assert client.post("/api/v1/auth/dev", json=body, headers=headers).status_code == 200
        me = client.get("/api/v1/me").json()
        assert me["development"] is True
        assert me["display_name"] == "Development curator"
        assert client.post("/api/v1/museums", json={"title": "Synthetic dev museum"}, headers={"Origin": ORIGIN, "X-CSRF-Token": me["csrf_token"]}).status_code == 201
    monkeypatch.setenv("DEV_AUTH_ENABLED", "0")
    disabled = create_app("sqlite:///" + str(tmp_path / "dev.db"), SECRET, ORIGIN)
    with TestClient(disabled) as production_client:
        production_client.cookies.update(client.cookies)
        assert production_client.get("/api/v1/me").status_code == 401
    app.state.engine.dispose()


def test_dev_login_disabled_by_default(setup):
    _, client = setup
    options = client.get("/api/v1/auth/options").json()
    assert options["development_login"] is False
    assert client.post("/api/v1/auth/dev", json={"username": "curator@thalaimurai.local", "password": "thalaimurai-dev"}, headers={"Origin": ORIGIN, "X-CSRF-Token": options["csrf_token"]}).status_code == 404


def test_capture_retry_is_idempotent_and_changed_payload_is_rejected(setup):
    app, client = setup
    store = app.state.image_store = MemoryStore()
    signin(client, "owner")
    key = str(uuid4())
    first = upload(client, key=key)
    second = upload(client, key=key)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert len(store.objects) == 2
    assert upload(client, key=key, title="A different intent").status_code == 409
