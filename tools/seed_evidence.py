"""Add clearly synthetic TH-03 sources to the existing synthetic dev exhibit."""
from pathlib import Path
from io import BytesIO
from uuid import uuid4
import os
import httpx
from dotenv import load_dotenv
from PIL import Image
from pypdf import PdfWriter

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / "apps/api/.env", override=True)
origin = os.environ["PUBLIC_ORIGIN"]
with httpx.Client(base_url=origin, timeout=30) as client:
    options = client.get("/api/v1/auth/options").json()
    headers = {"Origin": origin, "X-CSRF-Token": options["csrf_token"]}
    client.post("/api/v1/auth/dev", json={"username": "curator@thalaimurai.local", "password": "thalaimurai-dev"}, headers=headers).raise_for_status()
    headers["X-CSRF-Token"] = client.get("/api/v1/me").json()["csrf_token"]
    museums = client.get("/api/v1/museums").json()
    museum = next((m for m in museums if m["title"] == "Development collection — synthetic objects"), None)
    if not museum:
        raise SystemExit("Run tools/seed_local.py first. No unrelated museum will be modified.")
    objects = client.get(f"/api/v1/museums/{museum['id']}/exhibits").json()
    item = next((e for e in objects if e["title"] == "Synthetic test mark"), None)
    if not item:
        raise SystemExit("Run tools/seed_local.py first. No unrelated exhibit will be modified.")
    before = client.get(f"/api/v1/exhibits/{item['id']}/evidence")
    before.raise_for_status()
    labels = {e["source_label"] for e in before.json()}
    picture = BytesIO()
    Image.new("RGB", (320, 240), "#805538").save(picture, "PNG")
    document = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=400)
    writer.add_metadata({"/Title": "Synthetic TH-03 demonstration; not a real family document"})
    writer.write(document)
    for raw, mime, label in [(picture.getvalue(), "image/png", "Synthetic supporting image — test only"), (document.getvalue(), "application/pdf", "Synthetic PDF — test only")]:
        if label in labels:
            continue
        response = client.post(f"/api/v1/exhibits/{item['id']}/evidence", data={"source_label": label}, files={"file": ("synthetic", raw, mime)}, headers={**headers, "Idempotency-Key": str(uuid4())})
        response.raise_for_status()
    assert client.get(f"/api/v1/exhibits/{item['id']}").json() == item
    print("Synthetic supporting image and PDF available. Original exhibit and cover unchanged.")
