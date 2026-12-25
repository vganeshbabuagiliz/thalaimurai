"""Create one explicitly synthetic local exhibit through the development API."""
from pathlib import Path
import json
import os
import sys
import httpx
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/api"))
from dotenv import load_dotenv
load_dotenv(ROOT / "apps/api/.env", override=True)
from PIL import Image, ImageDraw
from io import BytesIO
from uuid import uuid4

origin = os.environ["PUBLIC_ORIGIN"]
with httpx.Client(base_url=origin, timeout=30) as client:
    options = client.get("/api/v1/auth/options").json()
    headers = {"Origin": origin, "X-CSRF-Token": options["csrf_token"]}
    client.post("/api/v1/auth/dev", json={"username": "curator@thalaimurai.local", "password": "thalaimurai-dev"}, headers=headers).raise_for_status()
    headers["X-CSRF-Token"] = client.get("/api/v1/me").json()["csrf_token"]
    headers["Idempotency-Key"] = str(uuid4())
    museums = client.get("/api/v1/museums").json()
    museum = next((m for m in museums if m["title"] == "Development collection — synthetic objects"), None)
    if museum is None:
        museum = client.post("/api/v1/museums", json={"title": "Development collection — synthetic objects"}, headers=headers).json()
    exhibits = client.get(f"/api/v1/museums/{museum['id']}/exhibits").json()
    if not any(e["title"] == "Synthetic test mark" for e in exhibits):
        image = Image.new("RGB", (800,600), "#e9dcc7")
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((200,100,600,500), radius=32, fill="#805538")
        draw.line([(280,220),(520,220)], fill="#f4ebdb", width=18)
        draw.line([(400,220),(400,420)], fill="#f4ebdb", width=18)
        draw.line([(300,170),(500,170)], fill="#f4ebdb", width=18)
        raw = BytesIO()
        image.save(raw, "PNG")
        (ROOT / ".local/synthetic-object.png").write_bytes(raw.getvalue())
        response = client.post(f"/api/v1/museums/{museum['id']}/exhibits/capture", data={"title": "Synthetic test mark", "context": "A generated geometric illustration for local upload testing. This is not a real family object or a historical account.", "identity_confirmed": "true"}, files={"image": ("synthetic-object.png", raw.getvalue(), "image/png")}, headers=headers)
        response.raise_for_status()
    print("Synthetic local exhibit available in the development collection.")
