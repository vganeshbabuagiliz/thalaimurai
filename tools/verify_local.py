"""Exercise real project-local PostgreSQL + Azure Blob emulator through FastAPI.
All temporary rows/blobs created here are removed after verification.
"""
from pathlib import Path
import json
import os
import sys
from io import BytesIO
from uuid import uuid4
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/api"))
from dotenv import load_dotenv
load_dotenv(ROOT / "apps/api/.env", override=True)
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from PIL import Image
from app.main import create_app
from app.models import CaptureRequest, Asset, AuthSession, Exhibit, Membership, Museum

app = create_app()
origin = os.environ["PUBLIC_ORIGIN"]
museum_id = None
asset_keys = []
try:
    with TestClient(app, base_url=origin) as client:
        options = client.get("/api/v1/auth/options").json()
        headers = {"Origin": origin, "X-CSRF-Token": options["csrf_token"]}
        response = client.post("/api/v1/auth/dev", json={"username": "curator@thalaimurai.local", "password": "thalaimurai-dev"}, headers=headers)
        assert response.status_code == 200, response.text
        me = client.get("/api/v1/me").json()
        headers["X-CSRF-Token"] = me["csrf_token"]
        headers["Idempotency-Key"] = str(uuid4())
        museum = client.post("/api/v1/museums", json={"title": "Synthetic integration " + uuid4().hex[:8]}, headers=headers)
        assert museum.status_code == 201, museum.text
        museum_id = museum.json()["id"]
        data = BytesIO()
        Image.new("RGB", (100, 120), "#805538").save(data, "PNG")
        result = client.post(f"/api/v1/museums/{museum_id}/exhibits/capture", data={"title": "Synthetic image for integration verification", "context": "Not a real family object", "identity_confirmed": "true"}, files={"image": ("synthetic.png", data.getvalue(), "image/png")}, headers=headers)
        assert result.status_code == 201, result.text
        item = result.json()
        with app.state.sessions() as db:
            asset = db.get(Asset, item["cover_asset_id"])
            asset_keys = [asset.blob_key, asset.preview_blob_key]
            assert app.state.image_store.get(asset.blob_key) == data.getvalue()
        preview = client.get(f"/api/v1/assets/{item['cover_asset_id']}/content")
        assert preview.status_code == 200 and preview.headers["content-type"] == "image/jpeg"
        assert preview.headers["cache-control"] == "no-store"
        assert client.get(f"/api/v1/museums/{museum_id}/exhibits").json()[0]["cover_asset_id"] == item["cover_asset_id"]
        assert client.get(f"/api/v1/exhibits/{item['id']}").status_code == 200
        assert client.post("/api/v1/auth/signout", headers=headers).status_code == 200
        assert client.get(f"/api/v1/assets/{item['cover_asset_id']}/content").status_code == 401
    evidence = {"verified_at": datetime.now(timezone.utc).isoformat(), "database": "PostgreSQL, isolated project-local cluster", "storage": "Azure Blob SDK with private Azurite container", "checks": ["dev sign-in", "museum creation", "multipart image capture", "original preserved", "private preview", "gallery/detail", "sign-out blocks media"], "result": "passed", "live_cloud_or_oidc": False}
    (ROOT / ".local/integration-verification.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))
finally:
    for key in asset_keys:
        app.state.image_store.delete(key)
    if museum_id:
        with app.state.sessions() as db:
            db.execute(delete(CaptureRequest).where(CaptureRequest.museum_id == museum_id))
            db.execute(delete(Asset).where(Asset.museum_id == museum_id))
            db.execute(delete(Exhibit).where(Exhibit.museum_id == museum_id))
            db.execute(delete(Membership).where(Membership.museum_id == museum_id))
            db.execute(delete(Museum).where(Museum.id == museum_id))
            db.commit()
    app.state.engine.dispose()
